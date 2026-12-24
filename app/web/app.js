const API = "";
const $ = (id) => document.getElementById(id);
const fmt = (value, quote="USD") => { const n = Number(value); if(!Number.isFinite(n)) return "—"; const rendered=new Intl.NumberFormat("en-US",{maximumFractionDigits:n<1?6:2}).format(n); return quote==="USDT" ? rendered+" USDT" : new Intl.NumberFormat("en-US",{style:"currency",currency:"USD",maximumFractionDigits:n<1?6:2}).format(n); };
const numFmt = (value) => Number(value).toLocaleString("en-US",{maximumFractionDigits:4});
async function get(path){const r=await fetch(API+path,{headers:{Accept:"application/json"}});let body={};try{body=await r.json();}catch{}if(!r.ok){const detail=body.detail;const error=new Error(detail?.error||detail?.message||detail||"Request failed (HTTP "+r.status+")");error.status=r.status;error.retryAfter=Number(r.headers.get("Retry-After")||detail?.retry_after||0);throw error;}return body;}
async function loadHealth(){try{const [health,quality]=await Promise.all([get("/api/v1/health"),get("/api/v1/data-quality")]);$("api-health").textContent=health.status.toUpperCase();$("venue-count").textContent=quality.sources_configured;$("coverage").textContent=quality.sources_configured+" venue"+(quality.sources_configured===1?"":"s");$("network-status").textContent=quality.live_verified?"Verification enabled":"Feeds not verified";$("status-copy").textContent=quality.message||"Source status loaded. Review each feed's limitations.";}catch(e){$("network-status").textContent="API unavailable";$("api-health").textContent="Unavailable";$("status-copy").textContent=e.message;}}
let pricesLoading=false;
let nextPriceRefreshAt=0;
async function loadPrices(){
 if(pricesLoading||Date.now()<nextPriceRefreshAt)return;
 pricesLoading=true;
 const tbody=$("market-rows");
 tbody.innerHTML='<tr><td colspan="7" class="empty">Requesting exchange trades and 24-hour statistics independently…</td></tr>';
 const assets=[
  {name:"Bitcoin",symbol:"BTCUSDT",exchange:"Binance",quote:"USDT",endpoint:"/api/v1/last-trade/binance/BTCUSDT",statsEndpoint:"/api/v1/stats/24h/binance/BTCUSDT"},
  {name:"Bitcoin",symbol:"BTC-USD",exchange:"Coinbase",quote:"USD",endpoint:"/api/v1/last-trade/coinbase/BTC-USD"},
  {name:"Ethereum",symbol:"ETHUSDT",exchange:"Binance",quote:"USDT",endpoint:"/api/v1/last-trade/binance/ETHUSDT",statsEndpoint:"/api/v1/stats/24h/binance/ETHUSDT"},
  {name:"Ethereum",symbol:"ETH-USD",exchange:"Coinbase",quote:"USD",endpoint:"/api/v1/last-trade/coinbase/ETH-USD"}
 ];
 const results=await Promise.all(assets.map(async x=>{
  const [tradeResult,statsResult]=await Promise.allSettled([
   get(x.endpoint),
   x.statsEndpoint?get(x.statsEndpoint):Promise.resolve(null)
  ]);
  const d=tradeResult.status==="fulfilled"?tradeResult.value:null;
  const stats=statsResult.status==="fulfilled"?statsResult.value:null;
  const error=tradeResult.status==="rejected"?tradeResult.reason:null;
  const statsError=statsResult.status==="rejected"?statsResult.reason:null;
  return {...x,d,stats,error,statsError};
 }));
 const retryDelays=results.flatMap(x=>[x.error?.retryAfter,x.statsError?.retryAfter]).filter(x=>Number.isFinite(x)&&x>0);
 if(retryDelays.length)nextPriceRefreshAt=Date.now()+Math.max(...retryDelays)*1000;
 for(const ticker of ["BTC","ETH"]){
  const group=results.filter(x=>x.symbol.startsWith(ticker));
  const selected=group.find(x=>x.exchange==="Binance"&&x.d?.live_verified)||group.find(x=>x.d?.live_verified)||group.find(x=>x.d)||group.find(x=>x.stats);
  if(selected?.d){
   $(ticker.toLowerCase()+"-price").textContent=fmt(selected.d.price,selected.quote);
   $(ticker.toLowerCase()+"-label").textContent=ticker+" / "+selected.quote;
   const age=selected.d.freshness?.age_ms;
   $(ticker.toLowerCase()+"-meta").textContent=selected.exchange+" · "+selected.d.data_status+(Number.isFinite(age)?" · "+Math.max(0,Math.round(age/1000))+"s old":"");
  }else{
   $(ticker.toLowerCase()+"-price").textContent=selected?.stats?fmt(selected.stats.last_price,selected.quote):"—";
   $(ticker.toLowerCase()+"-meta").textContent=selected?.stats?"Binance 24h ticker · not event-time verified":"No recent trade available from either venue";
  }
 }
 const verified=results.filter(x=>x.d?.live_verified).length;
 const unavailable=results.filter(x=>x.error).length;
 $("network-status").textContent=verified?"Recent trades verified":"No fresh trades verified";
 $("status-copy").textContent=verified+" of "+results.length+" recent-trade requests passed the 30-second event-time check. "+unavailable+" trade feeds unavailable; 24-hour statistics were requested independently.";
 tbody.innerHTML=results.map(x=>{
  const change=x.stats?Number(x.stats.price_change_percent):null;
  const volume=x.stats?Number(x.stats.quote_volume):null;
  const changeText=Number.isFinite(change)?(change>0?"+":"")+change.toFixed(2)+"%":"—";
  const volumeText=Number.isFinite(volume)?new Intl.NumberFormat("en-US",{maximumFractionDigits:0}).format(volume)+" "+x.quote:"—";
  const price=x.d?fmt(x.d.price,x.quote):(x.stats?fmt(x.stats.last_price,x.quote):"—");
  const status=x.d?(x.d.live_verified?"VERIFIED · "+Math.round((x.d.freshness?.age_ms||0)/1000)+"s":x.d.data_status.toUpperCase()):"TRADE UNAVAILABLE";
  return '<tr><td class="asset">'+x.name+'</td><td class="pair">'+x.symbol+'</td><td>'+x.exchange+'</td><td>'+price+'</td><td class="'+(change>0?"positive":change<0?"negative":"")+'">'+changeText+'</td><td>'+volumeText+'</td><td><span class="tag '+(x.d?.live_verified?"verified":"")+'">'+status+'</span></td></tr>';
 }).join("");
 pricesLoading=false;
}
async function loadAnalysis(){const target=$("analysis-result");target.innerHTML='<div class="empty">Calculating indicators…</div>';try{const symbol=$("chart-symbol").value.trim().toUpperCase();const interval=$("chart-interval").value;if(!/^[A-Z0-9]{5,20}$/.test(symbol))throw new Error("Enter a valid venue pair such as BTCUSDT.");const d=await get("/api/v1/analysis/binance/"+encodeURIComponent(symbol)+"?interval="+encodeURIComponent(interval)+"&limit=100");const a=d.analysis;const rows=[["RSI · 14",a.rsi_14.toFixed(2)],["MACD",a.macd.toFixed(3)],["MACD SIGNAL",a.macd_signal.toFixed(3)],["EMA · 20",numFmt(a.ema_20)],["ATR · 14",a.atr_14.toFixed(3)],["TREND",a.trend.toUpperCase()],["BB · LOWER",numFmt(a.bollinger_20.lower)],["BB · UPPER",numFmt(a.bollinger_20.upper)],["MOMENTUM · 5",a.momentum_pct["5_candles"].toFixed(2)+"%"],["REALIZED VOLATILITY",a.realized_volatility_pct_per_candle.toFixed(3)+"%"],["SUPPORT",numFmt(a.support_levels[0])],["RESISTANCE",numFmt(a.resistance_levels[0])],["BREAKOUT",a.breakout.toUpperCase()],["MARKET STRUCTURE",a.market_structure.toUpperCase()]];target.innerHTML=rows.map(([k,v])=>'<div class="indicator"><span>'+k+'</span><b>'+v+'</b></div>').join("");}catch(e){target.innerHTML='<div class="empty">Analysis unavailable: '+String(e.message).replace(/[<>&"]/g,"")+'</div>';}}
$("refresh").addEventListener("click",()=>{nextPriceRefreshAt=0;loadPrices();});$("analyze").addEventListener("click",()=>loadAnalysis());loadHealth();loadPrices();
setInterval(()=>{if(!document.hidden)loadPrices();},30000);
async function loadChart(){
 const interval=$("chart-interval").value;
 const symbol=$("chart-symbol").value.trim().toUpperCase();
 const canvas=$("price-chart");
 const empty=$("chart-empty");
 $("chart-title").textContent=symbol+" · "+interval+" · BINANCE SPOT";
 $("chart-meta").textContent="Requesting 80 historical candles…";
 empty.textContent="Loading Binance candlestick data…";
 empty.classList.remove("hidden");
 try{
  if(!/^[A-Z0-9]{5,20}$/.test(symbol))throw new Error("Enter a valid Binance pair such as BTCUSDT.");
  const d=await get("/api/v1/candles/"+encodeURIComponent(symbol)+"?interval="+encodeURIComponent(interval)+"&limit=80");
  if(!Array.isArray(d.candles)||d.candles.length<2)throw new Error("The exchange returned fewer than two candles.");
  const candles=d.candles;
  const values=candles.map(c=>({o:Number(c.open),h:Number(c.high),l:Number(c.low),c:Number(c.close)}));
  if(values.some(v=>![v.o,v.h,v.l,v.c].every(Number.isFinite)))throw new Error("The exchange returned invalid candle values.");
  const rect=canvas.getBoundingClientRect();
  const width=Math.max(320,Math.floor(rect.width||canvas.parentElement.clientWidth-34));
  const height=Math.max(220,Math.floor(rect.height||310));
  const ratio=Math.min(window.devicePixelRatio||1,2);
  canvas.width=Math.round(width*ratio);canvas.height=Math.round(height*ratio);
  const ctx=canvas.getContext("2d");
  if(!ctx)throw new Error("This browser could not create a chart drawing surface.");
  ctx.setTransform(ratio,0,0,ratio,0,0);ctx.clearRect(0,0,width,height);
  const max=Math.max(...values.map(v=>v.h));const min=Math.min(...values.map(v=>v.l));
  const range=max-min||Math.max(max*.001,1);
  const pad={top:18,right:76,bottom:28,left:8};const plotW=width-pad.left-pad.right;const plotH=height-pad.top-pad.bottom;
  const y=v=>pad.top+(max-v)/range*plotH;
  ctx.font="11px monospace";ctx.textAlign="left";ctx.lineWidth=1;
  for(let i=0;i<=4;i++){
   const value=max-range*i/4,yy=pad.top+plotH*i/4;
   ctx.strokeStyle="#294057";ctx.beginPath();ctx.moveTo(pad.left,yy);ctx.lineTo(width-pad.right,yy);ctx.stroke();
   ctx.fillStyle="#a6b7c9";ctx.fillText(value.toLocaleString("en-US",{maximumFractionDigits:2}),width-pad.right+7,yy+4);
  }
  const step=plotW/candles.length;const body=Math.max(2,Math.min(13,step*.62));
  values.forEach((v,i)=>{
   const x=pad.left+step*(i+.5);const rising=v.c>=v.o;const color=rising?"#69e0d0":"#ef8c91";
   ctx.strokeStyle=color;ctx.fillStyle=color;ctx.lineWidth=1.4;
   ctx.beginPath();ctx.moveTo(x,y(v.h));ctx.lineTo(x,y(v.l));ctx.stroke();
   const top=Math.min(y(v.o),y(v.c));const bodyHeight=Math.max(1.5,Math.abs(y(v.o)-y(v.c)));
   ctx.fillRect(x-body/2,top,body,bodyHeight);
  });
  const last=values[values.length-1];const lastY=y(last.c);
  ctx.strokeStyle="#8bb6ff";ctx.setLineDash([4,4]);ctx.beginPath();ctx.moveTo(pad.left,lastY);ctx.lineTo(width-pad.right,lastY);ctx.stroke();ctx.setLineDash([]);
  ctx.fillStyle="#8bb6ff";ctx.fillText(last.c.toLocaleString("en-US",{maximumFractionDigits:2}),width-pad.right+7,lastY-7);
  const firstTime=new Date(candles[0].open_time);const lastTime=new Date(candles[candles.length-1].open_time);
  $("chart-meta").textContent=candles.length+" candles · "+firstTime.toLocaleString()+" — "+lastTime.toLocaleString()+" · "+d.exchange+" · historical, not live-verified";
  empty.classList.add("hidden");
 }catch(e){
  $("chart-meta").textContent="Candle feed unavailable";
  empty.textContent="Chart unavailable: "+String(e.message).replace(/[<>&"]/g,"");
  empty.classList.remove("hidden");
 }
}
const coinMatch=window.location.pathname.match(/^\/coin\/([A-Z0-9]{5,20})$/i);if(coinMatch)$("chart-symbol").value=coinMatch[1].toUpperCase();function updateCoinPageLink(){const symbol=$("chart-symbol").value.trim().toUpperCase();$("coin-page-link").href="/coin/"+encodeURIComponent(symbol);}updateCoinPageLink();$("chart-symbol").addEventListener("input",updateCoinPageLink);$("chart-interval").addEventListener("change",loadChart);$("symbol-apply").addEventListener("click",()=>{loadChart();loadAnalysis();});$("chart-symbol").addEventListener("keydown",event=>{if(event.key==="Enter"){loadChart();loadAnalysis();}});window.addEventListener("resize",()=>{if($("chart-interval"))loadChart();});loadChart();if(coinMatch)loadAnalysis();
