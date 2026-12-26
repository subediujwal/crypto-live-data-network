import sys,time,json,random,os,tempfile
from datetime import datetime,timezone
sys.path.insert(0,'.')
from app.analysis.binance_futures_candle_scanner import BinanceFuturesCandleScanner as Sc
from app.analysis.futures_scan_signal_pipeline import build_usdm_futures_signal_report as sig
from app.analysis.futures_scan_job import run_usdm_futures_scan_job as job
from app.exchanges.binance_futures_research import BinanceFuturesResearchAdapter as A
from app.scan_jobs import ScanJobStore, ScanJobWorker, MAX_CHECKPOINT_BYTES
from app.analysis.futures_quant_indicators import compute_futures_indicators as ind
ST={'15m':900000,'1h':3600000,'4h':14400000}
class Clock:
    t=0.0
    def __call__(s): return s.t
def make(n_pairs,latency,clock):
    start=int(time.time()*1000)
    syms=['BTC']+[f'C{i:03d}' for i in range(n_pairs-1)]
    def http(url,timeout):
        clock.t+=latency
        from urllib.parse import urlparse,parse_qs
        u=urlparse(url);q={k:v[0] for k,v in parse_qs(u.query).items()}
        if u.path.endswith('/time'): return json.dumps({'serverTime':int(time.time()*1000)}).encode()
        if u.path.endswith('exchangeInfo'): return json.dumps({'symbols':[{'symbol':s+'USDT','baseAsset':s,'quoteAsset':'USDT','marginAsset':'USDT','status':'TRADING','contractType':'PERPETUAL'} for s in syms]}).encode()
        if u.path.endswith('24hr'): return json.dumps([{'symbol':s+'USDT','quoteVolume':str(1e9-i),'closeTime':start} for i,s in enumerate(syms)]).encode()
        step=ST[q['interval']];now=int(time.time()*1000);last=now//step*step;r=random.Random(q['symbol']+q['interval']);p=100;rows=[]
        for k in range(int(q['limit']),-1,-1):
            o=last-k*step;c=p*(1+r.gauss(0,.004))
            rows.append([o,f'{p:.8f}',f'{max(p,c)*1.001:.8f}',f'{min(p,c)*.999:.8f}',f'{c:.8f}',f'{r.uniform(10000,90000):.8f}',o+step-1,f'{r.uniform(1e6,9e6):.8f}',1234,'5000.12345678','500000.12345678','0']);p=c
        return json.dumps(rows[-int(q['limit']):]).encode()
    return A(http_get=http)
for pairs,lat in ((50,0.0),(100,0.0),(50,0.4),(100,0.4),(100,0.8)):
    clk=Clock();ad=make(pairs,lat,clk);writes=[0,0,0]
    def cb(cp,pr):
        n=len(json.dumps(cp,separators=(',',':')));writes[0]+=1;writes[1]+=n;writes[2]=max(writes[2],n)
    rep=Sc(ad,request_weight_budget=1000,max_pairs=pairs,monotonic_clock=clk).scan(checkpoint_callback=cb)
    c=rep['sections']['candles']
    print(f'pairs={pairs} latency={lat}s done={c["completed_symbol_interval_pairs"]}/{c["requested_symbol_interval_pairs"]} ticker_skipped={c["ticker_unavailable_symbol_interval_pairs"]} writes={writes[0]} total_MB={writes[1]/1e6:.0f} max_ckpt_MB={writes[2]/1e6:.2f} limit_MB={MAX_CHECKPOINT_BYTES/1e6:.1f}')
    if lat==0:
        s=sig(rep); final=len(json.dumps({'schema_version':1,'current_stage':'completed','result':{'scan':rep,'signals':s}},separators=(',',':')))
        print('   final stored result MB=%.2f'%(final/1e6),'BTC:',s['results'][0]['symbol'],s['results'][0]['signal_status'],s['results'][0]['evidence'] and {t:s['results'][0]['evidence'][t]['btc_relative_return_pct_points'] for t in ('1h','4h')})
# real store + worker end to end
os.environ.update(APP_ACCESS_MODE='private',BINANCE_USDM_FUTURES_SCAN_ENABLED='true',BINANCE_USDM_FUTURES_DATA_USE_CLEARED='true')
for pairs in (50,100):
    d=tempfile.mkdtemp();st=ScanJobStore(d+'/j.db');clk=Clock();ad=make(pairs,0,clk)
    j,_=st.create_or_get({'scanner_type':'binance_usdm_futures','max_pairs':pairs,'request_weight_budget':1000})
    w=ScanJobWorker(st,lambda p,c,s:job(p,c,s,adapter=ad));t=time.time();w.start()
    while st.get(j['scan_id'])['state'] in('queued','running') and time.time()-t<400: time.sleep(.5)
    g=st.get(j['scan_id']);print('worker',pairs,g['state'],g['error_code'],g['error'],'secs=%.0f'%(time.time()-t),'db_MB=%.1f'%(sum(os.path.getsize(d+'/'+f) for f in os.listdir(d))/1e6));w.stop()
d=tempfile.mkdtemp();open(d+'/bad.db','wb').write(os.urandom(4096))
try: ScanJobStore(d+'/bad.db')
except Exception as e: print('corrupt db ->',type(e).__name__,e)
