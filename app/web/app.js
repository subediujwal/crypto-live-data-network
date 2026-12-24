const API = "";
const $ = (id) => document.getElementById(id);
function fmt(value, quote="USD") {
 if(value===null||value===undefined||value==="") return "—";
 const n=Number(value);
 if(!Number.isFinite(n)) return "—";
 const rendered=new Intl.NumberFormat("en-US",{maximumFractionDigits:n<1?8:2}).format(n);
 return quote==="USDT" ? rendered+" USDT" : new Intl.NumberFormat("en-US",{style:"currency",currency:"USD",maximumFractionDigits:n<1?8:2}).format(n);
}
const numFmt = (value) => value===null||value===undefined||value===""||!Number.isFinite(Number(value)) ? "—" : Number(value).toLocaleString("en-US",{maximumFractionDigits:4});
const compactUsd = value => value===null||value===undefined||value===""||!Number.isFinite(Number(value)) ? "—" : new Intl.NumberFormat("en-US",{style:"currency",currency:"USD",notation:"compact",maximumFractionDigits:2}).format(Number(value));
const percentFmt = value => value===null||value===undefined||value===""||!Number.isFinite(Number(value)) ? "—" : Number(value).toFixed(2)+"%";

const safe = (value) => String(value ?? "").replace(/[<>&"]/g, c=>({"<":"&lt;",">":"&gt;","&":"&amp;",'"':"&quot;"}[c]));
async function get(path,{signal,timeoutMs=15000}={}){const controller=new AbortController();let timedOut=false;const abortFromCaller=()=>controller.abort();if(signal?.aborted)controller.abort();else signal?.addEventListener("abort",abortFromCaller,{once:true});const timer=setTimeout(()=>{timedOut=true;controller.abort();},timeoutMs);try{const r=await fetch(API+path,{headers:{Accept:"application/json"},signal:controller.signal});let body={};try{body=await r.json();}catch{}if(!r.ok){const detail=body.detail;const error=new Error(detail?.error||detail?.message||detail||"Request failed (HTTP "+r.status+")");error.status=r.status;error.retryAfter=Number(r.headers.get("Retry-After")||detail?.retry_after||0);error.setup=detail?.setup;throw error;}return body;}catch(error){if(timedOut)throw new Error("Request timed out after "+Math.ceil(timeoutMs/1000)+" seconds.");throw error;}finally{clearTimeout(timer);signal?.removeEventListener("abort",abortFromCaller);}}
async function loadHealth(){try{const [health,quality]=await Promise.all([get("/api/v1/health"),get("/api/v1/data-quality")]);$("api-health").textContent=health.status.toUpperCase();$("venue-count").textContent=quality.sources_configured;$("network-status").textContent="API online";$("status-copy").textContent=quality.message||"Source status loaded. Review each feed's limitations.";}catch(e){$("network-status").textContent="API unavailable";$("api-health").textContent="Unavailable";$("status-copy").textContent=e.message;}}
let pricesLoading=false;
let nextPriceRefreshAt=0;
const displayedTrades={};
function updateTradeMeta(key){
 const item=displayedTrades[key];if(!item)return;
 const trade=item.trade;const eventMs=Date.parse(trade.source_timestamp||"");
 const ageMs=Number.isFinite(eventMs)?Date.now()-eventMs:NaN;
 const maxAgeMs=Number(trade.freshness?.max_age_ms)||30000;
 const verified=trade.live_verified===true&&Number.isFinite(ageMs)&&ageMs>=-5000&&ageMs<=maxAgeMs;
 const status=Number.isFinite(ageMs)&&ageMs>maxAgeMs?"STALE":verified?"LIVE-VERIFIED":"NOT LIVE-VERIFIED";
 const ageLabel=Number.isFinite(ageMs)?" · event age "+Math.max(0,Math.round(ageMs/1000))+"s":" · event age unavailable";
 $(key+"-meta").textContent="Coinbase "+item.product+" · "+status+ageLabel+" · event "+(trade.source_timestamp||"timestamp unavailable")+" · received "+(trade.received_at||"time unavailable");
}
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
    delete displayedTrades[key];
    $(key+"-price").textContent="—";
    $(key+"-meta").textContent="Coinbase · UNAVAILABLE · "+(item.error?.message||"No trade response");
    continue;
   }
   const trade=item.data;
   $(key+"-price").textContent=fmt(trade.price,"USD");
   displayedTrades[key]={product:item.product,trade};
   updateTradeMeta(key);
  }
 }finally{pricesLoading=false;}
}

let selectedCoinName="Bitcoin";
let quickSearchTimer=null;
let quickSearchRequest=0;
let coinPage=1;
let coinPages=1;
let coinSearch="";
let coinsLoading=false;
async function loadStablecoinMonitor(){
 const status=$("stablecoin-status");
 status.textContent="Loading Binance Spot stablecoin/USDT ticker observations…";
 try{
  const report=await get("/api/v1/stablecoins/monitor");
  const rows=report.records||[];
  $("stablecoin-table").querySelector("tbody").innerHTML=rows.length?rows.map(item=>'<tr><td>'+safe(item.symbol)+'</td><td>'+fmt(item.last_price_usdt,"USDT")+'</td><td>'+Number(item.peg_deviation_bps_vs_usdt).toFixed(2)+' bps</td><td>'+(item.change_24h_pct===null||item.change_24h_pct===undefined?"—":Number(item.change_24h_pct).toFixed(2))+'%</td><td>'+numFmt(item.quote_volume_24h_usdt)+'</td><td>'+safe(item.status)+'</td><td>'+safe(item.data_status)+'</td></tr>').join(""):'<tr><td colspan="7">No eligible stablecoin/USDT pairs are available from this exchange.</td></tr>';
  status.textContent="Binance Spot · "+report.record_count+" pairs · "+safe(report.data_status)+" · "+safe(report.generated_at)+" · reference: 1 USDT";
 }catch(e){status.textContent="Stablecoin monitor unavailable: "+safe(e.message);$("stablecoin-table").querySelector("tbody").innerHTML='<tr><td colspan="7">Market data unavailable.</td></tr>';}
}

