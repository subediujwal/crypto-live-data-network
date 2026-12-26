from pathlib import Path


def test_scanner_ui_discloses_render_free_ephemeral_storage():
    html = Path("app/web/index.html").read_text(encoding="utf-8")
    assert html.count("On Render Free the filesystem is ephemeral") >= 2
    assert "a job can resume only while its database file survives" in html
    assert "No persistent disk is configured" in html
