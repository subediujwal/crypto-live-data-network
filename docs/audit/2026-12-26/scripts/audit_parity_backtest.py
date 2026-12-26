import sys,json,random,time
sys.path.insert(0,'.')
from app.analysis.binance_futures_candle_scanner import BinanceFuturesCandleScanner as Sc
from app.exchanges.binance_futures_research import BinanceFuturesResearchAdapter as A
from app.analysis.futures_quant_indicators import compute_futures_indicators as ind
from app.analysis.futures_signal_eligibility import evaluate_futures_research_signal as ev
import app.analysis.usdm_futures_backtest as bt
# 1 candle closes mid-scan
ST=900000; T=1_800_000_000_000//14400000*14400000 + 5*ST
now=int(time.time()*1000); T=now//ST*ST
srv=T-1000
def http(url,timeout):
    from urllib.parse import urlparse,parse_qs
    u=urlparse(url);q={k:v[0] for k,v in parse_qs(u.query).items()}
    if u.path.endswith('/time'): return json.dumps({'serverTime':srv}).encode()
    if u.path.endswith('exchangeInfo'): return json.dumps({'symbols':[{'symbol':'BTCUSDT','baseAsset':'BTC','quoteAsset':'USDT','status':'TRADING','contractType':'PERPETUAL'}]}).encode()
    if u.path.endswith('24hr'): return json.dumps([{'symbol':'BTCUSDT','quoteVolume':'1','closeTime':srv}]).encode()
    step={'15m':ST,'1h':4*ST,'4h':16*ST}[q['interval']]
    last=T//step*step   # exchange has already opened the bar at T
    return json.dumps([[last-k*step,'1','1','1','1','1',last-k*step+step-1,'1',1,'1','1','0'] for k in range(100,-1,-1)]).encode()
a=A(http_get=http);a.max_age_ms={**a.max_age_ms,'server_time':2*ST}
r=Sc(a).scan()
print('boundary crossed during scan:',{k:(v['status'],v.get('returned_candles')) for k,v in r['results'][0]['candles'].items()})
# 2 live 100-bar window vs backtest full prefix
def series(seed,n):
    g=random.Random(seed);p=100;out=[]
    for i in range(n):
        c=p*(1+g.gauss(0,.004));out.append({'open_time_ms':i*ST,'close_time_ms':(i+1)*ST-1,'open':p,'high':max(p,c)*1.001,'low':min(p,c)*.999,'close':c,'volume':g.uniform(1e4,9e4),'is_closed':True});p=c
    return out
q={'status':'valid'};mx={'rsi':0,'hist_sign_flips':0,'ema_flips':0};N=0
for seed in range(20):
    c=series(seed,600)
    for end in range(400,600,10):
        f=ind(c[:end],q);w=ind(c[end-100:end],q);N+=1
        mx['rsi']=max(mx['rsi'],abs(f['rsi_14']['value']-w['rsi_14']['value']))
        mx['hist_sign_flips']+=(f['macd']['histogram']['value']>0)!=(w['macd']['histogram']['value']>0)
        mx['ema_flips']+=(f['ema_12']['value']>f['ema_26']['value'])!=(w['ema_12']['value']>w['ema_26']['value'])
print('window parity',N,mx)
c=series(0,100)
for n in (35,50,100):
    f=ind(series(1,600),q);w=ind(series(1,600)[-n:],q);print(' n=%d hist full=%.5f window=%.5f rsi %.2f/%.2f'%(n,f['macd']['histogram']['value'],w['macd']['histogram']['value'],f['rsi_14']['value'],w['rsi_14']['value']))
# 3 runtime
for n in (1000,2000,5000):
    def mk(seed,iv):
        step={'15m':ST,'1h':4*ST,'4h':16*ST}[iv]; m={'15m':n,'1h':n//4+40,'4h':n//16+40}[iv]
        off=0 if iv=='15m' else -40*step
        return [{**x,'open_time_ms':10**6*ST+off+i*step,'close_time_ms':10**6*ST+off+(i+1)*step-1} for i,x in enumerate(series(seed,m))]
    s={i:mk(2,i) for i in ('15m','1h','4h')}
    t=time.time();res=bt.run_usdm_futures_backtest('ETHUSDT',s,{i:mk(3,i) for i in s});print('backtest bars',n,res['status'],'%.1fs'%(time.time()-t),res.get('signal_observations'))
    if n==1000:
        b=bt.run_usdm_futures_backtest('BTCUSDT',s,s);print(' BTC vs BTC:',b['signal_observations'])
    if time.time()-t>100: break
# 4 legacy engine stop gap
from app.analysis import futures_walk_forward_backtest as L
L._point_in_time_signal=lambda cd:{'signal':'BUY','signal_eligible':True} if cd['open_time_ms']==60*ST else {'signal':'WAIT'}
rows=[{'open_time_ms':i*ST,'close_time_ms':(i+1)*ST-1,'open':100,'high':100.5,'low':99.5,'close':100,'is_closed':True,'atr_15m':1.0} for i in range(120)]
rows[63].update(open=90,high=91,low=89,close=90)
t=L.run_usdm_futures_walk_forward_backtest(rows,symbol='ETHUSDT')
tr=(t['in_sample_trades']+t['out_of_sample_trades'])[0]
print('legacy gap: bar opens 90, stop',tr['stop_price'],'filled at',tr['exit_price'])
