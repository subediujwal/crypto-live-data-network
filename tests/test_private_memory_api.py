import base64
from copy import deepcopy

from fastapi.testclient import TestClient

from app.main import app
from app.memory import api as memory_api
from app.memory.store import MemoryStoreNotConfigured, MemoryStoreUnavailable


client = TestClient(app)
PASSWORD = "owner-private-memory-test-password"


def basic_headers():
    token = base64.b64encode(f"owner:{PASSWORD}".encode()).decode("ascii")
    return {"Authorization": f"Basic {token}"}


class MemoryStoreStub:
    def __init__(self):
        self.entries = []

    def status(self):
        return {"enabled": True, "backend": "private_github_branch", "encrypted_at_rest": True,
                "revision": len(self.entries), "entries": len(self.entries)}

    def list_entries(self, *, limit=50, offset=0):
        items = deepcopy(self.entries[offset:offset + limit])
        return {"items": items, "total": len(self.entries), "revision": len(self.entries)}

    def search(self, query, *, limit=50):
        needle = query.casefold()
        items = [item for item in self.entries
                 if needle in item["title"].casefold() or needle in item["content"].casefold()]
        return {"items": deepcopy(items[:limit]), "total": len(items), "revision": len(self.entries)}

    def get_entry(self, entry_id):
        for item in self.entries:
            if item["id"] == entry_id:
                return deepcopy(item)
        from app.memory.store import MemoryEntryNotFound
        raise MemoryEntryNotFound("The requested memory entry was not found.")

    def create_entry(self, *, title, content, tags=None):
        item = {"id": "a" * 32, "title": title, "content": content,
                "tags": tags or [], "created_at": "2026-12-25T00:00:00+00:00",
                "updated_at": "2026-12-25T00:00:00+00:00"}
        self.entries.append(item)
        return deepcopy(item)

    def update_entry(self, entry_id, changes):
        item = self.get_entry(entry_id)
        item.update(changes)
        self.entries[0] = item
        return deepcopy(item)

    def delete_entry(self, entry_id):
        self.entries = [item for item in self.entries if item["id"] != entry_id]


def enable_private_mode(monkeypatch):
    monkeypatch.setenv("APP_ACCESS_MODE", "private")
    monkeypatch.setenv("APP_ACCESS_USERNAME", "owner")
    monkeypatch.setenv("APP_ACCESS_PASSWORD", PASSWORD)


def test_private_memory_routes_are_hidden_in_public_mode(monkeypatch):
    monkeypatch.setenv("APP_ACCESS_MODE", "public")
    response = client.get("/api/v1/private-memory/status")
    assert response.status_code == 404

    created = client.post(
        "/api/v1/private-memory/entries",
        json={"title": "note", "content": "private"},
    )
    updated = client.patch(
        "/api/v1/private-memory/entries/" + "a" * 32,
        json={"title": "note"},
    )
    deleted = client.delete("/api/v1/private-memory/entries/" + "a" * 32)
    assert created.status_code == updated.status_code == deleted.status_code == 404


def test_private_memory_routes_require_basic_auth(monkeypatch):
    enable_private_mode(monkeypatch)
    response = client.get("/api/v1/private-memory/status")
    assert response.status_code == 401
    assert response.headers["www-authenticate"].startswith("Basic ")
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["pragma"] == "no-cache"


def test_status_reports_not_configured_without_leaking_configuration(monkeypatch):
    enable_private_mode(monkeypatch)

    def not_configured():
        raise MemoryStoreNotConfigured("missing setup")

    monkeypatch.setattr(memory_api, "get_memory_store", not_configured)
    response = client.get("/api/v1/private-memory/status", headers=basic_headers())
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    assert response.json()["enabled"] is False
    assert "token" not in response.text.lower()
    assert "key" not in response.text.lower()


