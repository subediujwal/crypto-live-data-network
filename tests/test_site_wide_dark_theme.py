from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CSS = (ROOT / "app/web/styles.css").read_text()
HTML = (ROOT / "app/web/index.html").read_text()


def test_dark_theme_applies_to_every_in_site_view():
    assert ":root{" in CSS and "color-scheme:dark" in CSS
    assert "body[data-view]{" in CSS
    for selector in (
        "body[data-view] .coin-research-card",
        "body[data-view] .futures-data-card",
        "body[data-view] .signal-summary-grid article",
        "body[data-view] .table-wrap",
        "body[data-view] .mobile-bottom-nav",
    ):
        assert selector in CSS


def test_dark_theme_covers_controls_and_content_surfaces():
    assert "body[data-view] input" in CSS
    assert "body[data-view] select" in CSS
    assert "body[data-view] .resource-menu" in CSS
    assert "body[data-view] footer" in CSS
    assert "background:#121a27" in CSS


def test_dark_stylesheet_has_a_new_cache_busting_version():
    assert "/static/styles.css?v=usdm-futures-integrated-dashboard-20261226" in HTML



def test_homepage_has_one_main_navigation_and_footer():
    assert HTML.count('<main>') == 1
    assert HTML.count('</main>') == 1
    assert HTML.count('class="mobile-bottom-nav"') == 1
    assert HTML.count("<footer>") == 1