async function loadVolatilityScanner(){
 const status=$("scanner-status");
 status.textContent="Scanning completed 1h Binance Spot candles for ATR and realized volatility…";
 try{
  const report=await get("/api/v1/scanners/volatility?timeframe=1h&limit=10");
  const rows=report.results||[];
  $("volatility-table").querySelector("tbody").innerHTML=rows.length?rows.map(item=>'<tr><td>'+safe(item.symbol)+'</td><td>'+Number(item.atr_pct).toFixed(2)+'%</td><td>'+Number(item.realized_volatility_pct_per_candle).toFixed(3)+'%</td><td>'+safe(item.volatility_regime)+'</td><td>'+safe(item.trend)+'</td><td>'+(item.volume_ratio_20===null?"—":Number(item.volume_ratio_20).toFixed(2)+"x")+'</td></tr>').join(""):'<tr><td colspan="6">No volatility results available.</td></tr>';
  status.textContent="Volatility scan · "+report.data_quality.status+" · "+report.symbols_scanned+"/"+report.symbols_requested+" pairs · "+safe(report.generated_at)+" · cache "+safe(report.cache_status);
 }catch(e){status.textContent="Volatility scan failed: "+safe(e.message);}
}
async function loadBreakoutScanner(){
 const status=$("scanner-status");
 status.textContent="Scanning completed 4h Binance Spot candles for 20-candle range breaks…";
 try{
  const report=await get("/api/v1/scanners/breakouts?timeframe=4h&limit=10");
  const rows=report.results||[];
  $("breakout-table").querySelector("tbody").innerHTML=rows.length?rows.map(item=>'<tr><td>'+safe(item.symbol)+'</td><td>'+safe(item.status)+'</td><td>'+fmt(item.breakout_level,item.symbol.endsWith("USDT")?"USDT":"USD")+'</td><td>'+(item.distance_from_level_pct===null?"—":Number(item.distance_from_level_pct).toFixed(3)+"%")+'</td><td>'+(item.breakout_volume_ratio_20===null?"—":Number(item.breakout_volume_ratio_20).toFixed(2)+"x")+'</td><td>'+Number(item.rsi_14).toFixed(1)+'</td></tr>').join(""):'<tr><td colspan="6">No breakout results available.</td></tr>';
  status.textContent="Breakout scan · "+report.data_quality.status+" · "+report.symbols_scanned+"/"+report.symbols_requested+" pairs · "+safe(report.generated_at)+" · historical completed candles";
 }catch(e){status.textContent="Breakout scan failed: "+safe(e.message);}
}

async function loadFutures(){
 const symbol=$("chart-symbol").value.trim().toUpperCase();
 const status=$("futures-status");
 const button=$("load-futures");
 button.disabled=true;button.textContent="Loading…";
 status.textContent="Fetching independent USDⓈ-M futures market-data endpoints…";
 $("futures-history").innerHTML="";
 try{
  const report=await get("/api/v1/futures/"+encodeURIComponent(symbol));
  const mark=report.mark_price||{},funding=report.funding_history||{},oi=report.open_interest||{},oiHistory=report.open_interest_history||{},basis=report.basis_history||{};
  const quote=symbol.endsWith("USDT")?"USDT":"USD";
  const rate=mark.last_funding_rate;
  const latestOi=(oiHistory.records||[]).slice(-1)[0];
  const latestBasis=(basis.records||[]).slice(-1)[0];
  $("futures-metrics").innerHTML='<article class="metric"><span>MARK PRICE</span><strong>'+fmt(mark.mark_price,quote)+'</strong><small>'+safe(mark.data_status||"unavailable")+'</small></article><article class="metric"><span>INDEX PRICE</span><strong>'+fmt(mark.index_price,quote)+'</strong><small>Source: Binance futures index</small></article><article class="metric"><span>LAST FUNDING</span><strong>'+(rate===null||rate===undefined?"—":(Number(rate)*100).toFixed(4)+"%")+'</strong><small>Next: '+safe(mark.next_funding_time||"unavailable")+'</small></article><article class="metric"><span>OPEN INTEREST</span><strong>'+numFmt(oi.open_interest_contracts)+'</strong><small>'+safe(oi.data_status||"unavailable")+'</small></article>';
  const fundingRows=(funding.records||[]).slice(-8).reverse().map(row=>'<tr><td>'+safe(row.funding_time)+'</td><td>'+((Number(row.funding_rate)*100).toFixed(4))+'%</td><td>'+fmt(row.mark_price,quote)+'</td><td>'+safe(row.rate_type||"—")+'</td></tr>').join("");
  const oiRows=(oiHistory.records||[]).slice(-8).reverse().map(row=>'<tr><td>'+safe(row.timestamp)+'</td><td>'+numFmt(row.sum_open_interest)+'</td><td>'+fmt(row.sum_open_interest_value,quote)+'</td></tr>').join("");
  $("futures-history").innerHTML='<div class="futures-history-grid"><div><h3>FUNDING HISTORY</h3><div class="table-wrap"><table><thead><tr><th>FUNDING TIME</th><th>RATE</th><th>MARK PRICE</th><th>TYPE</th></tr></thead><tbody>'+(fundingRows||'<tr><td colspan="4">No funding history available.</td></tr>')+'</tbody></table></div></div><div><h3>OPEN INTEREST · 1H</h3><div class="table-wrap"><table><thead><tr><th>PERIOD END</th><th>CONTRACTS</th><th>VALUE</th></tr></thead><tbody>'+(oiRows||'<tr><td colspan="3">No open-interest history available.</td></tr>')+'</tbody></table></div></div></div><div class="futures-basis"><b>BASIS · PERPETUAL</b><span>'+ (latestBasis?fmt(latestBasis.basis,quote):"—")+'</span><small>'+ (latestBasis?(Number(latestBasis.basis_rate)*100).toFixed(4)+"% basis rate":"No basis history")+'</small></div>';
  status.textContent="Binance USDⓈ-M · "+safe(report.data_quality.status)+" · "+report.data_quality.successful_components+"/"+report.data_quality.required_components+" components · generated "+safe(report.generated_at);
 }catch(e){
  $("futures-metrics").innerHTML='<div class="empty">Futures data unavailable: '+safe(e.message)+'</div>';
  status.textContent="Futures request failed: "+safe(e.message);
 }finally{button.disabled=false;button.textContent="Load futures metrics";}
}

async function loadSignalArchive(){
 const status=$("signal-archive-status");
 status.textContent="Loading versioned signal archive and performance summary…";
 try{
  const [health,history,performance]=await Promise.all([
   get("/api/v1/signals/health"),get("/api/v1/signals/history?days=30&limit=30"),get("/api/v1/signals/performance")
  ]);
  $("signal-total").textContent=String(performance.total_records??history.signal_count??0);
  $("signal-win-rate").textContent=performance.win_rate_pct===null||performance.win_rate_pct===undefined?"—":Number(performance.win_rate_pct).toFixed(2)+"%";
  $("signal-average-r").textContent=performance.average_r_multiple===null||performance.average_r_multiple===undefined?"—":Number(performance.average_r_multiple).toFixed(3)+"R";
  $("signal-decisions").textContent=String(performance.decisive_outcomes??0);
  const archive=health.archive||{};
  status.textContent=archive.reachable?"Private GitHub archive reachable · durable · branch "+safe(archive.branch):archive.archive_configured?"Archive token configured but branch is not reachable: "+safe(archive.error||"archive not initialized yet"):"Archive not configured · local SQLite fallback is ephemeral and may be lost on Render restart. Add a read-only GITHUB_ARCHIVE_TOKEN in Render; scheduled scans remain disabled until SIGNALS_SCHEDULE_ENABLED is enabled.";
  const signals=(history.signals||[]).slice(0,50);
  $("signal-archive-table").querySelector("tbody").innerHTML=signals.length?signals.map(signal=>{
   const outcome=signal.outcome||{};
   return '<tr><td>'+safe(signal.symbol)+'</td><td>'+safe(signal.direction)+'</td><td>'+safe(signal.status)+'</td><td>'+Number(signal.confidence_score||0)+'/100</td><td>'+safe(signal.generated_at||"—")+'</td><td>'+safe(signal.expires_at||"—")+'</td><td>'+safe(outcome.status||"pending")+'</td><td>'+(outcome.r_multiple===null||outcome.r_multiple===undefined?"—":Number(outcome.r_multiple).toFixed(2)+"R")+'</td></tr>';
  }).join(""):'<tr><td colspan="8">No archived signals are available for the selected period.</td></tr>';
 }catch(e){
  status.textContent="Signal archive unavailable: "+safe(e.message);
  $("signal-archive-table").querySelector("tbody").innerHTML='<tr><td colspan="8">Archive unavailable.</td></tr>';
 }
}

