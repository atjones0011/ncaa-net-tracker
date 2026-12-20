/* NET Pulse shared helpers (plain globals; no build step). */
/* Fallbacks for older iOS Safari: Array.at (15.4+) and canvas roundRect (16+). */
if(!Array.prototype.at)Object.defineProperty(Array.prototype,"at",{value:function(i){i=Math.trunc(i)||0;if(i<0)i+=this.length;return this[i]},writable:true,configurable:true});
if(window.CanvasRenderingContext2D&&!CanvasRenderingContext2D.prototype.roundRect)CanvasRenderingContext2D.prototype.roundRect=function(x,y,w,h,r){r=Math.min(r,w/2,h/2);this.moveTo(x+r,y);this.arcTo(x+w,y,x+w,y+h,r);this.arcTo(x+w,y+h,x,y+h,r);this.arcTo(x,y+h,x,y,r);this.arcTo(x,y,x+w,y,r);this.closePath()};
const $=id=>document.getElementById(id);
const esc=s=>String(s).replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
const dayNum=d=>Math.floor(Date.parse(d)/864e5);
const days=(a,b)=>dayNum(b)-dayNum(a);
const fmtDate=(d,o={month:"short",day:"numeric"})=>new Date(d+"T00:00:00Z").toLocaleDateString("en-US",{...o,timeZone:"UTC"});

/* ---- sport state: hash first token > localStorage > men ---- */
function getSport(){
  const t=decodeURIComponent(location.hash.slice(1)).split("|")[0];
  let s=null;try{s=localStorage.getItem("np.sport")}catch(e){}
  return ["men","women"].includes(t)?t:(s||"men");
}
function saveSport(s){try{localStorage.setItem("np.sport",s)}catch(e){}}
async function loadSport(s){await Promise.all([loadColors(),loadRivals(),loadSlugs()]);return fetch(`data/${s}.json`,{cache:"no-cache"}).then(r=>r.json())}
/* ---- school colors: data/colors.json (school -> hex); hash palette is the fallback ---- */
let COLORS=null;
async function loadColors(){
  if(COLORS)return;
  COLORS=await fetch("data/colors.json",{cache:"no-cache"}).then(r=>r.ok?r.json():{}).catch(()=>({}));
}

/* ---- header ---- */
/* Features that are built but switched off. Bubble Watch is paused until we decide what "bubble" means with the
   expanded tournament field (the code stays in reports.html). */
