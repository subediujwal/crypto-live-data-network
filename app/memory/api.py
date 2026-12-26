"""Authenticated, private-only API for the encrypted AI memory workspace."""
from __future__ import annotations

import os
import threading

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Response, status
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.memory.store import (
    GitHubEncryptedMemoryStore,
    MemoryEntryNotFound,
    MemoryStoreConflict,
    MemoryStoreCorrupt,
    MemoryStoreError,
    MemoryStoreLimit,
    MemoryStoreNotConfigured,
    MemoryStoreUnavailable,
)


router = APIRouter(
    prefix="/api/v1/private-memory",
    tags=["private-memory"],
    dependencies=[],
)
_store_instance: GitHubEncryptedMemoryStore | None = None
_store_lock = threading.Lock()


def require_private_mode() -> None:
    if os.getenv("APP_ACCESS_MODE", "public").strip().lower() != "private":
        raise HTTPException(status_code=404, detail="Not found.")


def get_memory_store() -> GitHubEncryptedMemoryStore:
    global _store_instance
    with _store_lock:
        if _store_instance is not None:
            return _store_instance
        _store_instance = GitHubEncryptedMemoryStore.from_environment()
        return _store_instance


def reset_memory_store_for_tests() -> None:
    global _store_instance
    with _store_lock:
        _store_instance = None