function renderAnalystScenario(scenario,quote){
 if(!scenario)return '<div class="empty">No scenario: data quality or fresh price requirements were not met.</div>';
 const zone=scenario.entry_reference_range;
 const rr=scenario.risk_reward;
 return '<div class="scenario-card"><div class="scenario-head"><b>'+safe(scenario.direction.toUpperCase())+'</b><span class="tag">'+safe(scenario.status)+'</span></div><div class="scenario-grid"><div><small>ENTRY REFERENCE</small><strong>'+fmt(zone.low,quote)+' – '+fmt(zone.high,quote)+'</strong></div><div><small>INVALIDATION</small><strong>'+fmt(scenario.invalidation_level,quote)+'</strong></div><div><small>TARGET 1</small><strong>'+fmt(scenario.targets[0],quote)+'</strong></div><div><small>TARGET 2</small><strong>'+fmt(scenario.targets[1],quote)+'</strong></div><div><small>R:R · TARGET 1 / 2</small><strong>'+rr.target_1.toFixed(2)+' / '+rr.target_2.toFixed(2)+'</strong></div><div><small>CONFIDENCE SCORE</small><strong>'+scenario.confidence.score+'/100 · '+safe(scenario.confidence.label)+'</strong></div></div><p>'+safe(scenario.activation_condition)+'</p><small class="muted">Evidence score, not a probability. Conditional research only.</small></div>';
}
let analystRequestId=0;
async function loadAnalyst(){
 const requestId=++analystRequestId;
 const symbol=$("chart-symbol").value.trim().toUpperCase();
 const status=$("analyst-status");
 const button=$("run-analyst");
 $("analyst-json-link").href="/api/v1/analyst/"+encodeURIComponent(symbol);
 button.disabled=true;button.textContent="Analyzing…";
 status.textContent="Fetching five completed-candle timeframes and independent exchange observations…";
 $("analyst-summary").innerHTML='<div class="empty">Building source-aware report…</div>';
 $("quick-analysis-direction").textContent="ANALYSIS RUNNING";$("quick-analysis-confidence").textContent="—";$("quick-analysis-quality").textContent="CHECKING";$("quick-analysis-reason").textContent="Refreshing selected coin; previous result cleared."; $("quick-analysis-source").textContent="Verifying recent-trade sources";$("quick-analysis-meta").textContent="Fetching five-timeframe research…";
 $("analyst-timeframes").innerHTML="";$("analyst-scenarios").innerHTML="";$("analyst-exchanges").innerHTML="";
 try{
  const report=await get("/api/v1/analyst/"+encodeURIComponent(symbol));
  if(requestId!==analystRequestId)return;
  const market=report.current_market;
  const quickBias=String(report.research_bias||"insufficient_data");
  const quickDirectional=report.research_status==="conditional_scenarios"&&(quickBias==="bullish_research_bias"||quickBias==="bearish_research_bias");
  const quickDirection=quickDirectional?(quickBias==="bullish_research_bias"?"BUY RESEARCH":"SELL RESEARCH"):"HOLD · NO QUALIFIED SIGNAL";
  const quickScenario=quickDirectional?(report.scenarios||{})[quickBias==="bullish_research_bias"?"bullish":"bearish"]:null;
  $("quick-analysis-direction").textContent=quickDirection;
  $("quick-analysis-confidence").textContent=quickScenario&&quickScenario.confidence?String(quickScenario.confidence.score)+"/100 · "+String(quickScenario.confidence.label||"evidence"):"Not established";
  $("quick-analysis-quality").textContent=String((report.data_quality||{}).status||"unknown").toUpperCase();
  $("quick-analysis-reason").textContent=quickScenario?"Conditional setup only; activation and invalidation rules apply.":((report.no_opportunity_reasons||[])[0]||"Available evidence does not justify a directional research signal.");
  const verifiedSources=(report.exchange_comparison||[]).filter(item=>item.live_verified===true).map(item=>item.exchange);
  $("quick-analysis-source").textContent=verifiedSources.length?"Verified recent-trade reference: "+verifiedSources.join(", "):"No verified recent-trade reference";
  $("quick-analysis-meta").textContent="Generated "+String(report.generated_at||"time unavailable")+" · "+String(report.data_quality&&report.data_quality.successful_timeframes||0)+"/"+String(report.data_quality&&report.data_quality.required_timeframes?report.data_quality.required_timeframes.length:5)+" timeframes available · research only";
  $("analyst-summary").innerHTML='<article class="metric"><span>RESEARCH BIAS</span><strong>'+safe(report.research_bias.replaceAll("_"," ").toUpperCase())+'</strong><small>'+safe(report.research_status)+'</small></article><article class="metric"><span>CURRENT REFERENCE</span><strong>'+fmt(market.price,market.quote_currency||"USD")+'</strong><small>'+safe(market.source||"No verified venue")+' · '+(market.live_verified?"verified recent trade":"not verified")+'</small></article><article class="metric"><span>DATA QUALITY</span><strong>'+safe(report.data_quality.status.toUpperCase())+'</strong><small>'+report.data_quality.successful_timeframes+'/'+report.data_quality.required_timeframes.length+' timeframes · '+report.data_quality.verified_recent_trade_venues+' verified trade venues</small></article>';
  $("analyst-timeframes").innerHTML='<h3>TIMEFRAME ALIGNMENT</h3><div class="analyst-timeframe-grid">'+report.timeframes.map(item=>'<article class="metric"><span>'+safe(item.timeframe)+'</span><strong>'+safe((item.trend||"unavailable").toUpperCase())+'</strong><small>RSI '+(item.rsi_14===null||item.rsi_14===undefined?"—":Number(item.rsi_14).toFixed(1))+' · '+safe(item.data_status)+'</small></article>').join("")+'</div>';
  $("analyst-scenarios").innerHTML='<h3>CONDITIONAL SCENARIOS</h3><div class="analyst-scenario-grid">'+renderAnalystScenario(report.scenarios.bullish,market.quote_currency||"USD")+renderAnalystScenario(report.scenarios.bearish,market.quote_currency||"USD")+'</div>';
  $("analyst-exchanges").innerHTML='<h3>EXCHANGE COMPARISON</h3><div class="analyst-exchange-grid">'+report.exchange_comparison.map(item=>'<div class="exchange-pill"><b>'+safe(item.exchange)+'</b><strong>'+fmt(item.price,item.quote_currency||"USD")+'</strong><small>'+safe(item.data_status)+' · '+(item.live_verified?"verified":"unverified")+'</small></div>').join("")+'</div>';
  const reasons=report.no_opportunity_reasons||[];
  const age=report.cache_age_seconds!==null&&report.cache_age_seconds!==undefined?" · cache "+Math.round(Number(report.cache_age_seconds))+"s":"";
  status.textContent="Source-aware report · "+safe(report.symbol)+" · "+safe(report.generated_at)+" · "+safe(report.data_quality.status)+age+(reasons.length?" · "+reasons.join(" "):"");
 }catch(e){
  if(requestId!==analystRequestId)return;
  $("analyst-summary").innerHTML='<div class="empty">Analyst report unavailable: '+safe(e.message)+'</div>';
  $("quick-analysis-direction").textContent="ANALYSIS UNAVAILABLE";$("quick-analysis-confidence").textContent="—";$("quick-analysis-quality").textContent="DEGRADED";$("quick-analysis-reason").textContent=safe(e.message);$("quick-analysis-source").textContent="No current source verification";$("quick-analysis-meta").textContent="Could not retrieve the selected coin research snapshot.";
  status.textContent="Analyst request failed: "+safe(e.message);
 }finally{if(requestId===analystRequestId){button.disabled=false;button.textContent="Analyze current pair";}}
}

