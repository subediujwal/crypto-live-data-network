import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP_JS = (ROOT / "app/web/app.js").read_text()
HTML = (ROOT / "app/web/index.html").read_text()
CSS = (ROOT / "app/web/styles.css").read_text()


def test_every_menu_view_has_a_matching_section_and_visibility_rule():
    match = re.search(r"const RESOURCE_ITEMS=\[(.*?)\n\];", APP_JS, re.S)
    assert match, "RESOURCE_ITEMS declaration must remain discoverable"
    view_ids = re.findall(r'\bid:"([^"]+)"', match.group(1))
    assert view_ids, "Expected resource menu entries"

    for view_id in view_ids:
        if view_id == "api-docs":
            continue
        assert re.search(rf'id=["\']{re.escape(view_id)}["\']', HTML), (
            f"Menu view {view_id!r} has no matching HTML section"
        )
        selector = f'body[data-view="{view_id}"] #{view_id}'
        assert selector in CSS, (
            f"Menu view {view_id!r} has no CSS visibility selector"
        )


def test_research_screens_are_explicitly_reachable():
    for view_id in ("futures-research", "market-scanner"):
        assert f'body[data-view="{view_id}"] #{view_id}' in CSS
        assert re.search(rf'id=["\']{view_id}["\']', HTML)
