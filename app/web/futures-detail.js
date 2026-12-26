(function(){
"use strict";
const $=id=>document.getElementById(id);
const match=location.pathname.match(/^\/futures\/([A-Z0-9]{2,16}USDT)$/i);
const symbol=match?match[1].toUpperCase():"";
let interval="1h",requestId=0,lastData=null;
const fmt=v=>Number.isFinite(Number(v))?Number(v).toLocaleString("en-US",{maximumSignificantDigits:8}):"—";
const compact=v=>Number.isFinite(Number(v))?new Intl.NumberFormat("en-US",{notation:"compact",maximumFractionDigits:2}).format(Number(v))+" USDT":"—";
const age=ms=>Number.isFinite(Number(ms))&&Number(ms)>=0?(Number(ms)<60000?Math.round(Number(ms)/1000)+"s":Math.round(Number(ms)/60000)+"m"):"—";
function status(message,warning=false){const el=$("futures-chart-status");el.textContent=message;el.classList.toggle("warning",warning);}
function draw(data){
 const canvas=$("futures-chart"),ctx=canvas.getContext("2d");if(!ctx)throw new Error("Canvas rendering is unavailable.");
 const rect=canvas.getBoundingClientRect(),ratio=Math.min(window.devicePixelRatio||1,2),w=Math.max(320,Math.floor(rect.width)),h=Math.max(220,Math.floor(rect.height));
 canvas.width=Math.round(w*ratio);canvas.height=Math.round(h*ratio);ctx.setTransform(ratio,0,0,ratio,0,0);ctx.clearRect(0,0,w,h);
 const rows=data.candles||[];if(rows.length<2)throw new Error("Fewer than two validated candles were returned.");
 const pad={l:12,r:72,t:18,b:24},high=Math.max(...rows.map(x=>Number(x.high))),low=Math.min(...rows.map(x=>Number(x.low))),span=high-low||1;
 const y=v=>pad.t+(high-Number(v))/span*(h-pad.t-pad.b),step=(w-pad.l-pad.r)/rows.length,body=Math.max(2,step*.58);
 ctx.font="10px system-ui";ctx.lineWidth=1;
 for(let i=0;i<=4;i++){const v=high-span*i/4,yy=y(v);ctx.strokeStyle="#26364b";ctx.beginPath();ctx.moveTo(pad.l,yy);ctx.lineTo(w-pad.r,yy);ctx.stroke();ctx.fillStyle="#9aa9bd";ctx.fillText(fmt(v),w-pad.r+7,yy+3);}
 rows.forEach((c,i)=>{const x=pad.l+i*step+step/2,o=y(c.open),cl=y(c.close),up=Number(c.close)>=Number(c.open);ctx.strokeStyle=up?"#22c58b":"#f16d79";ctx.fillStyle=ctx.strokeStyle;ctx.beginPath();ctx.moveTo(x,y(c.high));ctx.lineTo(x,y(c.low));ctx.stroke();ctx.fillRect(x-body/2,Math.min(o,cl),body,Math.max(1,Math.abs(cl-o)));});
 const ema=period=>{const k=2/(period+1),values=[Number(rows[0].close)];for(let i=1;i<rows.length;i++)values.push(Number(rows[i].close)*k+values[i-1]*(1-k));return values;};
 const drawLine=(values,color)=>{ctx.strokeStyle=color;ctx.lineWidth=1.5;ctx.beginPath();values.forEach((value,i)=>{const x=pad.l+i*step+step/2;if(i===0)ctx.moveTo(x,y(value));else ctx.lineTo(x,y(value));});ctx.stroke();};
 drawLine(ema(20),"#60a5fa");drawLine(ema(50),"#fbbf24");
 const first=new Date(rows[0].open_time),last=new Date(rows[rows.length-1].open_time);ctx.fillStyle="#9aa9bd";ctx.fillText(first.toLocaleString(),pad.l,h-6);ctx.textAlign="right";ctx.fillText(last.toLocaleString(),w-pad.r,h-6);ctx.textAlign="left";
}
function renderTable(rows){
 $("futures-candle-rows").innerHTML=rows.slice(-12).reverse().map(c=>"<tr><td>"+new Date(c.open_time).toISOString().replace("T"," ").replace(".000Z"," UTC")+"</td><td>"+fmt(c.open)+"</td><td>"+fmt(c.high)+"</td><td>"+fmt(c.low)+"</td><td>"+fmt(c.close)+"</td><td>"+fmt(c.volume)+"</td></tr>").join("");
}
async function load(){
 if(!symbol){$("futures-title").textContent="Invalid Futures symbol";status("Use a validated USDT perpetual market symbol.",true);return;}
 const id=++requestId; $("futures-title").textContent=symbol+" · USD-M Futures";
 document.querySelectorAll("[data-interval]").forEach(b=>b.setAttribute("aria-pressed",String(b.dataset.interval===interval)));
 status("Requesting "+interval+" completed Futures candles. No Spot fallback is permitted.");
 try{
  const response=await fetch("/api/v1/futures/"+encodeURIComponent(symbol)+"/candles?interval="+encodeURIComponent(interval),{cache:"no-store",headers:{Accept:"application/json"}});
  const body=await response.json().catch(()=>null);if(id!==requestId)return;
  if(!response.ok){const detail=body?.detail;const message=typeof detail==="string"?detail:detail?.error||detail?.message||"HTTP "+response.status;throw new Error(message+(detail?.retry_after?" Retry-After: "+detail.retry_after:""));}
  if(body?.symbol!==symbol||body?.market_type!=="USD-M Futures USDT perpetual"||body?.timeframe!==interval||!Array.isArray(body?.candles))throw new Error("The API response did not match the requested Futures market and timeframe.");
  lastData=body;draw(body);renderTable(body.candles);
  $("futures-close").textContent=fmt(body.candles.at(-1).close)+" USDT";
  $("futures-volume").textContent=compact(body.quote_volume_24h);
  $("futures-age").textContent=age(body.data_age_ms);
  $("futures-count").textContent=String(body.candle_count);
  const analysis=body.analysis||{};
  $("futures-rsi").textContent=fmt(analysis.rsi_14);
  $("futures-ema20").textContent=fmt(analysis.ema_20);
  $("futures-ema50").textContent=fmt(analysis.ema_50);
  $("futures-macd").textContent=fmt(analysis.macd_histogram);
  const support=(analysis.support_levels||[]).map(fmt).join(", ")||"—";
  const resistance=(analysis.resistance_levels||[]).map(fmt).join(", ")||"—";
  $("futures-provenance").textContent="Source: "+body.source+" · candle close: "+body.source_timestamp+" · received: "+body.received_at+" · age: "+age(body.data_age_ms)+" · "+body.market_type+" · breakout: "+(analysis.breakout||"—")+" · structure: "+(analysis.market_structure||"—")+" · support: "+support+" · resistance: "+resistance+".";
  status("Validated "+body.candle_count+" completed "+interval+" candles for "+symbol+". EMA overlays and RSI/MACD metrics use this same candle window; the displayed close is not a live latest-trade price.");
 }catch(error){if(id!==requestId)return;status("Futures data unavailable: "+error.message+" No Spot or third-party fallback was used.",true);$("futures-candle-rows").innerHTML='<tr><td colspan="6">No verified candles available.</td></tr>';}
}
document.querySelectorAll("[data-interval]").forEach(button=>button.addEventListener("click",()=>{if(interval===button.dataset.interval)return;interval=button.dataset.interval;load();}));
window.addEventListener("resize",()=>{if(lastData)draw(lastData);});
load();
})();