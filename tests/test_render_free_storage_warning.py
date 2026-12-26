from pathlib import Path


def test_scanner_ui_discloses_render_free_local_storage_limitation():
    html = Path("app/web/index.html").read_text(encoding="utf-8")
    assert html.count("Render Free local SQLite is ephemeral") >= 2
    assert "may be lost on restart, spin-down or redeploy" in html
    assert "Use configured PostgreSQL for cross-redeploy durability" in html