function renderMarketRanking(rows,kind){
 if(!Array.isArray(rows)||!rows.length)return '<p class="empty">No qualifying data in the current provider coverage window.</p>';
 return rows.map((coin,index)=>{
  const change=coin.change_24h_pct;
  const hasChange=change!==null&&change!==undefined&&Number.isFinite(Number(change));
  const changeText=hasChange?(Number(change)>0?"+":"")+Number(change).toFixed(2)+"%":"—";
  const secondary=kind==="volume"?"Vol "+fmt(coin.volume_24h_usd):changeText;
  const cls=kind==="volume"?"":hasChange&&Number(change)>0?"positive":hasChange&&Number(change)<0?"negative":"";
  return '<div class="ranking-row"><span class="ranking-index">'+(index+1)+'</span><span class="ranking-name">'+safe(coin.name)+'<small>'+safe((coin.symbol||"").toUpperCase())+'</small></span><strong>'+fmt(coin.price_usd)+'</strong><span class="'+cls+'">'+secondary+'</span></div>';
 }).join("");
}
async function loadMarketRankings(){
 const status=$("market-rankings-status");
 try{
  const data=await get("/api/v1/market/rankings");
  $("top-gainers").innerHTML=renderMarketRanking(data.top_gainers,"change");
  $("top-losers").innerHTML=renderMarketRanking(data.top_losers,"change");
  $("top-volume").innerHTML=renderMarketRanking(data.top_volume,"volume");
  const age=data.cache_age_seconds!==null&&data.cache_age_seconds!==undefined?" · API cache "+Math.round(Number(data.cache_age_seconds))+"s":"";
  status.textContent=data.source+" · "+data.universe_scope+" · aggregated, not exchange-specific or live-verified"+age;
 }catch(e){
  ["top-gainers","top-losers","top-volume"].forEach(id=>$(id).innerHTML='<p class="empty">Market rankings unavailable: '+safe(e.message)+'</p>');
  status.textContent="Market rankings unavailable";
 }
}

async function loadGlobalMarket(){
 const status=$("global-market-status");
 try{
  const data=await get("/api/v1/market/global");
  $("global-market-cap").textContent=compactUsd(data.market_cap_usd);
  $("global-market-volume").textContent=compactUsd(data.volume_24h_usd);
  $("btc-dominance").textContent=percentFmt(data.btc_dominance_pct);
  $("eth-dominance").textContent=percentFmt(data.eth_dominance_pct);
  $("fear-greed").textContent=data.fear_greed_value===null||data.fear_greed_value===undefined?"—":String(data.fear_greed_value)+"/100";
  $("fear-greed-meta").textContent=data.fear_greed_sentiment||"Sentiment unavailable";
  const sourceTime=data.source_timestamp?" · source "+new Date(data.source_timestamp).toLocaleString():"";
  const cacheAge=data.cache_age_seconds!==null&&data.cache_age_seconds!==undefined?" · API cache "+Math.round(Number(data.cache_age_seconds))+"s":"";
  status.textContent=data.source+" · aggregated global snapshot · not exchange-specific or live-verified"+sourceTime+cacheAge;
 }catch(e){
  ["global-market-cap","global-market-volume","btc-dominance","eth-dominance","fear-greed"].forEach(id=>$(id).textContent="—");
  $("fear-greed-meta").textContent="Sentiment unavailable";
  status.textContent="Global market snapshot unavailable: "+safe(e.message);
 }
}