const FEATURES={bubble:false};
const NAV=[["index.html","Dashboard","dashboard"],["rankings.html","Rankings","rankings"],["reports.html","Reports","reports"],["teams.html","Teams","teams"],["compare.html","Compare","compare"],["reports.html#SPORT|conf","Conferences","conf"]];
function renderShell(active){
  $("topbar").innerHTML=`<div class="topbar-in"><div class="brand"><b>NET Pulse</b><small>College Basketball Résumé Tracker</small></div>
    <nav class="nav">${NAV.map(([h,l,k])=>`<a href="${h.replace("SPORT",getSport())}" class="${k===active?"on":""}">${l}</a>`).join("")}</nav></div>`;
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
const teamColor=name=>(COLORS&&COLORS[name])||TILE_COLORS[hashIdx(name)];
const rgb=h=>[1,3,5].map(i=>parseInt(h.slice(i,i+2),16));
const lum=h=>{const [r,g,b]=rgb(h).map(v=>{v/=255;return v<=.03928?v/12.92:Math.pow((v+.055)/1.055,2.4)});return .2126*r+.7152*g+.0722*b};
// very light school colors (yellow, white) vanish on a white page, so darken them for lines and tiles
function lineColor(h){
  let [r,g,b]=rgb(h);
  while(lum("#"+[r,g,b].map(v=>Math.round(v).toString(16).padStart(2,"0")).join(""))>.4){r*=.9;g*=.9;b*=.9}
  return "#"+[r,g,b].map(v=>Math.round(v).toString(16).padStart(2,"0")).join("");
}
const similar=(a,b)=>{const x=rgb(a),y=rgb(b);return Math.hypot(x[0]-y[0],x[1]-y[1],x[2]-y[2])<60};
/* Teams sharing (nearly) the same color get different line styles so they stay distinguishable on one chart. */
const DASHES=[[],[9,5],[2,4],[10,4,2,4]], POINTS=["circle","triangle","rect","rectRot"];
function lineStyles(names){
  const out=[];
  names.forEach(n=>{
    const color=lineColor(teamColor(n)), k=out.filter(o=>similar(o.color,color)).length;
    out.push({color,dash:DASHES[k%4],point:POINTS[k%4]});
  });
  return out;
}
const lineSwatch=s=>`<svg width="30" height="8" viewBox="0 0 30 8" style="vertical-align:middle"><line x1="1" y1="4" x2="29" y2="4" stroke="${s.color}" stroke-width="2.5" stroke-dasharray="${s.dash.join(" ")}" stroke-linecap="round"/></svg>`;
const mono=(name,size="m",color)=>{const bg=color||lineColor(teamColor(name));return `<span class="mono ${size}" style="background:${bg};color:${lum(bg)>.3?"#1b2540":"#fff"}">${esc(initials(name))}</span>`};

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

const teamHref=(sport,name)=>`team.html#${sport}|${encodeURIComponent(name)}`;
const teamLink=(sport,name)=>`<a href="${teamHref(sport,name)}" style="color:inherit;font-weight:600">${esc(name)}</a>`;
const isoDay=v=>new Date(v*864e5).toISOString().slice(0,10);

/* ---- chart.js plugin: colored "Team: rank" pills at the end of each line ---- */
const endLabels={id:"endLabels",afterDatasetsDraw(ch){
  const {ctx}=ch, items=[];
  ch.data.datasets.forEach((ds,i)=>{
    if(ds.noLabel)return;
    const pts=ch.getDatasetMeta(i).data; if(!pts.length)return;
    const p=pts[pts.length-1], raw=ds.data[ds.data.length-1];
    items.push({y:p.y,x:p.x,text:`${ds.label}: ${raw.y}`,color:ds.borderColor});
  });
  items.sort((a,b)=>a.y-b.y);
  for(let i=1;i<items.length;i++) if(items[i].y-items[i-1].y<22) items[i].y=items[i-1].y+22;
  ctx.save(); ctx.font="600 12px -apple-system,Segoe UI,sans-serif"; ctx.textBaseline="middle";
  items.forEach(it=>{
    const w=ctx.measureText(it.text).width+16, x=Math.min(it.x+8,ch.width-w-2);
    ctx.fillStyle=it.color; ctx.beginPath(); ctx.roundRect(x,it.y-10,w,20,6); ctx.fill();
    ctx.fillStyle="#fff"; ctx.fillText(it.text,x+8,it.y+.5);
  });
  ctx.restore();
}};

// Sortable table: cols = [{h, v(row)->sort value, f(row)->html, n:numeric}]
function table(cols,rows,sortCol=0,asc=true){
  const id="t"+Math.random().toString(36).slice(2);
  const draw=()=>{
    const c=cols[sortCol];
    const sorted=[...rows].sort((a,b)=>{
      const x=c.v(a),y=c.v(b);
      if(x==null)return 1; if(y==null)return -1;
      return (x<y?-1:x>y?1:0)*(asc?1:-1);
    });
    const el=$(id); if(!el)return;
    el.innerHTML=`<table><thead><tr>${cols.map((c,i)=>`<th class="${c.n?"n":""}" data-i="${i}">${c.h}${i===sortCol?(asc?" ▲":" ▼"):""}</th>`).join("")}</tr></thead>
      <tbody>${sorted.map(r=>`<tr>${cols.map(c=>`<td class="${c.n?"n":""}">${c.f?c.f(r):esc(c.v(r)??"")}</td>`).join("")}</tr>`).join("")}</tbody></table>`;
    el.querySelectorAll("th").forEach(th=>th.onclick=()=>{const i=+th.dataset.i;asc=i===sortCol?!asc:true;sortCol=i;draw()});
  };
  setTimeout(draw);
  return `<div class="wrap" id="${id}"></div>`;
}


/* ---- team type-ahead (replaces <datalist>, which iOS Safari only shows as a keyboard strip, prefix-only) ----
   items() -> [{name, sub}]. Matches anywhere in the name ignoring punctuation and spaces ("johns" finds St. John's), prefix matches first. Tap/click picks; Enter picks the
   highlighted (default: top) match, so the keyboard's Go/Return key works on a phone. */
function teamPicker({input,list,items,onPick}){
  let shown=[],act=0;
  const close=()=>{list.hidden=true;input.setAttribute("aria-expanded","false")};
  const mark=()=>[...list.children].forEach((li,i)=>li.classList.toggle("on",i===act));
  function draw(){
    const q=input.value.trim().toLowerCase();
    if(!q){close();return}
    const norm=s=>s.toLowerCase().replace(/[^a-z0-9]/g,""),nq=norm(q),all=items(),lc=x=>norm(x.name);
    shown=[...all.filter(x=>lc(x).startsWith(nq)),...all.filter(x=>!lc(x).startsWith(nq)&&lc(x).includes(nq))].slice(0,8);
    act=0;
    list.innerHTML=shown.length?shown.map((x,i)=>`<li role="option" data-i="${i}">${mono(x.name,"s")}<span>${esc(x.name)}</span><small>${esc(x.sub||"")}</small></li>`).join(""):'<li class="none">No matching team</li>';
    list.hidden=false;input.setAttribute("aria-expanded","true");mark();
  }
  const pick=i=>{const x=shown[i];if(!x)return;input.value="";close();onPick(x.name)};
  input.setAttribute("role","combobox");input.setAttribute("aria-autocomplete","list");
  input.addEventListener("input",draw);
  input.addEventListener("focus",draw);
  input.addEventListener("keydown",e=>{
    if(e.key==="ArrowDown"||e.key==="ArrowUp"){if(!shown.length)return;e.preventDefault();act=(act+(e.key==="ArrowDown"?1:-1)+shown.length)%shown.length;mark()}
    else if(e.key==="Enter"){e.preventDefault();pick(act)}
    else if(e.key==="Escape")close();
  });
  list.addEventListener("click",e=>{const li=e.target.closest("li[data-i]");if(li)pick(+li.dataset.i)});
  document.addEventListener("pointerdown",e=>{if(e.target!==input&&!list.contains(e.target))close()});
}

/* ---- game rows from <sport>-games.json: [date, opp, rank, loc, res, ts, os, quad, conf, venue, raw] ---- */
const gm=a=>a?{date:a[0],opp:a[1],rank:a[2],loc:a[3],res:a[4],ts:a[5],os:a[6],q:a[7],conf:a[8],venue:a[9],raw:a[10]}:null;

/* ---- Quad trends: cumulative wins/losses per Quad as the season unfolded (current NET classifies each game) ---- */
const QLAB=["Quad 1","Quad 2","Quad 3","Quad 4"];
let QCHARTS=[];
function destroyQuadCharts(){QCHARTS.forEach(c=>c.destroy());QCHARTS=[]}
function quadSeries(gt){
  const all=gt.games.map(gm), played=all.filter(g=>g.res).sort((a,b)=>a.date<b.date?-1:a.date>b.date?1:0);
  const dates=[...new Set(played.map(g=>g.date))];
  const cum=[0,1,2,3].map(()=>({w:0,l:0})), q=[0,1,2,3].map(()=>({w:[],l:[]}));
  let k=0;
  dates.forEach(d=>{
    while(k<played.length&&played[k].date===d){const g=played[k++];cum[g.q-1][g.res==="W"?"w":"l"]++}
    cum.forEach((x,i)=>{q[i].w.push(x.w);q[i].l.push(x.l)});
  });
  const up=all.filter(g=>!g.res);
  return {dates,q,final:cum,remain:[1,2,3,4].map(n=>up.filter(g=>g.q===n).length)};
}
function drawQuadCharts(el,gt,endDate){
  destroyQuadCharts();
  const S=quadSeries(gt);
  if(!S.dates.length){el.className="";el.innerHTML='<p class="note">No games played yet.</p>';return}
  el.className="qgrid";
  el.innerHTML=[0,1,2,3].map(i=>`<div class="qbox"><div class="qh"><b>${QLAB[i]}</b><span>${S.final[i].w}-${S.final[i].l}</span><small>${S.remain[i]} to play</small></div><div class="qc"><canvas id="qc${i}"></canvas></div></div>`).join("");
  const x0=dayNum(S.dates[0])-1, lastX=dayNum(S.dates.at(-1)), x1=Math.max(lastX,endDate?dayNum(endDate):0);   // run flat to the latest snapshot
  [0,1,2,3].forEach(i=>{
    const pts=k=>{const p=[{x:x0,y:0},...S.dates.map((d,j)=>({x:dayNum(d),y:S.q[i][k][j]}))];if(x1>lastX)p.push({x:x1,y:p.at(-1).y});return p};
    const ds=(label,k,color,dash)=>({label,data:pts(k),borderColor:color,backgroundColor:color,borderWidth:2.5,borderDash:dash,stepped:"before",pointRadius:0,pointHoverRadius:4});
    QCHARTS.push(new Chart($("qc"+i),{type:"line",data:{datasets:[ds("Wins","w","#16a34a",[]),ds("Losses","l","#dc2626",[7,4])]},options:{
      maintainAspectRatio:false,animation:false,interaction:{mode:"index",intersect:false},
      plugins:{legend:{display:false},tooltip:{callbacks:{title:t=>fmtDate(isoDay(t[0].parsed.x)),label:c=>`${c.dataset.label}: ${c.parsed.y}`}}},
      scales:{x:{type:"linear",min:x0,max:x1,ticks:{maxTicksLimit:5,callback:v=>Number.isInteger(v)?fmtDate(isoDay(v)):""},grid:{display:false}},
              y:{beginAtZero:true,suggestedMax:3,ticks:{precision:0,maxTicksLimit:5},grid:{color:"#eef1f7"}}}}}));
  });
}

/* ---- hand-curated rivalries (data/rivalries.csv) and share-page slugs ---- */
let RIVALS=null, SLUGS=null;
async function loadRivals(){if(RIVALS)return;RIVALS=await fetch("data/rivalries.json",{cache:"no-cache"}).then(r=>r.ok?r.json():{}).catch(()=>({}))}
async function loadSlugs(){if(SLUGS)return;SLUGS=await fetch("data/slugs.json",{cache:"no-cache"}).then(r=>r.ok?r.json():{}).catch(()=>({}))}
// the static, link-preview-friendly page for a team; falls back to the current URL if slugs aren't built yet
function shareUrl(sport,name){const s=SLUGS&&SLUGS[sport]&&SLUGS[sport][name];return s?new URL(`t/${sport}/${s}.html`,location.href).href:location.href}

/* ---- related teams: ranking proximity + conference + rivalry/geography ----
   Rivalries are hard to derive at scale, so they come from a small curated list; geography (same city / same state,
   from each team's home arena) and "they play each other outside the conference" fill in the rest. */
function relation(a,b,d,G){
  const L=d.dates.length-1, ta=d.teams[a], tb=d.teams[b];
  const gap=Math.abs(ta.ranks[L]-tb.ranks[L]), sameConf=ta.conf===tb.conf;
  const ha=G&&G.teams[a]&&G.teams[a].home, hb=G&&G.teams[b]&&G.teams[b].home;
  const sameCity=!!(ha&&hb&&ha[1]&&ha[1]===hb[1]&&ha[2]===hb[2]), sameState=!!(ha&&hb&&ha[2]&&ha[2]===hb[2]);
  const rival=!!(RIVALS&&RIVALS[a]&&RIVALS[a].includes(b));
  const meet=!!(G&&G.teams[a]&&G.teams[a].games.some(g=>g[1]===b));
  const score=Math.exp(-gap/12)+(sameConf?.8:0)+(sameCity?.6:sameState?.45:0)+(rival?1.2:0)+(!sameConf&&meet?.35:0);
  const why=[];
  if(rival)why.push("Rival");
  if(sameCity)why.push("Same city");else if(sameState)why.push("In-state");
  if(sameConf)why.push("Same conference");
  if(!sameConf&&meet&&!rival)why.push("Plays them");
  if(gap<=10&&gap>0)why.push(`${gap} spot${gap>1?"s":""} apart`);
  return {score,why,gap,sameConf,geo:sameCity||sameState,rival,meet};
}
function relatedTeams(name,d,G,limit=6,exclude=[]){
  return current(d).filter(r=>r.name!==name&&!exclude.includes(r.name)).map(r=>({...r,rel:relation(name,r.name,d,G)}))
    .sort((a,b)=>b.rel.score-a.rel.score||a.rank-b.rank).slice(0,limit);
}
const whyChips=why=>why.map(w=>`<span class="why">${esc(w)}</span>`).join("");
// Suggestions for a comparison: three lenses, each judged against whichever selected team it relates to most.
function suggestGroups(picked,d,G,per=4){
  const rows=current(d).filter(r=>!picked.includes(r.name)).map(r=>{
    const rels=picked.map(p=>({p,rel:relation(p,r.name,d,G)})), top=[...rels].sort((a,b)=>b.rel.score-a.rel.score)[0];
    return {...r,anchor:top.p,why:top.rel.why,score:top.rel.score,minGap:Math.min(...rels.map(x=>x.rel.gap)),
      confPeer:rels.some(x=>x.rel.sameConf),local:rels.some(x=>x.rel.rival||x.rel.geo)};
  });
  const pick=(f,s)=>rows.filter(f).sort(s).slice(0,per);
  return [
    {title:"Closest in NET",items:pick(()=>true,(a,b)=>a.minGap-b.minGap||a.rank-b.rank)},
    {title:"Same conference",items:pick(r=>r.confPeer,(a,b)=>a.minGap-b.minGap||a.rank-b.rank)},
    {title:"Rivals & in-state",items:pick(r=>r.local,(a,b)=>b.score-a.score||a.rank-b.rank)},
  ].filter(g=>g.items.length);
}
