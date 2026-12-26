from pathlib import Path


def test_scanner_ui_discloses_render_free_ephemeral_storage_without_suggesting_temporary_free_postgres():
    html = Path("app/web/index.html").read_text(encoding="utf-8")
    assert html.count("Render Free has no permanent durable database") == 2
    assert "can disappear on restart, spin-down or redeploy" in html
    assert "Use a durable PostgreSQL database for production job history and recovery." not in html