async function loadGlobalCoins(){
 if(coinsLoading)return;
 coinsLoading=true;
 const body=$("global-coin-rows");
 body.innerHTML='<tr><td colspan="8" class="empty">Loading asset catalogue and USD market data…</td></tr>';
 $("coin-source-status").textContent="Connecting to CoinGecko global asset catalogue…";
 try{
  const params=new URLSearchParams({page:String(coinPage),limit:"50"});
  if(coinSearch)params.set("search",coinSearch);
  const data=await get("/api/v1/coins?"+params.toString());
  coinPages=Math.max(1,data.pages||1);
  $("coin-count").textContent=Number(data.total).toLocaleString("en-US")+" matching assets · "+Number(data.catalogue_count).toLocaleString("en-US")+" in catalogue";
  $("coin-page-label").textContent="Page "+coinPage+" of "+coinPages;
  $("coin-prev").disabled=coinPage<=1;
  $("coin-next").disabled=coinPage>=coinPages;
  const catalogueAge=Number.isFinite(Number(data.catalogue_cache_age_seconds))?" · catalogue cache "+Math.round(Number(data.catalogue_cache_age_seconds))+"s":"";
  $("coin-source-status").textContent=data.source+" · "+data.price_data_status+catalogueAge+" · aggregated market data, not exchange-specific trades";
  if(!data.coins.length){body.innerHTML='<tr><td colspan="9" class="empty">No assets match this search.</td></tr>';return;}
  body.innerHTML=data.coins.map(coin=>{
   const rawChange=coin.change_24h_pct;
   const change=Number(rawChange);
   const hasChange=rawChange!==null&&rawChange!==undefined&&rawChange!==""&&Number.isFinite(change);
   const changeText=hasChange?(change>0?"+":"")+change.toFixed(2)+"%":"—";
   const status=coin.price_usd!==null&&coin.price_usd!==undefined?"AGGREGATED · NOT LIVE-VERIFIED":"PRICE UNAVAILABLE";
   const timestamp=(coin.source_timestamp?" · "+new Date(coin.source_timestamp).toLocaleString():"")+(coin.cache_age_seconds!==null&&coin.cache_age_seconds!==undefined?" · API cache "+Math.round(Number(coin.cache_age_seconds))+"s":"");
   const fallback=safe((coin.symbol||coin.name||"?").slice(0,2).toUpperCase());
   const logo=coin.image_url
    ? '<span class="coin-logo-wrap"><img class="coin-logo" src="'+safe(coin.image_url)+'" alt="" loading="lazy" referrerpolicy="no-referrer"><span class="coin-logo-fallback" hidden>'+fallback+'</span></span>'
    : '<span class="coin-logo-wrap"><span class="coin-logo-fallback">'+fallback+'</span></span>';
   const saved=getWatchlistIds().includes(coin.id);
   const watchButton='<button class="outline watchlist-toggle" data-watchlist-id="'+safe(coin.id)+'" aria-pressed="'+(saved?"true":"false")+'">'+(saved?"Saved":"Add")+'</button>';
   return '<tr><td class="asset"><span class="asset-identity">'+logo+'<span>'+safe(coin.name)+'</span></span></td><td class="pair">'+safe(coin.symbol)+'</td><td>'+fmt(coin.price_usd)+'</td><td class="'+(hasChange&&change>0?"positive":hasChange&&change<0?"negative":"")+'">'+changeText+'</td><td>'+fmt(coin.market_cap_usd)+'</td><td>'+fmt(coin.volume_24h_usd)+'</td><td class="pair">'+safe(coin.id)+'</td><td><span class="tag">'+status+'</span><small class="coin-time">'+safe(timestamp)+'</small></td><td>'+watchButton+'</td></tr>';
  }).join("");
  body.querySelectorAll("img.coin-logo").forEach(img=>img.addEventListener("error",()=>{img.hidden=true;if(img.nextElementSibling)img.nextElementSibling.hidden=false;},{once:true}));
 }catch(e){
  $("coin-count").textContent="Catalogue unavailable";
  $("coin-page-label").textContent="Page "+coinPage;
  $("coin-source-status").textContent=e.message+(e.setup?" "+e.setup:"");
  body.innerHTML='<tr><td colspan="9" class="empty">Global coin directory unavailable. '+safe(e.message)+(e.setup?"<br>"+safe(e.setup):"")+'</td></tr>';
  $("coin-prev").disabled=true;$("coin-next").disabled=true;
 }finally{coinsLoading=false;}
}
const WATCHLIST_STORAGE_KEY="cldn.watchlist.v1";
let watchlistRequestId=0;
function getWatchlistIds(){
 try{
  const value=JSON.parse(localStorage.getItem(WATCHLIST_STORAGE_KEY)||"[]");
  return Array.isArray(value)?[...new Set(value.filter(id=>typeof id==="string"&&id.length>0))].slice(0,50):[];
 }catch{return [];}
}
function saveWatchlistIds(ids){
 try{localStorage.setItem(WATCHLIST_STORAGE_KEY,JSON.stringify(ids));return true;}
 catch{return false;}
}
function updateWatchlistButtons(){
 const saved=new Set(getWatchlistIds());
 document.querySelectorAll("[data-watchlist-id]").forEach(button=>{
  const active=saved.has(button.dataset.watchlistId);
  button.textContent=active?"Saved":"Add";
  button.setAttribute("aria-pressed",active?"true":"false");
 });
}
async function toggleWatchlist(coinId){
 const ids=getWatchlistIds();
 const next=ids.includes(coinId)?ids.filter(id=>id!==coinId):ids.length<50?[...ids,coinId]:ids;
 if(next.length===ids.length&& !ids.includes(coinId)){
  $("watchlist-status").textContent="Watchlist limit reached (50 assets). Remove an asset before adding another.";
  return;
 }
 if(!saveWatchlistIds(next)){
  $("watchlist-status").textContent="This browser could not save local storage. Check browser privacy/storage settings.";
  return;
 }
 updateWatchlistButtons();
 await loadWatchlist();
}
async function loadWatchlist(){
 const requestId=++watchlistRequestId;
 const body=$("watchlist-rows");
 const ids=getWatchlistIds();
 if(!ids.length){
  body.innerHTML='<tr><td colspan="7" class="empty">Add assets from the directory above. Your list is stored only in this browser.</td></tr>';
  $("watchlist-status").textContent="0 saved assets · local browser storage · CoinGecko aggregated data, not live-verified.";
  return;
 }
 body.innerHTML='<tr><td colspan="7" class="empty">Refreshing '+ids.length+' watchlist assets…</td></tr>';
 try{
  const data=await get("/api/v1/coins?ids="+encodeURIComponent(ids.join(",")));
  if(requestId!==watchlistRequestId)return;
  const rows=(data.coins||[]).map(coin=>{
   const raw=coin.change_24h_pct,change=Number(raw);
   const hasChange=raw!==null&&raw!==undefined&&raw!==""&&Number.isFinite(change);
   const changeText=hasChange?(change>0?"+":"")+change.toFixed(2)+"%":"—";
   return '<tr><td class="asset">'+safe(coin.name)+'</td><td class="pair">'+safe(coin.symbol)+'</td><td>'+fmt(coin.price_usd)+'</td><td class="'+(hasChange&&change>0?"positive":hasChange&&change<0?"negative":"")+'">'+changeText+'</td><td>'+fmt(coin.market_cap_usd)+'</td><td>'+fmt(coin.volume_24h_usd)+'</td><td><button class="outline" data-watchlist-remove="'+safe(coin.id)+'">Remove</button></td></tr>';
  });
  for(const missing of data.missing_ids||[])rows.push('<tr><td colspan="6" class="empty">'+safe(missing)+' is no longer in the current CoinGecko catalogue.</td><td><button class="outline" data-watchlist-remove="'+safe(missing)+'">Remove</button></td></tr>');
  body.innerHTML=rows.length?rows.join(""):'<tr><td colspan="7" class="empty">No watchlist market data is currently available.</td></tr>';
  $("watchlist-status").textContent=ids.length+" saved assets · "+(data.coins||[]).length+" returned · "+data.source+" · aggregated USD, not exchange-specific or live-verified.";
 }catch(error){
  if(requestId!==watchlistRequestId)return;
  body.innerHTML='<tr><td colspan="7" class="empty">Watchlist refresh unavailable: '+safe(error.message)+'</td></tr>';
  $("watchlist-status").textContent="Saved IDs remain in this browser; market values were not refreshed.";
 }
}
function searchCoins(){coinSearch=$("coin-search").value.trim();coinPage=1;loadGlobalCoins();loadWatchlist();}
$("coin-search-button").addEventListener("click",searchCoins);
$("global-coin-rows").addEventListener("click",event=>{const button=event.target.closest("[data-watchlist-id]");if(button)toggleWatchlist(button.dataset.watchlistId);});
$("watchlist-rows").addEventListener("click",event=>{const button=event.target.closest("[data-watchlist-remove]");if(button)toggleWatchlist(button.dataset.watchlistRemove);});
$("watchlist-refresh").addEventListener("click",loadWatchlist);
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
let analysisRequestId=0;
async function loadAnalysis(){
 const requestId=++analysisRequestId;
 $("analysis-coin-label").textContent="Binance Spot · "+selectedCoinName+" ("+$("chart-symbol").value.trim().toUpperCase()+")";
 const target=$("analysis-result");
 const symbol=$("chart-symbol").value.trim().toUpperCase();
 const interval=$("chart-interval").value;
 target.innerHTML='<div class="empty">Calculating indicators for '+safe(symbol)+' · '+safe(interval)+'…</div>';
 try{
  if(!/^[A-Z0-9]{5,20}$/.test(symbol))throw new Error("Enter a valid venue pair such as BTCUSDT.");
  const d=await get("/api/v1/analysis/binance/"+encodeURIComponent(symbol)+"?interval="+encodeURIComponent(interval)+"&limit=250");
  if(requestId!==analysisRequestId)return;
  const a=d.analysis;
  const rows=[["RSI · 14",a.rsi_14.toFixed(2)],["MACD",a.macd.toFixed(3)],["MACD SIGNAL",a.macd_signal.toFixed(3)],["EMA · 9",numFmt(a.ema_9)],["EMA · 20",numFmt(a.ema_20)],["EMA · 50",numFmt(a.ema_50)],["EMA · 200",numFmt(a.ema_200)],["SMA · 20",numFmt(a.sma_20)],["SMA · 50",numFmt(a.sma_50)],["SMA · 200",numFmt(a.sma_200)],["VOLUME RATIO · 20",numFmt(a.volume_ratio_20)],["ATR · 14",a.atr_14.toFixed(3)],["TREND",a.trend.toUpperCase()],["BB · LOWER",numFmt(a.bollinger_20.lower)],["BB · UPPER",numFmt(a.bollinger_20.upper)],["MOMENTUM · 5",a.momentum_pct["5_candles"].toFixed(2)+"%"],["REALIZED VOLATILITY",a.realized_volatility_pct_per_candle.toFixed(3)+"%"],["SUPPORT",numFmt(a.support_levels[0])],["RESISTANCE",numFmt(a.resistance_levels[0])],["BREAKOUT",a.breakout.toUpperCase()],["MARKET STRUCTURE",a.market_structure.toUpperCase()]];
  const meta=(d.source||d.exchange||"Binance")+" · "+interval+" · "+(d.analysis_candles??a.sample_size??"")+" completed candles · historical analysis";
  target.innerHTML=rows.map(([k,v])=>'<div class="indicator"><span>'+k+'</span><b>'+v+'</b></div>').join("")+'<small class="analysis-meta">'+safe(meta)+'</small>';
 }catch(e){
  if(requestId!==analysisRequestId)return;
  target.innerHTML='<div class="empty">Analysis unavailable: '+safe(e.message)+'</div>';
 }
}


