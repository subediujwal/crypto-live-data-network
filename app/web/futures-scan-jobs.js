(function(){
"use strict";
const byId=id=>document.getElementById(id);
const startButton=byId("futures-job-start");
const statusNode=byId("futures-job-status");
const rowsNode=byId("futures-job-rows");
if(!startButton||!statusNode||!rowsNode)return;
const esc=value=>String(value??"").replace(/[&<>"']/g,ch=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[ch]));
const sleep=ms=>new Promise(resolve=>setTimeout(resolve,ms));
let active=false;
function setStatus(message){statusNode.textContent=message;}
function renderProgress(job){
 const wrap=byId("futures-job-progress");wrap.hidden=false;
 byId("futures-job-state").textContent=String(job.state||"unknown").toUpperCase();
 const p=job.progress&&typeof job.progress==="object"?job.progress:{};
 byId("futures-job-stage").textContent=p.stage||p.current_stage||"Checkpoint not reported";
 const done=Number(p.completed),total=Number(p.total);
 byId("futures-job-count").textContent=Number.isFinite(done)&&Number.isFinite(total)?done+" / "+total:"Not reported";
}
function renderSummary(summary){
 const node=byId("futures-job-summary");node.hidden=false;
 const values=[["BUY",summary.buy_count],["SELL",summary.sell_count],["WAIT",summary.wait_count],["Unavailable",summary.unavailable_count]];
 node.innerHTML=values.map(([label,value])=>'<div><span>'+label+'</span><strong>'+esc(value??"—")+'</strong></div>').join("");
}
function renderResults(report){
 const signal=report&&report.signals&&typeof report.signals==="object"?report.signals:{};
 const results=Array.isArray(signal.results)?signal.results:[];
 if(!results.length){rowsNode.innerHTML='<tr><td class="empty" colspan="6">The completed report contains no symbol rows. No signal is inferred.</td></tr>';return;}
 rowsNode.innerHTML=results.map(item=>{
  const symbol=String(item.symbol||"").toUpperCase();
  const label=item.signal_status==="unavailable"?"UNAVAILABLE":String(item.signal||"WAIT").toUpperCase();
  const evidence=Array.isArray(item.reasons)?item.reasons.join("; "):"";
  const volume=item.quote_volume_24h;
  const volumeText=volume===null||volume===undefined?"—":Number.isFinite(Number(volume))?new Intl.NumberFormat("en-US",{notation:"compact",maximumFractionDigits:2}).format(Number(volume)):"—";
  return '<tr><td class="pair">'+esc(symbol)+'</td><td><b>'+esc(label)+'</b></td><td>'+esc(item.signal_status||"unknown")+'</td><td>'+esc(volumeText)+'</td><td>'+esc(evidence||"No reason details returned")+'</td><td><button type="button" class="outline futures-job-inspect" data-symbol="'+esc(symbol)+'">Inspect contract</button></td></tr>';
 }).join("");
 rowsNode.querySelectorAll(".futures-job-inspect").forEach(button=>button.addEventListener("click",()=>{
  const symbol=button.dataset.symbol;
  const field=byId("futures-symbol"),load=byId("futures-run");
  if(field)field.value=symbol;
  if(load){load.click();byId("futures-research")?.scrollIntoView({behavior:"smooth",block:"start"});}
 }));
}
async function requestJson(url,options){
 const response=await fetch(url,{cache:"no-store",credentials:"same-origin",...(options||{}),headers:{Accept:"application/json",...(options&&options.headers||{})}});
 let body={};try{body=await response.json();}catch(_){}
 if(!response.ok){
  const detail=body.detail;
  const message=detail&&typeof detail==="object"?(detail.message||detail.error):detail;
  const error=new Error(message||("Request failed (HTTP "+response.status+")"));error.status=response.status;throw error;
 }
 return body;
}
async function watchJob(job){
 const scanId=job.scan_id;
 if(!scanId)throw new Error("The server did not return a scan ID.");
 const statusUrl=job.status_url||("/api/v1/scanner/scans/"+encodeURIComponent(scanId));
 const deadline=Date.now()+8*60*1000;
 while(Date.now()<deadline){
  const current=await requestJson(statusUrl);
  renderProgress(current);
  if(current.state==="completed"){
   const report=await requestJson("/api/v1/scanner/scans/"+encodeURIComponent(scanId)+"/result");
   renderSummary(current.result_summary||{});
   renderResults(report);
   setStatus("Scan completed · "+(current.completed_at||"completion time unavailable")+" · labels are research-only; live provider verification is not implied.");
   return;
  }
  if(current.state==="failed"||current.state==="cancelled"){
   setStatus("Scan "+current.state+": "+(current.error||current.error_code||"No error detail returned."));
   return;
  }
  setStatus("Scan "+current.state+" · showing persisted worker checkpoint; polling only because you started this scan.");
  await sleep(2500);
 }
 setStatus("Status polling timed out after 8 minutes. The job may still be running; start no duplicate scan. Refresh the page only when you are ready to check it again.");
}
startButton.addEventListener("click",async()=>{
 if(active)return;
 active=true;startButton.disabled=true;startButton.textContent="Starting…";
 rowsNode.innerHTML='<tr><td class="empty" colspan="6">Waiting for scan results. No placeholder signals are displayed.</td></tr>';
 const query=new URLSearchParams({
  max_pairs:String(byId("futures-job-max").value),
  candle_limit:String(byId("futures-job-candles").value),
  request_weight_budget:String(byId("futures-job-budget").value),
  benchmark_symbol:"BTCUSDT"
 });
 try{
  setStatus("Submitting a manual owner-only USD-M Futures scan request…");
  const job=await requestJson("/api/v1/scanner/futures/scan?"+query.toString(),{
   method:"POST",headers:{"Idempotency-Key":"futures-dashboard-"+Date.now()}
  });
  renderProgress(job);
  await watchJob(job);
 }catch(error){
  setStatus("Futures scan not available: "+String(error.message||error)+" No BUY/SELL result has been assumed.");
  if(error.status===503)rowsNode.innerHTML='<tr><td class="empty" colspan="6">Scanner/provider gate is closed. No scan was performed.</td></tr>';
 }finally{
  active=false;startButton.disabled=false;startButton.textContent="Start Futures scan ↗";
 }
});
})();