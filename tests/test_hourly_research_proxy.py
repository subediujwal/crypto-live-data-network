from fastapi.testclient import TestClient

from app import main

client = TestClient(main.app)


def test_hourly_research_proxy_requires_server_side_token(monkeypatch):
    monkeypatch.delenv("GITHUB_RESEARCH_READ_TOKEN", raising=False)
    response = client.get("/api/v1/research/hourly/latest")
    assert response.status_code == 503
    assert response.json()["detail"]["data_status"] == "unavailable"


def test_hourly_research_proxy_only_reads_allowlisted_report(monkeypatch):
    monkeypatch.setenv("GITHUB_RESEARCH_READ_TOKEN", "test-read-only-token")
    response = client.get("/api/v1/research/hourly/unknown")
    assert response.status_code == 404


def test_hourly_research_proxy_keeps_token_server_side(monkeypatch):
    monkeypatch.setenv("GITHUB_RESEARCH_READ_TOKEN", "test-read-only-token")
    observed = {}

    class FakeResponse:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def read(self):
            return b'{"report_type":"hourly_market_research","reports":[]}'

    def fake_urlopen(request, timeout):
        observed["url"] = request.full_url
        observed["authorization"] = request.get_header("Authorization")
        observed["timeout"] = timeout
        return FakeResponse()

    monkeypatch.setattr(main.urllib.request, "urlopen", fake_urlopen)
    response = client.get("/api/v1/research/hourly/latest")
    assert response.status_code == 200
    assert response.json()["report_type"] == "hourly_market_research"
    assert observed["authorization"] == "Bearer test-read-only-token"
    assert observed["url"].endswith("/contents/docs/research/latest.json")
    assert observed["timeout"] == 12
    assert "test-read-only-token" not in response.text
    assert response.headers["cache-control"].startswith("public, max-age=60")
