"""Encrypted private memory storage backed by one private GitHub branch.

The GitHub Contents API is used only as a small personal-memory persistence
backend. The application keeps no plaintext disk cache or in-process fallback.
"""
from __future__ import annotations

import base64
import json
import os
import re
import threading
import time
import uuid
from copy import deepcopy
from datetime import datetime, timezone
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

from cryptography.fernet import Fernet, InvalidToken


MAX_ENTRIES = 300
MAX_TITLE_CHARS = 120
MAX_CONTENT_CHARS = 8_000
MAX_TAGS = 12
MAX_TAG_CHARS = 40
MAX_PLAINTEXT_BYTES = 350_000
MAX_ENCRYPTED_BYTES = 512_000
SCHEMA_VERSION = 1


class MemoryStoreError(Exception):
    """Base class for safe, non-sensitive storage errors."""


class MemoryStoreNotConfigured(MemoryStoreError):
    pass


class MemoryStoreUnavailable(MemoryStoreError):
    pass


class MemoryStoreConflict(MemoryStoreError):
    pass


class MemoryStoreCorrupt(MemoryStoreError):
    pass


class MemoryEntryNotFound(MemoryStoreError):
    pass


class MemoryStoreLimit(MemoryStoreError):
    pass


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _validate_entry_fields(title: str, content: str, tags: list[str]) -> tuple[str, str, list[str]]:
    if not isinstance(title, str) or not title.strip() or len(title.strip()) > MAX_TITLE_CHARS:
        raise ValueError("title must contain 1 to 120 characters")
    if not isinstance(content, str) or not content.strip() or len(content) > MAX_CONTENT_CHARS:
        raise ValueError("content must contain 1 to 8000 characters")
    if not isinstance(tags, list) or len(tags) > MAX_TAGS:
        raise ValueError("tags must contain no more than 12 values")
    clean_tags = []
    seen = set()
    for value in tags:
        if not isinstance(value, str) or not value.strip() or len(value.strip()) > MAX_TAG_CHARS:
            raise ValueError("each tag must contain 1 to 40 characters")
        item = value.strip()
        key = item.casefold()
        if key not in seen:
            clean_tags.append(item)
            seen.add(key)
    return title.strip(), content.strip(), clean_tags


