const API = "";
const $ = (id) => document.getElementById(id);
const fmt = (value, quote="USD") => { if(value===null||value===undefined||value==="") return "—"; const n = Number(value); if(!Number.isFinite(n)) return "—"; const rendered=new Intl.NumberFormat("en-US",{maximumFractionDigits:n<1?8:2}).format(n); return quote==="USDT" ? rendered+" USDT" : new Intl.NumberFormat("en-US",{style:"currency",currency:"USD",maximumFractionDigits:n<1?8:2}).format(n); };
const numFmt = (value) => Number(value).toLocaleString("en-US",{maximumFractionDigits:4});
const safe = (value) => String(value ?? "").replace(/[<>&"]/g, c=>({"<":"&lt;",">":"&gt;","&":"&amp;",'"':"&quot;"}[c]));
const logoKey = (value) => String(value || "").toLowerCase().replace(/[^a-z0-9]/g, "").slice(0, 20);
function coinLogo(coin){
 const symbol=logoKey(coin.symbol);
 const label=safe(String(coin.symbol||coin.name||"?").slice(0,3).toUpperCase());
 if(!symbol)return '<span class="coin-logo" aria-label="'+safe(coin.name||"Cryptocurrency")+' logo"><span class="coin-logo-fallback">'+label+'</span></span>';
 const fallback="https://assets.coincap.io/assets/icons/"+symbol+"@2x.png";
 const generic="https://cdn.jsdelivr.net/npm/cryptocurrency-icons@0.18.1/128/color/generic.png";
 return '<span class="coin-logo" role="img" aria-label="'+safe(coin.name||coin.symbol||"Cryptocurrency")+' logo"><span class="coin-logo-fallback">'+label+'</span><img class="coin-logo-image" src="https://cdn.jsdelivr.net/npm/cryptocurrency-icons@0.18.1/128/color/'+symbol+'.png" data-fallback="'+fallback+'" data-generic="'+generic+'" alt="" loading="lazy" decoding="async"></span>';
}
document.addEventListener("error",event=>{
 const img=event.target;
 if(!img?.classList?.contains("coin-logo-image"))return;
 if(img.dataset.fallback && img.dataset.fallbackTried!=="1"){img.dataset.fallbackTried="1";img.src=img.dataset.fallback;return;}
 if(img.dataset.generic && img.dataset.genericTried!=="1"){img.dataset.genericTried="1";img.src=img.dataset.generic;return;}
 img.remove();
},true);

async function get(path,{timeoutMs=15000}={}){const controller=new AbortController();const duration=Math.max(1000,Number(timeoutMs)||15000);const timer=setTimeout(()=>controller.abort(),duration);try{const r=await fetch(API+path,{cache:"no-store",credentials:"same-origin",headers:{Accept:"application/json"},signal:controller.signal});let body={};try{body=await r.json();}catch{}if(!r.ok){const detail=body.detail;const retryAfter=Number(r.headers.get("Retry-After")||detail?.retry_after_seconds||detail?.retry_after||body.retry_after_seconds||0);const message=detail?.error||detail?.message||(typeof detail==="string"?detail:"Request failed (HTTP "+r.status+")");const error=new Error(retryAfter>0?message+" Retry in "+retryAfter+" seconds.":message);error.status=r.status;error.retryAfter=retryAfter;error.setup=detail?.setup;throw error;}return body;}catch(error){if(error?.name==="AbortError")throw new Error("Request timed out after "+Math.round(duration/1000)+" seconds.");throw error;}finally{clearTimeout(timer);}}
async function post(path,{timeoutMs=15000,headers={}}={}){
 const controller=new AbortController();
 const duration=Math.max(1000,Number(timeoutMs)||15000);
 const timer=setTimeout(()=>controller.abort(),duration);
 try{
  const response=await fetch(API+path,{method:"POST",cache:"no-store",credentials:"same-origin",headers:{Accept:"application/json","X-Requested-With":"XMLHttpRequest",...headers},signal:controller.signal});
  let body={};try{body=await response.json();}catch{}
  if(!response.ok){
   const detail=body.detail;
   const message=detail?.error||detail?.message||(typeof detail==="string"?detail:"Request failed (HTTP "+response.status+")");
   const error=new Error(message);error.status=response.status;error.activeScan=detail?.active_scan;error.retryAfter=Number(response.headers.get("Retry-After")||detail?.retry_after_seconds||detail?.retry_after||0);throw error;
  }
  return body;
 }catch(error){
  if(error?.name==="AbortError")throw new Error("Request timed out after "+Math.round(duration/1000)+" seconds.");
  throw error;
 }finally{clearTimeout(timer);}
}

async function loadHealth(){try{const [health,quality]=await Promise.all([get("/api/v1/health"),get("/api/v1/data-quality")]);$("api-health").textContent=health.status.toUpperCase();$("venue-count").textContent=quality.sources_configured;$("network-status").textContent="API online";$("status-copy").textContent=quality.message||"Source status loaded. Review each feed's limitations.";}catch(e){$("network-status").textContent="API unavailable";$("api-health").textContent="Unavailable";$("status-copy").textContent=e.message;}}

const HOURLY_RESEARCH_URL="/api/v1/research/hourly/latest";
const HOURLY_HISTORY_URL="/api/v1/research/hourly/history";
let hourlyResearchLoading=false;
let hourlyResearchLoaded=false;
function researchDate(value){
 const date=value?new Date(value):null;
 return date&&!Number.isNaN(date.getTime())?date.toLocaleString():"Timestamp unavailable";
}
function renderHourlyResearch(report){
 const generated=report.generated_at?new Date(report.generated_at):null;
 const validDate=generated&&!Number.isNaN(generated.getTime());
 const ageMs=validDate?Date.now()-generated.getTime():Infinity;
 const next=validDate?new Date(generated.getTime()+3600000):null;
 $("research-generated-at").textContent=researchDate(report.generated_at)+" (local time)";
 $("research-next-at").textContent=next?researchDate(next.toISOString())+(Date.now()>next.getTime()?" · overdue":""):"Not available";
 const state=ageMs>2*3600000?"REPORT STALE":ageMs>75*60000?"SCHEDULE DELAYED":String(report.status||"unknown").toUpperCase();
 $("research-status").textContent=state+" · "+(report.reports||[]).length+"/"+(report.coverage||[]).length+" markets";
 const errors=Array.isArray(report.errors)?report.errors:[];
 const statusCopy=report.status==="completed"?"Latest scheduled research completed.":report.status==="partial"?"Partial research run: some markets could not be retrieved.":"The latest scheduled run could not retrieve market research.";
 $("research-message").textContent=statusCopy+(ageMs>75*60000?" The hourly schedule appears overdue; the last saved report remains visible.":"");
 const cards=(report.reports||[]).map(item=>{
  const analysis=item.technical_analysis||{};
  const quality=item.data_quality||{};
  const trade=item.market_observation;
  const candles=item.candle_window||{};
  const price=trade&&trade.price!=null?trade.price:analysis.latest_close;
  const priceLabel=trade&&trade.price!=null?"Latest Binance trade observation":"Last 1h candle close";
  const verified=quality.recent_trade_live_verified===true;
  const rsi=Number(analysis.rsi_14), momentum=Number(analysis.momentum_pct?.["20_candles"]);
  const trend=String(analysis.trend||"unknown").replace(/_/g," ");
  const breakout=String(analysis.breakout||"not available").replace(/_/g," ");
  const structure=String(analysis.market_structure||"not available").replace(/_/g," ");
  const candleTime=researchDate(candles.received_at);
  const eventTime=trade?.source_timestamp?researchDate(trade.source_timestamp):"No verified trade timestamp";
  return '<article class="research-card"><div class="research-card-head"><div><b>'+safe(item.request?.symbol||"Unknown pair")+'</b><small>Binance Spot · '+safe(item.request?.timeframe||"1h")+' candles</small></div><span class="research-pill '+(verified?"verified":"unverified")+'">'+(verified?"TRADE VERIFIED":"TRADE UNVERIFIED")+'</span></div><strong class="research-price">'+fmt(price,"USDT")+'</strong><small class="research-price-label">'+priceLabel+'</small><div class="research-metrics"><div><span>TREND</span><b>'+safe(trend)+'</b></div><div><span>RSI · 14</span><b>'+(Number.isFinite(rsi)?rsi.toFixed(1):"—")+'</b></div><div><span>20-CANDLE MOMENTUM</span><b class="'+(momentum>0?"positive":momentum<0?"negative":"")+'">'+(Number.isFinite(momentum)?(momentum>0?"+":"")+momentum.toFixed(2)+"%":"—")+'</b></div><div><span>BREAKOUT</span><b>'+safe(breakout)+'</b></div></div><div class="research-card-foot"><span>Trade event: '+safe(eventTime)+'</span><span>Candles received: '+safe(candleTime)+'</span><span>Historical candle analysis · not a prediction</span></div></article>';
 }).join("");
 $("research-results").innerHTML=cards||'<div class="empty">No successful market reports in this run.</div>';
 if(errors.length){
  const failed=errors.map(error=>safe(error.symbol)+": "+safe(error.error)).join(" · ");
  $("research-message").textContent+=" Failed markets: "+failed;
 }
 $("research-provenance").textContent="Generated "+researchDate(report.generated_at)+" · Source: Binance Spot public REST API · 1h OHLCV · "+(report.requested_candles||100)+" candles per pair · "+(report.reports||[]).length+" successful / "+errors.length+" unavailable. Candle data is historical and never marked live-verified. "+(report.limitations||[]).join(" ");
}
async function loadHourlyResearch(force=false){
 if(hourlyResearchLoading||(!force&&hourlyResearchLoaded))return;
 hourlyResearchLoading=true;
 try{
  const stamp=Date.now();
  const report=await get(HOURLY_RESEARCH_URL+"?t="+stamp,{timeoutMs:90000});
  if(report.report_type!=="hourly_market_research"||!Array.isArray(report.reports))throw new Error("Research report has an unsupported format.");
  renderHourlyResearch(report);
  try{
   const history=await get(HOURLY_HISTORY_URL+"?t="+stamp,{timeoutMs:30000});
   const runs=Array.isArray(history.reports)?history.reports.slice(-6).reverse():[];
   $("research-history").innerHTML=runs.length?runs.map(run=>'<div class="research-history-row"><span>'+safe(researchDate(run.generated_at))+'</span><b class="'+(run.status==="completed"?"positive":run.status==="partial"?"warn":"negative")+'">'+safe(String(run.status||"unknown").toUpperCase())+'</b><small>'+safe(run.symbols_completed)+' completed · '+safe(run.symbols_failed)+' unavailable</small></div>').join(""):'<span class="muted">No completed research runs recorded yet.</span>';
  }catch(historyError){
   $("research-history").innerHTML='<span class="muted">Recent history is unavailable in this process.</span>';
  }
  hourlyResearchLoaded=true;
 }catch(error){
  $("research-status").textContent="REPORT UNAVAILABLE";
  $("research-message").textContent="On-demand hourly research is unavailable: "+error.message+" Provider errors and missing sections are not replaced with fabricated values.";
 }finally{hourlyResearchLoading=false;}
}

let pricesLoading=false;
let nextPriceRefreshAt=0;
async function loadPrices(){
 if(pricesLoading||Date.now()<nextPriceRefreshAt)return;
 pricesLoading=true;
 const assets=[
  {name:"Bitcoin",symbol:"BTC",product:"BTC-USD"},
  {name:"Ethereum",symbol:"ETH",product:"ETH-USD"}
 ];
 try{
  const results=await Promise.all(assets.map(async asset=>{
   try{return {...asset,data:await get("/api/v1/last-trade/coinbase/"+asset.product+"?max_age_seconds=30")};}
   catch(error){return {...asset,error};}
  }));
  const retryDelays=results.map(item=>item.error?.retryAfter).filter(value=>Number.isFinite(value)&&value>0);
  if(retryDelays.length)nextPriceRefreshAt=Date.now()+Math.max(...retryDelays)*1000;
  for(const item of results){
   const key=item.symbol.toLowerCase();
   if(!item.data){
    $(key+"-price").textContent="—";
    $(key+"-meta").textContent="Coinbase · UNAVAILABLE · "+(item.error?.message||"No trade response");
    const homePrice=$("home-"+key+"-price"),homeStatus=$("home-"+key+"-status");if(homePrice)homePrice.textContent="—";if(homeStatus)homeStatus.textContent="UNAVAILABLE · "+(item.error?.message||"No trade response");
    continue;
   }
   const trade=item.data;
   const ageMs=Number(trade.freshness?.age_ms);
   const ageLabel=Number.isFinite(ageMs)?" · event age "+Math.max(0,Math.round(ageMs/1000))+"s":" · event age unavailable";
   const status=trade.live_verified===true?"LIVE-VERIFIED":trade.data_status==="stale_trade"?"STALE":"NOT LIVE-VERIFIED";
   $(key+"-price").textContent=fmt(trade.price,"USD");
   $(key+"-meta").textContent="Coinbase "+item.product+" · "+status+ageLabel+" · event "+(trade.source_timestamp||"timestamp unavailable")+" · received "+(trade.received_at||"time unavailable");
   const homePrice=$("home-"+key+"-price"),homeStatus=$("home-"+key+"-status");if(homePrice)homePrice.textContent=fmt(trade.price,"USD");if(homeStatus)homeStatus.textContent=status+" · event age "+(Number.isFinite(ageMs)?Math.max(0,Math.round(ageMs/1000))+"s":"unavailable")+" · "+(trade.source_timestamp||"timestamp unavailable");
  }
 }finally{pricesLoading=false;}
}

const compactUsd = (value) => { if(value===null||value===undefined||value==="")return "—";const n=Number(value);if(!Number.isFinite(n))return "—";return new Intl.NumberFormat("en-US",{style:"currency",currency:"USD",notation:"compact",maximumFractionDigits:2}).format(n);};
let topCoinsLoading=false;
let topCoinsData=[];
let topCoinsPage=1;
const topCoinsPageSize=20;
function renderTopCoins(){
 const body=$("top-coin-rows");
 const pages=Math.max(1,Math.ceil(topCoinsData.length/topCoinsPageSize));
 topCoinsPage=Math.min(Math.max(1,topCoinsPage),pages);
 const start=(topCoinsPage-1)*topCoinsPageSize;
 const visible=topCoinsData.slice(start,start+topCoinsPageSize);
 body.innerHTML=visible.map(coin=>{
  const change=coin.change_24h_pct===null||coin.change_24h_pct===undefined||coin.change_24h_pct===""?NaN:Number(coin.change_24h_pct);
  const changeText=Number.isFinite(change)?(change>0?"+":"")+change.toFixed(2)+"%":"—";
  const updated=coin.source_timestamp?new Date(coin.source_timestamp).toLocaleString():"provider timestamp unavailable";
  const received=coin.received_at?new Date(coin.received_at).toLocaleString():"receipt time unavailable";
  const assetId=String(coin.id||"");
  const assetName=/^\d{1,20}$/.test(assetId)?'<a class="coin-research-link" href="/asset/'+encodeURIComponent(assetId)+'?rank='+encodeURIComponent(coin.market_cap_rank)+'" target="_blank" rel="noopener noreferrer">'+safe(coin.name)+'</a>':safe(coin.name);
  return '<tr data-coin-id="'+safe(assetId)+'" data-symbol="'+safe(coin.symbol)+'" data-name="'+safe(coin.name)+'"><td class="pair">#'+safe(coin.market_cap_rank)+'</td><td class="asset">'+coinLogo(coin)+'<span class="coin-name">'+assetName+'</span> <span class="pair">'+safe(coin.symbol)+'</span></td><td>'+fmt(coin.price_usd)+'</td><td>'+compactUsd(coin.market_cap_usd)+'</td><td class="'+(change>0?"positive":change<0?"negative":"")+'">'+changeText+'</td><td><span class="tag">AGGREGATED · NOT LIVE-VERIFIED</span><small class="coin-time">Provider: '+safe(updated)+'<br>Received: '+safe(received)+'</small></td></tr>';
 }).join("");
 $("top-coins-page-label").textContent="Page "+topCoinsPage+" of "+pages+" · showing "+(start+1)+"–"+(start+visible.length)+" of "+topCoinsData.length;
 $("top-coins-prev").disabled=topCoinsPage<=1;
 $("top-coins-next").disabled=topCoinsPage>=pages;
}
function renderHomeMarketBoard(data){
 const leaders=$("home-market-leaders"),gainersNode=$("home-gainers"),losersNode=$("home-losers");
 if(!leaders||!gainersNode||!losersNode)return;
 const coins=Array.isArray(data?.coins)?data.coins:[];
 const changeOf=c=>{
  if(c?.change_24h_pct===null||c?.change_24h_pct===undefined||c?.change_24h_pct==="")return NaN;
  const value=Number(c.change_24h_pct);
  return Number.isFinite(value)?value:NaN;
 };
 const valid=coins.filter(c=>c&&c.price_usd!==null&&c.price_usd!==undefined&&c.price_usd!==""&&Number.isFinite(Number(c.price_usd))&&Number(c.price_usd)>0&&c.name&&c.symbol);
 const seen=new Set();const unique=valid.filter(c=>{const id=String(c.id||c.symbol).toLowerCase();if(seen.has(id))return false;seen.add(id);return true;});
 const assetMarkup=c=>{
  const change=changeOf(c);
  return '<div class="home-asset-row" role="button" tabindex="0" data-home-asset="'+safe(c.id||"")+'" data-symbol="'+safe(c.symbol||"")+'" data-name="'+safe(c.name||"")+'" data-home-rank="'+safe(c.market_cap_rank||"")+'">'+coinLogo(c)+'<span class="home-asset-name"><b>'+safe(c.name)+'</b><small>'+safe(String(c.symbol).toUpperCase())+' · #'+safe(c.market_cap_rank??"—")+'</small></span><span class="home-asset-price">'+fmt(c.price_usd)+'</span><span class="home-asset-change '+(change>0?"positive":change<0?"negative":"")+'">'+(Number.isFinite(change)?((change>0?"+":"")+change.toFixed(2)+"%"):"—")+'</span></div>';
 };
 const stable=new Set(["USDT","USDC","DAI","FDUSD","TUSD","USDE","USDS","USDD","PYUSD","USDP","FRAX","USTC"]);
 const movers=unique.filter(c=>!stable.has(String(c.symbol).toUpperCase())&&Number.isFinite(changeOf(c)));
 const gainers=movers.filter(c=>changeOf(c)>0).sort((a,b)=>changeOf(b)-changeOf(a)).slice(0,5);
 const losers=movers.filter(c=>changeOf(c)<0).sort((a,b)=>changeOf(a)-changeOf(b)).slice(0,5);
 const moverMarkup=c=>'<div class="home-mover-row"><span>'+coinLogo(c)+'<span><b>'+safe(c.symbol.toUpperCase())+'</b><small>'+safe(c.name)+'</small></span></span><strong class="'+(Number(c.change_24h_pct)>0?"positive":"negative")+'">'+(Number(c.change_24h_pct)>0?"+":"")+Number(c.change_24h_pct).toFixed(2)+'%</strong></div>';
 const leadersList=unique.slice().sort((a,b)=>{
  const rankA=Number(a.market_cap_rank),rankB=Number(b.market_cap_rank);
  return (Number.isFinite(rankA)?rankA:Infinity)-(Number.isFinite(rankB)?rankB:Infinity);
 }).slice(0,5);
 leaders.innerHTML=leadersList.map(assetMarkup).join("")||'<div class="home-empty">No eligible market leaders in this snapshot.</div>';
 gainersNode.innerHTML=gainers.map(moverMarkup).join("")||'<div class="home-empty">No eligible positive movers in this snapshot.</div>';
 losersNode.innerHTML=losers.map(moverMarkup).join("")||'<div class="home-empty">No eligible negative movers in this snapshot.</div>';
 const source=data.source||"Market data provider";
 const received=data.received_at?new Date(data.received_at).toLocaleString():"receipt timestamp unavailable";
 const fallback=data.fallback_for?" · fallback source":"";
 $("home-market-status").textContent=unique.length+" assets loaded";
 $("home-market-updated").textContent=source+fallback+" · received "+received;
 $("home-movers-updated").textContent=source+" · top 100 snapshot";
 $("home-market-provenance").textContent=source+" aggregated Top 100 market-cap snapshot · service received "+received+". 24h movers are ranked only within this returned Top 100 dataset; stablecoins are excluded. These are not exchange-specific latest trades or executable liquidity.";
}
async function loadTopCoins(){
 if(topCoinsLoading)return;
 topCoinsLoading=true;
 const body=$("top-coin-rows");
 try{
  const data=await get("/api/v1/coins/top-market-cap");
  if(!Array.isArray(data.coins)||data.coins.length<1||data.coins.length>100)throw new Error("Provider returned an invalid Top 100 asset list.");
  topCoinsData=data.coins;
  renderTopCoins();
  renderHomeMarketBoard(data);
  const cache=data.cache_status==="cached"?" · cached "+Number(data.cache_age_seconds||0).toFixed(0)+"s":" · refreshed";
  $("top-coins-updated").textContent=(data.source||"CoinPaprika")+" · "+(data.received_at?new Date(data.received_at).toLocaleString():"receipt time unavailable")+cache;
  const sourceDescription=data.fallback_for
   ?"CoinLore fallback used because CoinPaprika was unavailable. "+safe(data.fallback_reason)+" · "+safe(data.data_status)+" · live_verified=false. Aggregated observations are not exchange-specific trades or executable liquidity."
   :safe(data.source)+" · top 100 ordered by reported USD market capitalization · "+safe(data.data_status)+" · live_verified=false. Aggregated market capitalization and prices are not exchange-specific trades or executable liquidity.";
  const sourceCredit=data.fallback_for
   ?'<a class="provider-attribution" href="https://www.coinlore.com/" target="_blank" rel="noopener noreferrer">Data provided by CoinLore</a>'
   :'<a class="provider-attribution" href="https://coinpaprika.com/api" target="_blank" rel="noopener noreferrer">Powered by CoinPaprika</a> · Free API is for personal use.';
  $("top-coins-source").innerHTML=sourceDescription+" · "+sourceCredit;
 }catch(e){
  topCoinsData=[];
  renderHomeMarketBoard({coins:[]});
  $("home-market-status").textContent="Rankings unavailable";$("home-market-updated").textContent=e.message;
  body.innerHTML='<tr><td colspan="6" class="empty">Top-100 market data unavailable. '+safe(e.message)+(e.setup?"<br>"+safe(e.setup):"")+'</td></tr>';
  $("top-coins-updated").textContent="Rankings unavailable";
  $("top-coins-page-label").textContent="Rankings unavailable";
  $("top-coins-prev").disabled=true;$("top-coins-next").disabled=true;
  $("top-coins-source").textContent=e.message+(e.setup?" "+e.setup:"")+" · No stale rankings are presented as current.";
 }finally{topCoinsLoading=false;}
}
$("top-coins-prev").addEventListener("click",()=>{if(topCoinsPage>1){topCoinsPage--;renderTopCoins();}});
$("top-coins-next").addEventListener("click",()=>{if(topCoinsPage<Math.ceil(topCoinsData.length/topCoinsPageSize)){topCoinsPage++;renderTopCoins();}});


let coinResearchRank=0;
let coinResearchAssetId="";
let coinResearchLoading=false;
let coinResearchPending=null;
let coinResearchHistoryRows=[];
let coinResearchHistorySection=null;

let coinPage=1;
let coinPages=1;
let coinSearch="";
let coinsLoading=false;
async function loadGlobalCoins(){
 if(coinsLoading)return;
 coinsLoading=true;
 const body=$("global-coin-rows");
 body.innerHTML='<tr><td colspan="6" class="empty">Loading asset catalogue and USD prices…</td></tr>';
 $("coin-source-status").textContent="Connecting to CoinLore keyless global asset catalogue…";
 try{
  const params=new URLSearchParams({page:String(coinPage),limit:"50"});
  if(coinSearch)params.set("search",coinSearch);
  const data=await get("/api/v1/coins?"+params.toString());
  coinPages=Math.max(1,data.pages||1);
  $("coin-count").textContent=data.search_limited?"Up to "+Number(data.total).toLocaleString("en-US")+" matching assets · provider search capped at 20":Number(data.total).toLocaleString("en-US")+" matching assets · "+Number(data.catalogue_count).toLocaleString("en-US")+" listed assets";
  $("coin-page-label").textContent="Page "+coinPage+" of "+coinPages;
  $("coin-prev").disabled=coinPage<=1;
  $("coin-next").disabled=coinPage>=coinPages;
  $("coin-source-status").textContent=data.source+" · "+data.price_data_status+" · "+(data.catalogue_cache_status||data.cache_status||"provider response")+(data.price_error?" · prices unavailable: "+data.price_error.error:"");
  if(!data.coins.length){body.innerHTML='<tr><td colspan="6" class="empty">No assets match this search.</td></tr>';return;}
  body.innerHTML=data.coins.map(coin=>{
   const change=coin.change_24h_pct===null||coin.change_24h_pct===undefined||coin.change_24h_pct===""?NaN:Number(coin.change_24h_pct);
   const changeText=Number.isFinite(change)?(change>0?"+":"")+change.toFixed(2)+"%":"—";
   const status=coin.price_usd!==null&&coin.price_usd!==undefined?"AGGREGATED · NOT LIVE-VERIFIED":"PRICE UNAVAILABLE";
   const timestamp=(coin.source_timestamp?"Provider: "+new Date(coin.source_timestamp).toLocaleString():"Provider timestamp unavailable")+(coin.received_at?" · Received: "+new Date(coin.received_at).toLocaleString():"");
   return '<tr class="global-coin-row" data-coin-id="'+safe(coin.id)+'" data-symbol="'+safe(coin.symbol||"")+'" data-name="'+safe(coin.name||"")+'" data-coin-rank="'+safe(coin.market_cap_rank??coin.provider_rank??"")+'" tabindex="0" aria-haspopup="dialog" aria-label="Open '+safe(coin.name)+' details in the coin comparison drawer"><td class="asset">'+coinLogo(coin)+'<span class="coin-name">'+safe(coin.name)+'</span></td><td class="pair">'+safe(coin.symbol)+'</td><td>'+fmt(coin.price_usd)+'</td><td class="'+(change>0?"positive":change<0?"negative":"")+'">'+changeText+'</td><td class="pair">'+safe(coin.id)+'</td><td><span class="tag">'+status+'</span><small class="coin-time">'+safe(timestamp)+'</small></td></tr>';
  }).join("");
 }catch(e){
  $("coin-count").textContent="Catalogue unavailable";
  $("coin-page-label").textContent="Page "+coinPage;
  $("coin-source-status").textContent=e.message+(e.setup?" "+e.setup:"");
  body.innerHTML='<tr><td colspan="6" class="empty">Global coin directory unavailable. '+safe(e.message)+(e.setup?"<br>"+safe(e.setup):"")+'</td></tr>';
  $("coin-prev").disabled=true;$("coin-next").disabled=true;
 }finally{coinsLoading=false;}
}
function searchCoins(){coinSearch=$("coin-search").value.trim();coinPage=1;loadGlobalCoins();}
$("coin-search-button").addEventListener("click",searchCoins);
$("coin-search").addEventListener("keydown",event=>{if(event.key==="Enter")searchCoins();});
$("coin-prev").addEventListener("click",()=>{if(coinPage>1){coinPage--;loadGlobalCoins();}});
$("coin-next").addEventListener("click",()=>{if(coinPage<coinPages){coinPage++;loadGlobalCoins();}});

async function loadExchangeSnapshots(){
 const body=$("exchange-snapshot-rows");
 if(!body)return;
 const requests=[
  {name:"Bybit",pair:"BTCUSDT",url:"/api/v1/market/bybit/BTCUSDT",quote:"USDT"},
  {name:"Kraken",pair:"XBTUSD",url:"/api/v1/market/kraken/XBTUSD",quote:"USD"}
 ];
 const results=await Promise.all(requests.map(async source=>{
  try{return {...source,data:await get(source.url)};}
  catch(error){return {...source,error};}
 }));
 body.innerHTML=results.map(item=>{
  if(item.error)return '<tr><td>'+item.name+'</td><td>'+item.pair+'</td><td colspan="3">—</td><td>UNAVAILABLE · '+safe(item.error.message)+'</td></tr>';
  const d=item.data;
  const change=Number(d.price_change_pct);
  const changeText=Number.isFinite(change)?(change>0?"+":"")+change.toFixed(2)+"%"+(d.change_basis==="rolling_24h"?" · rolling 24h":" · since UTC daily open"):"—";
  const volume=d.quote_volume_24h!==undefined?numFmt(d.quote_volume_24h)+" "+item.quote:numFmt(d.base_volume_24h)+" base";
  return '<tr><td class="asset">'+item.name+'</td><td class="pair">'+item.pair+'</td><td>'+fmt(d.last_price,item.quote)+'</td><td class="'+(change>0?"positive":change<0?"negative":"")+'">'+changeText+'</td><td>'+volume+'</td><td><span class="tag">SNAPSHOT · NOT LIVE-VERIFIED</span><small class="coin-time">'+safe(new Date(d.received_at).toLocaleString())+'</small></td></tr>';
 }).join("");
}
async function loadAnalysis(){const target=$("analysis-result");target.innerHTML='<div class="empty">Calculating indicators…</div>';try{const symbol=$("chart-symbol").value.trim().toUpperCase();const interval=$("chart-interval").value;if(!/^[A-Z0-9]{5,20}$/.test(symbol))throw new Error("Enter a valid venue pair such as BTCUSDT.");const d=await get("/api/v1/analysis/binance/"+encodeURIComponent(symbol)+"?interval="+encodeURIComponent(interval)+"&limit=100");const a=d.analysis;const rows=[["RSI · 14",a.rsi_14.toFixed(2)],["MACD",a.macd.toFixed(3)],["MACD SIGNAL",a.macd_signal.toFixed(3)],["EMA · 20",numFmt(a.ema_20)],["ATR · 14",a.atr_14.toFixed(3)],["TREND",a.trend.toUpperCase()],["BB · LOWER",numFmt(a.bollinger_20.lower)],["BB · UPPER",numFmt(a.bollinger_20.upper)],["MOMENTUM · 5",a.momentum_pct["5_candles"].toFixed(2)+"%"],["REALIZED VOLATILITY",a.realized_volatility_pct_per_candle.toFixed(3)+"%"],["SUPPORT",numFmt(a.support_levels[0])],["RESISTANCE",numFmt(a.resistance_levels[0])],["BREAKOUT",a.breakout.toUpperCase()],["MARKET STRUCTURE",a.market_structure.toUpperCase()]];target.innerHTML=rows.map(([k,v])=>'<div class="indicator"><span>'+k+'</span><b>'+v+'</b></div>').join("");}catch(e){target.innerHTML='<div class="empty">Analysis unavailable: '+safe(e.message)+'</div>';}}

function researchObject(section){
 const value=section?.data;
 if(Array.isArray(value))return value.find(item=>item&&typeof item==="object")||{};
 if(value&&typeof value==="object"){
  const keys=Object.keys(value);
  if(keys.length===1&&value[keys[0]]&&typeof value[keys[0]]==="object")return value[keys[0]];
  return value;
 }
 return value===undefined||value===null?{}:{value};
}
function researchValue(object,keys){
 for(const key of keys){if(object&&object[key]!==undefined&&object[key]!==null&&object[key]!=="")return object[key];}
 return null;
}
function researchFlattenFields(value,prefix="",depth=0,rows=[]){
 if(Array.isArray(value)){if(prefix)rows.push([prefix,JSON.stringify(value).slice(0,600)]);return rows;}
 if(value&&typeof value==="object"){
  for(const [key,item] of Object.entries(value)){
   const label=prefix?prefix+" · "+key:key;
   if(item&&typeof item==="object"&&!Array.isArray(item)&&depth<2)researchFlattenFields(item,label,depth+1,rows);
   else if(Array.isArray(item))rows.push([label,JSON.stringify(item).slice(0,600)]);
   else rows.push([label,item]);
  }
 }else if(prefix)rows.push([prefix,value]);
 return rows;
}
function researchFieldMarkup(value){
 if(value===null||value===undefined)return "—";
 const textValue=String(value);
 if(typeof value==="string"&&/^https?:\/\//i.test(value))return '<a href="'+safe(value)+'" target="_blank" rel="noopener noreferrer">'+safe(value)+'</a>';
 return safe(textValue);
}
function researchMetric(label,value,detail="",valueId=""){
 return '<div class="coin-research-metric"><span>'+safe(label)+'</span><strong'+(valueId?' id="'+safe(valueId)+'"':"")+'>'+safe(value===null||value===undefined?"—":value)+'</strong><small>'+safe(detail)+'</small></div>';
}
function researchArrayPreview(value){
 if(!Array.isArray(value)||!value.length)return "";
 const rows=value.filter(item=>item&&typeof item==="object"&&!Array.isArray(item)).slice(0,24);
 if(!rows.length)return '<pre>'+safe(JSON.stringify(value.slice(0,24),null,2))+'</pre>';
 const keys=[...new Set(rows.flatMap(item=>Object.keys(item)))].slice(0,10);
 const header='<thead><tr>'+keys.map(key=>'<th>'+safe(key.replace(/_/g," "))+'</th>').join("")+'</tr></thead>';
 const body='<tbody>'+rows.map(item=>'<tr>'+keys.map(key=>{const cell=item[key];const display=cell&&typeof cell==="object"?JSON.stringify(cell):cell;return '<td>'+safe(display===undefined||display===null?"—":String(display))+'</td>';}).join("")+'</tr>').join("")+'</tbody>';
 return '<div class="coin-research-table-wrap"><table class="coin-research-data-table">'+header+body+'</table></div><p class="coin-research-meta">Showing '+rows.length+' of '+value.length+' provider rows in original order. Open the complete raw response for every returned record.</p>';
}
function renderCoinResearchSection(name,section){
 const labels={quote:"Market quote",profile:"Project profile",markets:"Trading markets",liquidity:"Liquidity & market quality",social:"Social statistics",history:"Daily price history · OHLCV",intraday:"24-hour intraday price history",sparklines:"Multi-period price sparklines",technicals:"Technical indicators",performance:"Historical performance",forecast:"Provider forecast",mcp_research:"MCP research · key levels, correlation, forecast accuracy & news"};
 const title=labels[name]||name;
 if(!section||section.status!=="available"){
  const reason=(section?.error||section?.reason||(section?.status==="not_requested"?"Not requested because provider limits or availability stopped further calls.":"No data returned by provider."))+(section?.retry_after?" Retry-After: "+section.retry_after+".":"");
  return '<article class="coin-research-card"><h3>'+safe(title)+'</h3><p class="research-unavailable">'+safe(reason)+'</p></article>';
 }
 const raw=section.raw??section.data;
 const object=researchObject(section);
 const entries=researchFlattenFields(object).slice(0,40);
 const fields=entries.length?'<dl class="coin-research-fields">'+entries.map(([key,value])=>'<dt>'+safe(key.replace(/_/g," "))+'</dt><dd>'+researchFieldMarkup(value)+'</dd>').join("")+'</dl>':'<p class="research-unavailable">Structured fields are available in the raw provider response below.</p>';
 const arrayPreview=researchArrayPreview(section.data);
 const json=safe(JSON.stringify(raw,null,2));
 const timestamp='Provider: '+(section.source_timestamp||"not supplied")+' · Received: '+(section.received_at||"not recorded")+' · '+(section.cache_status==="cached"?"cached "+Number(section.cache_age_seconds||0).toFixed(0)+"s":"fresh response");
 return '<article class="coin-research-card"><h3>'+safe(title)+'</h3><p class="coin-research-meta">'+safe(timestamp)+'</p>'+fields+arrayPreview+'<details><summary>View complete provider response</summary><pre>'+json+'</pre></details></article>';
}
function renderCoinLoreMcpSection(section){
 if(!section||!["available","partial"].includes(section.status))return renderCoinResearchSection("mcp_research",section);
 const data=researchObject(section);
 const summary=typeof data.summary==="string"?data.summary:(data.summary?JSON.stringify(data.summary):"");
 const factsRaw=data.facts;
 const facts=Array.isArray(factsRaw)?factsRaw.map((item,index)=>[
  item?.label||item?.name||item?.key||("Fact "+(index+1)),
  item?.value!==undefined?item.value:item
 ]):Object.entries(factsRaw&&typeof factsRaw==="object"?factsRaw:{});
 const factHtml=facts.length?'<dl class="coin-research-fields coin-mcp-facts">'+facts.map(([key,value])=>'<dt>'+safe(key)+'</dt><dd>'+safe(value===null?"—":(typeof value==="object"?JSON.stringify(value):value))+'</dd>').join("")+'</dl>':'<p class="research-unavailable">No structured research facts were returned.</p>';
 const news=Array.isArray(data.news)?data.news:[];
 const newsHtml=news.length?'<ul class="coin-mcp-news-list">'+news.map(item=>{
  const title=item?.title||item?.headline||"Untitled headline";
  const url=String(item?.url||item?.link||"");
  const link=(url.startsWith("https://")||url.startsWith("http://"))?'<a href="'+safe(url)+'" target="_blank" rel="noopener noreferrer">'+safe(title)+'</a>':safe(title);
  const meta=[item?.kind,item?.source,item?.published_at||item?.publishedAt||item?.published].filter(Boolean).join(" · ");
  return '<li>'+link+(meta?'<small>'+safe(meta)+'</small>':"")+'</li>';
 }).join("")+'</ul>':'<p class="research-unavailable">No coin-specific headlines were returned.</p>';
 const detailSections=[
  ["Daily support/resistance · pivots, Fibonacci and confluence",data.support_resistance_daily],
  ["Weekly support/resistance · pivots, Fibonacci and confluence",data.support_resistance_weekly],
  ["Full technical analysis · moving averages and oscillators",data.technical_analysis],
  ["Full model forecast · 13-day path and long-term scenarios",data.forecast_detail],
  ["Extended news response · up to 25 headlines",data.news_detail]
 ];
 const detailHtml=detailSections.map(([label,value])=>value&&typeof value==="object"?'<details><summary>'+safe(label)+'</summary><pre>'+safe(JSON.stringify(value,null,2))+'</pre></details>':"").join("");
 const toolStatus=Object.entries(data.tool_status||{}).map(([key,value])=>{
  const timing=[value.source_timestamp?"Source "+value.source_timestamp:"",value.received_at?"Received "+value.received_at:""].filter(Boolean).join(" · ");
  return '<li><strong>'+safe(key)+'</strong>: '+safe(value.status)+(value.error?' · '+safe(value.error):value.reason?' · '+safe(value.reason):"")+(value.retry_after?' · Retry after '+safe(value.retry_after):"")+(timing?' <small>'+safe(timing)+'</small>':"")+'</li>';
 }).join("");
 const toolStatusHtml=toolStatus?'<details><summary>MCP tool coverage and unavailable parts</summary><ul class="coin-mcp-tool-status">'+toolStatus+'</ul></details>':"";
 const unavailable=Array.isArray(data.unavailable)?'<p class="coin-research-meta">Unavailable report parts: '+safe(data.unavailable.join(", "))+'</p>':"";
 const warnings=Array.isArray(section.warnings)&&section.warnings.length?'<ul class="research-unavailable">'+section.warnings.map(item=>'<li>'+safe(item)+'</li>').join("")+'</ul>':"";
 const timestamp='Provider: '+(section.source_timestamp||"not supplied")+' · Received: '+(section.received_at||"not recorded")+' · '+(section.cache_status==="cached"?"cached "+Number(section.cache_age_seconds||0).toFixed(0)+"s":"fresh response");
 const sourceUrl=String(section.source_url||"");
 const sourceLink=sourceUrl.startsWith("https://")?'<a href="'+safe(sourceUrl)+'" target="_blank" rel="noopener noreferrer">CoinLore MCP source</a>':"";
 return '<article class="coin-research-card"><h3>CoinLore MCP research report</h3><p class="coin-research-meta">'+safe(timestamp)+(sourceLink?" · "+sourceLink:"")+'</p>'+(summary?'<p class="coin-mcp-summary">'+safe(summary)+'</p>':"")+'<h4>Research facts · key levels, volatility, correlations and model accuracy</h4>'+factHtml+unavailable+(news.length?'<h4>Latest coin headlines <span class="muted">· external publishers, not verified by CoinLore</span></h4>':"")+newsHtml+detailHtml+toolStatusHtml+warnings+'<details><summary>View complete MCP provider response</summary><pre>'+safe(JSON.stringify(section.raw??data,null,2))+'</pre></details></article>';
}
function syncCoinResearchNavigation(){
 if(document.body.dataset.view!=="coin-research")return;
 const label=$("coin-research-rank");
 if(label)label.textContent=coinResearchRank?"Provider search rank #"+coinResearchRank:"Provider rank unavailable";
 const rankValue=$("coin-research-directory-rank-value");
 if(rankValue)rankValue.textContent=coinResearchRank||"—";
}
function drawCoinResearchCandles(section){
 coinResearchHistorySection=section;
 const canvas=$("coin-research-candles"),empty=$("coin-research-chart-empty"),meta=$("coin-research-chart-meta");
 if(!canvas||!empty||!meta)return;
 const rows=Array.isArray(section?.data)?section.data:[];
 const normalized=rows.map(row=>{
  if(!row||typeof row!=="object")return null;
  const rawTime=row.time??row.timestamp??row.date??row.open_time;
  const numericTime=typeof rawTime==="number"||(typeof rawTime==="string"&&/^\d{9,13}$/.test(rawTime))?Number(rawTime):null;
  let time=numericTime!==null?(numericTime<1e12?numericTime*1000:numericTime):Date.parse(rawTime);
  const o=Number(row.open),h=Number(row.high),l=Number(row.low),c=Number(row.close),v=Number(row.volume??0);
  if(!Number.isFinite(time)||![o,h,l,c].every(Number.isFinite)||o<=0||h<=0||l<=0||c<=0||h<Math.max(o,c,l)||l>Math.min(o,c,h))return null;
  return {time,o,h,l,c,v:Number.isFinite(v)?v:0};
 }).filter(Boolean).sort((a,b)=>a.time-b.time);
 coinResearchHistoryRows=normalized;
 if(section?.status!=="available"||normalized.length<2){
  empty.textContent=section?.status==="available"?"CoinLore returned fewer than two valid daily OHLCV candles.":"Daily OHLCV is unavailable for this asset.";
  empty.classList.remove("hidden");meta.textContent="No chart plotted; unavailable source data is not substituted.";return;
 }
 const range=Number($("coin-research-chart-range")?.value||90);
 const candles=normalized.slice(-range);
 const rect=canvas.getBoundingClientRect(),width=Math.max(320,Math.floor(rect.width||canvas.parentElement.clientWidth||600)),height=320;
 const ratio=Math.min(window.devicePixelRatio||1,2);
 canvas.width=Math.round(width*ratio);canvas.height=Math.round(height*ratio);
 const ctx=canvas.getContext("2d");
 if(!ctx){empty.textContent="This browser cannot draw the candlestick chart.";empty.classList.remove("hidden");return;}
 ctx.setTransform(ratio,0,0,ratio,0,0);ctx.clearRect(0,0,width,height);
 const max=Math.max(...candles.map(x=>x.h)),min=Math.min(...candles.map(x=>x.l)),span=max-min||Math.max(max*.001,1);
 const pad={top:18,right:88,bottom:30,left:10},plotW=width-pad.left-pad.right,plotH=height-pad.top-pad.bottom;
 const y=value=>pad.top+(max-value)/span*plotH;
 ctx.font="11px monospace";ctx.lineWidth=1;
 for(let i=0;i<=4;i++){
  const value=max-span*i/4,yy=pad.top+plotH*i/4;
  ctx.strokeStyle="rgba(128,145,170,.22)";ctx.beginPath();ctx.moveTo(pad.left,yy);ctx.lineTo(width-pad.right,yy);ctx.stroke();
  ctx.fillStyle="#93a4bb";ctx.fillText(value.toLocaleString("en-US",{maximumSignificantDigits:7}),width-pad.right+7,yy+4);
 }
 const step=plotW/candles.length,body=Math.max(2,Math.min(13,step*.62));
 candles.forEach((candle,index)=>{
  const x=pad.left+step*(index+.5),up=candle.c>=candle.o,color=up?"#16a34a":"#dc2626";
  ctx.strokeStyle=color;ctx.fillStyle=color;ctx.lineWidth=1.25;
  ctx.beginPath();ctx.moveTo(x,y(candle.h));ctx.lineTo(x,y(candle.l));ctx.stroke();
  const top=Math.min(y(candle.o),y(candle.c)),bodyHeight=Math.max(1.5,Math.abs(y(candle.o)-y(candle.c)));
  ctx.fillRect(x-body/2,top,body,bodyHeight);
 });
 const last=candles[candles.length-1],lastY=y(last.c);
 ctx.strokeStyle="#3861fb";ctx.setLineDash([4,4]);ctx.beginPath();ctx.moveTo(pad.left,lastY);ctx.lineTo(width-pad.right,lastY);ctx.stroke();ctx.setLineDash([]);
 ctx.fillStyle="#3861fb";ctx.fillText(last.c.toLocaleString("en-US",{maximumSignificantDigits:7}),width-pad.right+7,lastY-7);
 empty.classList.add("hidden");
 const firstDate=new Date(candles[0].time),lastDate=new Date(last.time);
 const received=section.received_at?new Date(section.received_at):null;
 const source=section.source_timestamp||"not supplied by provider";
 meta.textContent=candles.length+" daily candles · "+firstDate.toLocaleDateString()+" — "+lastDate.toLocaleDateString()+" · source timestamp "+source+" · service received "+(received&&!Number.isNaN(received.getTime())?received.toLocaleString():"not supplied")+" · CoinLore aggregated USD OHLCV; not live-verified.";
}
async function loadCoinResearch(assetId,rank=0){
 if(coinResearchLoading){coinResearchPending={assetId:String(assetId),rank:Number(rank)||0};return;}
 coinResearchLoading=true;
 coinResearchAssetId=String(assetId);
 coinResearchRank=Number(rank)||coinResearchRank||0;
 $("coin-research-title").textContent="Coin provider ID "+coinResearchAssetId;
 $("coin-research-status").textContent="Loading available CoinLore research sections…";
 $("coin-research-overview").innerHTML='<div class="empty">Loading quote, project profile, markets, liquidity, social data, history and analytics. This may take several seconds because provider requests are deliberately paced.</div>';
 $("coin-research-sections").innerHTML="";
 syncCoinResearchNavigation();
 try{
  const data=await get("/api/v1/coin-research/"+encodeURIComponent(coinResearchAssetId),{timeoutMs:60000});
  if(data.asset_id!==coinResearchAssetId)return;
  const sections=data.sections||{};
  const quote=researchObject(sections.quote),profile=researchObject(sections.profile);
  const name=researchValue(quote,["name"])||researchValue(profile,["name"])||"Asset "+coinResearchAssetId;
  const symbol=researchValue(quote,["symbol"])||researchValue(profile,["symbol"])||"";
  const price=researchValue(quote,["price_usd","price"]);
  const marketCap=researchValue(quote,["market_cap_usd","market_cap"]);
  const volume=researchValue(quote,["volume_24h_usd","volume_24h"]);
  const change=researchValue(quote,["percent_change_24h","change_24h"]);
  const supply=researchValue(quote,["circulating_supply","csupply"]);
  $("coin-research-title").textContent=name+(symbol?" · "+symbol:"");
  const count=(data.available_sections||[]).length;
  $("coin-research-status").textContent=count+" of 12 research sections available · "+(data.data_status||"unknown").toUpperCase();
  $("coin-research-overview").innerHTML=
   researchMetric("USD price",price===null?"—":fmt(price),"CoinLore aggregated quote")+
   researchMetric("Market capitalization",marketCap===null?"—":compactUsd(marketCap),"USD · provider quote")+
   researchMetric("24-hour volume",volume===null?"—":compactUsd(volume),"USD · provider quote")+
   researchMetric("24-hour change",change===null?"—":(Number(change)>0?"+":"")+Number(change).toFixed(2)+"%","provider-reported change")+
   researchMetric("Circulating supply",supply===null?"—":numFmt(supply),symbol||"provider-reported")+
   researchMetric("Total supply",researchValue(quote,["total_supply","tsupply"])===null?"—":numFmt(researchValue(quote,["total_supply","tsupply"])),symbol||"provider-reported")+
   researchMetric("Maximum supply",researchValue(quote,["max_supply","msupply"])===null?"—":numFmt(researchValue(quote,["max_supply","msupply"])),symbol||"provider-reported")+
   researchMetric("1-hour change",researchValue(quote,["percent_change_1h","change_1h"])===null?"—":String(researchValue(quote,["percent_change_1h","change_1h"]))+"%","provider-reported")+
   researchMetric("7-day change",researchValue(quote,["percent_change_7d","change_7d"])===null?"—":String(researchValue(quote,["percent_change_7d","change_7d"]))+"%","provider-reported")+
   researchMetric("Provider search rank",coinResearchRank||"—","Provider rank supplied with the global catalogue result","coin-research-directory-rank-value")+
   researchMetric("Provider-reported rank",researchValue(quote,["rank","market_cap_rank"])??"—","Raw CoinLore ticker field; may be null")+
   researchMetric("Research coverage",count+"/12","Sections with a provider response")+
   researchMetric("Verification","NOT LIVE-VERIFIED","Aggregated source; not an exchange trade");
  drawCoinResearchCandles(sections.history||{status:"unavailable"});
  $("coin-research-sections").innerHTML=Object.entries(sections).map(([key,value])=>key==="mcp_research"?renderCoinLoreMcpSection(value):renderCoinResearchSection(key,value)).join("");
  if(data.limitations?.length)$("coin-research-sections").insertAdjacentHTML("beforeend",'<article class="coin-research-card"><h3>Source limitations</h3><ul>'+data.limitations.map(item=>'<li class="research-unavailable">'+safe(item)+'</li>').join("")+'</ul></article>');
  $("coin-research-status").textContent=count+" of 12 sections available · Source receipt "+(data.received_at||"not supplied");
 }catch(error){
  $("coin-research-status").textContent="Coin research unavailable";
  $("coin-research-overview").innerHTML='<div class="empty">Unable to load this coin profile: '+safe(error.message)+'</div>';
 }finally{
  coinResearchLoading=false;syncCoinResearchNavigation();
  if(coinResearchPending){const pending=coinResearchPending;coinResearchPending=null;loadCoinResearch(pending.assetId,pending.rank);}
 }
}
$("coin-research-back").addEventListener("click",()=>{window.history.pushState({},"","/");openResource("markets");});
$("coin-research-chart-range").addEventListener("change",()=>drawCoinResearchCandles(coinResearchHistorySection||{status:"unavailable"}));
window.addEventListener("resize",()=>{if(document.body.dataset.view==="coin-research"&&coinResearchHistoryRows.length>1)drawCoinResearchCandles(coinResearchHistorySection||{status:"unavailable"});});

const PRIVATE_MEMORY_BASE="/api/v1/private-memory";
let privateMemoryWorkspaceReady=false;
let privateMemoryLoading=false;
let privateMemoryEditingId=null;

async function privateMemoryRequest(path,options={}){
 const method=String(options.method||"GET").toUpperCase();
 const headers={Accept:"application/json"};
 if(options.body!==undefined){headers["Content-Type"]="application/json";}
 if(["POST","PATCH","DELETE"].includes(method)){headers["X-CLDN-Memory-Request"]="1";}
 const controller=new AbortController();
 const timer=setTimeout(()=>controller.abort(),15000);
 try{
  const response=await fetch(API+PRIVATE_MEMORY_BASE+path,{
   method,cache:"no-store",credentials:"same-origin",headers,signal:controller.signal,
   body:options.body===undefined?undefined:JSON.stringify(options.body)
  });
  let payload={};
  if(response.status!==204){try{payload=await response.json();}catch{}}
  if(!response.ok){
   const detail=payload?.detail;
   const message=typeof detail==="string"?detail:(detail?.message||"Private memory request failed (HTTP "+response.status+").");
   const error=new Error(message);error.status=response.status;throw error;
  }
  return payload;
 }catch(error){
  if(error?.name==="AbortError")throw new Error("Private memory request timed out after 15 seconds.");
  throw error;
 }finally{clearTimeout(timer);}
}
function renderPrivateMemoryEntries(items){
 const target=$("private-memory-entries");
 if(!target)return;
 const rows=Array.isArray(items)?items:[];
 if(!rows.length){target.innerHTML='<div class="empty">No matching memories are stored.</div>';return;}
 target.innerHTML=rows.map(item=>{
  const tags=(Array.isArray(item.tags)?item.tags:[]).map(tag=>'<span class="private-memory-tag">'+safe(tag)+'</span>').join("");
  const date=item.updated_at?researchDate(item.updated_at):"Timestamp unavailable";
  const body=safe(item.content).replace(/\r?\n/g,"<br>");
  return '<article class="private-memory-entry"><div class="private-memory-entry-head"><div><h4>'+safe(item.title)+'</h4><small>Updated '+safe(date)+'</small></div><div class="private-memory-entry-actions"><button type="button" class="outline private-memory-edit" data-memory-edit="'+safe(item.id)+'">Edit</button><button type="button" class="outline private-memory-delete" data-memory-delete="'+safe(item.id)+'">Delete</button></div></div><p>'+body+'</p><div class="private-memory-tags">'+tags+'</div></article>';
 }).join("");
}
async function loadPrivateMemoryEntries(query=""){
 const target=$("private-memory-entries");
 if(target)target.innerHTML='<div class="empty">Loading encrypted memories…</div>';
 try{
  const result=query
   ?await privateMemoryRequest("/search",{method:"POST",body:{query,limit:50}})
   :await privateMemoryRequest("/entries?limit=50&offset=0");
  renderPrivateMemoryEntries(result.items||[]);
  const status=$("private-memory-status");
  if(status)status.textContent="Encrypted memory connected · "+(result.total||0)+" active entries · revision "+(result.revision||0)+".";
 }catch(error){
  if(target)target.innerHTML='<div class="empty">Unable to load memories: '+safe(error.message)+'</div>';
  const status=$("private-memory-status");
  if(status)status.textContent=error.status===404?"Private memory is hidden until the application is configured for private mode.":error.message;
 }
}
async function loadPrivateMemoryWorkspace(){
 if(privateMemoryLoading)return;
 privateMemoryLoading=true;
 const status=$("private-memory-status");
 if(status)status.textContent="Checking private encrypted storage…";
 try{
  const result=await privateMemoryRequest("/status");
  if(!result.enabled){
   if(status)status.textContent=result.message||"Private memory storage is not configured. No unencrypted fallback is used.";
   $("private-memory-entries").innerHTML='<div class="empty">Configure the server-side storage token and encryption key before saving memories.</div>';
   privateMemoryWorkspaceReady=false;
   return;
  }
  privateMemoryWorkspaceReady=true;
  await loadPrivateMemoryEntries();
 }catch(error){
  privateMemoryWorkspaceReady=false;
  if(status)status.textContent=error.status===404?"Private memory is available only when APP_ACCESS_MODE=private.":error.message;
  $("private-memory-entries").innerHTML='<div class="empty">Private memory is unavailable. Check owner authentication and server-side configuration.</div>';
 }finally{privateMemoryLoading=false;}
}
async function savePrivateMemory(){
 const title=$("private-memory-title"),content=$("private-memory-content"),tags=$("private-memory-tags");
 const button=$("private-memory-save"),status=$("private-memory-save-status");
 if(!privateMemoryWorkspaceReady){status.textContent="Private memory storage is not ready.";return;}
 if(!title.value.trim()||!content.value.trim()){status.textContent="Enter a title and memory content.";return;}
 button.disabled=true;status.textContent="Saving to encrypted storage…";
 try{
  const payload={title:title.value.trim(),content:content.value.trim(),tags:tags.value.split(",").map(value=>value.trim()).filter(Boolean)};
  const editingId=privateMemoryEditingId;
  const path=editingId?"/entries/"+encodeURIComponent(editingId):"/entries";
  await privateMemoryRequest(path,{method:editingId?"PATCH":"POST",body:payload});
  title.value="";content.value="";tags.value="";
  privateMemoryEditingId=null;
  $("private-memory-save").textContent="Save encrypted memory";
  $("private-memory-form-heading").textContent="Create a memory";
  $("private-memory-cancel-edit").hidden=true;
  status.textContent=editingId?"Memory updated in encrypted storage.":"Memory saved to encrypted storage.";
  await loadPrivateMemoryEntries();
 }catch(error){status.textContent=error.message;}
 finally{button.disabled=false;}
}
if($("private-memory-save"))$("private-memory-save").addEventListener("click",savePrivateMemory);
if($("private-memory-search-button"))$("private-memory-search-button").addEventListener("click",()=>{
 const query=$("private-memory-search").value.trim();
 if(query.length>=2)loadPrivateMemoryEntries(query);
 else loadPrivateMemoryEntries();
});
if($("private-memory-search"))$("private-memory-search").addEventListener("keydown",event=>{
 if(event.key==="Enter"){event.preventDefault();$("private-memory-search-button").click();}
});
if($("private-memory-cancel-edit"))$("private-memory-cancel-edit").addEventListener("click",()=>{
 privateMemoryEditingId=null;
 $("private-memory-title").value="";
 $("private-memory-content").value="";
 $("private-memory-tags").value="";
 $("private-memory-save").textContent="Save encrypted memory";
 $("private-memory-form-heading").textContent="Create a memory";
 $("private-memory-cancel-edit").hidden=true;
 $("private-memory-save-status").textContent="Edit cancelled.";
});
if($("private-memory-entries"))$("private-memory-entries").addEventListener("click",async event=>{
 const editButton=event.target.closest("[data-memory-edit]");
 if(editButton&&privateMemoryWorkspaceReady){
  editButton.disabled=true;
  try{
   const item=await privateMemoryRequest("/entries/"+encodeURIComponent(editButton.dataset.memoryEdit));
   $("private-memory-title").value=item.title||"";
   $("private-memory-content").value=item.content||"";
   $("private-memory-tags").value=Array.isArray(item.tags)?item.tags.join(", "):"";
   privateMemoryEditingId=item.id;
   $("private-memory-save").textContent="Update encrypted memory";
   $("private-memory-form-heading").textContent="Edit memory";
   $("private-memory-cancel-edit").hidden=false;
   $("private-memory-save-status").textContent="Editing selected memory.";
   $("private-memory-title").focus();
  }catch(error){
   const status=$("private-memory-status");if(status)status.textContent=error.message;
  }finally{editButton.disabled=false;}
  return;
 }
 const button=event.target.closest("[data-memory-delete]");
 if(!button||!privateMemoryWorkspaceReady)return;
 if(!window.confirm("Remove this memory from the current encrypted snapshot? Earlier encrypted Git history is retained."))return;
 button.disabled=true;
 try{
  await privateMemoryRequest("/entries/"+encodeURIComponent(button.dataset.memoryDelete),{method:"DELETE"});
  if(privateMemoryEditingId===button.dataset.memoryDelete)$("private-memory-cancel-edit").click();
  await loadPrivateMemoryEntries();
 }catch(error){const status=$("private-memory-status");if(status)status.textContent=error.message;button.disabled=false;}
});


const RESOURCE_ITEMS=[
 {id:"private-memory",title:"Private AI Memory",description:"Encrypted owner-only notes and reusable project context",icon:"⌘",keywords:"private memory encrypted notes saved context workspace"},
 {id:"hourly-research",title:"Hourly Research",description:"On-demand cached BTC, ETH, BNB, XRP and SOL reports",icon:"◷",keywords:"hourly on-demand research snapshot report"},
 {id:"futures-research",title:"Binance Futures Research",description:"Funding, open interest, taker flow and order-book evidence",icon:"⌁",keywords:"binance futures funding open interest taker flow derivatives research"},
 {id:"futures-market-scanner",title:"USD-M Futures Market Scanner",description:"Owner-only top-50/100 15m, 1h and 4h research candidates",icon:"⌗",keywords:"binance futures whole market scanner buy sell research candidates"},
 {id:"overview",title:"Market Overview",description:"Bitcoin, Ethereum and platform status",icon:"◫",keywords:"overview price snapshot status"},
 {id:"market-signals",title:"Market Research & Signals",description:"Three-timeframe conditional BUY / SELL scenarios",icon:"◈",keywords:"buy sell signals market research technical analysis"},
 {id:"market-scanner",title:"Whole-Market Scanner",description:"Binance Spot USDT candles across 15m, 1h, 4h and 1d",icon:"⌗",keywords:"whole market scanner binance candles relative strength btc"},
 {id:"top-coins",title:"Top 100 Coins",description:"Leading assets by market capitalization",icon:"★",keywords:"top assets market cap"},
 {id:"markets",title:"Global Coin Search",description:"Search the global asset catalogue",icon:"⌕",keywords:"search catalogue crypto tokens"},
 {id:"chart",title:"Price Charts",description:"Coinbase candles and timeframes",icon:"▥",keywords:"chart candles price graph"},
 {id:"exchange-comparison",title:"Exchange Comparison",description:"Separate Bybit and Kraken snapshots",icon:"⇄",keywords:"exchange compare bybit kraken"},
 {id:"analysis",title:"Technical Analysis",description:"RSI, MACD, EMA and market structure",icon:"⌁",keywords:"indicators technical research rsi macd"},
 {id:"data-contract",title:"Data Quality & Principles",description:"Sources, timestamps and limitations",icon:"✓",keywords:"data quality provenance freshness"},
 {id:"api-docs",title:"API Documentation",description:"Endpoint reference and schemas",icon:"⌘",keywords:"api docs openapi"}
];

const menuToggle=$("resource-menu-toggle"),resourceMenu=$("resource-menu"),menuBackdrop=$("resource-menu-backdrop");
function closeResourceMenu(){
 if(!resourceMenu)return;
 resourceMenu.classList.remove("open");resourceMenu.setAttribute("aria-hidden","true");
 menuBackdrop.hidden=true;menuToggle.setAttribute("aria-expanded","false");
}
function openResourceMenu(){
 if(!resourceMenu)return;
 $("resource-menu-items").innerHTML=RESOURCE_ITEMS.map(item=>'<button class="resource-menu-item" type="button" data-open-view="'+item.id+'"><span class="resource-icon">'+item.icon+'</span><span class="resource-copy"><b>'+safe(item.title)+'</b><small>'+safe(item.description)+'</small></span><span class="resource-arrow">›</span></button>').join("");
 resourceMenu.classList.add("open");resourceMenu.setAttribute("aria-hidden","false");
 menuBackdrop.hidden=false;menuToggle.setAttribute("aria-expanded","true");
}
if(menuToggle)menuToggle.addEventListener("click",()=>resourceMenu.classList.contains("open")?closeResourceMenu():openResourceMenu());
if($("resource-menu-close"))$("resource-menu-close").addEventListener("click",closeResourceMenu);
if(menuBackdrop)menuBackdrop.addEventListener("click",closeResourceMenu);
document.addEventListener("keydown",event=>{if(event.key==="Escape")closeResourceMenu();});

function openAssetResearchInNewTab(assetId,rank=0){
 const id=String(assetId||"");
 if(!/^\d{1,20}$/.test(id))return;
 const numericRank=Number(rank)||0;
 const href="/asset/"+encodeURIComponent(id)+(numericRank>0?"?rank="+encodeURIComponent(numericRank):"");
 window.open(href,"_blank","noopener,noreferrer");
}
const globalCoinRows=$("global-coin-rows");
const homeLeaderList=$("home-market-leaders");
async function resolveCoinLoreDirectoryIdentity(symbol,name){
 const first=await get("/api/v1/coins?page=1&limit=100");
 const pages=Number(first?.pages)||1;
 if(!Array.isArray(first?.coins)||pages<1||pages>200)throw new Error("The complete CoinLore directory could not be read safely.");
 const catalogueStamp=first.catalogue_received_at||null;
 const rows=[...first.coins];
 for(let page=2;page<=pages;page++){
  const data=await get("/api/v1/coins?page="+page+"&limit=100");
  if(!Array.isArray(data?.coins)||((data.catalogue_received_at||null)!==catalogueStamp))throw new Error("The CoinLore directory changed during pagination; identity resolution was withheld.");
  rows.push(...data.coins);
 }
 const matches=rows.filter(c=>String(c.symbol||"").trim().toUpperCase()===symbol&&String(c.name||"").trim().toLowerCase()===name.toLowerCase()&&/^\d{1,20}$/.test(String(c.id||"")));
 if(matches.length!==1)throw new Error(matches.length>1?"Multiple CoinLore assets match this name and symbol.":"No exact CoinLore name-and-symbol match was found.");
 return matches[0];
}
async function openHomeAssetResearch(row){
 const providerId=String(row.dataset.homeAsset||"");
 const rank=Number(row.dataset.homeRank)||0;
 if(/^\d{1,20}$/.test(providerId)){openAssetResearchInNewTab(providerId,rank);return;}
 const ticker=String(row.querySelector(".home-asset-name small")?.textContent||"").split("·")[0].trim().toUpperCase();
 const name=String(row.querySelector(".home-asset-name b")?.textContent||"").trim();
 if(!/^[A-Z0-9]{2,15}$/.test(ticker)||!name)return;
 const tab=window.open("about:blank","_blank");
 if(!tab){$("home-market-status").textContent="Allow pop-ups to open coin research";return;}
 try{
  tab.opener=null;
  const exact=await resolveCoinLoreDirectoryIdentity(ticker,name);
  tab.location.replace("/asset/"+encodeURIComponent(exact.id)+(rank?"?rank="+rank:""));
 }catch(error){
  tab.close();
  $("home-market-status").textContent="Profile unavailable: "+error.message;
 }
}
if(homeLeaderList){
 homeLeaderList.addEventListener("click",event=>{const row=event.target.closest("[data-home-asset]");if(row)openHomeAssetResearch(row);});
 homeLeaderList.addEventListener("keydown",event=>{if(event.key!=="Enter"&&event.key!==" ")return;const row=event.target.closest("[data-home-asset]");if(row){event.preventDefault();openHomeAssetResearch(row);}});
}
if(globalCoinRows){
 const openGlobalCoinRow=row=>openAssetResearchInNewTab(row.dataset.coinId,Number(row.dataset.coinRank)||0);
 globalCoinRows.addEventListener("click",event=>{const row=event.target.closest("tr.global-coin-row");if(row)openGlobalCoinRow(row);});
 globalCoinRows.addEventListener("keydown",event=>{if(event.key!=="Enter"&&event.key!==" ")return;const row=event.target.closest("tr.global-coin-row");if(row){event.preventDefault();openGlobalCoinRow(row);}});
}
function openAssetResearch(assetId,rank=0,push=true){
 const id=String(assetId||"");
 if(!/^\d{1,20}$/.test(id))return;
 coinResearchAssetId=id;
 coinResearchRank=Number(rank)||0;
 if(push)window.history.pushState({assetId:id,rank:coinResearchRank},"","/asset/"+encodeURIComponent(id)+(coinResearchRank?"?rank="+coinResearchRank:""));
 document.body.dataset.view="coin-research";
 closeResourceMenu();
 document.querySelectorAll(".mobile-bottom-nav button").forEach(button=>button.classList.toggle("bottom-nav-active",button.dataset.openView==="coin-research"));
 const results=$("global-search-results");if(results)results.hidden=true;
 window.scrollTo({top:0,behavior:"smooth"});
 loadCoinResearch(id,coinResearchRank);
 syncCoinResearchNavigation();
}
const FUTURES_RESEARCH_FEATURE_LABELS={
 mark_index_basis_pct:"Mark / index basis",
 latest_funding_rate:"Latest funding rate",
 next_funding_time:"Next funding time",
 funding_history_mean:"Funding history mean",
 funding_history_observations:"Funding observations",
 funding_zscore:"Funding z-score",
 open_interest_value_change_pct:"Open-interest value change",
 taker_flow_imbalance:"Taker-flow imbalance",
 taker_buy_sell_ratio:"Taker buy / sell ratio",
 global_longShortRatio:"Global account long / short ratio",
 global_longAccount:"Global long-account share",
 global_shortAccount:"Global short-account share",
 spread_bps:"Best-book spread (bps)",
 top_depth_imbalance:"Top-20 depth imbalance",
 realized_volatility_pct_per_candle:"Realized volatility per candle",
 return_observations:"Return observations"
};
function futuresResearchValue(key,value){
 if(value===null||value===undefined||value==="")return "Unavailable";
 if(key==="next_funding_time")return new Date(value).toLocaleString();
 const number=Number(value);
 if(!Number.isFinite(number))return String(value);
 if(key==="latest_funding_rate"||key==="funding_history_mean")return (number*100).toFixed(5)+"%";
 if(key.endsWith("_pct"))return number.toFixed(4)+"%";
 if(key==="spread_bps")return number.toFixed(2)+" bps";
 return number.toLocaleString("en-US",{maximumFractionDigits:6});
}
function renderFuturesResearch(report){
 const status=$("futures-research-status"),features=$("futures-research-features"),sections=$("futures-research-sections");
 if(!status||!features||!sections)return;
 const coverage=report.coverage||{};
 status.textContent="Research "+String(report.research_status||"unknown").toUpperCase()+" · "+(coverage.available??0)+" available · "+(coverage.stale??0)+" stale · "+(coverage.unavailable??0)+" unavailable of "+(coverage.total??0)+" sections · "+(report.cache_status||"fresh")+" cache ("+(report.cache_age_seconds===undefined?"0":Math.round(report.cache_age_seconds))+"s old) · received "+(report.received_at?new Date(report.received_at).toLocaleString():"time unavailable")+" · NOT LIVE-VERIFIED";
 const featureEntries=Object.entries(report.derived_features||{});
 features.innerHTML=featureEntries.length?featureEntries.map(([key,value])=>'<div class="indicator"><span>'+safe(FUTURES_RESEARCH_FEATURE_LABELS[key]||key)+'</span><b>'+safe(futuresResearchValue(key,value))+'</b></div>').join(""):'<div class="empty">No descriptive features could be calculated from the available sections.</div>';
 const entries=Object.entries(report.sections||{});
 sections.innerHTML=entries.map(([key,section])=>{
  const data=section.data;
  const recordCount=Array.isArray(data)?data.length:null;
  const preview=Array.isArray(data)?data.slice(0,3):data&&typeof data==="object"?Object.fromEntries(Object.entries(data).slice(0,14)):data;
  const raw=preview===null||preview===undefined?"No data returned":JSON.stringify(preview,null,2);
  const freshness=section.freshness||{};
  const age=freshness.age_ms===null||freshness.age_ms===undefined?"age unavailable":Math.max(0,Math.round(freshness.age_ms/1000))+"s old";
  const sourceTime=section.source_timestamp||"source timestamp unavailable";
  const finality=section.finality_reference?"Candle finality: "+section.finality_reference:"";
  const sourceUrl=String(section.source_url||"");
  const sourceLink=sourceUrl.startsWith("https://fapi.binance.com/")?'<a href="'+safe(sourceUrl)+'" target="_blank" rel="noopener noreferrer">Source endpoint ↗</a>':"";
  const error=section.error?'<p class="futures-error">'+safe(section.error.message||JSON.stringify(section.error))+(section.error.upstream_status?' · HTTP '+safe(section.error.upstream_status):"")+(section.error.retry_after?' · Retry after '+safe(section.error.retry_after)+'s':"")+'</p>':"";
  return '<details class="futures-data-card"><summary><span>'+safe(key.replaceAll("_"," "))+(recordCount===null?"":" · "+recordCount+" records")+'</span><span class="tag">'+safe(section.status||"unknown")+'</span></summary><div class="futures-data-meta"><span>'+safe(sourceTime)+'</span><span>'+safe(age)+'</span><span>Received '+safe(section.received_at||"unavailable")+'</span>'+sourceLink+'</div>'+error+'<pre>'+safe(String(raw).slice(0,5000))+'</pre></details>';
 }).join("")||'<div class="empty">No Futures research sections returned.</div>';
 renderFuturesCandles(report);
}
function renderFuturesCandles(report){
 const canvas=$("futures-candlestick-chart"),status=$("futures-chart-status");
 if(!canvas||!status)return;
 const section=report?.sections?.candles||{},rows=Array.isArray(section.data)?section.data:[];
 const valid=rows.filter(row=>row&&Number.isFinite(Number(row.open_time_ms))&&[row.open,row.high,row.low,row.close].every(v=>Number.isFinite(Number(v))&&Number(v)>0)&&Number(row.high)>=Math.max(Number(row.open),Number(row.close),Number(row.low))&&Number(row.low)<=Math.min(Number(row.open),Number(row.close),Number(row.high)));
 $("futures-chart-source").textContent="Source: "+String(section.source||"Binance USD-M Futures")+" · "+String(section.source_url||"venue endpoint");
 const freshness=section.freshness||{};
 const age=freshness.age_ms===null||freshness.age_ms===undefined?"age unavailable":Math.max(0,Math.round(freshness.age_ms/1000))+"s old";
 $("futures-chart-freshness").textContent="Freshness: "+String(section.status||"unavailable")+" · "+age+" · source "+String(section.source_timestamp||"timestamp unavailable");
 $("futures-chart-count").textContent="Candles: "+valid.length+" / "+rows.length+" returned";
 const ctx=canvas.getContext("2d");
 if(!ctx)return;
 const width=Math.max(320,canvas.clientWidth||canvas.parentElement.clientWidth||640),height=360,dpr=Math.max(1,window.devicePixelRatio||1);
 canvas.width=Math.round(width*dpr);canvas.height=Math.round(height*dpr);canvas.style.height=height+"px";ctx.setTransform(dpr,0,0,dpr,0,0);ctx.clearRect(0,0,width,height);
 ctx.fillStyle="#0b1220";ctx.fillRect(0,0,width,height);
 if(section.status!=="available"||valid.length<2){status.textContent=section.error?.message||"Completed Futures candles are unavailable or stale. No chart is drawn from unverified data.";ctx.fillStyle="#aab7ca";ctx.font="13px system-ui";ctx.fillText("Candlestick data unavailable",18,34);return;}
 const margin={left:76,right:18,top:18,bottom:42},plotW=width-margin.left-margin.right,plotH=height-margin.top-margin.bottom;
 const lows=valid.map(r=>Number(r.low)),highs=valid.map(r=>Number(r.high));let min=Math.min(...lows),max=Math.max(...highs);if(!(max>min)){min*=.999;max*=1.001;}const pad=(max-min)*.06;min-=pad;max+=pad;
 const y=value=>margin.top+(max-value)/(max-min)*plotH;
 ctx.strokeStyle="#263449";ctx.lineWidth=1;ctx.fillStyle="#aab7ca";ctx.font="10px system-ui";
 for(let n=0;n<=4;n++){const value=max-(max-min)*n/4,yy=y(value);ctx.beginPath();ctx.moveTo(margin.left,yy);ctx.lineTo(width-margin.right,yy);ctx.stroke();ctx.fillText(value.toLocaleString("en-US",{maximumFractionDigits:value<1?6:2}),6,yy+3);}
 const step=plotW/valid.length,bodyW=Math.max(2,Math.min(10,step*.62));
 valid.forEach((row,i)=>{const open=Number(row.open),close=Number(row.close),high=Number(row.high),low=Number(row.low),x=margin.left+step*(i+.5),up=close>=open;ctx.strokeStyle=up?"#22c55e":"#ef4444";ctx.fillStyle=ctx.strokeStyle;ctx.beginPath();ctx.moveTo(x,y(high));ctx.lineTo(x,y(low));ctx.stroke();const top=y(Math.max(open,close)),bottom=y(Math.min(open,close));ctx.fillRect(x-bodyW/2,top,bodyW,Math.max(1,bottom-top));});
 const first=new Date(valid[0].open_time_ms),last=new Date(valid[valid.length-1].open_time_ms);ctx.fillStyle="#aab7ca";ctx.fillText(first.toLocaleString(),margin.left,height-12);const endLabel=last.toLocaleString();ctx.fillText(endLabel,Math.max(margin.left,width-margin.right-ctx.measureText(endLabel).width),height-12);
 status.textContent="Completed "+String(report.interval||"")+" Binance USD-M candles · "+valid.length+" bars · chart uses only the validated Futures candle section.";
}
async function loadFuturesResearch(){
 const button=$("futures-run"),status=$("futures-research-status");
 const symbol=$("futures-symbol")?.value.trim().toUpperCase()||"";
 const interval=$("futures-interval")?.value||"1h";
 const limit=Number($("futures-limit")?.value||100);
 if(!/^[A-Z0-9]{5,20}$/.test(symbol)){status.textContent="Enter a valid venue-native Futures symbol such as BTCUSDT.";return;}
 if(button){button.disabled=true;button.textContent="Loading research…";}
 status.textContent="Requesting Binance USD-M Futures public data. No account or order endpoint is used.";
 try{
  const params=new URLSearchParams({interval,limit:String(limit)});
  const report=await get("/api/v1/research/binance-futures/"+encodeURIComponent(symbol)+"?"+params.toString(),{timeoutMs:90000});
  renderFuturesResearch(report);
 }catch(error){
  status.textContent="Futures research unavailable: "+String(error.message||error);
  $("futures-research-features").innerHTML='<div class="empty">No features shown because the request failed.</div>';
  $("futures-research-sections").innerHTML="";
  renderFuturesCandles({interval,sections:{candles:{status:"unavailable",data:[],error:{message:String(error.message||error)}}}});
 }finally{
  if(button){button.disabled=false;button.textContent="Load Futures research ↗";}
 }
}
let futuresScanInProgress=false;
let futuresScanPollTimer=null;
let futuresScanAutoLoopEnabled=false;
let futuresScanAutoLoopTimer=null;
let futuresScanAutoLoopNextAt=0;
const FUTURES_SCAN_AUTO_LOOP_BUFFER_SECONDS=60;

function setFuturesScanStartVisible(visible){
 const button=$("futures-scan-start");if(button)button.hidden=!visible;
}
function setFuturesScanAutoLoopEnabled(enabled){
 futuresScanAutoLoopEnabled=Boolean(enabled);
 const stopButton=$("futures-scan-stop");if(stopButton)stopButton.hidden=!futuresScanAutoLoopEnabled;
 if(futuresScanAutoLoopEnabled)setFuturesScanStartVisible(false);
}
function clearFuturesScanAutoLoopTimer(){
 if(futuresScanAutoLoopTimer){clearTimeout(futuresScanAutoLoopTimer);futuresScanAutoLoopTimer=null;}
 futuresScanAutoLoopNextAt=0;
}
function restoreFuturesScanControls(){
 const button=$("futures-scan-start"),pairs=$("futures-scan-pairs");
 if(button){button.disabled=false;button.textContent="Start continuous USD-M scan ↗";}
 if(pairs)pairs.disabled=futuresScanAutoLoopEnabled||futuresScanInProgress;
 setFuturesScanStartVisible(!futuresScanAutoLoopEnabled&&!futuresScanInProgress);
 const stopButton=$("futures-scan-stop");if(stopButton)stopButton.hidden=!futuresScanAutoLoopEnabled;
}
function stopFuturesScanAutoLoop(message){
 clearFuturesScanAutoLoopTimer();setFuturesScanAutoLoopEnabled(false);
 if(!futuresScanInProgress)restoreFuturesScanControls();
 if(message){const status=$("futures-scan-job-status");if(status)status.textContent=message;}
}
function scheduleNextFuturesScanCycle(cooldownSeconds=0,upstreamStatus=null){
 if(!futuresScanAutoLoopEnabled)return;
 clearFuturesScanAutoLoopTimer();
 const providerWait=Math.max(0,Number(cooldownSeconds)||0);
 const totalWait=providerWait+FUTURES_SCAN_AUTO_LOOP_BUFFER_SECONDS;
 futuresScanAutoLoopNextAt=Date.now()+totalWait*1000;
 setFuturesScanStartVisible(false);
 const tick=()=>{
  if(!futuresScanAutoLoopEnabled){clearFuturesScanAutoLoopTimer();return;}
  const remaining=Math.max(0,Math.ceil((futuresScanAutoLoopNextAt-Date.now())/1000));
  if(remaining<=0){
   clearFuturesScanAutoLoopTimer();
   const status=$("futures-scan-job-status");
   if(status)status.textContent="Automatic USD-M Futures scan starting…";
   startFuturesScan({automatic:true});return;
  }
  const minutes=Math.floor(remaining/60),seconds=remaining%60;
  const wait=minutes?minutes+"m "+String(seconds).padStart(2,"0")+"s":seconds+"s";
  const status=$("futures-scan-job-status");
  if(status)status.textContent=(providerWait>0?"FUTURES COOLDOWN + 60s SAFETY WAIT":"NEXT USD-M SCAN IN 60s")+
   " · next scan in "+wait+(upstreamStatus?" · last provider restriction HTTP "+upstreamStatus:"");
  const stopButton=$("futures-scan-stop");if(stopButton)stopButton.hidden=false;
  futuresScanAutoLoopTimer=setTimeout(tick,1000);
 };
 tick();
}
async function getFuturesScanCooldown(){
 return await get("/api/v1/scanner/futures/cooldown");
}

function updateFuturesScanBudget(){
 const pairs=Number($("futures-scan-pairs")?.value||50);
 const budget=pairs===100?642:342;
 const budgetNode=$("futures-scan-budget-value"),helpNode=$("futures-scan-budget-help");
 if(budgetNode)budgetNode.textContent=String(budget);
 if(helpNode)helpNode.textContent="42 discovery + "+pairs+" × 3 intervals × 2";
}

function futuresScanTimeframeSummary(row){
 const timeframes=row.timeframes||{};
 return ["15m","1h","4h"].map(interval=>{
  const timeframe=timeframes[interval]||{};
  const quality=timeframe.quality_report?.status||"unavailable";
  const freshness=timeframe.freshness?.status||"unavailable";
  const ageMs=timeframe.freshness?.age_ms;
  const ageLabel=typeof ageMs==="number"&&Number.isFinite(ageMs)?" "+Math.max(0,Math.round(ageMs/60000))+"m":" age n/a";
  return interval.toUpperCase()+" "+quality+"/"+freshness+ageLabel;
 }).join(" · ");
}

function renderFuturesScanReport(report,scanId){
 const status=$("futures-scan-job-status"),summary=$("futures-scan-summary"),resultsNode=$("futures-scan-results");
 if(!status||!summary||!resultsNode)return;
 const scan=report.scan||{},signals=report.signals||{},coverage=signals.coverage||{},candleCoverage=scan.sections?.candles||{};
 const budget=scan.request_budget||{};
 const buys=Number(coverage.signals_buy||0),sells=Number(coverage.signals_sell||0);
 const waits=Number(coverage.signals_wait||0),unavailable=Number(coverage.unavailable||0);
 const rows=Array.isArray(signals.results)?signals.results:[];
 const byLiquidity=(a,b)=>(Number(a.liquidity_rank)||999999)-(Number(b.liquidity_rank)||999999);
 const candidates=rows.filter(row=>row.signal_status==="candidate"&&(row.signal==="BUY"||row.signal==="SELL"))
  .sort(byLiquidity).slice(0,10);
 const waitsList=rows.filter(row=>row.signal_status==="wait").sort(byLiquidity).slice(0,8);
 const unavailableList=rows.filter(row=>row.signal_status==="unavailable").sort(byLiquidity).slice(0,8);
 status.textContent="Job complete · scan "+String(report.scan_status||"unknown").toUpperCase()+" · signals "+String(report.signal_status||"unknown").toUpperCase()+" · generated "+(report.generated_at?new Date(report.generated_at).toLocaleString():"time unavailable")+" · NOT LIVE-VERIFIED";
 summary.hidden=false;
 summary.innerHTML=
  '<div><span>BUY</span><b>'+buys+'</b></div>'+
  '<div><span>SELL</span><b>'+sells+'</b></div>'+
  '<div><span>WAIT</span><b>'+waits+'</b></div>'+
  '<div><span>UNAVAILABLE</span><b>'+unavailable+'</b></div>'+
  '<div><span>CANDLE COVERAGE</span><b>'+Number(candleCoverage.completed_symbol_interval_pairs||0)+' / '+Number(candleCoverage.requested_symbol_interval_pairs||0)+'</b></div>'+
  '<div><span>REQUEST WEIGHT</span><b>'+Number(budget.weight_used||0)+' / '+Number(budget.weight_limit||0)+'</b></div>';
 const waitMarkup=waitsList.length
  ?'<div class="futures-scan-secondary-heading"><b>Representative WAIT results</b><small>Top '+waitsList.length+' by liquidity · not eligible BUY/SELL candidates</small></div>'+
   '<div class="futures-scan-wait-list">'+waitsList.map(row=>
    '<div><b>'+safe(row.symbol)+'</b><span>WAIT · '+safe((row.reasons||[]).slice(0,2).join(" · ")||"No aligned setup")+'</span>'+
    '<a class="outline futures-scan-open-chart" href="'+safe("/?futures="+encodeURIComponent(row.symbol)+"#futures-research")+'" target="_blank" rel="noopener noreferrer">Open chart ↗</a></div>'
   ).join("")+'</div>'
  :"";
 const unavailableMarkup=unavailableList.length
  ?'<div class="futures-scan-secondary-heading"><b>Unavailable evidence</b><small>First '+unavailableList.length+' unavailable symbols · inspect source/coverage on the chart page</small></div>'+
   '<div class="futures-scan-unavailable-list">'+unavailableList.map(row=>
    '<div><b>'+safe(row.symbol)+'</b><span>'+safe((row.reasons||[]).slice(0,2).join(" · ")||"Required market evidence unavailable")+'</span>'+
    '<a class="outline futures-scan-open-chart" href="'+safe("/?futures="+encodeURIComponent(row.symbol)+"#futures-research")+'" target="_blank" rel="noopener noreferrer">Open chart ↗</a></div>'
   ).join("")+'</div>'
  :"";
 if(candidates.length){
  resultsNode.innerHTML='<div class="futures-scan-results-heading"><b>Top eligible research candidates</b><small>Liquidity rank order · not a trade recommendation</small></div>'+
   '<div class="futures-scan-candidate-grid">'+candidates.map(row=>{
    const signal=row.signal==="BUY"?"buy":"sell";
    const reasons=Array.isArray(row.reasons)?row.reasons.slice(0,4):[];
    return '<article class="futures-scan-candidate '+signal+'">'+
     '<div class="futures-scan-candidate-head"><b>'+safe(row.symbol)+'</b><span class="futures-scan-signal '+signal+'">'+safe(row.signal)+'</span></div>'+
     '<div class="futures-scan-candidate-meta">Liquidity rank #'+safe(row.liquidity_rank??"—")+' · 24h quote volume '+safe(compactUsd(row.quote_volume_24h))+'</div>'+
     '<div class="futures-scan-timeframes">'+safe(futuresScanTimeframeSummary(row))+'</div>'+
     '<p>'+safe(reasons.join(" · ")||"All provisional eligibility conditions passed.")+'</p>'+
     '<a class="outline futures-scan-open-chart" href="'+safe("/?futures="+encodeURIComponent(row.symbol)+"#futures-research")+'" target="_blank" rel="noopener noreferrer">Open chart ↗</a>'+
     (scanId?'<button type="button" class="outline futures-backtest-run" data-run-futures-backtest="1" data-scan-id="'+safe(scanId)+'" data-symbol="'+safe(row.symbol)+'">Run historical backtest</button><div class="futures-backtest-result" data-backtest-result="'+safe(row.symbol)+'" aria-live="polite"></div>':"")+
    '</article>';
   }).join("")+'</div>'+waitMarkup+unavailableMarkup;
 }else{
  resultsNode.innerHTML='<div class="empty">No eligible BUY / SELL candidates in this scan. The ruleset returned WAIT for '+waits+' symbols and unavailable evidence for '+unavailable+'. No candidate is fabricated.</div>'+
   waitMarkup+unavailableMarkup;
 }
 if(candleCoverage.provider_circuit_breaker?.halted){
  status.textContent+=" · PROVIDER CIRCUIT BREAKER OPEN ("+String(candleCoverage.provider_circuit_breaker.upstream_status||"blocked")+")";
 }
}

async function runFuturesScanBacktest(button){
 const scanId=button.dataset.scanId||"",symbol=(button.dataset.symbol||"").toUpperCase();
 const output=$("futures-scan-results")?.querySelector('[data-backtest-result="'+symbol+'"]');
 if(!/^[0-9a-f-]{36}$/i.test(scanId)||!/^[A-Z0-9]{5,20}$/.test(symbol)||!output)return;
 button.disabled=true;button.textContent="Backtesting…";
 output.textContent="Running point-in-time historical research using only this completed scan's candles. No orders are created.";
 try{
  const params=new URLSearchParams({initial_equity:"10000",fee_bps_per_side:"6",slippage_bps_per_side:"5",risk_per_trade:"0.01",max_leverage:"1",folds:"3"});
  const result=await post("/api/v1/scanner/scans/"+encodeURIComponent(scanId)+"/backtest/"+encodeURIComponent(symbol)+"?"+params.toString(),{timeoutMs:90000});
  const oos=result.out_of_sample||{},ins=result.in_sample||{},funding=result.funding||{};
  const metric=(value,suffix="")=>value===null||value===undefined||!Number.isFinite(Number(value))?"n/a":Number(value).toFixed(2)+suffix;
  output.innerHTML='<div class="futures-backtest-heading"><b>Historical backtest · '+safe(result.symbol||symbol)+'</b><span>'+safe(result.strategy_validation_status||"research only")+'</span></div>'+
   '<div class="futures-backtest-metrics">'+
    '<div><span>OUT-OF-SAMPLE TRADES</span><b>'+safe(oos.trade_count??0)+'</b></div>'+
    '<div><span>NET RETURN</span><b>'+safe(metric(oos.net_return_pct,"%"))+'</b></div>'+
    '<div><span>WIN RATE</span><b>'+safe(metric(oos.win_rate_pct,"%"))+'</b></div>'+
    '<div><span>PROFIT FACTOR</span><b>'+safe(metric(oos.profit_factor_net))+'</b></div>'+
    '<div><span>MAX DRAWDOWN</span><b>'+safe(metric(oos.max_drawdown_pct,"%"))+'</b></div>'+
    '<div><span>IN-SAMPLE TRADES</span><b>'+safe(ins.trade_count??0)+'</b></div>'+
   '</div><p class="futures-backtest-warning">Research only · funding '+safe(funding.status||"not supplied")+' · liquidation not modelled · live verification false · no orders. Performance claims are not allowed.</p>';
  if(result.status!=="completed")output.textContent="Backtest status: "+String(result.status||"unknown")+" · "+JSON.stringify(result.data_quality||{});
 }catch(error){
  output.textContent="Backtest unavailable: "+String(error.message||error)+" · scan ID "+scanId;
 }finally{
  button.disabled=false;button.textContent="Run historical backtest";
 }
}

async function pollFuturesScanJob(scanId,startedAt){
 if(!futuresScanInProgress)return;
 const status=$("futures-scan-job-status"),button=$("futures-scan-start");
 if(Date.now()-startedAt>20*60*1000){
  futuresScanInProgress=false;
  stopFuturesScanAutoLoop("Polling stopped after 20 minutes. The job may still be running; reconnect using scan ID "+scanId+".");
  restoreFuturesScanControls();
  return;
 }
 try{
  const job=await get("/api/v1/scanner/scans/"+encodeURIComponent(scanId));
  const progress=job.progress||{};
  if(job.state==="completed"){
   const result=await get("/api/v1/scanner/scans/"+encodeURIComponent(scanId)+"/result");
   renderFuturesScanReport(result,scanId);
   futuresScanInProgress=false;
   if(futuresScanAutoLoopEnabled){
    if(button){button.disabled=true;button.textContent="Waiting for next scan…";}
    try{
     const cooldown=await getFuturesScanCooldown();
     scheduleNextFuturesScanCycle(cooldown.active?cooldown.retry_after_seconds:0,cooldown.upstream_status);
    }catch(error){
     stopFuturesScanAutoLoop("Automatic Futures scanning paused because the saved cooldown could not be verified: "+String(error.message||error));
    }
   }else{
    restoreFuturesScanControls();
   }
   return;
  }
  if(job.state==="failed"||job.state==="cancelled"){
   futuresScanInProgress=false;
   stopFuturesScanAutoLoop("Futures scan "+job.state+": "+(job.error?.message||job.error_message||"No result was produced.")+" · scan ID "+scanId);
   restoreFuturesScanControls();
   return;
  }
  status.textContent=String(job.state||"queued").toUpperCase()+" · "+String(progress.stage||"starting")+" · "+Number(progress.completed||0)+"/"+Number(progress.total||0)+" · scan "+scanId;
  futuresScanPollTimer=setTimeout(()=>pollFuturesScanJob(scanId,startedAt),2500);
 }catch(error){
  futuresScanInProgress=false;
  stopFuturesScanAutoLoop("Unable to read Futures scan job: "+String(error.message||error)+" · scan ID "+scanId);
  restoreFuturesScanControls();
 }
}

async function startFuturesScan({automatic=false}={}){
 const button=$("futures-scan-start"),status=$("futures-scan-job-status");
 if(!button||!status||futuresScanInProgress)return;
 if(!automatic)setFuturesScanAutoLoopEnabled(true);
 if(automatic&&!futuresScanAutoLoopEnabled)return;
 const pairs=Number($("futures-scan-pairs")?.value||50);
 const budget=pairs===100?642:342;
 const params=new URLSearchParams({
  max_pairs:String(pairs),candle_limit:"100",request_weight_budget:String(budget),benchmark_symbol:"BTCUSDT"
 });
 const requestKey=window.crypto?.randomUUID?window.crypto.randomUUID():"usdm-"+Date.now()+"-"+Math.random().toString(36).slice(2);
 button.disabled=true;button.textContent="Checking cooldown…";
 const pairSelect=$("futures-scan-pairs");if(pairSelect)pairSelect.disabled=true;
 setFuturesScanStartVisible(!futuresScanAutoLoopEnabled);
 const summary=$("futures-scan-summary");if(summary)summary.hidden=true;
 const resultsNode=$("futures-scan-results");if(resultsNode)resultsNode.innerHTML='<div class="empty">Waiting for completed scan evidence…</div>';
 if(futuresScanPollTimer){clearTimeout(futuresScanPollTimer);futuresScanPollTimer=null;}
 try{
  status.textContent="Checking the persisted USD-M Futures cooldown before queueing. No exchange request is made by this check.";
  const cooldown=await getFuturesScanCooldown();
  if(!futuresScanAutoLoopEnabled){
   restoreFuturesScanControls();
   status.textContent="Automatic Futures scanning stopped before a new job was queued.";
   return;
  }
  if(cooldown.active){
   button.disabled=false;button.textContent="Waiting for cooldown…";
   scheduleNextFuturesScanCycle(cooldown.retry_after_seconds,cooldown.upstream_status);
   return;
  }
  button.textContent="Queueing USD-M scan…";
  status.textContent="Submitting an on-demand owner-only Futures scan. The worker will collect market data only after the job is claimed.";
  const job=await post("/api/v1/scanner/futures/scan?"+params.toString(),{headers:{"Idempotency-Key":requestKey}});
  if(!job.scan_id)throw new Error("The API accepted no scan ID.");
  futuresScanInProgress=true;
  button.disabled=true;button.textContent="Scan running…";
  status.textContent="Queued · scan "+job.scan_id;
  await pollFuturesScanJob(job.scan_id,Date.now());
 }catch(error){
  if(error.status===409&&error.activeScan?.scanner_type==="binance_usdm_futures"&&error.activeScan.scan_id){
   futuresScanInProgress=true;button.disabled=true;button.textContent="Scan running…";
   status.textContent="An existing Futures scan is active; reconnecting to its progress.";
   await pollFuturesScanJob(error.activeScan.scan_id,Date.now());
   return;
  }
  if(error.status===429){
   try{
    const cooldown=await getFuturesScanCooldown();
    const wait=Math.max(cooldown.active?cooldown.retry_after_seconds:0,error.retryAfter||0);
    button.disabled=false;button.textContent="Waiting for rate limit…";
    scheduleNextFuturesScanCycle(wait,cooldown.upstream_status||null);
    return;
   }catch(cooldownError){
    stopFuturesScanAutoLoop("Automatic Futures scanning paused because rate-limit/cooldown state could not be verified: "+String(cooldownError.message||cooldownError));
    restoreFuturesScanControls();
    return;
   }
  }
  stopFuturesScanAutoLoop("Futures scan not started: "+String(error.message||error)+". This endpoint requires private owner mode, both explicit data-use gates and healthy storage.");
  restoreFuturesScanControls();
 }
}

function signalPrice(value,quote){
 const number=Number(value);
 if(value===null||value===undefined||value===""||!Number.isFinite(number))return "Unavailable";
 return new Intl.NumberFormat("en-US",{maximumFractionDigits:number<1?8:4}).format(number)+(quote?" "+quote:"");
}
function renderSignalScenario(label,scenario,quote){
 if(!scenario)return '<article class="signal-scenario unavailable"><h3>'+safe(label)+' scenario</h3><p>No eligible conditional setup. Trend, momentum, structure or source-quality requirements were not met.</p></article>';
 const range=scenario.entry_reference_range||{},targets=Array.isArray(scenario.targets)?scenario.targets:[];
 return '<article class="signal-scenario '+(label==="BUY"?"buy":"sell")+'"><div class="signal-scenario-head"><h3>'+label+' scenario</h3><span class="tag">'+safe(scenario.status||"conditional")+'</span></div>'+
  '<p class="fine-print">Conditional only · no order is placed</p><div class="signal-level-grid">'+
  '<div><span>ENTRY REFERENCE RANGE</span><b>'+signalPrice(range.low,quote)+' – '+signalPrice(range.high,quote)+'</b></div>'+
  '<div><span>TRIGGER</span><b>'+signalPrice(range.trigger,quote)+'</b></div>'+
  '<div><span>INVALIDATION</span><b>'+signalPrice(scenario.invalidation_level,quote)+'</b></div>'+
  '<div><span>TARGET 1</span><b>'+signalPrice(targets[0],quote)+'</b></div>'+
  '<div><span>TARGET 2</span><b>'+signalPrice(targets[1],quote)+'</b></div>'+
  '<div><span>EVIDENCE SCORE</span><b>'+safe(scenario.confidence?.score??"—")+'/100 · '+safe(scenario.confidence?.label||"unrated")+'</b></div></div>'+
  '<p class="signal-activation">'+safe(scenario.activation_condition||"Activation condition unavailable.")+'</p>'+
  '<p class="fine-print">Illustrative risk/reward: '+safe(scenario.risk_reward?.target_1??"—")+'R / '+safe(scenario.risk_reward?.target_2??"—")+'R. Evidence score is not a probability.</p></article>';
}
function renderMarketSignalReport(report){
 const quality=report.data_quality||{},market=report.current_market||{},quote=market.quote_currency||"";
 const signal=String(report.signal||"HOLD").toUpperCase();
 $("market-signal-status").textContent=String(report.research_status||"unknown").replaceAll("_"," ").toUpperCase()+" · generated "+(report.generated_at?new Date(report.generated_at).toLocaleString():"time unavailable");
 $("market-signal-summary").innerHTML='<div class="signal-summary-grid">'+
  '<article><span>RESEARCH STATE</span><b class="signal-pill '+signal.toLowerCase()+'">'+safe(signal)+'</b><small>'+safe(report.signal_direction||"No aligned direction")+'</small></article>'+
  '<article><span>REFERENCE PRICE</span><b>'+signalPrice(market.price,quote)+'</b><small>'+safe(market.source||"No verified trade")+' · '+(market.live_verified===true?"event-time verified":"not verified")+'</small></article>'+
  '<article><span>TIMEFRAME COVERAGE</span><b>'+safe(quality.candle_coverage||"unknown")+'</b><small>1h · 4h · 1d completed candles</small></article>'+
  '<article><span>TRADE REFERENCE</span><b>'+safe(quality.trade_reference||"unknown")+'</b><small>'+safe(market.source_timestamp?new Date(market.source_timestamp).toLocaleString():"Event time unavailable")+'</small></article></div>';
 const scenarios=report.scenarios||{};
 $("market-signal-scenarios").innerHTML=renderSignalScenario("BUY",scenarios.bullish,quote)+renderSignalScenario("SELL",scenarios.bearish,quote);
 const rows=Array.isArray(report.timeframes)?report.timeframes:[];
 $("market-signal-timeframes").innerHTML=rows.length?'<div class="table-wrap signal-table-wrap"><table><thead><tr><th>TIMEFRAME</th><th>STATUS</th><th>VENUE</th><th>DATA SOURCE</th><th>TREND</th><th>RSI 14</th><th>MACD HISTOGRAM</th><th>BREAKOUT</th><th>COMPLETED CANDLES</th><th>LAST CANDLE CLOSE</th><th>CANDLE AGE (MS)</th></tr></thead><tbody>'+
  rows.map(row=>'<tr><td>'+safe(row.timeframe)+'</td><td>'+safe(row.data_status||"unavailable")+'</td><td>'+safe(row.exchange||"—")+'</td><td>'+safe(row.source||"—")+'</td><td>'+safe(row.analysis?.trend||"unknown")+'</td><td>'+signalPrice(row.analysis?.rsi_14,"")+'</td><td>'+signalPrice(row.analysis?.macd_histogram,"")+'</td><td>'+safe(row.analysis?.breakout||"unknown")+'</td><td>'+safe(row.sample_size??0)+'</td><td>'+safe(row.source_timestamp?new Date(row.source_timestamp).toLocaleString():"Unavailable")+'</td><td>'+safe(row.candle_age_ms??"—")+'</td></tr>').join("")+
  '</tbody></table></div>':'<div class="empty">No timeframe evidence returned.</div>';
 const reasons=Array.isArray(quality.reasons)?quality.reasons:[];
 $("market-signal-quality").textContent="Data quality: "+String(quality.candle_coverage||"unknown")+" · "+String(quality.trade_reference||"unknown")+". "+(reasons.length?reasons.join(" "):"All required source checks passed.")+" Source: "+String(quality.source||"not specified")+".";
}
async function loadMarketSignal(){
 const input=$("market-signal-symbol"),button=$("market-signal-run"),status=$("market-signal-status");
 const symbol=String(input?.value||"").trim().toUpperCase();
 if(!/^[A-Z0-9]{5,30}$/.test(symbol)){status.textContent="Enter a valid Binance Spot pair, for example BTCUSDT.";return;}
 button.disabled=true;button.textContent="Researching 1h · 4h · 1d…";
 status.textContent="Checking completed candles and a fresh event-time trade from the same Binance Spot market.";
 $("market-signal-summary").innerHTML='<div class="empty">Loading three-timeframe market research…</div>';
 $("market-signal-scenarios").innerHTML="";
 $("market-signal-timeframes").textContent="Loading timeframe evidence…";
 $("market-signal-quality").textContent="";
 try{
  const report=await get("/api/v1/analysis/signal/"+encodeURIComponent(symbol),{timeoutMs:90000});
  if(report.report_type!=="three_timeframe_conditional_market_signal"||report.symbol!==symbol)throw new Error("The API returned an unsupported report or a different symbol.");
  renderMarketSignalReport(report);
 }catch(error){
  const message=error?.status===429?"Shared signal research limit reached. Wait for Retry-After before requesting again.":"Market research unavailable: "+String(error?.message||error);
  status.textContent=message;
  $("market-signal-summary").innerHTML='<div class="empty">'+safe(message)+'</div>';
  $("market-signal-scenarios").innerHTML="";
  $("market-signal-timeframes").textContent="Unavailable.";
  $("market-signal-quality").textContent="No signal is inferred from missing or restricted data.";
 }finally{button.disabled=false;button.textContent="Run market research ↗";}
}
if($("market-signal-run"))$("market-signal-run").addEventListener("click",loadMarketSignal);
if($("market-signal-symbol"))$("market-signal-symbol").addEventListener("keydown",event=>{if(event.key==="Enter")loadMarketSignal();});

function openResource(id){
 if(id==="api-docs"){window.open("/docs","_blank","noopener");closeResourceMenu();return;}
 if(!RESOURCE_ITEMS.some(item=>item.id===id))return;
 closeResourceMenu();
 document.body.dataset.view=id;
 document.querySelectorAll(".mobile-bottom-nav button").forEach(button=>button.classList.toggle("bottom-nav-active",button.dataset.openView===id));
 const results=$("global-search-results");if(results)results.hidden=true;
 window.scrollTo({top:0,behavior:"smooth"});
 if(id==="hourly-research")loadHourlyResearch();
 if(id==="private-memory")loadPrivateMemoryWorkspace();
 if(id==="futures-research"){$("futures-research-status").textContent="Ready. Press Load Futures research to request a fresh snapshot; no data is fetched automatically.";}
 if(id==="futures-market-scanner"){$("futures-scan-job-status").textContent="On-demand only. Requires private owner mode and explicit data-use clearance; no scan is started automatically.";updateFuturesScanBudget();}
 if(id==="market-signals")$("market-signal-status").textContent="Ready. Enter a Binance Spot pair and request a source-verified three-timeframe report.";
 if(id==="market-scanner"){refreshScannerCooldown();loadLatestScannerJob();}
 if(id==="markets")loadGlobalCoins();
 if(id==="top-coins")loadTopCoins();
 if(id==="overview"){loadHealth();loadPrices();}
 if(id==="exchange-comparison")loadExchangeSnapshots();
 if(id==="chart"&&!chartLoading)loadChart();
}
if($("futures-run"))$("futures-run").addEventListener("click",loadFuturesResearch);
if($("futures-scan-start"))$("futures-scan-start").addEventListener("click",startFuturesScan);
if($("futures-scan-stop"))$("futures-scan-stop").addEventListener("click",()=>stopFuturesScanAutoLoop(futuresScanInProgress?"Automatic repeat stopped. The current Futures scan will finish; no next scan will be queued.":"Automatic Futures scanning stopped."));
if($("futures-scan-results"))$("futures-scan-results").addEventListener("click",event=>{
 const button=event.target.closest("[data-run-futures-backtest]");
 if(!button)return;
 runFuturesScanBacktest(button);
});
if($("futures-scan-pairs"))$("futures-scan-pairs").addEventListener("change",updateFuturesScanBudget);
function updateFuturesDetailLink(){const symbol=$("futures-symbol")?.value.trim().toUpperCase()||"BTCUSDT";if($("futures-detail-open")&&/^[A-Z0-9]{5,20}$/.test(symbol))$("futures-detail-open").href="/?futures="+encodeURIComponent(symbol)+"#futures-research";}
if($("futures-symbol"))$("futures-symbol").addEventListener("input",updateFuturesDetailLink);
updateFuturesDetailLink();
const futuresDetailSymbol=new URLSearchParams(location.search).get("futures");
if(futuresDetailSymbol&&/^[A-Z0-9]{5,20}$/i.test(futuresDetailSymbol)){ $("futures-symbol").value=futuresDetailSymbol.toUpperCase(); updateFuturesDetailLink(); setTimeout(()=>{ openResource("futures-research"); $("futures-research")?.scrollIntoView({behavior:"instant",block:"start"}); loadFuturesResearch(); },0); }
if($("futures-symbol"))$("futures-symbol").addEventListener("keydown",event=>{if(event.key==="Enter")loadFuturesResearch();});
function goHome(){
 closeResourceMenu();
 delete document.body.dataset.view;
 document.querySelectorAll(".mobile-bottom-nav button").forEach(button=>button.classList.toggle("bottom-nav-active",button.hasAttribute("data-home")));
 const results=$("global-search-results");if(results)results.hidden=true;
 window.scrollTo({top:0,behavior:"smooth"});
}
document.addEventListener("click",event=>{const button=event.target.closest("[data-open-view]");if(button)openResource(button.dataset.openView);});
document.querySelectorAll("[data-home]").forEach(button=>button.addEventListener("click",event=>{event.preventDefault();goHome();}));
const globalSearch=$("global-search"),globalResults=$("global-search-results"),globalClear=$("global-search-clear");
function searchResultsMarkup(term,assets=[]){
 const q=term.toLowerCase();
 const resources=RESOURCE_ITEMS.filter(item=>(item.title+" "+item.description+" "+item.keywords).toLowerCase().includes(q)).slice(0,5);
 const rows=[];
 resources.forEach(item=>rows.push('<button class="search-result" type="button" role="option" data-search-resource="'+item.id+'"><span class="search-result-icon">'+item.icon+'</span><span><b>'+safe(item.title)+'</b><small>'+safe(item.description)+'</small></span></button>'));
 assets.forEach(coin=>rows.push('<button class="search-result" type="button" role="option" data-search-coin-id="'+safe(coin.id)+'" data-search-rank="'+safe(coin.market_cap_rank??coin.provider_rank??"")+'"><span class="search-result-icon">'+safe(String(coin.symbol||"?").slice(0,3).toUpperCase())+'</span><span><b>'+safe(coin.name)+' · '+safe(coin.symbol)+'</b><small>Global catalogue · provider rank '+safe(coin.market_cap_rank??coin.provider_rank??"unranked")+'</small></span></button>'));
 if(!rows.length)rows.push('<div class="search-empty">No matching workspace or coin. Press Enter to search the global asset catalogue.</div>');
 return rows.join("");
}
let globalSearchTimer=null;
let globalSearchRequest=0;
async function loadGlobalSearchSuggestions(term,requestId){
 if(term.length<2)return;
 try{
  const params=new URLSearchParams({search:term,page:"1",limit:"20"});
  const data=await get("/api/v1/coins?"+params.toString());
  if(requestId!==globalSearchRequest||globalSearch.value.trim()!==term)return;
  globalResults.innerHTML=searchResultsMarkup(term,Array.isArray(data.coins)?data.coins.slice(0,6):[]);
 }catch(error){
  if(requestId!==globalSearchRequest)return;
  globalResults.innerHTML=searchResultsMarkup(term,[])+ '<div class="search-empty">Coin search: '+safe(error.message)+'</div>';
 }
}
if(globalSearch){
 globalSearch.addEventListener("input",()=>{
  const term=globalSearch.value.trim();globalClear.style.display=term?"block":"none";
  if(globalSearchTimer)clearTimeout(globalSearchTimer);
  const requestId=++globalSearchRequest;
  if(!term){globalResults.hidden=true;globalResults.innerHTML="";return;}
  globalResults.innerHTML=searchResultsMarkup(term);globalResults.hidden=false;
  globalSearchTimer=setTimeout(()=>loadGlobalSearchSuggestions(term,requestId),350);
 });
 globalSearch.addEventListener("focus",()=>{if(globalSearch.value.trim())globalResults.hidden=false;});
 globalSearch.addEventListener("keydown",event=>{
  if(event.key==="Escape"){globalResults.hidden=true;globalSearch.blur();}
  if(event.key==="Enter"){
   const term=globalSearch.value.trim();
   if(term){openResource("markets");$("coin-search").value=term;searchCoins();globalResults.hidden=true;}
  }
 });
 globalResults.addEventListener("click",event=>{
  const resource=event.target.closest("[data-search-resource]"),coin=event.target.closest("[data-search-coin-id]");
  if(resource){openResource(resource.dataset.searchResource);return;}
  if(coin){openAssetResearchInNewTab(coin.dataset.searchCoinId,Number(coin.dataset.searchRank)||0);globalResults.hidden=true;}
 });
 globalClear.addEventListener("click",()=>{globalSearch.value="";globalSearch.focus();globalResults.hidden=true;globalClear.style.display="none";});
 document.addEventListener("click",event=>{if(!event.target.closest(".global-search-wrap"))globalResults.hidden=true;});
}

const assetMatch=window.location.pathname.match(/^\/asset\/(\d{1,20})$/);
if(assetMatch){document.body.dataset.view="coin-research";const initialRank=Number(new URLSearchParams(window.location.search).get("rank")||0);loadCoinResearch(assetMatch[1],initialRank);}
window.addEventListener("popstate",()=>{const match=window.location.pathname.match(/^\/asset\/(\d{1,20})$/);if(match){document.body.dataset.view="coin-research";loadCoinResearch(match[1],Number(new URLSearchParams(window.location.search).get("rank")||0));}else goHome();});
if($("research-refresh"))$("research-refresh").addEventListener("click",()=>loadHourlyResearch(true));
/* Market data is loaded only after the user opens its research workspace. */

let chartLoading=false;
let chartReloadRequested=false;
let chartRequestId=0;
async function loadChart(){
 if(chartLoading){chartReloadRequested=true;chartRequestId++;return;}
 chartLoading=true;
 const requestId=++chartRequestId;
 const interval=$("chart-interval").value;
 const symbol=$("chart-symbol").value.trim().toUpperCase();
 const canvas=$("price-chart");
 const empty=$("chart-empty");
 let product="BTC-USD";
 $("chart-title").textContent=symbol+" · "+interval+" · COINBASE";
 $("chart-meta").textContent="Requesting 80 Coinbase candles…";
 empty.textContent="Loading Coinbase candlestick data…";
 empty.classList.remove("hidden");
 try{
  if(!/^[A-Z0-9]{5,20}$/.test(symbol))throw new Error("Enter a valid pair such as BTCUSDT.");
  const quote=symbol.endsWith("USDT")?"USDT":symbol.endsWith("USD")?"USD":null;
  if(!quote)throw new Error("Coinbase chart requires a USD- or USDT-quoted pair such as BTCUSDT.");
  let base=symbol.slice(0,-quote.length);
  if(base==="XBT")base="BTC";
  product=base+"-USD";
  const granularity={"1m":"ONE_MINUTE","5m":"FIVE_MINUTE","15m":"FIFTEEN_MINUTE","1h":"ONE_HOUR","4h":"FOUR_HOUR","1d":"ONE_DAY"}[interval];
  const seconds={"1m":60,"5m":300,"15m":900,"1h":3600,"4h":14400,"1d":86400}[interval];
  if(!granularity||!seconds)throw new Error("This timeframe is not supported by Coinbase.");
  const endSec=Math.floor(Date.now()/1000);
  const startSec=endSec-seconds*80;
  const params=new URLSearchParams({granularity,start:String(startSec),end:String(endSec)});
  const d=await get("/api/v1/candles/coinbase/"+encodeURIComponent(product)+"?"+params.toString());
  if(requestId!==chartRequestId)return;
  if(!Array.isArray(d.candles)||d.candles.length<2)throw new Error("Coinbase returned fewer than two candles.");
  const candles=d.candles;
  const values=candles.map(c=>({o:Number(c.open),h:Number(c.high),l:Number(c.low),c:Number(c.close)}));
  if(values.some(v=>![v.o,v.h,v.l,v.c].every(Number.isFinite)))throw new Error("Coinbase returned invalid candle values.");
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
  const pricePlotH=plotH*.72;const volumeTop=pad.top+pricePlotH+12;const volumePlotH=Math.max(0,plotH-pricePlotH-12);
  const y=v=>pad.top+(max-v)/range*pricePlotH;
  ctx.font="11px monospace";ctx.textAlign="left";ctx.lineWidth=1;
  for(let i=0;i<=4;i++){
   const value=max-range*i/4,yy=pad.top+pricePlotH*i/4;
   ctx.strokeStyle="rgba(128,145,170,.22)";ctx.beginPath();ctx.moveTo(pad.left,yy);ctx.lineTo(width-pad.right,yy);ctx.stroke();
   ctx.fillStyle="#93a4bb";ctx.fillText(value.toLocaleString("en-US",{maximumFractionDigits:2}),width-pad.right+7,yy+4);
  }
  const step=plotW/candles.length;const body=Math.max(2,Math.min(13,step*.62));
  const maxVolume=Math.max(0,...candles.map(c=>Number(c.volume)||0));
  ctx.strokeStyle="rgba(128,145,170,.22)";ctx.beginPath();ctx.moveTo(pad.left,volumeTop-6);ctx.lineTo(width-pad.right,volumeTop-6);ctx.stroke();
  ctx.fillStyle="#93a4bb";ctx.font="9px monospace";ctx.fillText("VOLUME",pad.left,volumeTop+10);
  candles.forEach((c,i)=>{
   const volume=Number(c.volume)||0;const barHeight=maxVolume>0?volume/maxVolume*Math.max(0,volumePlotH-14):0;
   const x=pad.left+step*(i+.5);ctx.fillStyle=Number(c.close)>=Number(c.open)?"#16a34a":"#dc2626";ctx.globalAlpha=.48;
   ctx.fillRect(x-body/2,volumeTop+volumePlotH-barHeight,body,barHeight);ctx.globalAlpha=1;
  });
  values.forEach((v,i)=>{
   const x=pad.left+step*(i+.5);const rising=v.c>=v.o;const color=rising?"#16a34a":"#dc2626";
   ctx.strokeStyle=color;ctx.fillStyle=color;ctx.lineWidth=1.4;
   ctx.beginPath();ctx.moveTo(x,y(v.h));ctx.lineTo(x,y(v.l));ctx.stroke();
   const top=Math.min(y(v.o),y(v.c));const bodyHeight=Math.max(1.5,Math.abs(y(v.o)-y(v.c)));
   ctx.fillRect(x-body/2,top,body,bodyHeight);
  });
  const last=values[values.length-1];const lastY=y(last.c);
  ctx.strokeStyle="#3861fb";ctx.setLineDash([4,4]);ctx.beginPath();ctx.moveTo(pad.left,lastY);ctx.lineTo(width-pad.right,lastY);ctx.stroke();ctx.setLineDash([]);
  ctx.fillStyle="#3861fb";ctx.fillText(last.c.toLocaleString("en-US",{maximumFractionDigits:2}),width-pad.right+7,lastY-7);
  const firstTime=new Date(candles[0].open_time);const lastTime=new Date(candles[candles.length-1].open_time);
  const lastCandle=candles[candles.length-1];
  const received=d.received_at?new Date(d.received_at):null;
  const receivedLabel=received&&!Number.isNaN(received.getTime())?received.toLocaleString():"unavailable";
  $("chart-title").textContent=product+" · "+interval+" · COINBASE";
  const candleState=lastCandle.is_closed===false?"last candle forming":"last candle closed";
  $("chart-meta").textContent=candles.length+" candles · "+firstTime.toLocaleString()+" — "+lastTime.toLocaleString()+" · last bucket "+lastCandle.open_time+" to "+lastCandle.close_time+" · "+candleState+" · service received "+receivedLabel+" · candle bucket, not latest trade";
  empty.classList.add("hidden");
 }catch(e){
  if(requestId!==chartRequestId)return;
  $("chart-title").textContent=product+" · "+interval+" · COINBASE";
  $("chart-meta").textContent="Coinbase candle feed unavailable";
  empty.textContent="Chart unavailable: "+safe(e.message);
  empty.classList.remove("hidden");
 }finally{
  chartLoading=false;
  if(chartReloadRequested){chartReloadRequested=false;loadChart();}
 }
}
const coinMatch=window.location.pathname.match(/^\/coin\/([A-Z0-9]{5,20})$/i);if(coinMatch){document.body.dataset.view="chart";$("chart-symbol").value=coinMatch[1].toUpperCase();}function updateCoinPageLink(){const symbol=$("chart-symbol").value.trim().toUpperCase();$("coin-page-link").href="/coin/"+encodeURIComponent(symbol);}updateCoinPageLink();$("chart-symbol").addEventListener("input",updateCoinPageLink);$("chart-interval").addEventListener("change",loadChart);$("symbol-apply").addEventListener("click",()=>{loadChart();loadAnalysis();});$("chart-symbol").addEventListener("keydown",event=>{if(event.key==="Enter"){loadChart();loadAnalysis();}});window.addEventListener("resize",()=>{if(document.body.dataset.view==="chart"&&$("chart-interval"))loadChart();});if(coinMatch&&document.body.dataset.view==="chart")loadChart();if(coinMatch&&document.body.dataset.view==="analysis")loadAnalysis();
if(!document.body.dataset.view){loadHealth();loadPrices();loadTopCoins();}



let scannerActiveJobId=null;
let scannerPollTimer=null;
let scannerRequestBusy=false;

async function scannerRequest(path,options={}){
 const response=await fetch(API+path,{
  ...options,
  cache:"no-store",
  headers:{Accept:"application/json",...(options.headers||{})}
 });
 let body={};
 try{body=await response.json();}catch{}
 if(!response.ok){
  const detail=body.detail;
  const message=detail?.message||detail?.error||(typeof detail==="string"?detail:"Scanner request failed (HTTP "+response.status+").");
  const error=new Error(message);
  error.status=response.status;
  error.detail=detail;
  error.retryAfterSeconds=Number(detail?.retry_after_seconds||body.retry_after_seconds||response.headers.get("Retry-After")||0);
  throw error;
 }
 return body;
}
function scannerMessage(message){const node=$("scanner-job-message");if(node)node.textContent=message;}
let scannerCooldownTimer=null;
let scannerCooldownUntil=0;
let scannerAutoLoopEnabled=false;
let scannerAutoLoopTimer=null;
let scannerAutoLoopNextAt=0;
const SCANNER_AUTO_LOOP_BUFFER_SECONDS=60;
function setScannerAutoLoopEnabled(enabled){
 scannerAutoLoopEnabled=Boolean(enabled);
 const stopButton=$("scanner-stop");if(stopButton)stopButton.hidden=!scannerAutoLoopEnabled;
 if(scannerAutoLoopEnabled)setScannerStartVisible(false);
}
function clearScannerAutoLoopTimer(){if(scannerAutoLoopTimer){clearTimeout(scannerAutoLoopTimer);scannerAutoLoopTimer=null;}scannerAutoLoopNextAt=0;}
function stopScannerAutoLoop(message){
 clearScannerAutoLoopTimer();setScannerAutoLoopEnabled(false);
 if(!scannerActiveJobId)setScannerStartVisible(true);
 if(message)scannerMessage(message);
}
function scheduleNextScannerCycle(cooldownSeconds=0,upstreamStatus=null){
 if(!scannerAutoLoopEnabled)return;
 clearScannerAutoLoopTimer();
 const providerWait=Math.max(0,Number(cooldownSeconds)||0);
 const totalWait=providerWait+SCANNER_AUTO_LOOP_BUFFER_SECONDS;
 scannerAutoLoopNextAt=Date.now()+totalWait*1000;setScannerStartVisible(false);
 const tick=()=>{
  if(!scannerAutoLoopEnabled){clearScannerAutoLoopTimer();return;}
  const remaining=Math.max(0,Math.ceil((scannerAutoLoopNextAt-Date.now())/1000));
  if(remaining<=0){
   clearScannerAutoLoopTimer();scannerSetStatus("AUTO SCAN STARTING");
   scannerMessage("The provider cooldown plus the extra 60-second safety buffer has elapsed. Starting the next scan.");
   startWholeMarketScan({automatic:true});return;
  }
  const minutes=Math.floor(remaining/60),secs=remaining%60;
  const wait=minutes?minutes+"m "+String(secs).padStart(2,"0")+"s":secs+"s";
  scannerSetStatus(providerWait>0?"COOLDOWN + SAFETY WAIT":"NEXT SCAN IN 1 MINUTE");
  scannerMessage("Automatic scanning is enabled. Next scan in "+wait+
   (providerWait>0?" (Binance cooldown "+providerWait+"s + 60s safety buffer).":" (60s interval).")+
   (upstreamStatus?" Last provider restriction: HTTP "+upstreamStatus+".":""));
  scannerAutoLoopTimer=setTimeout(tick,1000);
 };
 tick();
}
function setScannerStartVisible(visible){const button=$("scanner-run");if(button)button.hidden=!visible;}
function stopScannerCooldownTimer(){if(scannerCooldownTimer){clearTimeout(scannerCooldownTimer);scannerCooldownTimer=null;}scannerCooldownUntil=0;}
function beginScannerCooldown(seconds,upstreamStatus){
 const duration=Math.max(0,Number(seconds)||0);stopScannerCooldownTimer();
 if(duration<=0){setScannerStartVisible(true);return;}
 scannerCooldownUntil=Date.now()+duration*1000;setScannerStartVisible(false);scannerSetStatus("BINANCE COOLING DOWN");
 const tick=()=>{
  const remaining=Math.max(0,Math.ceil((scannerCooldownUntil-Date.now())/1000));
  if(remaining<=0){stopScannerCooldownTimer();setScannerStartVisible(true);scannerSetStatus("READY TO SCAN");scannerMessage("Binance cooldown has expired. You can start one new scan.");return;}
  const minutes=Math.floor(remaining/60),secs=remaining%60;
  const wait=minutes?minutes+"m "+String(secs).padStart(2,"0")+"s":secs+"s";
  scannerMessage("Start button hidden to prevent repeat requests. Binance Spot cooldown"+(upstreamStatus?" (HTTP "+upstreamStatus+")":"")+" · available again in "+wait+".");
  scannerCooldownTimer=setTimeout(tick,1000);
 };
 tick();
}
async function refreshScannerCooldown(){
 try{
  const state=await get("/api/v1/scanner/cooldown");
  if(state.active&&!scannerAutoLoopEnabled)beginScannerCooldown(state.retry_after_seconds,state.upstream_status);
  else if(!state.active&&!scannerAutoLoopEnabled){stopScannerCooldownTimer();setScannerStartVisible(true);}
  return state;
 }catch(error){if(error.status===404||error.status===401||error.status===403)setScannerStartVisible(true);return null;}
}

function scannerSetStatus(value){const node=$("scanner-job-status");if(node)node.textContent=value;}
function scannerNumber(value){return value!==null&&value!==undefined&&Number.isFinite(Number(value))?Number(value).toLocaleString("en-US"):"—";}
function renderScannerReport(report){
 const coverage=report.pair_scan_coverage||{};
 $("scanner-eligible").textContent=scannerNumber(coverage.eligible_pairs_discovered);
 $("scanner-attempted").textContent=scannerNumber(coverage.pairs_attempted);
 $("scanner-complete").textContent=scannerNumber(coverage.pairs_with_complete_candles);
 $("scanner-percent").textContent=coverage.coverage_pct==null?"—":Number(coverage.coverage_pct).toFixed(1)+"%";
 const rows=Array.isArray(report.deep_analysis?.results)?report.deep_analysis.results:[];
 const html=rows.slice(0,100).map(row=>{
  const tech=row.technical_analysis||{};
  const tf=tech.timeframes||{};
  const rs=tech.relative_strength_vs_btc?.timeframes||{};
  const rsValues=["1h","4h","1d"].map(key=>rs[key]?.relative_performance_pct).filter(value=>value!==null&&value!==undefined&&Number.isFinite(Number(value)));
  const rsLabel=rsValues.length?(rsValues.reduce((a,b)=>a+Number(b),0)/rsValues.length).toFixed(2)+"%":"—";
  const bias=String(tech.directional_research_bias||"unavailable").toUpperCase();
  const score=row.ranking_score!==null&&row.ranking_score!==undefined&&Number.isFinite(Number(row.ranking_score))?Number(row.ranking_score).toFixed(1):"—";
  const trend=key=>safe(tf[key]?.analysis?.trend||tf[key]?.analysis?.market_structure||tf[key]?.status||"—");
  const symbol=String(row.symbol||"");
  return '<tr><td><b>'+safe(symbol||"—")+'</b></td><td>'+safe(bias)+'</td><td>'+score+'</td><td>'+safe(rsLabel)+'</td><td>'+trend("15m")+'</td><td>'+trend("1h")+'</td><td>'+trend("4h")+'</td><td>'+trend("1d")+'</td><td>'+safe(tech.status||"unavailable")+'</td><td><button class="scanner-backtest-button" type="button" data-scanner-backtest="'+safe(symbol)+'">Backtest</button></td></tr>';
 }).join("");
 $("scanner-results").innerHTML=html||'<tr><td colspan="10" class="empty">No ranked results. Check the data-quality and provider coverage report below.</td></tr>';
 const circuit=coverage.provider_circuit_breaker||{};
 const status=coverage.status||"partial";
 const limitations=Array.isArray(report.deep_analysis?.limitations)?report.deep_analysis.limitations.join(" "):"";
 $("scanner-provenance").textContent=
  "Candle coverage: "+status+". "+scannerNumber(coverage.pairs_without_complete_candles)+" attempted pairs lack complete 15m/1h/4h/1d candle sets. "+
  (circuit.halted?"Provider circuit breaker opened after HTTP "+(circuit.upstream_status||"restriction")+". "+(circuit.reason||""):"No provider circuit-breaker event recorded.")+
  " Results are research rankings, not trade instructions. "+limitations;
 scannerSetStatus(status==="complete"?"CANDLE COVERAGE COMPLETE":"PARTIAL CANDLE COVERAGE");
 scannerMessage("Scan report loaded. "+scannerNumber(rows.length)+" candidate records returned; final BUY/SELL eligibility is a separate verification stage.");
}
async function pollScannerJob(scanId){
 if(!scanId)return;
 try{
  const job=await get("/api/v1/scanner/scans/"+encodeURIComponent(scanId));
  const progress=job.progress||{};
  scannerSetStatus(String(job.state||"unknown").toUpperCase());
  scannerMessage("Scan "+scanId+" · "+safe(progress.stage||"working")+" · "+scannerNumber(progress.completed)+" / "+scannerNumber(progress.total)+" progress units. This page checks only while the job is active.");
  if(["completed","failed","cancelled"].includes(job.state)){
   scannerActiveJobId=null;
   if(scannerPollTimer){clearTimeout(scannerPollTimer);scannerPollTimer=null;}
   if(job.state==="completed"){
    const report=await get("/api/v1/scanner/scans/"+encodeURIComponent(scanId)+"/result",{timeoutMs:90000});
    renderScannerReport(report);
   }else{
    scannerSetStatus(String(job.state).toUpperCase());
    scannerMessage(job.error||"The scanner job did not complete. No successful full-market scan is claimed.");
   }
   const cooldown=await refreshScannerCooldown();
   if(scannerAutoLoopEnabled){
    if(cooldown)scheduleNextScannerCycle(cooldown.active?cooldown.retry_after_seconds:0,cooldown.upstream_status);
    else stopScannerAutoLoop("Automatic scanning paused because saved provider cooldown could not be verified. Restart it after access is restored.");
   }
   return;
  }
  scannerPollTimer=setTimeout(()=>pollScannerJob(scanId),3000);
 }catch(error){
  scannerSetStatus("STATUS UNAVAILABLE");
  scannerMessage("Could not read scanner progress: "+error.message);
  if(error.status===401||error.status===403||error.status===404){
   scannerActiveJobId=null;
   if(scannerPollTimer){clearTimeout(scannerPollTimer);scannerPollTimer=null;}
   return;
  }
  scannerPollTimer=setTimeout(()=>pollScannerJob(scanId),7000);
 }
}
async function loadLatestScannerJob(){
 if(scannerRequestBusy||scannerActiveJobId)return;
 try{
  const job=await get("/api/v1/scanner/latest");
  if(job.scan_id){
   scannerActiveJobId=job.scan_id;
   if(job.state==="completed"){
    const report=await get("/api/v1/scanner/scans/"+encodeURIComponent(job.scan_id)+"/result",{timeoutMs:90000});
    renderScannerReport(report);
    scannerActiveJobId=null;
    const cooldown=await refreshScannerCooldown();
    if(scannerAutoLoopEnabled){if(cooldown)scheduleNextScannerCycle(cooldown.active?cooldown.retry_after_seconds:0,cooldown.upstream_status);else stopScannerAutoLoop("Automatic scanning paused because provider cooldown could not be verified.");}
   }else if(["queued","running"].includes(job.state)){
    pollScannerJob(job.scan_id);
   }else{
    const previousError=String(job.error||"");
    if(job.state==="failed"&&previousError.includes("Binance requests paused by the shared rate-limit cooldown")){
     scannerSetStatus("BINANCE COOLDOWN");
     scannerMessage("The previous scan stopped before market analysis because Binance temporarily restricted the service IP. No valid scan coverage was produced. Wait for the exchange cooldown to expire before starting a new scan.");
    }else{
     scannerSetStatus(String(job.state||"unknown").toUpperCase());
     scannerMessage(job.error||"Latest scanner job is not active.");
    }
    scannerActiveJobId=null;
    const cooldown=await refreshScannerCooldown();
    if(scannerAutoLoopEnabled){if(cooldown)scheduleNextScannerCycle(cooldown.active?cooldown.retry_after_seconds:0,cooldown.upstream_status);else stopScannerAutoLoop("Automatic scanning paused because provider cooldown could not be verified.");}
   }
  }else{
   scannerSetStatus("NO SCAN YET");
   scannerMessage("No saved scanner job is available. Start a scan only after owner access and provider permission are enabled.");
   if(scannerAutoLoopEnabled){const cooldown=await refreshScannerCooldown();if(cooldown)scheduleNextScannerCycle(cooldown.active?cooldown.retry_after_seconds:0,cooldown.upstream_status);else stopScannerAutoLoop("Automatic scanning paused because provider cooldown could not be verified.");}
  }
 }catch(error){
  scannerSetStatus(error.status===404?"PRIVATE MODE REQUIRED":"SCANNER UNAVAILABLE");
  scannerMessage(error.message+" Scanner endpoints remain private and provider-permission gated.");
 }
}
async function startWholeMarketScan(options={}){
 if(scannerRequestBusy||scannerActiveJobId)return;
 const button=$("scanner-run");
 const minVolume=Number($("scanner-min-volume")?.value||1_000_000);
 if(!Number.isFinite(minVolume)||minVolume<=0){scannerMessage("Enter a positive quote-volume threshold.");return;}
 if(!options.automatic)setScannerAutoLoopEnabled(true);
 scannerRequestBusy=true;
 if(button){button.disabled=true;button.textContent="Starting scan…";button.hidden=true;}
 scannerSetStatus("REQUESTING SCAN");
 scannerMessage("Submitting a private scan request. No provider call is made until the API accepts the job.");
 try{
  const query=new URLSearchParams({
   quote_asset:"USDT",
   min_quote_volume:String(minVolume),
   max_deep_candidates:"1000",
   universe_limit:"10000"
  });
  const job=await scannerRequest("/api/v1/scanner/scan?"+query.toString(),{
   method:"POST",
   headers:{"Idempotency-Key":"web-scan-"+Date.now()}
  });
  scannerActiveJobId=job.scan_id;
  scannerSetStatus(String(job.state||"queued").toUpperCase());
  scannerMessage("One scan has been accepted. The Start button stays hidden until this job finishes.");
  pollScannerJob(job.scan_id);
 }catch(error){
  if(error.status===409&&error.detail?.active_scan?.scan_id){
   scannerActiveJobId=error.detail.active_scan.scan_id;
   scannerMessage("An existing scan is already active. Showing its progress.");
   pollScannerJob(scannerActiveJobId);
  }else if(error.status===429){
   const retryAfter=Math.max(1,Number(error.retryAfterSeconds||0));
   if(scannerAutoLoopEnabled){
    scheduleNextScannerCycle(retryAfter,error.detail?.upstream_status||null);
    scannerMessage("No scan was queued. Automatic mode will retry only after the provider cooldown plus 60 extra seconds.");
   }else if(error.detail?.status==="provider_cooldown_active"){
    beginScannerCooldown(retryAfter,error.detail.upstream_status||418);
    scannerMessage("No scan was queued. The Start button will return after the cooldown.");
   }else{
    beginScannerCooldown(retryAfter,null);
    scannerSetStatus("RATE LIMITED");
    scannerMessage("The scan start limit was reached. The Start button will return after the cooldown. No scan coverage is claimed.");
   }
  }else{
   scannerSetStatus(error.status===404?"PRIVATE MODE REQUIRED":error.status===503?"PROVIDER ACCESS DISABLED":"REQUEST FAILED");
   scannerMessage(error.message+" No scan coverage is claimed.");
   if(scannerAutoLoopEnabled){
    if([401,403,404,503].includes(error.status))stopScannerAutoLoop("Automatic scanning paused because access or provider availability is not ready. Fix the issue before starting again.");
    else scheduleNextScannerCycle(0,null);
   }
  }
 }finally{
  scannerRequestBusy=false;
  if(button){button.disabled=false;button.textContent="Start whole-market scan ↗";}
  if(scannerActiveJobId||scannerAutoLoopEnabled){setScannerStartVisible(false);}
  else if(!scannerCooldownTimer){setScannerStartVisible(true);}
 }
}
if($("scanner-run"))$("scanner-run").addEventListener("click",startWholeMarketScan);
if($("scanner-stop"))$("scanner-stop").addEventListener("click",()=>{stopScannerAutoLoop("Automatic scanning stopped. The current scan, if any, will finish, but no further scan will start.");refreshScannerCooldown();});
if(scannerAutoLoopEnabled){setScannerAutoLoopEnabled(true);}


let scannerBacktestBusy=false;
async function runScannerBacktest(symbol){
 if(scannerBacktestBusy)return;
 scannerBacktestBusy=true;
 const panel=$("scanner-backtest-result");
 if(panel)panel.textContent="Running the 500-candle long-only Spot walk-forward baseline for "+symbol+"…";
 try{
  const report=await get("/api/v1/scanner/backtest/"+encodeURIComponent(symbol)+"?interval=1h&limit=500",{timeoutMs:90000});
  const oos=report.out_of_sample||{};
  const pct=value=>value===null||value===undefined?"n/a":Number(value).toFixed(2)+"%";
  const number=value=>value===null||value===undefined?"n/a":Number(value).toFixed(2);
  const folds=Array.isArray(report.walk_forward_folds)?report.walk_forward_folds.length:0;
  if(panel)panel.textContent=
   symbol+" · OUT-OF-SAMPLE "+number(oos.trade_count)+" trades · net return "+pct(oos.net_return_pct)+
   " · win rate "+pct(oos.win_rate_pct)+" · profit factor "+number(oos.profit_factor)+
   " · average trade "+pct(oos.average_return_pct)+" · max drawdown "+pct(oos.max_drawdown_pct)+
   " · fees "+number(oos.fees_paid)+" · estimated slippage "+number(oos.slippage_estimated)+
   " · "+folds+" walk-forward folds. "+(report.limitations||[]).join(" ");
 }catch(error){
  if(panel)panel.textContent="Backtest unavailable for "+symbol+": "+error.message+" No profitability claim is made.";
 }finally{scannerBacktestBusy=false;}
}
if($("scanner-results"))$("scanner-results").addEventListener("click",event=>{
 const button=event.target?.closest?.("[data-scanner-backtest]");
 if(button)runScannerBacktest(button.getAttribute("data-scanner-backtest"));
});