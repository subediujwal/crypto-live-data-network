import sys,pathlib
from playwright.sync_api import sync_playwright
web=pathlib.Path(sys.argv[1])/'app/web'
def h(r):
    path=r.request.url.split('http://app.test',1)[-1].split('?')[0].split('#')[0]
    if path=='/': return r.fulfill(body=(web/'index.html').read_bytes(),content_type='text/html')
    if path.startswith('/static/'):
        f=web/path[8:]; return r.fulfill(body=f.read_bytes(),content_type='text/css' if f.suffix=='.css' else 'application/javascript')
    calls.append(path); r.fulfill(status=503,body='{}',content_type='application/json')
with sync_playwright() as p:
    b=p.chromium.launch();pg=b.new_page();calls=[];pg.route('**/*',h);pg.goto('http://app.test/');pg.wait_for_timeout(1000);print('landing calls',len(calls),end='; ')
    out={}
    for v in ['market-scanner','futures-research','futures-market-scanner','futures-scan-jobs','chart','markets']:
        if not pg.query_selector('#'+v): continue
        pg.goto('http://app.test/');pg.click('#resource-menu-toggle')
        btn=pg.query_selector(f'#resource-menu-items [data-open-view="{v}"]')
        if not btn: out[v]='no menu entry';continue
        btn.click();pg.wait_for_timeout(300);out[v]=pg.is_visible('#'+v)
    print(out);b.close()