def test_memory_crud_search_and_no_store_headers(monkeypatch):
    enable_private_mode(monkeypatch)
    store = MemoryStoreStub()
    monkeypatch.setattr(memory_api, "get_memory_store", lambda: store)
    headers = {**basic_headers(), "X-CLDN-Memory-Request": "1"}

    status_response = client.get("/api/v1/private-memory/status", headers=basic_headers())
    assert status_response.status_code == 200
    assert status_response.headers["cache-control"] == "no-store"

    created = client.post(
        "/api/v1/private-memory/entries",
        json={"title": "Project plan", "content": "Remember the data audit", "tags": ["project"]},
        headers=headers,
    )
    assert created.status_code == 201
    assert created.headers["cache-control"] == "no-store"
    entry_id = created.json()["id"]

    listed = client.get("/api/v1/private-memory/entries", headers=basic_headers())
    assert listed.status_code == 200
    assert listed.json()["total"] == 1
    assert listed.headers["cache-control"] == "no-store"

    found = client.post(
        "/api/v1/private-memory/search",
        json={"query": "data", "limit": 50},
        headers=basic_headers(),
    )
    assert found.status_code == 200
    assert found.request.url.query == b""
    assert found.json()["total"] == 1
    legacy_get = client.get("/api/v1/private-memory/search?q=data", headers=basic_headers())
    assert legacy_get.status_code == 405

    updated = client.patch(
        f"/api/v1/private-memory/entries/{entry_id}",
        json={"title": "Project plan updated"},
        headers=headers,
    )
    assert updated.status_code == 200
    assert updated.json()["title"] == "Project plan updated"

    deleted = client.delete(f"/api/v1/private-memory/entries/{entry_id}", headers=headers)
    assert deleted.status_code == 204
    assert deleted.headers["cache-control"] == "no-store"


def test_memory_mutations_require_custom_same_origin_header(monkeypatch):
    enable_private_mode(monkeypatch)
    monkeypatch.setattr(memory_api, "get_memory_store", lambda: MemoryStoreStub())
    response = client.post(
        "/api/v1/private-memory/entries",
        json={"title": "Note", "content": "Private content"},
        headers=basic_headers(),
    )
    assert response.status_code == 403


def test_memory_update_requires_at_least_one_non_null_field(monkeypatch):
    enable_private_mode(monkeypatch)
    store = MemoryStoreStub()
    monkeypatch.setattr(memory_api, "get_memory_store", lambda: store)
    created = client.post(
        "/api/v1/private-memory/entries",
        json={"title": "Note", "content": "Private content"},
        headers={**basic_headers(), "X-CLDN-Memory-Request": "1"},
    )
    entry_id = created.json()["id"]
    response = client.patch(
        f"/api/v1/private-memory/entries/{entry_id}",
        json={},
        headers={**basic_headers(), "X-CLDN-Memory-Request": "1"},
    )
    assert response.status_code == 422


def test_memory_status_and_storage_responses_are_not_cached(monkeypatch):
    enable_private_mode(monkeypatch)
    monkeypatch.setattr(memory_api, "get_memory_store", lambda: MemoryStoreStub())
    for path in ("/api/v1/private-memory/status", "/api/v1/private-memory/entries"):
        response = client.get(path, headers=basic_headers())
        assert response.headers["cache-control"] == "no-store"


def test_private_memory_error_responses_are_never_cached(monkeypatch):
    # Validation and storage errors are still memory API responses and must
    # never be cached by browsers or intermediaries.
    enable_private_mode(monkeypatch)

    invalid = client.get(
        "/api/v1/private-memory/entries?limit=101",
        headers=basic_headers(),
    )
    assert invalid.status_code == 422
    assert invalid.headers["cache-control"] == "no-store"
    assert invalid.headers["pragma"] == "no-cache"

    def unavailable_store():
        raise MemoryStoreUnavailable("storage unavailable")

    monkeypatch.setattr(memory_api, "get_memory_store", unavailable_store)
    unavailable = client.get(
        "/api/v1/private-memory/entries",
        headers=basic_headers(),
    )
    assert unavailable.status_code == 503
    assert unavailable.headers["cache-control"] == "no-store"
    assert unavailable.headers["pragma"] == "no-cache"


def test_private_memory_hidden_route_response_is_never_cached(monkeypatch):
    monkeypatch.setenv("APP_ACCESS_MODE", "public")
    response = client.get("/api/v1/private-memory/status")
    assert response.status_code == 404
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["pragma"] == "no-cache"

    preflight = client.options(
        "/api/v1/private-memory/status",
        headers={
            "Origin": "https://new-research-market-dashboard.onrender.com",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert preflight.status_code == 200
    assert preflight.headers["cache-control"] == "no-store"
    assert preflight.headers["pragma"] == "no-cache"
    mutation_preflight = client.options(
        "/api/v1/private-memory/entries",
        headers={
            "Origin": "https://new-research-market-dashboard.onrender.com",
            "Access-Control-Request-Method": "PATCH",
            "Access-Control-Request-Headers": "content-type,x-cldn-memory-request",
        },
    )
    assert mutation_preflight.status_code == 200
    allowed_methods = mutation_preflight.headers.get("access-control-allow-methods", "")
    allowed_headers = mutation_preflight.headers.get("access-control-allow-headers", "").lower()
    assert "PATCH" in allowed_methods and "DELETE" in allowed_methods
    assert "x-cldn-memory-request" in allowed_headers
    assert mutation_preflight.headers["cache-control"] == "no-store"
    assert mutation_preflight.headers["pragma"] == "no-cache"
