from pathlib import Path


def test_scanner_ui_discloses_render_free_ephemeral_storage():
    html = Path("app/web/index.html").read_text(encoding="utf-8")
    assert html.count("On Render Free, local filesystem storage is ephemeral") == 2
    assert "Use a durable PostgreSQL database for production job history and recovery." in html