async function searchQuickCoins(){
 const input=$("coin-quick-search");const query=input.value.trim();
 const results=$("coin-quick-results");const status=$("coin-quick-status");
 if(!query){results.hidden=true;results.innerHTML="";status.textContent="Enter a coin name or ticker to search.";return;}
 const requestId=++quickSearchRequest;
 status.textContent="Searching the asset catalogue…";results.hidden=false;results.innerHTML='<div class="quick-search-empty">Searching…</div>';
 try{
  const params=new URLSearchParams({search:query,page:"1",limit:"8"});
  const data=await get("/api/v1/coins?"+params.toString());
  if(requestId!==quickSearchRequest)return;
  const rows=(data.coins||[]).slice(0,8);
  const direct=query.toUpperCase().replace(/[^A-Z0-9]/g,"");
  const directPair=direct.endsWith("USDT")||direct.endsWith("USD")?direct:direct+"USDT";
  const directButton='<button type="button" class="quick-search-result" data-quick-symbol="'+safe(directPair)+'" data-quick-name="'+safe(query)+'"><span><b>Try exchange pair</b><small>'+safe(directPair)+'</small></span></button>';
  results.innerHTML=rows.length?rows.map(coin=>{
   const name=safe(coin.name||coin.symbol||"Unknown asset");
   const symbol=safe(String(coin.symbol||"").toUpperCase());
   const id=safe(coin.id||"");
   const logo=coin.image_url?'<img src="'+safe(coin.image_url)+'" alt="" loading="lazy">':'';
   return '<button type="button" class="quick-search-result" data-quick-symbol="'+symbol+'" data-quick-name="'+name+'">'+logo+'<span><b>'+name+'</b><small>'+symbol+' · '+id+'</small></span><span class="quick-search-price">'+fmt(coin.price_usd)+'</span></button>';
  }).join("")+((/(USDT|USD)$/i.test(query.trim()))?directButton:""):directButton;
  status.textContent=rows.length?rows.length+" matching assets · CoinGecko catalogue. Selecting a coin requests its Binance Spot USDT pair; not every listed asset has that pair.":"No catalogue match; try the direct exchange pair.";
 }catch(e){
  if(requestId!==quickSearchRequest)return;
  const direct=query.toUpperCase().replace(/[^A-Z0-9]/g,"");
  const pair=direct.endsWith("USDT")||direct.endsWith("USD")?direct:direct+"USDT";
  results.innerHTML='<button type="button" class="quick-search-result" data-quick-symbol="'+safe(pair)+'" data-quick-name="'+safe(query)+'"><span><b>Try exchange pair</b><small>'+safe(pair)+'</small></span></button>';
  status.textContent="Coin catalogue unavailable: "+safe(e.message)+". You can try a direct exchange pair.";
 }
}
function selectQuickCoin(symbol,name){
 const normalized=String(symbol||"").toUpperCase().replace(/[^A-Z0-9]/g,"");
 if(!normalized)return;
 const pair=normalized.endsWith("USDT")||normalized.endsWith("USD")?normalized:normalized+"USDT";
 selectedCoinName=name||normalized;
 $("chart-symbol").value=pair;$("coin-quick-search").value=selectedCoinName;
 $("coin-quick-results").hidden=true;
 $("coin-quick-status").textContent="Selected "+selectedCoinName+" · requesting "+pair+" from "+$("chart-exchange").value+"…";
 $("chart-interval").value="1h";chartEndTimeMs=null;
 loadChart();loadAnalysis();loadAnalyst();
 $("chart").scrollIntoView({behavior:"smooth",block:"start"});
}
$("coin-quick-search-button").addEventListener("click",searchQuickCoins);
$("coin-quick-search").addEventListener("keydown",event=>{if(event.key==="Enter")searchQuickCoins();});
$("coin-quick-search").addEventListener("input",()=>{clearTimeout(quickSearchTimer);quickSearchTimer=setTimeout(searchQuickCoins,300);});
$("coin-quick-results").addEventListener("click",event=>{const result=event.target.closest("[data-quick-symbol]");if(result)selectQuickCoin(result.dataset.quickSymbol,result.dataset.quickName);});
document.addEventListener("click",event=>{if(!event.target.closest("#quick-search"))$("coin-quick-results").hidden=true;});

const refreshButton=$("refresh");if(refreshButton)refreshButton.addEventListener("click",()=>{nextPriceRefreshAt=0;loadPrices();});
$("analyze").addEventListener("click",()=>loadAnalysis());
loadHealth();loadPrices();loadGlobalCoins();loadExchangeSnapshots();
setInterval(()=>{if(!document.hidden)loadPrices();},30000);
setInterval(()=>{Object.keys(displayedTrades).forEach(updateTradeMeta);},1000);

