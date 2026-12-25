from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_homepage_static_assets_are_versioned_to_bypass_stale_browser_cache():
    response = client.get("/")

    assert response.status_code == 200
    assert 'href="/static/styles.css?v=dark-global-20261225"' in response.text
    assert 'src="/static/app.js?v=b449056a1a993ab3"' in response.text
