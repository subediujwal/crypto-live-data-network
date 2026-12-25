from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_homepage_static_assets_are_versioned_to_bypass_stale_browser_cache():
    response = client.get("/")

    assert response.status_code == 200
    assert 'href="/static/styles.css?v=60017fdc7fbdd293"' in response.text
    assert 'src="/static/app.js?v=113d338b550fe325"' in response.text
