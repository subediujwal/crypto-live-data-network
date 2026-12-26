import base64
import json
from urllib.parse import parse_qs, urlsplit

import pytest
from cryptography.fernet import Fernet

from app.memory.store import (
    GitHubEncryptedMemoryStore,
    MemoryEntryNotFound,
    MemoryStoreConflict,
    MemoryStoreCorrupt,
    MemoryStoreLimit,
    MemoryStoreNotConfigured,
    MemoryStoreUnavailable,
)


class FakeGitHubContents:
    def __init__(self):
        self.sha = None
        self.raw = None
        self.requests = []
        self.private = True

    def transport(self, method, url, headers, body, timeout):
        self.requests.append((method, url, headers, body, timeout))
        assert url.startswith("https://api.github.com/repos/subediujwal/private-ai-memory-store")
        assert "top-secret-token" not in url
        assert headers["Authorization"] == "Bearer top-secret-token"
        if method == "GET" and url.rstrip("/").endswith("/repos/subediujwal/private-ai-memory-store"):
            return 200, json.dumps({"private": self.private}).encode()
        if "/contents/" in url:
            assert parse_qs(urlsplit(url).query).get("ref") == ["private-ai-memory-store"]
        if method == "GET" and "/branches/" in url:
            return 200, json.dumps({"name": "private-ai-memory-store"}).encode()
        if method == "GET":
            if self.raw is None:
                return 404, b""
            payload = {
                "sha": self.sha,
                "encoding": "base64",
                "content": base64.b64encode(self.raw).decode("ascii"),
                "size": len(self.raw),
            }
            return 200, json.dumps(payload).encode()
        payload = json.loads(body)
        assert payload["branch"] == "private-ai-memory-store"
        assert payload["message"] == "Update encrypted private AI memory"
        incoming_sha = payload.get("sha")
        if self.raw is not None and incoming_sha != self.sha:
            return 409, b""
        if self.raw is None and incoming_sha is not None:
            return 422, b""
        self.raw = base64.b64decode(payload["content"])
        self.sha = f"{(len(self.requests) + 1):040x}"
        return 201, json.dumps({"content": {"sha": self.sha}}).encode()


def make_store(fake=None, key=None):
    fake = fake or FakeGitHubContents()
    encryption_key = key or Fernet.generate_key()
    store = GitHubEncryptedMemoryStore(
        repository="subediujwal/private-ai-memory-store",
        branch="private-ai-memory-store",
        path="private-memory/store.enc",
        token="top-secret-token",
        encryption_key=encryption_key,
        transport=fake.transport,
    )
    return store, fake, encryption_key


def test_private_memory_round_trip_search_update_and_delete_are_encrypted():
    store, fake, key = make_store()
    created = store.create_entry(
        title="Market research",
        content="BTC support and data-quality notes",
        tags=["BTC", "research"],
    )
    assert len(created["id"]) == 32
    assert fake.raw is not None
    assert b"BTC support" not in fake.raw

    # The active GitHub file contains only a Fernet token, never the plaintext note.
    decoded = Fernet(key).decrypt(fake.raw)
    assert b"BTC support and data-quality notes" in decoded

    status = store.status()
    assert status["enabled"] is True
    assert status["entries"] == 1
    assert status["revision"] == 1

    fetched = store.get_entry(created["id"])
    assert fetched["content"] == "BTC support and data-quality notes"
    assert store.search("support")["total"] == 1
    assert store.list_entries()["total"] == 1

    updated = store.update_entry(created["id"], {"title": "Updated title", "tags": ["btc", "BTC"]})
    assert updated["title"] == "Updated title"
    assert updated["tags"] == ["btc"]

    store.delete_entry(created["id"])
    assert store.list_entries()["total"] == 0
    with pytest.raises(MemoryEntryNotFound):
        store.get_entry(created["id"])
    assert all(request[2]["Authorization"] == "Bearer top-secret-token" for request in fake.requests)


def test_wrong_encryption_key_fails_closed():
    fake = FakeGitHubContents()
    first, _, _ = make_store(fake=fake)
    first.create_entry(title="Secret", content="do not leak")
    second, _, _ = make_store(fake=fake)
    with pytest.raises(MemoryStoreCorrupt):
        second.list_entries()


def test_github_sha_conflict_is_not_silently_overwritten():
    fake = FakeGitHubContents()
    store, _, _key = make_store(fake=fake)

    def conflict(method, url, headers, body, timeout):
        if method == "GET" and url.rstrip("/").endswith("/repos/subediujwal/private-ai-memory-store"):
            return 200, json.dumps({"private": True}).encode()
        if method == "GET":
            empty_document = {
                "schema_version": 1,
                "revision": 0,
                "updated_at": "2026-12-25T00:00:00+00:00",
                "entries": [],
            }
            encrypted = store._fernet.encrypt(json.dumps(
                empty_document, separators=(",", ":"), sort_keys=True
            ).encode())
            payload = {
                "sha": "a" * 40,
                "encoding": "base64",
                "content": base64.b64encode(encrypted).decode(),
                "size": len(encrypted),
            }
            return 200, json.dumps(payload).encode()
        return 409, b""

    store._transport = conflict
    with pytest.raises(MemoryStoreConflict):
        store.create_entry(title="Concurrent", content="conflict")



