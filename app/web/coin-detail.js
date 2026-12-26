(function () {
"use strict";
const allowedSignals = new Set(["BTCUSDT","ETHUSDT","BNBUSDT","XRPUSDT","SOLUSDT"]);
const state = { id: null, symbol: "", name: "", profile: null, signal: null, comparison: null, comparisonError: null, comparisonInterval: "1h", comparisonRequest: 0, providerId: null, request: 0 };
const $ = id => document.getElementById(id);
const esc = v => String(v ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const fmt = v => v === null || v === undefined || v === "" || !Number.isFinite(Number(v)) ? "—" : Number(v).toLocaleString("en-US",{maximumFractionDigits:4});
const usd = v => v === null || v === undefined || v === "" || !Number.isFinite(Number(v)) ? "—" : new Intl.NumberFormat("en-US",{style:"currency",currency:"USD",notation:"compact",maximumFractionDigits:3}).format(Number(v));
const time = v => { if(!v)return "not supplied"; const d=new Date(v); return Number.isNaN(d.getTime())?"invalid timestamp":d.toLocaleString(); };
const getSection = (p,k) => p?.sections?.[k]?.status === "available" ? p.sections[k] : null;
const obj = v => Array.isArray(v) ? (v.find(x=>x&&typeof x==="object")||{}) : (v&&typeof v==="object"?v:{});
const pick = (o,keys) => { for(const k of keys)if(o&&o[k]!==undefined&&o[k]!==null)return o[k];return null; };
const css = "#coin-detail-overlay{position:fixed;inset:0;background:#0009;z-index:1090;opacity:0;pointer-events:none;transition:opacity .18s}#coin-detail-overlay.open{opacity:1;pointer-events:auto}#coin-detail-drawer{position:fixed;z-index:1091;inset:0 0 0 auto;width:min(740px,100vw);overflow:auto;background:var(--panel,#0b1118);color:var(--text,#e6edf3);border-left:1px solid var(--border,#334155);transform:translateX(102%);transition:transform .2s;padding:0 20px 36px}#coin-detail-drawer.open{transform:translateX(0)}.cd-head{position:sticky;top:0;background:var(--panel,#0b1118);z-index:2;padding:14px 0;border-bottom:1px solid #ffffff20;display:flex;justify-content:space-between;align-items:center}.cd-head h2{font-size:1.1rem;margin:0}.cd-head small,.cd-meta{display:block;font-size:.72rem;opacity:.7;margin-top:5px}.cd-close{background:transparent;color:inherit;border:1px solid #ffffff40;border-radius:8px;padding:8px 12px}.cd-section{margin:20px 0}.cd-section h3{font-size:.75rem;text-transform:uppercase;letter-spacing:.12em;opacity:.7}.cd-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(125px,1fr));gap:8px}.cd-metric,.cd-card,.cd-note{border:1px solid #ffffff20;border-radius:10px;padding:11px;margin:8px 0;overflow-wrap:anywhere}.cd-metric b{display:block}.cd-metric span{font-size:.7rem;opacity:.7}.cd-table{width:100%;border-collapse:collapse;font-size:.78rem}.cd-table td,.cd-table th{text-align:left;padding:6px;border-bottom:1px solid #ffffff18;vertical-align:top}.cd-list{font-size:.82rem;line-height:1.5;padding-left:20px}.cd-chart{width:100%;height:180px;background:#ffffff08;border:1px solid #ffffff20;border-radius:8px}.cd-error{border-color:#a44}.cd-warning{border-color:#98702b}@media(max-width:600px){#coin-detail-drawer{width:100vw;padding:0 14px 30px}}@media(prefers-reduced-motion:reduce){#coin-detail-drawer,#coin-detail-overlay{transition:none}}";
function init(){
 if($("coin-detail-drawer"))return;
 const style=document.createElement("style");style.textContent=css;document.head.appendChild(style);
 const root=document.createElement("div");root.innerHTML='<div id="coin-detail-overlay"></div><aside id="coin-detail-drawer" role="dialog" aria-modal="true" aria-labelledby="cd-title" aria-hidden="true" inert><header class="cd-head"><div><h2 id="cd-title">Coin details</h2><small id="cd-subtitle">Aggregated provider research</small></div><button id="cd-close" class="cd-close" type="button">Close</button></header><a href="#" id="cd-back">← Back</a><div id="cd-body" aria-live="polite"></div></aside>';document.body.appendChild(root);
 $("coin-detail-overlay").addEventListener("click",close);$("cd-close").addEventListener("click",close);$("cd-back").addEventListener("click",e=>{e.preventDefault();close();});
 document.addEventListener("click",onClick,true);document.addEventListener("keydown",onKey,true);window.addEventListener("popstate",onHistory);window.addEventListener("hashchange",onHistory);
 if(location.hash.startsWith("#coin/")){const id=location.hash.slice(6);if(/^\d{1,20}$/.test(id))open(id,"","",false);}
}
function rowDetails(row){
 const id=row.dataset.coinId||row.dataset.homeAsset||row.dataset.assetId||"";
 const symbol=(row.dataset.symbol||row.querySelector(".pair,.home-asset-name small")?.textContent||"").trim().split(/\s+/)[0].toUpperCase();
 const name=(row.dataset.name||row.querySelector(".coin-name,.home-asset-name b")?.textContent||"").trim();
 return {id:String(id),symbol,name};
}
async function resolveCoinLoreId({id,symbol,name}){
 if(/^\d{1,20}$/.test(id))return id;
 if(!symbol||!name)throw new Error("This provider row has no exact name and symbol; no CoinLore ID was guessed.");
 const mapped=Object.entries(verifiedSignalAssets).find(([,asset])=>asset.coinpaprikaId===String(id));
 if(mapped&&(symbol!==mapped[1].symbol||name.toLowerCase()!==mapped[1].name.toLowerCase())){
  throw new Error("The provider slug does not match the mapped asset's exact name and symbol.");
 }
 const query=new URLSearchParams({symbol,name});
 const result=await get("/api/v1/coins/resolve?"+query.toString());
 if(
  !result||result.match_count!==1||result.identity_match!=="exact_name_symbol_in_complete_catalogue"
  ||!/^[0-9]{1,20}$/.test(String(result.id||""))
  ||String(result.symbol||"").trim().toUpperCase()!==symbol
  ||String(result.name||"").trim().toLowerCase()!==name.toLowerCase()
  ||(mapped&&String(result.id)!==mapped[0])
 ){
  throw new Error("The complete CoinLore catalogue did not confirm one exact name-and-symbol identity; no profile was guessed.");
 }
 return String(result.id);
}
async function openFromRow(row){
 const details=rowDetails(row);
 if(/^\d{1,20}$/.test(details.id)){open(details.id,details.symbol,details.name,true,details.id);return;}
 const request=++state.request;
 state.id="resolving";state.symbol=details.symbol;state.name=details.name;state.profile=null;state.signal=null;
 const drawer=$("coin-detail-drawer"),overlay=$("coin-detail-overlay");
 drawer.inert=false;drawer.setAttribute("aria-hidden","false");drawer.classList.add("open");overlay.classList.add("open");
 $("cd-title").textContent=details.name||details.symbol||"Coin details";
 $("cd-subtitle").textContent="Resolving provider identity · no ticker-only guess";
 $("cd-body").innerHTML='<div class="cd-note">Matching this provider asset to an exact CoinLore ID…</div>';
 $("cd-close").focus();
 try{
  const id=await resolveCoinLoreId(details);
  if(request!==state.request)return;
  open(id,details.symbol,details.name,true,details.id);
 }catch(error){
  if(request!==state.request)return;
  $("cd-body").innerHTML='<div class="cd-note cd-warning">'+esc(error.message)+'</div><p class="cd-meta">The profile was not opened because provider IDs must match exactly. Try the Global Coin Search catalogue, which uses numeric CoinLore IDs.</p>';
  state.id=null;
 }
}
function onClick(e){
 const timeframe=e.target?.closest?.("[data-cd-timeframe]");
 if(timeframe){
  const interval=String(timeframe.dataset?.cdTimeframe||"");
  if(state.id&&["5m","15m","1h","4h","1d","7d","30d"].includes(interval)){
   e.preventDefault();e.stopImmediatePropagation();
   state.comparisonInterval=interval;
   loadComparison(state.id,state.request);
  }
  return;
 }
 // Preserve native navigation and modified/new-tab clicks on links inside asset rows.
 if(e.button!==0||e.metaKey||e.ctrlKey||e.shiftKey||e.altKey)return;
 if(e.target.closest("a[href],button,input,select,textarea,[contenteditable='true']"))return;
 const row=e.target.closest("[data-coin-id],[data-home-asset],[data-asset-id]");if(!row)return;
 e.preventDefault();e.stopImmediatePropagation();openFromRow(row);
}
function onKey(e){
 if(e.target.closest?.("a[href],button,input,select,textarea,[contenteditable='true']"))return;
 if(state.id===null&&(e.key==="Enter"||e.key===" ")){const row=e.target.closest?.("[data-coin-id],[data-home-asset],[data-asset-id]");if(row){e.preventDefault();e.stopImmediatePropagation();openFromRow(row);return;}}
 const d=$("coin-detail-drawer");if(!d||d.inert)return;
 if(e.key==="Escape"){e.preventDefault();close();return;}
 if(e.key==="Tab"){const a=[...d.querySelectorAll('a[href],button:not([disabled])')];if(!a.length)return;const first=a[0],last=a[a.length-1];if(e.shiftKey&&document.activeElement===first){e.preventDefault();last.focus();}else if(!e.shiftKey&&document.activeElement===last){e.preventDefault();first.focus();}}
}
function onHistory(){if(location.hash.startsWith("#coin/")){const id=location.hash.slice(6);if(/^\d{1,20}$/.test(id)&&id!==state.id)open(id,"","",false);}else if(state.id)close(false);}
function open(id,symbol,name,push=true,providerId=id){
 state.id=id;state.symbol=symbol;state.name=name;state.profile=null;state.signal=null;state.providerId=String(providerId||id);state.comparison=null;state.comparisonError=null;state.comparisonInterval="1h";state.comparisonRequest++;const n=++state.request;
 $("coin-detail-drawer").inert=false;$("coin-detail-drawer").setAttribute("aria-hidden","false");$("coin-detail-drawer").classList.add("open");$("coin-detail-overlay").classList.add("open");
 $("cd-title").textContent=name||symbol||"Coin details";$("cd-subtitle").textContent="CoinLore asset "+id+" · aggregated, not live-verified";
 $("cd-body").innerHTML='<div class="cd-note">Loading coin research. Provider sections may be partial or unavailable.</div>';
 if(push&&location.hash!=="#coin/"+id)history.pushState({coin:id},"","#coin/"+id);$("cd-close").focus();load(id,n);
}
function close(update=true){const d=$("coin-detail-drawer");if(!d||d.inert)return;d.classList.remove("open");$("coin-detail-overlay").classList.remove("open");d.inert=true;d.setAttribute("aria-hidden","true");state.request++;state.comparisonRequest++;state.comparison=null;state.id=null;if(update&&location.hash.startsWith("#coin/"))history.replaceState(history.state,"",location.pathname+location.search);}
async function get(url){const r=await fetch(url,{cache:"no-store",headers:{Accept:"application/json"}});const b=await r.json().catch(()=>null);if(!r.ok)throw new Error(typeof b?.detail==="string"?b.detail:b?.detail?.error||b?.detail?.message||"HTTP "+r.status);return b;}
// Auditable cross-provider allowlist. The numeric CoinLore ID, CoinPaprika slug,
// canonical CoinLore name/symbol and Binance Spot USDT pair must all agree.
const verifiedSignalAssets = Object.freeze({
 "90":Object.freeze({coinpaprikaId:"btc-bitcoin",name:"Bitcoin",symbol:"BTC",pair:"BTCUSDT"}),
 "80":Object.freeze({coinpaprikaId:"eth-ethereum",name:"Ethereum",symbol:"ETH",pair:"ETHUSDT"}),
 "2710":Object.freeze({coinpaprikaId:"bnb-binance-coin",name:"Binance Coin",symbol:"BNB",pair:"BNBUSDT"}),
 "58":Object.freeze({coinpaprikaId:"xrp-xrp",name:"XRP",symbol:"XRP",pair:"XRPUSDT"}),
 "48543":Object.freeze({coinpaprikaId:"sol-solana",name:"Solana",symbol:"SOL",pair:"SOLUSDT"})
});
async function resolveVerifiedSignalPair(id, quote, providerId=id){
 const assetId=String(id||"");
 const mapping=verifiedSignalAssets[assetId];
 const symbol=String(quote?.symbol||"").trim().toUpperCase();
 const name=String(quote?.name||"").trim();
 const sourceId=String(providerId||"");
 if(!mapping||String(quote?.id??"")!==assetId||symbol!==mapping.symbol||name.toLowerCase()!==mapping.name.toLowerCase())return null;
 if(sourceId!==assetId&&sourceId!==mapping.coinpaprikaId)return null;
 // The exact numeric profile ID, canonical name/symbol and provider slug must
 // all agree with this explicit allowlist. No capped ticker search is needed.
 return mapping.pair;
}
async function load(id,n){
 try{
  state.profile=await get("/api/v1/coin-research/"+encodeURIComponent(id));if(n!==state.request)return;
  const quote=obj(getSection(state.profile,"quote")?.data),profileData=obj(getSection(state.profile,"profile")?.data);
  state.symbol=String(pick(quote,["symbol"])||pick(profileData,["symbol"])||state.symbol||"").toUpperCase();
  state.name=String(pick(quote,["name"])||pick(profileData,["name"])||state.name||"");
  let pair=null;
  try{pair=await resolveVerifiedSignalPair(id,quote,state.providerId);}
  catch(e){state.signal={unavailable:true,reason:"asset_resolution_failed",error:"Could not verify this asset's provider identity: "+(e?.message||"directory lookup failed")};}
  if(n!==state.request)return;
  if(!state.signal?.unavailable){
   if(pair&&allowedSignals.has(pair)){
    try{
     const report=await get("/api/v1/analysis/signal/"+pair);
     if(String(report?.symbol||"").toUpperCase()!==pair)throw new Error("The signal API returned a different or unverified market symbol.");
     state.signal=report;
    }catch(e){state.signal={unavailable:true,reason:"provider_request_failed",error:e?.message||"Signal research request failed."};}
   }else state.signal={unavailable:true,reason:"asset_resolution_failed",error:"No verified CoinLore ID ↔ CoinPaprika slug ↔ Binance USDT pair mapping exists for this asset."};
  }
  if(n===state.request){render();loadComparison(id,n);}
 }catch(e){if(n==state.request)$("cd-body").innerHTML='<div class="cd-note cd-error">Coin profile unavailable: '+esc(e.message)+'</div>';}
}
function metric(label,value,formatter=fmt){const missing=value===null||value===undefined||value==="";return '<div class="cd-metric"><b'+(missing?' title="Not available from the current source"':'')+'>'+(missing?"—":esc(formatter(value)))+'</b><span>'+esc(label)+'</span></div>';}
function renderChart(section){
 const rows=Array.isArray(section?.data)?section.data:[];
 const candles=rows.map(r=>{if(!r||typeof r!=="object")return null;const raw=r.time??r.timestamp??r.date??r.open_time;const t=typeof raw==="number"||/^\d{9,13}$/.test(String(raw||""))?(Number(raw)<1e12?Number(raw)*1000:Number(raw)):Date.parse(raw);const o=Number(r.open),h=Number(r.high),l=Number(r.low),c=Number(r.close);if(!Number.isFinite(t)||![o,h,l,c].every(Number.isFinite)||o<=0||l<=0||h<Math.max(o,c,l)||l>Math.min(o,c,h))return null;return{t,o,h,l,c};}).filter(Boolean).sort((a,b)=>a.t-b.t).slice(-120);
 if(section?.status!=="available"||candles.length<2)return '<div class="cd-note cd-warning">Daily candles unavailable: '+esc(section?.error||"Fewer than two valid OHLCV records.")+'</div>';
 const max=Math.max(...candles.map(x=>x.h)),min=Math.min(...candles.map(x=>x.l)),span=max-min||1,w=680,h=180,p=8,step=(w-2*p)/candles.length;
 const y=v=>p+(max-v)/span*(h-2*p);
 const shapes=candles.map((c,i)=>{const x=p+i*step+step/2,color=c.c>=c.o?"#16a34a":"#dc2626";return '<line x1="'+x+'" y1="'+y(c.h)+'" x2="'+x+'" y2="'+y(c.l)+'" stroke="'+color+'"/><rect x="'+(x-step*.3)+'" y="'+Math.min(y(c.o),y(c.c))+'" width="'+Math.max(2,step*.6)+'" height="'+Math.max(1,Math.abs(y(c.o)-y(c.c)))+'" fill="'+color+'"/>';}).join("");
 return '<svg class="cd-chart" viewBox="0 0 '+w+' '+h+'" role="img" aria-label="CoinLore daily candlestick chart">'+shapes+'</svg><p class="cd-meta">'+candles.length+' daily candles · source '+esc(time(section.source_timestamp))+' · received '+esc(time(section.received_at))+' · aggregated USD, not live-verified.</p>';
}
function renderSection(p,key,title){
 const s=p.sections?.[key];if(!s||s.status!=="available")return '<div class="cd-card"><b>'+esc(title)+'</b><p class="cd-meta">'+esc(s?.error||s?.reason||"Not available from current source.")+'</p></div>';
 const data=s.data,entries=Array.isArray(data)?data.slice(0,8).map((v,i)=>[String(i+1),v]):data&&typeof data==="object"?Object.entries(data).slice(0,12):[["value",data]];
 return '<div class="cd-card"><b>'+esc(title)+'</b><table class="cd-table"><tbody>'+entries.map(([k,v])=>'<tr><th>'+esc(k.replace(/_/g," "))+'</th><td>'+esc(v===null||v===undefined?"—":typeof v==="object"?JSON.stringify(v):v)+'</td></tr>').join("")+'</tbody></table><p class="cd-meta">Source '+esc(time(s.source_timestamp))+' · received '+esc(time(s.received_at))+' · '+esc(s.cache_status||"cache unknown")+(s.cache_age_seconds!==undefined?" "+fmt(s.cache_age_seconds)+"s":"")+'</p></div>';
}
function renderSignal(){
 if(!state.signal||state.signal.unsupported)return '<div class="cd-note">No verified Binance USDT pair mapping is enabled for this exact CoinLore asset identity. No ticker-only pair is guessed.</div>';
 if(state.signal.unavailable)return '<div class="cd-note cd-warning"><b>Signal unavailable</b><p>'+esc(state.signal.error||"The signal request failed.")+'</p><p>Reason: '+esc(state.signal.reason||"provider_request_failed")+'</p><p>No HOLD, BUY or SELL conclusion is inferred from a failed request.</p></div>';
 const s=state.signal;
 if(!["BUY","SELL","HOLD","WATCHLIST","UNAVAILABLE"].includes(String(s.signal||"").toUpperCase()))return '<div class="cd-note cd-warning"><b>Signal unavailable</b><p>The signal response did not contain a recognized research state.</p></div>';
 const sig=String(s.signal).toUpperCase(),scenario=s.scenarios&&typeof s.scenarios==="object"&&s.scenarios[s.signal_direction],conditional=Boolean(s.signal_eligible===true&&(sig==="BUY"||sig==="SELL")&&s.research_status==="conditional_scenario"&&scenario&&s.current_market?.live_verified===true&&s.execution_enabled===false),label=conditional?"CONDITIONAL "+sig+" SCENARIO":(sig==="UNAVAILABLE"?"UNAVAILABLE":(sig==="HOLD"?"HOLD / WATCHLIST":"WATCHLIST"));
 const reasons=[...(typeof s.reason==="string"&&s.reason?[s.reason]:[]),...(Array.isArray(s.reasons)?s.reasons:[]),...(Array.isArray(s.limitations)?s.limitations:[]),...(Array.isArray(s.data_quality?.reasons)?s.data_quality.reasons:[])];
 const current=s.current_market||{};
 const tfs=Array.isArray(s.timeframes)?s.timeframes:[];
 const tfRows=tfs.map(tf=>{const a=tf.analysis||{},unavailable=tf.data_status==="unavailable";return '<tr><th>'+esc(tf.timeframe||"—")+'</th><td>'+esc(unavailable?"UNAVAILABLE":tf.data_status||"unknown")+'</td><td>'+esc(fmt(a.ema_20??a.ema20))+'</td><td>'+esc(fmt(a.ema_50??a.ema50))+'</td><td>'+esc(fmt(a.ema_200??a.ema200))+'</td><td>'+esc(fmt(a.rsi_14??a.rsi14))+'</td><td>'+esc(fmt(a.macd_histogram))+'</td><td>'+esc(fmt(a.atr_14??a.atr14))+'</td></tr>'+(unavailable&&tf.error?'<tr><td colspan="8">'+esc(tf.error)+'</td></tr>':"");}).join("");
 const evidence=s.evidence&&typeof s.evidence==="object"?Object.entries(s.evidence).map(([direction,item])=>'<div class="cd-card"><b>'+esc(direction)+' evidence · '+esc(item.score??"—")+'</b><p class="cd-meta">Trend votes '+esc(item.trend_votes??"—")+' · momentum votes '+esc(item.momentum_votes??"—")+' · structure confirmations '+esc(item.structure_confirmations??"—")+' · conflicts '+esc(item.structure_conflicts??"—")+'</p></div>').join(""):"";
 const scenarios=s.scenarios&&typeof s.scenarios==="object"?Object.entries(s.scenarios).filter(([,v])=>v&&typeof v==="object").map(([direction,v])=>'<div class="cd-card"><b>'+esc(direction)+' conditional scenario</b><p class="cd-meta">Entry reference '+esc(fmt(v.entry_reference_range?.low))+' – '+esc(fmt(v.entry_reference_range?.high))+' · trigger '+esc(fmt(v.entry_reference_range?.trigger))+' · invalidation '+esc(fmt(v.invalidation_level))+'</p><p class="cd-meta">Targets '+esc((v.targets||[]).map(fmt).join(" / ")||"—")+' · R/R '+esc(v.risk_reward?.target_1??"—")+' / '+esc(v.risk_reward?.target_2??"—")+'</p><p>'+esc(v.activation_condition||"Conditional; no order is placed.")+'</p><p class="cd-meta">'+esc(v.methodology||"")+'</p></div>').join(""):"";
 return '<div class="cd-card"><b>'+esc(label)+'</b><p class="cd-meta">'+esc(state.symbol+"USDT")+' · research_status: '+esc(s.research_status||"not supplied")+' · live trade verified: '+esc(current.live_verified===true?"yes":"no")+' · execution enabled: no</p><p>'+(conditional?"A conditional research scenario only. It is inactive until its stated completed-candle trigger is met; this is not an active entry instruction and no order is placed.":"No verified conditional setup is available. Treat this pair as HOLD / WATCHLIST; missing or stale evidence is never promoted to a trade.")+'</p><p class="cd-meta">Reference price '+esc(fmt(current.price))+' '+esc(current.quote_currency||"")+' · event '+esc(time(current.source_timestamp))+' · received '+esc(time(current.received_at))+' · trade age '+esc(current.freshness_age_ms===undefined?"—":fmt(current.freshness_age_ms)+"ms")+' · receipt age '+esc(current.receipt_age_ms===undefined?"—":fmt(current.receipt_age_ms)+"ms")+'</p></div>'+
 (tfRows?'<div class="cd-card"><b>Signal timeframe evidence</b><div style="overflow-x:auto"><table class="cd-table"><thead><tr><th>TF</th><th>Status</th><th>EMA20</th><th>EMA50</th><th>EMA200</th><th>RSI14</th><th>MACD hist</th><th>ATR14</th></tr></thead><tbody>'+tfRows+'</tbody></table></div></div>':"")+
 (evidence?'<div class="cd-section"><h4>Evidence scores · not probabilities</h4>'+evidence+'</div>':"")+
 (scenarios?'<div class="cd-section"><h4>Conditional levels · inactive until trigger</h4>'+scenarios+'</div>':"")+
 (reasons.length?'<div class="cd-card"><b>Data quality and limitations</b><ul class="cd-list">'+reasons.map(x=>'<li>'+esc(x)+'</li>').join("")+'</ul></div>':"");
}
async function loadComparison(id,parentRequest){
 const sequence=++state.comparisonRequest;
 state.comparison=null;
 state.comparisonError=null;
 const mapping=verifiedSignalAssets[String(id||"")];
 if(!mapping){
  state.comparisonError=new Error("No verified CoinLore/CoinPaprika/Binance identity mapping is enabled for this asset.");
  if(parentRequest===state.request&&sequence===state.comparisonRequest)render();
  return;
 }
 render();
 try{
  const interval=state.comparisonInterval;
  const data=await get("/api/v1/coin-comparison/"+encodeURIComponent(id)+"/bitcoin?interval="+encodeURIComponent(interval));
  if(parentRequest!==state.request||sequence!==state.comparisonRequest)return;
  if(!data||typeof data!=="object"||data.identity_mapping_verified!==true
    ||String(data.coin?.id||"")!==String(id)||data.coin?.pair!==mapping.pair
    ||data.bitcoin?.pair!=="BTCUSDT"){
   throw new Error("The comparison API did not confirm the exact supported asset and Binance Spot pair.");
  }
  state.comparison=data;
 }catch(error){
  if(parentRequest!==state.request||sequence!==state.comparisonRequest)return;
  state.comparisonError=error;
 }
 if(parentRequest===state.request&&sequence===state.comparisonRequest)render();
}
function comparisonLine(values,label){
 const finite=(Array.isArray(values)?values:[]).map(Number).filter(Number.isFinite);
 if(finite.length<2)return '<div class="cd-note cd-warning">'+esc(label)+': fewer than two valid observations.</div>';
 const min=Math.min(...finite),max=Math.max(...finite),span=max-min||1,width=680,height=160,pad=10;
 const points=finite.map((value,index)=>{
  const x=pad+(width-2*pad)*index/(finite.length-1);
  const y=height-pad-(value-min)/span*(height-2*pad);
  return x.toFixed(1)+","+y.toFixed(1);
 }).join(" ");
 return '<div class="cd-meta">'+esc(label)+'</div><svg class="cd-chart" viewBox="0 0 '+width+' '+height+'" role="img" aria-label="'+esc(label)+'"><polyline points="'+points+'" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/></svg>';
}
function renderComparison(){
 const intervals=["5m","15m","1h","4h","1d","7d","30d"];
 const buttons=intervals.map(x=>'<button type="button" data-cd-timeframe="'+x+'" aria-pressed="'+(state.comparisonInterval===x)+'" class="cd-close" style="margin:2px;'+(state.comparisonInterval===x?'border-color:#38bdf8':'')+'">'+x+'</button>').join("");
 if(!state.comparison){
  const message=state.comparisonError?state.comparisonError.message:"Loading synchronized Binance Spot candles…";
  return '<div class="cd-card"><b>Coin vs Bitcoin intelligence</b><p>'+esc(message)+'</p><div>'+buttons+'</div><p class="cd-meta">Unsupported, ambiguous or unavailable pair mappings are not guessed. No comparison score is generated without sufficient fresh matched candles.</p></div>';
 }
 const d=state.comparison,rows=Array.isArray(d.observations)?d.observations:[],last=rows[rows.length-1]||{};
 const fmtPct=v=>v===null||v===undefined?"Unavailable":(v*100).toFixed(2)+"%";
 const horizon=(key,field)=>d.relative_returns?.[key]?.[field];
 const coin=d.coin||{},btc=d.bitcoin||{},score=d.relative_strength||{},corr=d.correlation||{};
 const metrics=[
  ["Current price (USDT)",last.coin_price, last.btc_price],
  ["1h return",horizon("1h","coin_return"),horizon("1h","bitcoin_return"),true],
  ["24h return",horizon("24h","coin_return"),horizon("24h","bitcoin_return"),true],
  ["7d return",horizon("7d","coin_return"),horizon("7d","bitcoin_return"),true],
  ["30d return",horizon("30d","coin_return"),horizon("30d","bitcoin_return"),true],
  ["Trading volume (quote)",last.coin_volume,last.btc_volume],
  ["Market trend",d.coin_trend,d.bitcoin_trend],
  ["RSI",d.rsi?.coin,d.rsi?.bitcoin],
  ["Volatility (% per candle)",d.volatility?.coin_pct_per_candle,d.volatility?.bitcoin_pct_per_candle]
 ];
 const table='<div style="overflow-x:auto"><table class="cd-table"><thead><tr><th>Metric</th><th>'+esc(coin.name||state.name||"Selected coin")+'</th><th>Bitcoin</th></tr></thead><tbody>'+metrics.map(r=>'<tr><th>'+esc(r[0])+'</th><td>'+esc(r[3]?fmtPct(r[1]):(typeof r[1]==="number"?fmt(r[1]):r[1]??"Unavailable"))+'</td><td>'+esc(r[3]?fmtPct(r[2]):(typeof r[2]==="number"?fmt(r[2]):r[2]??"Unavailable"))+'</td></tr>').join("")+'</tbody></table></div>';
 const relative=Object.entries(d.relative_returns||{}).map(([k,v])=>'<li>'+esc(k)+': '+esc(fmtPct(v.relative_return))+' vs BTC ('+esc(v.status)+')</li>').join("");
 const trend=d.market_trend||"INSUFFICIENT DATA";
 const decision=score.score===null||score.score===undefined?"INSUFFICIENT DATA":trend;
 const correlation=corr.value===null||corr.value===undefined?"Unavailable":Number(corr.value).toFixed(3)+" (n="+esc(corr.sample_size||0)+")";
 const correlationRows=Object.entries(d.correlation_by_horizon||{}).map(([k,v])=>'<li>'+esc(k)+': '+esc(v.value===null||v.value===undefined?(v.status||"unavailable"):(Number(v.value).toFixed(3)+" (n="+(v.sample_pairs??v.sample_size??0)+")"))+'</li>').join("");
 const chart=d.status==="available"&&rows.length>=2?comparisonLine(rows.map(x=>x.coin_price),"Coin price performance")+comparisonLine(rows.map(x=>x.btc_price),"BTC price performance")+comparisonLine(rows.map(x=>x.coin_price/rows[0].coin_price/(x.btc_price/rows[0].btc_price)),"Normalized relative performance")+comparisonLine(rows.map(x=>x.ratio),"Coin/BTC ratio"): '<div class="cd-note cd-warning">Charts unavailable: data is stale or insufficient.</div>';
 const limitations=[...(d.limitations||[])];
 if(d.freshness?.fresh!==true)limitations.unshift("Data is stale or the latest completed candle timestamp is unavailable.");
 return '<div class="cd-card"><b>Coin vs Bitcoin intelligence</b><p>'+esc(decision)+' · '+esc(score.classification||"INSUFFICIENT DATA")+'</p><p>'+esc(d.market_behaviour||"Market behaviour unavailable")+'</p><p><b>Relative strength: '+esc(score.score===null||score.score===undefined?"Unavailable":score.score+"/100")+'</b> <span class="cd-meta">Evidence weight, not probability of profit.</span></p><div>'+buttons+'</div>'+table+'<p class="cd-meta">Correlation: '+esc(correlation)+' · '+esc(d.correlation_interpretation||"Interpretation unavailable")+' · status '+esc(corr.status||"unknown")+' · matched completed candles '+esc(d.matched_observation_count||0)+'</p><h4>Relative returns</h4><ul class="cd-list">'+relative+'</ul><h4>Correlation by horizon</h4><ul class="cd-list">'+correlationRows+'</ul><h4>Comparable charts · synchronized candle timestamps</h4>'+chart+'<h4>Supporting evidence</h4><ul class="cd-list">'+(score.evidence||[]).map(x=>'<li>'+esc(x)+'</li>').join("")+'</ul><h4>Data quality and limitations</h4><ul class="cd-list">'+limitations.map(x=>'<li>'+esc(x)+'</li>').join("")+'</ul><p class="cd-meta">Source '+esc(d.source||"unavailable")+' · coin candle close '+esc(time(d.source_timestamps?.coin))+' · BTC candle close '+esc(time(d.source_timestamps?.bitcoin))+' · received '+esc(time(d.received_at?.coin))+' / '+esc(time(d.received_at?.bitcoin))+' · cache '+esc(d.cache_status||"unknown")+'</p></div>';
}
function render(){
 const p=state.profile||{},q=obj(getSection(p,"quote")?.data),pr=obj(getSection(p,"profile")?.data),sym=pick(q,["symbol"])||pick(pr,["symbol"])||state.symbol,name=pick(q,["name"])||pick(pr,["name"])||state.name;
 $("cd-title").textContent=[name,sym?"("+sym+")":""].filter(Boolean).join(" ")||"Coin details";
 $("cd-subtitle").textContent=(p.data_status||"unknown").toUpperCase()+" · CoinLore aggregated · received "+time(p.received_at)+" · live verification false";
 const unavailable=Object.entries(p.sections||{}).filter(([,s])=>s?.status!=="available").map(([k,s])=>k+": "+(s?.error||s?.reason||s?.status||"unavailable"));
 const limits=Array.isArray(p.limitations)?p.limitations:[];
 $("cd-body").innerHTML=
 '<section class="cd-section"><h3>Market metrics</h3><div class="cd-grid">'+metric("Price USD",pick(q,["price_usd","price"]),usd)+metric("Market cap USD",pick(q,["market_cap_usd","market_cap"]),usd)+metric("24h volume USD",pick(q,["volume_24h_usd","volume24"]),usd)+metric("24h change",pick(q,["percent_change_24h"]),v=>fmt(v)+"%")+metric("Provider rank",pick(q,["rank"]))+'</div><p class="cd-meta">CoinLore aggregated quote; no exchange-specific latest trade is claimed.</p></section>'+
 '<section class="cd-section"><h3>Daily price chart</h3>'+renderChart(p.sections?.history)+'</section>'+
 '<section class="cd-section"><h3>Coin vs Bitcoin</h3>'+renderComparison()+'</section>'+
 '<section class="cd-section"><h3>Conditional signal</h3>'+renderSignal()+'</section>'+
 '<section class="cd-section"><h3>Technical snapshot</h3>'+renderSection(p,"technicals","CoinLore technical indicators")+'</section>'+
 '<section class="cd-section"><h3>Markets and liquidity</h3>'+renderSection(p,"markets","Reported markets")+renderSection(p,"liquidity","Liquidity")+'</section>'+
 '<section class="cd-section"><h3>Project and supplementary research</h3>'+renderSection(p,"profile","Project profile")+renderSection(p,"performance","Performance")+renderSection(p,"forecast","Forecast model output")+renderSection(p,"mcp_research","Supplementary research")+'</section>'+
 '<section class="cd-section"><h3>Data availability</h3><div class="cd-note">'+esc(p.available_sections?.length||0)+' available of '+esc(Object.keys(p.sections||{}).length)+' sections. '+esc(unavailable.length?unavailable.join(" · "):"No unavailable sections reported.")+'</div></section>'+
 '<section class="cd-section"><h3>Limitations and attribution</h3><ul class="cd-list">'+limits.map(x=>'<li>'+esc(x)+'</li>').join("")+'</ul><p class="cd-meta">Source: <a href="'+esc(p.source_url||"https://www.coinlore.com/")+'" target="_blank" rel="noopener noreferrer">CoinLore</a>. Aggregated market data is not an exchange-specific live trade. Forecasts and technical levels are not guarantees. No order is placed.</p></section>';
}
if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",init);else init();
})();