def _set_no_store(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store"
    response.headers["Pragma"] = "no-cache"


def _run(operation):
    try:
        return operation()
    except MemoryEntryNotFound as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from None
    except MemoryStoreConflict as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from None
    except MemoryStoreLimit as exc:
        raise HTTPException(status_code=413, detail=str(exc)) from None
    except MemoryStoreNotConfigured:
        raise HTTPException(
            status_code=503,
            detail="Private memory storage is not configured. Add the required server-side credentials.",
        ) from None
    except (MemoryStoreCorrupt, MemoryStoreUnavailable):
        raise HTTPException(
            status_code=503,
            detail="Private memory storage is unavailable or its encrypted snapshot cannot be read.",
        ) from None
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    except MemoryStoreError:
        raise HTTPException(status_code=503, detail="Private memory storage is unavailable.") from None


def require_mutation_guard(
    header_value: str | None = Header(default=None, alias="X-CLDN-Memory-Request"),
) -> None:
    # A non-simple custom header prevents an HTML form on another origin from
    # issuing authenticated Basic-auth mutations as a cross-site request.
    if header_value != "1":
        raise HTTPException(status_code=403, detail="A same-origin memory request header is required.")


class MemoryCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str = Field(min_length=1, max_length=120)
    content: str = Field(min_length=1, max_length=8000)
    tags: list[str] = Field(default_factory=list, max_length=12)

    @field_validator("title", "content")
    @classmethod
    def nonblank_text(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("value must not be blank")
        return value.strip()

    @field_validator("tags")
    @classmethod
    def valid_tags(cls, values: list[str]) -> list[str]:
        cleaned = []
        seen = set()
        for value in values:
            if not isinstance(value, str) or not value.strip() or len(value.strip()) > 40:
                raise ValueError("each tag must contain 1 to 40 characters")
            item = value.strip()
            if item.casefold() not in seen:
                cleaned.append(item)
                seen.add(item.casefold())
        return cleaned


class MemoryUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str | None = Field(default=None, min_length=1, max_length=120)
    content: str | None = Field(default=None, min_length=1, max_length=8000)
    tags: list[str] | None = Field(default=None, max_length=12)

    @field_validator("title", "content")
    @classmethod
    def nonblank_optional_text(cls, value: str | None) -> str | None:
        if value is None:
            return value
        if not value.strip():
            raise ValueError("value must not be blank")
        return value.strip()

    @field_validator("tags")
    @classmethod
    def valid_optional_tags(cls, values: list[str] | None) -> list[str] | None:
        if values is None:
            return values
        cleaned = []
        seen = set()
        for value in values:
            if not isinstance(value, str) or not value.strip() or len(value.strip()) > 40:
                raise ValueError("each tag must contain 1 to 40 characters")
            item = value.strip()
            if item.casefold() not in seen:
                cleaned.append(item)
                seen.add(item.casefold())
        return cleaned

    @model_validator(mode="after")
    def require_at_least_one_field(self):
        if not self.model_fields_set:
            raise ValueError("provide at least one field to update")
        if any(getattr(self, name) is None for name in self.model_fields_set):
            raise ValueError("updated values cannot be null")
        return self


@router.get("/status")
def private_memory_status(
    response: Response,
    _private: None = Depends(require_private_mode),
):
    _set_no_store(response)
    try:
        result = get_memory_store().status()
        return result
    except MemoryStoreNotConfigured:
        return {
            "enabled": False,
            "backend": "not_configured",
            "encrypted_at_rest": None,
            "message": "Private memory is not configured. No local or plaintext fallback is used.",
        }
    except (MemoryStoreCorrupt, MemoryStoreUnavailable):
        raise HTTPException(
            status_code=503,
            detail="Private memory storage is unavailable or the encrypted snapshot is invalid.",
        ) from None


@router.get("/entries")
def list_private_memories(
    response: Response,
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0, le=5000),
    _private: None = Depends(require_private_mode),
):
    _set_no_store(response)
    return _run(lambda: get_memory_store().list_entries(limit=limit, offset=offset))


class MemorySearchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    query: str = Field(min_length=2, max_length=120)
    limit: int = Field(default=50, ge=1, le=100)

    @field_validator("query")
    @classmethod
    def valid_query(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("query must contain 2 to 120 nonblank characters")
        return cleaned


@router.post("/search")
def search_private_memories(
    body: MemorySearchRequest,
    response: Response,
    _private: None = Depends(require_private_mode),
):
    _set_no_store(response)
    return _run(lambda: get_memory_store().search(body.query, limit=body.limit))


@router.get("/entries/{entry_id}")
def get_private_memory(
    entry_id: str,
    response: Response,
    _private: None = Depends(require_private_mode),
):
    _set_no_store(response)
    return _run(lambda: get_memory_store().get_entry(entry_id))


@router.post("/entries", status_code=status.HTTP_201_CREATED)
def create_private_memory(
    body: MemoryCreateRequest,
    response: Response,
    _private: None = Depends(require_private_mode),
    _guard: None = Depends(require_mutation_guard),
):
    _set_no_store(response)
    return _run(lambda: get_memory_store().create_entry(
        title=body.title, content=body.content, tags=body.tags
    ))


@router.patch("/entries/{entry_id}")
def update_private_memory(
    entry_id: str,
    body: MemoryUpdateRequest,
    response: Response,
    _private: None = Depends(require_private_mode),
    _guard: None = Depends(require_mutation_guard),
):
    _set_no_store(response)
    changes = body.model_dump(exclude_unset=True)
    return _run(lambda: get_memory_store().update_entry(entry_id, changes))


@router.delete("/entries/{entry_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_private_memory(
    entry_id: str,
    response: Response,
    _private: None = Depends(require_private_mode),
    _guard: None = Depends(require_mutation_guard),
):
    _set_no_store(response)
    result = _run(lambda: get_memory_store().delete_entry(entry_id))
    return Response(status_code=status.HTTP_204_NO_CONTENT, headers={"Cache-Control": "no-store"})




class PrivateMemoryNoStoreMiddleware:
    """Mark every private-memory response as non-cacheable, including errors."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if (
            scope.get("type") != "http"
            or not (
                scope.get("path", "") == "/api/v1/private-memory"
                or scope.get("path", "").startswith("/api/v1/private-memory/")
            )
        ):
            await self.app(scope, receive, send)
            return

        async def send_no_store(message):
            if message.get("type") == "http.response.start":
                headers = [
                    (name, value)
                    for name, value in message.get("headers", [])
                    if name.lower() not in (b"cache-control", b"pragma")
                ]
                headers.extend([
                    (b"cache-control", b"no-store"),
                    (b"pragma", b"no-cache"),
                ])
                message = {**message, "headers": headers}
            await send(message)

        await self.app(scope, receive, send_no_store)
