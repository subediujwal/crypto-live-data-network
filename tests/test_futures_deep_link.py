from pathlib import Path


def test_futures_deep_link_opens_view_before_scrolling_and_loading():
    source = (Path(__file__).resolve().parents[1] / "app/web/app.js").read_text()
    start = source.index("const futuresDetailSymbol=")
    end = source.index('if($("futures-symbol"))$("futures-symbol").addEventListener("keydown"', start)
    handler = source[start:end]

    open_view = handler.index('openResource("futures-research")')
    scroll = handler.index('scrollIntoView')
    load = handler.index('loadFuturesResearch()')
    assert open_view < scroll < load