class GitHubEncryptedMemoryStore:
    """Serialised, encrypted memory snapshots stored in a dedicated private branch.

    GitHub's blob SHA is used as an optimistic concurrency token. A stale writer
    receives MemoryStoreConflict; it is never allowed to silently overwrite a
    newer snapshot.
    """

    def __init__(
        self,
        *,
        repository: str,
        branch: str,
        path: str,
        token: str,
        encryption_key: str | bytes,
        transport=None,
        timeout_seconds: float = 10.0,
    ):
        if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", str(repository or "")):
            raise MemoryStoreNotConfigured("Private memory repository configuration is invalid.")
        if (
            not isinstance(branch, str) or not branch or len(branch) > 200
            or branch.startswith("/") or branch.endswith("/")
            or ".." in branch or "//" in branch or "\\" in branch
            or not re.fullmatch(r"[A-Za-z0-9._/-]+", branch)
        ):
            raise MemoryStoreNotConfigured("Private memory branch configuration is invalid.")
        if (
            not isinstance(path, str) or not path or len(path) > 240
            or path.startswith("/") or path.endswith("/")
            or "\\" in path or any(part in ("", ".", "..") for part in path.split("/"))
            or not re.fullmatch(r"[A-Za-z0-9._/-]+", path)
        ):
            raise MemoryStoreNotConfigured("Private memory path configuration is invalid.")
        if not isinstance(token, str) or not token.strip():
            raise MemoryStoreNotConfigured("Private memory storage credentials are not configured.")
        try:
            self._fernet = Fernet(encryption_key.encode("ascii") if isinstance(encryption_key, str) else encryption_key)
        except (TypeError, ValueError, UnicodeEncodeError):
            raise MemoryStoreNotConfigured("Private memory encryption key is missing or invalid.") from None
        self.repository = repository
        self.branch = branch
        self.path = path
        self._token = token.strip()
        self._timeout = max(2.0, min(float(timeout_seconds), 20.0))
        self._transport = transport or self._urlopen_transport
        self._write_lock = threading.RLock()
        self._repository_verify_lock = threading.Lock()
        self._private_repository_verified_at: float | None = None

    @classmethod
    def from_environment(cls, *, transport=None):
        token = os.getenv("AI_MEMORY_GITHUB_TOKEN", "").strip()
        encryption_key = os.getenv("AI_MEMORY_ENCRYPTION_KEY", "").strip()
        if not token or not encryption_key:
            raise MemoryStoreNotConfigured("Private memory storage has not been configured.")
        repository = os.getenv("AI_MEMORY_GITHUB_REPOSITORY", "").strip()
        if not repository:
            raise MemoryStoreNotConfigured(
                "Set AI_MEMORY_GITHUB_REPOSITORY to a separate owner-controlled private repository."
            )
        if repository.casefold() == "subediujwal/crypto-live-data-network":
            raise MemoryStoreNotConfigured(
                "Private memory must use a separate repository, never the public project repository."
            )
        branch = os.getenv("AI_MEMORY_GITHUB_BRANCH", "private-ai-memory-store").strip()
        path = os.getenv("AI_MEMORY_GITHUB_PATH", "private-memory/store.enc").strip()
        return cls(
            repository=repository,
            branch=branch,
            path=path,
            token=token,
            encryption_key=encryption_key,
            transport=transport,
        )

    @staticmethod
    def _urlopen_transport(method: str, url: str, headers: dict, body: bytes | None, timeout: float):
        request = Request(url, data=body, headers=headers, method=method)
        try:
            with urlopen(request, timeout=timeout) as response:
                return response.status, response.read(MAX_ENCRYPTED_BYTES * 2 + 100_000)
        except HTTPError as exc:
            return exc.code, b""
        except (URLError, TimeoutError, OSError):
            raise MemoryStoreUnavailable("The private memory storage service could not be reached.") from None

    def _contents_url(self) -> str:
        owner_repo = self.repository.split("/", 1)
        encoded_path = quote(self.path, safe="/")
        query = urlencode({"ref": self.branch})
        return f"https://api.github.com/repos/{owner_repo[0]}/{owner_repo[1]}/contents/{encoded_path}?{query}"

    def _branch_url(self) -> str:
        owner_repo = self.repository.split("/", 1)
        encoded_branch = quote(self.branch, safe="")
        return f"https://api.github.com/repos/{owner_repo[0]}/{owner_repo[1]}/branches/{encoded_branch}"

    def _repository_url(self) -> str:
        owner_repo = self.repository.split("/", 1)
        return f"https://api.github.com/repos/{owner_repo[0]}/{owner_repo[1]}"

    def _verify_private_repository(self) -> None:
        # A branch inherits repository visibility. Never write encrypted memory
        # into a repository that has become public or cannot be verified.
        with self._repository_verify_lock:
            now = time.monotonic()
            if self._private_repository_verified_at is not None and now - self._private_repository_verified_at < 60:
                return
            status_code, body = self._request("GET", url=self._repository_url())
            if status_code != 200:
                raise MemoryStoreUnavailable(
                    "The private memory repository visibility could not be verified."
                )
            try:
                metadata = json.loads(body)
            except (TypeError, ValueError, json.JSONDecodeError):
                raise MemoryStoreUnavailable(
                    "The private memory repository metadata is invalid."
                ) from None
            if not isinstance(metadata, dict) or metadata.get("private") is not True:
                raise MemoryStoreNotConfigured(
                    "Private memory requires a GitHub repository whose visibility is private."
                )
            self._private_repository_verified_at = time.monotonic()

    def _request(self, method: str, body: bytes | None = None, *, url: str | None = None):
        headers = {
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {self._token}",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "CryptoLiveDataNetwork-PrivateMemory/1.0",
        }
        if body is not None:
            headers["Content-Type"] = "application/json"
        try:
            status_code, response_body = self._transport(
                method, url or self._contents_url(), headers, body, self._timeout
            )
        except MemoryStoreError:
            raise
        except Exception:
            # Do not surface exception strings; HTTP libraries may include request context.
            raise MemoryStoreUnavailable("The private memory storage request failed.") from None
        return int(status_code), response_body or b""

    @staticmethod
    def _empty_document() -> dict:
        return {
            "schema_version": SCHEMA_VERSION,
            "revision": 0,
            "updated_at": _now(),
            "entries": [],
        }

    @staticmethod
    def _validate_document(document: object) -> dict:
        if (
            not isinstance(document, dict)
            or isinstance(document.get("schema_version"), bool)
            or document.get("schema_version") != SCHEMA_VERSION
        ):
            raise MemoryStoreCorrupt("The encrypted memory snapshot has an unsupported format.")
        revision = document.get("revision")
        entries = document.get("entries")
        if isinstance(revision, bool) or not isinstance(revision, int) or revision < 0:
            raise MemoryStoreCorrupt("The encrypted memory snapshot failed validation.")
        if not isinstance(entries, list) or len(entries) > MAX_ENTRIES:
            raise MemoryStoreCorrupt("The encrypted memory snapshot failed validation.")
        clean_entries = []
        for item in entries:
            if not isinstance(item, dict):
                raise MemoryStoreCorrupt("The encrypted memory snapshot failed validation.")
            entry_id = item.get("id")
            title = item.get("title")
            content = item.get("content")
            tags = item.get("tags")
            created_at = item.get("created_at")
            updated_at = item.get("updated_at")
            if (
                not isinstance(entry_id, str) or not re.fullmatch(r"[0-9a-f]{32}", entry_id)
                or not isinstance(title, str) or not title or len(title) > MAX_TITLE_CHARS
                or not isinstance(content, str) or not content or len(content) > MAX_CONTENT_CHARS
                or not isinstance(tags, list) or len(tags) > MAX_TAGS
                or any(not isinstance(tag, str) or not tag or len(tag) > MAX_TAG_CHARS for tag in tags)
                or not isinstance(created_at, str) or not isinstance(updated_at, str)
            ):
                raise MemoryStoreCorrupt("The encrypted memory snapshot failed validation.")
            clean_entries.append({
                "id": entry_id,
                "title": title,
                "content": content,
                "tags": tags,
                "created_at": created_at,
                "updated_at": updated_at,
            })
        updated_at = document.get("updated_at")
        if not isinstance(updated_at, str):
            raise MemoryStoreCorrupt("The encrypted memory snapshot failed validation.")
        return {
            "schema_version": SCHEMA_VERSION,
            "revision": revision,
            "updated_at": updated_at,
            "entries": clean_entries,
        }

    def _load(self) -> tuple[dict, str | None]:
        self._verify_private_repository()
        status_code, body = self._request("GET")
        if status_code == 404:
            # A missing contents path is valid for a new store, but a missing or
            # inaccessible branch must not be mistaken for an empty memory.
            branch_status, _branch_body = self._request("GET", url=self._branch_url())
            if branch_status != 200:
                raise MemoryStoreUnavailable("The configured private memory repository or branch is unavailable.")
            return self._empty_document(), None
        if status_code != 200:
            raise MemoryStoreUnavailable("The private memory snapshot could not be read.")
        try:
            response = json.loads(body)
            if not isinstance(response, dict) or response.get("encoding") != "base64":
                raise ValueError("invalid GitHub contents response")
            sha = response.get("sha")
            if not isinstance(sha, str) or not re.fullmatch(r"[0-9a-f]{40}", sha):
                raise ValueError("invalid file SHA")
            encoded = response.get("content")
            if not isinstance(encoded, str):
                raise ValueError("missing file content")
            raw = base64.b64decode("".join(encoded.split()), validate=True)
            if len(raw) > MAX_ENCRYPTED_BYTES:
                raise ValueError("encrypted snapshot exceeds size limit")
            plaintext = self._fernet.decrypt(raw)
            if len(plaintext) > MAX_PLAINTEXT_BYTES:
                raise ValueError("decrypted snapshot exceeds size limit")
            decoded = json.loads(plaintext)
            return self._validate_document(decoded), sha
        except (ValueError, TypeError, KeyError, UnicodeDecodeError, InvalidToken, json.JSONDecodeError):
            raise MemoryStoreCorrupt("The encrypted memory snapshot is invalid or cannot be decrypted.") from None

    def _save(self, document: dict, current_sha: str | None) -> None:
        plaintext = json.dumps(
            document, ensure_ascii=False, separators=(",", ":"), sort_keys=True
        ).encode("utf-8")
        if len(plaintext) > MAX_PLAINTEXT_BYTES:
            raise MemoryStoreLimit("The private memory snapshot is full. Remove old entries or shorten their content.")
        encrypted = self._fernet.encrypt(plaintext)
        if len(encrypted) > MAX_ENCRYPTED_BYTES:
            raise MemoryStoreLimit("The encrypted private memory snapshot exceeds its storage limit.")
        payload = {
            "message": "Update encrypted private AI memory",
            "content": base64.b64encode(encrypted).decode("ascii"),
            "branch": self.branch,
        }
        if current_sha:
            payload["sha"] = current_sha
        status_code, response_body = self._request(
            "PUT", json.dumps(payload, separators=(",", ":")).encode("utf-8")
        )
        if status_code == 409:
            raise MemoryStoreConflict("The private memory changed concurrently. Reload it and retry.")
        if status_code not in (200, 201):
            raise MemoryStoreUnavailable("The encrypted memory snapshot could not be saved.")
        try:
            result = json.loads(response_body)
            new_sha = result.get("content", {}).get("sha")
            if not isinstance(new_sha, str) or not re.fullmatch(r"[0-9a-f]{40}", new_sha):
                raise ValueError("missing updated file SHA")
        except (ValueError, TypeError, AttributeError, json.JSONDecodeError):
            raise MemoryStoreUnavailable("The memory storage service returned an unexpected save response.") from None

    def status(self) -> dict:
        with self._write_lock:
            document, _sha = self._load()
        return {
            "enabled": True,
            "backend": "private_github_branch",
            "encrypted_at_rest": True,
            "revision": document["revision"],
            "entries": len(document["entries"]),
        }

    def list_entries(self, *, limit: int = 50, offset: int = 0) -> dict:
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 100:
            raise ValueError("limit must be between 1 and 100")
        if isinstance(offset, bool) or not isinstance(offset, int) or not 0 <= offset <= 5000:
            raise ValueError("offset must be between 0 and 5000")
        document, _sha = self._load()
        entries = sorted(document["entries"], key=lambda item: item["updated_at"], reverse=True)
        return {
            "items": deepcopy(entries[offset:offset + limit]),
            "total": len(entries),
            "revision": document["revision"],
        }

    def search(self, query: str, *, limit: int = 50) -> dict:
        if not isinstance(query, str) or not 2 <= len(query.strip()) <= 120:
            raise ValueError("query must contain 2 to 120 characters")
        document, _sha = self._load()
        needle = query.strip().casefold()
        matches = [
            item for item in document["entries"]
            if needle in item["title"].casefold()
            or needle in item["content"].casefold()
            or any(needle in tag.casefold() for tag in item["tags"])
        ]
        matches.sort(key=lambda item: item["updated_at"], reverse=True)
        return {
            "items": deepcopy(matches[:max(1, min(int(limit), 100))]),
            "total": len(matches),
            "revision": document["revision"],
        }

    def get_entry(self, entry_id: str) -> dict:
        document, _sha = self._load()
        for item in document["entries"]:
            if item["id"] == entry_id:
                return deepcopy(item)
        raise MemoryEntryNotFound("The requested memory entry was not found.")

    def create_entry(self, *, title: str, content: str, tags: list[str] | None = None) -> dict:
        title, content, tags = _validate_entry_fields(title, content, tags or [])
        with self._write_lock:
            document, sha = self._load()
            if len(document["entries"]) >= MAX_ENTRIES:
                raise MemoryStoreLimit("The private memory workspace has reached its entry limit.")
            now = _now()
            item = {
                "id": uuid.uuid4().hex,
                "title": title,
                "content": content,
                "tags": tags,
                "created_at": now,
                "updated_at": now,
            }
            document["entries"].append(item)
            document["revision"] += 1
            document["updated_at"] = now
            self._save(document, sha)
            return deepcopy(item)

    def update_entry(self, entry_id: str, changes: dict) -> dict:
        if not isinstance(changes, dict) or not changes or set(changes) - {"title", "content", "tags"}:
            raise ValueError("provide one or more supported fields to update")
        with self._write_lock:
            document, sha = self._load()
            item = next((row for row in document["entries"] if row["id"] == entry_id), None)
            if item is None:
                raise MemoryEntryNotFound("The requested memory entry was not found.")
            title = changes.get("title", item["title"])
            content = changes.get("content", item["content"])
            tags = changes.get("tags", item["tags"])
            title, content, tags = _validate_entry_fields(title, content, tags)
            item.update({"title": title, "content": content, "tags": tags, "updated_at": _now()})
            document["revision"] += 1
            document["updated_at"] = item["updated_at"]
            self._save(document, sha)
            return deepcopy(item)

    def delete_entry(self, entry_id: str) -> None:
        with self._write_lock:
            document, sha = self._load()
            filtered = [item for item in document["entries"] if item["id"] != entry_id]
            if len(filtered) == len(document["entries"]):
                raise MemoryEntryNotFound("The requested memory entry was not found.")
            document["entries"] = filtered
            document["revision"] += 1
            document["updated_at"] = _now()
            self._save(document, sha)
