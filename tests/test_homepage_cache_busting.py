from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_homepage_static_assets_are_versioned_to_bypass_stale_browser_cache():
    response = client.get("/")

    assert response.status_code == 200
    import re

    assert re.search(r'href="/static/styles\.css\?v=[^"]+"', response.text)
    assert re.search(r'src="/static/app\.js\?v=[^"]+"', response.text)