def test_github_validation_error_is_not_misreported_as_concurrent_conflict():
    store, fake, _key = make_store()
    store.create_entry(title="Existing", content="valid")
    
    def validation_error(method, url, headers, body, timeout):
        if method == "PUT":
            return 422, b""
        return fake.transport(method, url, headers, body, timeout)

    store._transport = validation_error
    with pytest.raises(MemoryStoreUnavailable):
        store.create_entry(title="Another", content="validation failure")

def test_invalid_fields_are_rejected_and_snapshot_size_is_bounded():
    store, _fake, _key = make_store()
    with pytest.raises(ValueError):
        store.create_entry(title="  ", content="not blank")
    with pytest.raises(ValueError):
        store.create_entry(title="title", content="content", tags=["x" * 41])
    with pytest.raises(ValueError):
        store.create_entry(title="title", content="x" * 8_001)
    with pytest.raises(MemoryStoreLimit):
        store._save({"oversized": "x" * 360_000}, None)


def test_environment_requires_both_server_side_secrets(monkeypatch):
    monkeypatch.delenv("AI_MEMORY_GITHUB_TOKEN", raising=False)
    monkeypatch.delenv("AI_MEMORY_ENCRYPTION_KEY", raising=False)
    with pytest.raises(MemoryStoreNotConfigured):
        GitHubEncryptedMemoryStore.from_environment()


def test_github_contents_transport_uses_https_and_bounded_timeout():
    store, fake, _key = make_store()
    store.status()
    method, url, headers, _body, timeout = fake.requests[0]
    assert method == "GET"
    assert url.startswith("https://")
    assert 2 <= timeout <= 20
    assert headers["X-GitHub-Api-Version"] == "2022-11-28"


def test_corrupt_encrypted_snapshot_is_not_overwritten():
    fake = FakeGitHubContents()
    store, _, _ = make_store(fake=fake)
    fake.raw = b"not-a-fernet-token"
    fake.sha = "b" * 40
    with pytest.raises(MemoryStoreCorrupt):
        store.create_entry(title="Do not replace", content="corrupt data")



def test_missing_store_requires_a_real_configured_branch():
    store, fake, _key = make_store()

    def inaccessible(method, url, headers, body, timeout):
        if method == "GET" and url.rstrip("/").endswith("/repos/subediujwal/private-ai-memory-store"):
            return 200, json.dumps({"private": True}).encode()
        if method == "GET" and "/contents/" in url:
            return 404, b""
        if method == "GET" and "/branches/" in url:
            return 404, b""
        raise AssertionError("A store write must not run when its branch is unavailable.")

    store._transport = inaccessible
    with pytest.raises(MemoryStoreUnavailable):
        store.status()


def test_public_github_repository_is_rejected_before_memory_contents_are_read():
    fake = FakeGitHubContents()
    fake.private = False
    store, _, _ = make_store(fake=fake)

    with pytest.raises(MemoryStoreNotConfigured):
        store.status()

    assert len(fake.requests) == 1
    assert "/contents/" not in fake.requests[0][1]
    assert "/branches/" not in fake.requests[0][1]


def test_environment_requires_an_explicit_separate_memory_repository(monkeypatch):
    from cryptography.fernet import Fernet

    monkeypatch.setenv("AI_MEMORY_GITHUB_TOKEN", "token")
    monkeypatch.setenv("AI_MEMORY_ENCRYPTION_KEY", Fernet.generate_key().decode())
    monkeypatch.delenv("AI_MEMORY_GITHUB_REPOSITORY", raising=False)
    with pytest.raises(MemoryStoreNotConfigured, match="separate owner-controlled private repository"):
        GitHubEncryptedMemoryStore.from_environment()


def test_environment_rejects_project_repository_even_if_configured(monkeypatch):
    from cryptography.fernet import Fernet

    monkeypatch.setenv("AI_MEMORY_GITHUB_TOKEN", "token")
    monkeypatch.setenv("AI_MEMORY_ENCRYPTION_KEY", Fernet.generate_key().decode())
    monkeypatch.setenv("AI_MEMORY_GITHUB_REPOSITORY", "subediujwal/crypto-live-data-network")
    with pytest.raises(MemoryStoreNotConfigured, match="separate repository"):
        GitHubEncryptedMemoryStore.from_environment()
