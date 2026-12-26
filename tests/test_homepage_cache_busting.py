import re

from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_homepage_static_assets_are_versioned_to_bypass_stale_browser_cache():
    response = client.get("/")

    assert response.status_code == 200
    for pattern, asset in (
        (r'href="(/static/styles\.css[^"]*)"', "styles.css"),
        (r'src="(/static/app\.js[^"]*)"', "app.js"),
    ):
        match = re.search(pattern, response.text)
        assert match, f"{asset} URL not found in homepage HTML"
        url = match.group(1)
        version = re.search(r"[?&]v=([A-Za-z0-9_.-]+)", url)
        assert version and len(version.group(1)) >= 8, (
            f"{asset} version parameter missing or too short: {url}"
        )
