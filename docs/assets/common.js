/* NET Pulse shared helpers (plain globals; no build step). */
const $=id=>document.getElementById(id);
const esc=s=>String(s).replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
const dayNum=d=>Math.floor(Date.parse(d)/864e5);
const days=(a,b)=>dayNum(b)-dayNum(a);
const fmtDate=(d,o={month:"short",day:"numeric"})=>new Date(d+"T00:00:00Z").toLocaleDateString("en-US",{...o,timeZone:"UTC"});

/* ---- sport state: hash first token > localStorage > men ---- */
function getSport(){
  const t=decodeURIComponent(location.hash.slice(1)).split("|")[0];
  return ["men","women"].includes(t)?t:(localStorage.getItem("np.sport")||"men");
}
function saveSport(s){try{localStorage.setItem("np.sport",s)}catch(e){}}
async function loadSport(s){return fetch(`data/${s}.json`,{cache:"no-cache"}).then(r=>r.json())}

/* ---- header ---- */
const NAV=[["index.html","Dashboard","dashboard"],["reports.html","Reports","reports"]];
function renderShell(active){
  $("topbar").innerHTML=`<div class="topbar-in"><div class="brand"><b>NET Pulse</b><small>College Basketball Résumé Tracker</small></div>
    <nav class="nav">${NAV.map(([h,l,k])=>`<a href="${h}" class="${k===active?"on":""}">${l}</a>`).join("")}</nav></div>`;
}
function livePill(d){
  const t=d.generated_at?new Date(d.generated_at).toLocaleString("en-US",{month:"short",day:"numeric",hour:"numeric",minute:"2-digit"}):"";
  return `<span class="pill"><i></i>Live · through ${fmtDate(d.dates.at(-1))}${t?` · updated ${t}`:""}</span>`;
}

/* ---- data helpers ---- */
function current(d){
  const L=d.dates.length-1;
  return Object.entries(d.teams).filter(([,t])=>t.ranks[L]!=null).map(([name,t])=>({name,conf:t.conf,rank:t.ranks[L],t}));
}
// index of the snapshot at least N days before the latest (earliest if history is shorter)
function baseIndex(d,n){
  const L=d.dates.length-1; let best=0;
  for(let i=0;i<L;i++) if(days(d.dates[i],d.dates[L])>=n) best=i;
  return best;
}
const delta=v=>v==null?'<span class="muted">–</span>':v>0?`<span class="up">▲ ${v}</span>`:v<0?`<span class="down">▼ ${-v}</span>`:'<span class="muted">0</span>';
const chg=(t,b,L)=>t.ranks[b]==null||t.ranks[L]==null?null:t.ranks[b]-t.ranks[L]; // positive = improved

/* ---- monogram tiles (stand-in for logos) ---- */
const TILE_COLORS=["#e8590c","#c92a2a","#1c7ed6","#2b8a3e","#7048e8","#0b7285","#a61e4d","#343a40","#d9480f","#1864ab","#5f3dc4","#087f5b"];
function initials(name){
  const w=name.replace(/[().&']/g,"").split(/[\s-]+/).filter(x=>x&&!/^(of|the|at)$/i.test(x));
  return w.length<2?(w[0]||"?")[0].toUpperCase():(w[0][0]+w[1][0]).toUpperCase();
}
function hashIdx(s){let h=0;for(const c of s)h=(h*31+c.charCodeAt(0))>>>0;return h%TILE_COLORS.length}
// deterministic color; `taken` lets a set of teams on one chart avoid collisions
function teamColor(name,taken=[]){
  let i=hashIdx(name);
  for(let k=0;k<TILE_COLORS.length&&taken.includes(TILE_COLORS[i]);k++) i=(i+1)%TILE_COLORS.length;
  return TILE_COLORS[i];
}
const mono=(name,size="m",color)=>`<span class="mono ${size}" style="background:${color||teamColor(name)}">${esc(initials(name))}</span>`;

/* ---- sparkline: ranks over time, improvement draws upward ---- */
function spark(ranks,color){
  const pts=ranks.map((r,i)=>[i,r]).filter(p=>p[1]!=null);
  if(pts.length<2)return "";
  const lo=Math.min(...pts.map(p=>p[1])),hi=Math.max(...pts.map(p=>p[1])),W=64,H=22,sp=Math.max(hi-lo,1);
  const x=i=>2+(W-4)*i/(ranks.length-1), y=r=>2+(H-4)*(r-lo)/sp;
  return `<svg class="spark" viewBox="0 0 ${W} ${H}"><polyline fill="none" stroke="${color}" stroke-width="1.8" stroke-linejoin="round" points="${pts.map(p=>x(p[0]).toFixed(1)+","+y(p[1]).toFixed(1)).join(" ")}"/></svg>`;
}

/* ---- "Today at a Glance": templated sentences over snapshot diffs ---- */
const wl=r=>{const m=/(\d+)-(\d+)/.exec(r||"");return m?[+m[1],+m[2]]:null};
function teamSentence(d,name,b){
  const L=d.dates.length-1,t=d.teams[name],c=chg(t,b,L),rank=t.ranks[L];
  if(rank==null)return null;
  const spots=n=>`${n} spot${n>1?"s":""}`;
  let s=!c?`<b>${esc(name)}</b> holds at NET ${rank}`:`<b>${esc(name)}</b> ${c>0?"climbs":"drops"} ${spots(Math.abs(c))} to NET ${rank}`;
  const a=wl(t.records[b]),z=wl(t.records[L]);
  const bits=[];
  if(a&&z&&(z[0]+z[1])>(a[0]+a[1])) bits.push(`going ${z[0]-a[0]}-${z[1]-a[1]} since ${fmtDate(d.dates[b])}`);
  const qa=t.quads[b],qz=t.quads[L];
  if(qa&&qz){
    const w1=wl(qz[0])[0]-wl(qa[0])[0], l3=wl(qz[2])[1]-wl(qa[2])[1], l4=wl(qz[3])[1]-wl(qa[3])[1];
    if(w1>0) bits.push(`adding ${w1} Quad 1 win${w1>1?"s":""}`);
    if(l3>0) bits.push(`with ${l3} Quad 3 loss${l3>1?"es":""}`);
    if(l4>0) bits.push(`with ${l4} Quad 4 loss${l4>1?"es":""}`);
  }
  return s+(bits.length?", "+bits.join(", "):"")+".";
}
function glance(d,picked,n=7){
  const L=d.dates.length-1,b=baseIndex(d,n),out=[];
  const pk=picked.filter(p=>d.teams[p]&&d.teams[p].ranks[L]!=null)
    .sort((x,y)=>Math.abs(chg(d.teams[y],b,L)||0)-Math.abs(chg(d.teams[x],b,L)||0)).slice(0,2);
  pk.forEach(p=>{const s=teamSentence(d,p,b);if(s)out.push(s)});
  const rows=current(d).map(r=>({...r,c:chg(r.t,b,L)})).filter(r=>r.c!=null);
  if(rows.length){
    const up=rows.reduce((a,r)=>r.c>a.c?r:a), dn=rows.reduce((a,r)=>r.c<a.c?r:a);
    out.push(`Biggest riser: <b>${esc(up.name)}</b> (▲ ${up.c} to NET ${up.rank}). Biggest faller: <b>${esc(dn.name)}</b> (▼ ${-dn.c} to NET ${dn.rank}).`);
  }
  return out;
}