let chartLimit=80;
let chartZoomTimer=null;
let chartEndTimeMs=null;
let chartDrag=null;
let chartRequestId=0;
let chartController=null;
async function loadChart(){
 if(chartController)chartController.abort();
 const requestController=new AbortController();
 chartController=requestController;
 const requestId=++chartRequestId;
 const requestedEndTimeMs=chartEndTimeMs;
 const interval=$("chart-interval").value;
 const symbol=$("chart-symbol").value.trim().toUpperCase();
 const exchange=$("chart-exchange").value;
 const canvas=$("price-chart");
 const empty=$("chart-empty");
 canvas.__chartState=null;
 const venueLabel=exchange==="coinbase"?"COINBASE":"BINANCE SPOT";
 let venueSymbol=symbol;
 $("selected-coin-name").textContent=selectedCoinName;
 $("selected-coin-symbol").textContent=symbol+" · "+venueLabel;
 $("chart-title").textContent=selectedCoinName+" ("+venueSymbol+") · "+interval+" · "+venueLabel;
 $("chart-meta").textContent="Requesting "+chartLimit+" historical candles…";
 empty.textContent="Loading "+venueLabel+" candlestick data…";
 empty.classList.remove("hidden");
 try{
  if(!/^[A-Z0-9]{5,20}$/.test(symbol))throw new Error("Enter a valid venue pair such as BTCUSDT.");
  let endpoint;
  if(exchange==="coinbase"){
   const granularity={"1m":"ONE_MINUTE","5m":"FIVE_MINUTE","15m":"FIFTEEN_MINUTE","1h":"ONE_HOUR","4h":"FOUR_HOUR","6h":"SIX_HOUR","1d":"ONE_DAY"}[interval];
   const seconds={"1m":60,"5m":300,"15m":900,"1h":3600,"4h":14400,"6h":21600,"1d":86400}[interval];
   if(!granularity||!seconds)throw new Error("This timeframe is not supported by Coinbase.");
   const quote=symbol.endsWith("USDT")?"USDT":symbol.endsWith("USD")?"USD":null;
   if(!quote)throw new Error("Coinbase chart requires a USD or USDT-quoted pair such as BTCUSDT.");
   let base=symbol.slice(0,-quote.length);
   if(base==="XBT")base="BTC";
   const product=base+"-USD";
   venueSymbol=product;
   const count=Math.min(chartLimit,349);
   const endSec=requestedEndTimeMs===null?Math.floor(Date.now()/1000):Math.floor(requestedEndTimeMs/1000);
   const startSec=endSec-seconds*count;
   const params=new URLSearchParams({granularity,start:String(startSec),end:String(endSec)});
   endpoint="/api/v1/candles/coinbase/"+encodeURIComponent(product)+"?"+params.toString();
  }else{
   const params=new URLSearchParams({interval,limit:String(chartLimit)});
   if(requestedEndTimeMs!==null)params.set("end_time_ms",String(requestedEndTimeMs));
   endpoint="/api/v1/candles/"+encodeURIComponent(symbol)+"?"+params.toString();
  }
  $("chart-title").textContent=selectedCoinName+" ("+venueSymbol+") · "+interval+" · "+venueLabel;
  const d=await get(endpoint,{signal:requestController.signal});
  if(requestId!==chartRequestId)return;
  const expectedTimeframe=exchange==="coinbase"?({"1m":"ONE_MINUTE","5m":"FIVE_MINUTE","15m":"FIFTEEN_MINUTE","1h":"ONE_HOUR","4h":"FOUR_HOUR","6h":"SIX_HOUR","1d":"ONE_DAY"}[interval]):interval;
  if(d.exchange!==exchange)throw new Error("The exchange response venue did not match the selected venue.");
  if(d.symbol!==venueSymbol)throw new Error("The exchange response symbol did not match the selected product.");
  if(d.timeframe!==expectedTimeframe)throw new Error("The exchange response timeframe did not match the selected timeframe.");
  if(!Array.isArray(d.candles)||d.candles.length<2)throw new Error("The exchange returned fewer than two candles.");
  const candles=d.candles;
  if(candles.some(c=>typeof c.is_closed!=="boolean"))throw new Error("The exchange response omitted candle finality metadata.");
  const values=candles.map(c=>({o:Number(c.open),h:Number(c.high),l:Number(c.low),c:Number(c.close),v:Number(c.volume),t:Date.parse(c.open_time)}));
  if(values.some(v=>![v.o,v.h,v.l,v.c,v.v,v.t].every(Number.isFinite)||v.v<0||v.h<v.l||v.h<Math.max(v.o,v.c)||v.l>Math.min(v.o,v.c)))throw new Error("The exchange returned invalid candle values or timestamps.");
  if(values.some((v,i)=>i>0&&v.t<=values[i-1].t))throw new Error("The exchange returned duplicate or non-chronological candles.");
  if(!d.received_at||!Number.isFinite(Date.parse(d.received_at)))throw new Error("The exchange response omitted a valid server receipt timestamp.");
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
   ctx.strokeStyle="#294057";ctx.beginPath();ctx.moveTo(pad.left,yy);ctx.lineTo(width-pad.right,yy);ctx.stroke();
   ctx.fillStyle="#a6b7c9";ctx.fillText(value.toLocaleString("en-US",{maximumFractionDigits:2}),width-pad.right+7,yy+4);
  }
  const step=plotW/candles.length;const body=Math.max(2,Math.min(13,step*.62));
  const maxVolume=Math.max(0,...candles.map(c=>Number(c.volume)||0));
  ctx.strokeStyle="#294057";ctx.beginPath();ctx.moveTo(pad.left,volumeTop-6);ctx.lineTo(width-pad.right,volumeTop-6);ctx.stroke();
  ctx.fillStyle="#8293a8";ctx.font="9px monospace";ctx.fillText("VOLUME",pad.left,volumeTop+10);
  candles.forEach((c,i)=>{
   const volume=Number(c.volume)||0;const barHeight=maxVolume>0?volume/maxVolume*Math.max(0,volumePlotH-14):0;
   const x=pad.left+step*(i+.5);ctx.fillStyle=Number(c.close)>=Number(c.open)?"#69e0d0":"#ef8c91";ctx.globalAlpha=.48;
   ctx.fillRect(x-body/2,volumeTop+volumePlotH-barHeight,body,barHeight);ctx.globalAlpha=1;
  });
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
  const receivedAt=d.received_at?new Date(d.received_at):null;
  const snapshotLabel=receivedAt&&!Number.isNaN(receivedAt.getTime())?"snapshot "+receivedAt.toLocaleTimeString():"snapshot time unavailable";
  const latestCandle=candles[candles.length-1];
  const candleState=latestCandle.is_closed===false?"last candle forming":"last candle closed";
  const viewLabel=requestedEndTimeMs===null?"latest window · auto-refresh 30s":"historical window · auto-refresh paused";
  const meta=selectedCoinName+" · "+candles.length+" candles · "+firstTime.toLocaleString()+" — "+lastTime.toLocaleString()+" · "+d.exchange+" · "+candleState+" · "+snapshotLabel+" · "+viewLabel+" · not live-trade verified";
  const venueNote=exchange==="coinbase"?"Coinbase "+venueSymbol+" candles (USD quote; not the selected USDT venue pair)":"Binance Spot "+venueSymbol+" candles";
  $("chart-source-note").textContent=venueNote+" · "+candleState+" · REST snapshot "+(requestedEndTimeMs===null?"auto-refreshes every 30 seconds while this latest view is open":"is historical; auto-refresh is paused")+" · candle bucket data, not latest-trade verification.";
  $("chart-meta").textContent=meta;
  canvas.__chartState={base:ctx.getImageData(0,0,canvas.width,canvas.height),ratio,width,height,pad,plotW,pricePlotH,max,min,range,candles,meta,endTimeMs:requestedEndTimeMs,interval};
  empty.classList.add("hidden");
 }catch(e){
  if(requestId!==chartRequestId||e.name==="AbortError")return;
  $("chart-meta").textContent="Candle feed unavailable";
  $("chart-source-note").textContent=exchange==="coinbase"?"Coinbase candle source unavailable.":"Binance Spot candle source unavailable.";
  empty.textContent="Chart unavailable: "+safe(e.message);
  empty.classList.remove("hidden");
 }finally{
  if(requestId===chartRequestId)chartController=null;
 }
}
const chartCanvas=$("price-chart");
chartCanvas.addEventListener("pointerdown",event=>{
 const state=chartCanvas.__chartState;if(!state)return;
 chartDrag={startX:event.clientX,state};
 chartCanvas.classList.add("dragging");
 try{chartCanvas.setPointerCapture(event.pointerId);}catch{}
});
function finishChartDrag(event){
 if(!chartDrag)return;
 const drag=chartDrag;chartDrag=null;chartCanvas.classList.remove("dragging");
 const delta=event.clientX-drag.startX;
 if(Math.abs(delta)>12){
  const intervals={"15m":900000,"1h":3600000,"4h":14400000,"6h":21600000,"1d":86400000};
  const step=drag.state.plotW/drag.state.candles.length;
  const shift=Math.round(delta/step);
  const lastOpen=Date.parse(drag.state.candles[drag.state.candles.length-1].open_time);
  const baseEnd=drag.state.endTimeMs===null?lastOpen:drag.state.endTimeMs;
  chartEndTimeMs=Math.max(0,baseEnd-shift*(intervals[drag.state.interval]||3600000));
  loadChart();
 }else{
  const state=drag.state;const ctx=chartCanvas.getContext("2d");
  ctx.putImageData(state.base,0,0);ctx.setTransform(state.ratio,0,0,state.ratio,0,0);
  $("chart-meta").textContent=state.meta;
 }
}
chartCanvas.addEventListener("pointerup",finishChartDrag);
chartCanvas.addEventListener("pointercancel",finishChartDrag);
chartCanvas.addEventListener("pointermove",event=>{
 const state=chartCanvas.__chartState;if(!state||chartDrag)return;
 const rect=chartCanvas.getBoundingClientRect();const x=event.clientX-rect.left;const y=event.clientY-rect.top;
 const step=state.plotW/state.candles.length;const index=Math.max(0,Math.min(state.candles.length-1,Math.floor((x-state.pad.left)/step)));
 const ctx=chartCanvas.getContext("2d");ctx.putImageData(state.base,0,0);ctx.setTransform(state.ratio,0,0,state.ratio,0,0);
 const crossX=state.pad.left+step*(index+.5);ctx.strokeStyle="#b7c8dc";ctx.lineWidth=1;ctx.setLineDash([3,4]);
 ctx.beginPath();ctx.moveTo(crossX,state.pad.top);ctx.lineTo(crossX,state.height-state.pad.bottom);ctx.stroke();
 if(y>=state.pad.top&&y<=state.pad.top+state.pricePlotH){
  ctx.beginPath();ctx.moveTo(state.pad.left,y);ctx.lineTo(state.width-state.pad.right,y);ctx.stroke();
 }
 ctx.setLineDash([]);
 const candle=state.candles[index];
 $("chart-meta").textContent=new Date(candle.open_time).toLocaleString()+" · O "+numFmt(candle.open)+" H "+numFmt(candle.high)+" L "+numFmt(candle.low)+" C "+numFmt(candle.close)+" · VOL "+numFmt(candle.volume);
});
chartCanvas.addEventListener("pointerleave",()=>{
 const state=chartCanvas.__chartState;if(!state)return;
 const ctx=chartCanvas.getContext("2d");ctx.putImageData(state.base,0,0);ctx.setTransform(state.ratio,0,0,state.ratio,0,0);
 $("chart-meta").textContent=state.meta;
});
chartCanvas.addEventListener("wheel",event=>{
 if(!chartCanvas.__chartState)return;
 event.preventDefault();chartLimit=Math.max(20,Math.min(500,chartLimit+(event.deltaY>0?20:-20)));clearTimeout(chartZoomTimer);chartZoomTimer=setTimeout(loadChart,180);
},{passive:false});
$("chart-older").addEventListener("click",()=>{
 const state=chartCanvas.__chartState;if(!state)return;
 chartEndTimeMs=Math.max(0,Date.parse(state.candles[0].open_time)-1);loadChart();
});
$("chart-latest").addEventListener("click",()=>{chartEndTimeMs=null;loadChart();});
const coinMatch=window.location.pathname.match(/^\/coin\/([A-Z0-9]{5,20})$/i);if(coinMatch){$("chart-symbol").value=coinMatch[1].toUpperCase();selectedCoinName=coinMatch[1].toUpperCase();}function updateCoinPageLink(){const symbol=$("chart-symbol").value.trim().toUpperCase();$("coin-page-link").href="/coin/"+encodeURIComponent(symbol);}updateCoinPageLink();$("chart-symbol").addEventListener("input",updateCoinPageLink);$("chart-interval").addEventListener("change",()=>{chartEndTimeMs=null;loadChart();loadAnalysis();});$("chart-exchange").addEventListener("change",()=>{chartEndTimeMs=null;loadChart();});$("symbol-apply").addEventListener("click",()=>{chartEndTimeMs=null;loadChart();loadAnalysis();});$("chart-symbol").addEventListener("keydown",event=>{if(event.key==="Enter"){chartEndTimeMs=null;loadChart();loadAnalysis();}});window.addEventListener("resize",()=>{if($("chart-interval"))loadChart();});$("run-analyst").addEventListener("click",loadAnalyst);$("refresh-signals").addEventListener("click",loadSignalArchive);$("load-futures").addEventListener("click",loadFutures);$("load-stablecoins").addEventListener("click",loadStablecoinMonitor);$("load-volatility").addEventListener("click",loadVolatilityScanner);$("load-breakouts").addEventListener("click",loadBreakoutScanner);let chartRefreshInProgress=false;async function refreshLatestChart(){if(document.hidden||chartEndTimeMs!==null||chartRefreshInProgress)return;chartRefreshInProgress=true;try{await loadChart();}finally{chartRefreshInProgress=false;}}loadSignalArchive();loadChart();loadAnalysis();loadAnalyst();loadGlobalMarket();loadMarketRankings();setInterval(()=>{if(!document.hidden){loadGlobalMarket();loadMarketRankings();}},60000);setInterval(refreshLatestChart,30000);document.addEventListener("visibilitychange",()=>{if(!document.hidden){loadPrices();updateTradeMeta("btc");updateTradeMeta("eth");refreshLatestChart();loadGlobalMarket();loadMarketRankings();}});if(coinMatch)loadAnalysis();
