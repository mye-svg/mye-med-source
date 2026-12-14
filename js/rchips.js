/* Source-type chips with counters on the chapter cards. Counts come from what the card
   actually shows plus the pack index; every chip filters the rows in that card. */
(function(){
 function ar(){try{return (document.documentElement.lang||'ar')!=="en"}catch(e){return true}}
 function T(a,e){return ar()?a:e}
 var CSS=".rchips{display:flex;flex-wrap:wrap;gap:6px;margin:6px 0 4px}"+
  ".rchip{font-size:11.5px;line-height:1;padding:5px 9px;border-radius:999px;border:1px solid rgba(255,255,255,.18);background:transparent;color:inherit;opacity:.75;cursor:pointer}"+
  ".rchip.on{opacity:1;border-color:rgba(180,255,60,.55);background:rgba(180,255,60,.12)}"+
  ".rchip b{font-weight:600;opacity:.8;margin-inline-start:4px}";
 function css(){if(document.getElementById("rchips-css"))return;var s=document.createElement("style");s.id="rchips-css";s.textContent=CSS;document.head.appendChild(s)}
 function parseGo(el){try{var v=el.getAttribute("data-go");return v?JSON.parse(v):null}catch(e){return null}}
 function tag(card){
  var btns=card.querySelectorAll("button");
  for(var i=0;i<btns.length;i++){
   var b=btns[i];if(b.getAttribute("data-rt"))continue;
   if(b.hasAttribute("data-readpdf")||b.hasAttribute("data-dlpdf")){b.setAttribute("data-rt","pdf");continue}
   var g=parseGo(b);
   if(g&&g.p==="lesson")b.setAttribute("data-rt","lesson");
   else if(g&&g.p==="spdf")b.setAttribute("data-rt","pdf");
  }
  var links=card.querySelectorAll("a[href]");
  for(var j=0;j<links.length;j++){if(!links[j].getAttribute("data-rt"))links[j].setAttribute("data-rt","video")}
  var pk=card.querySelectorAll(".pkline");
  for(var k=0;k<pk.length;k++){if(!pk[k].getAttribute("data-rt"))pk[k].setAttribute("data-rt","pack")}
 }
 function counts(card){
  var c={all:0,lesson:0,pdf:0,video:0,pack:0};
  var els=card.querySelectorAll("[data-rt]");
  for(var i=0;i<els.length;i++){var t=els[i].getAttribute("data-rt");if(c[t]!=null){c[t]++;c.all++}}
  return c;
 }
 function apply(card,kind){
  var els=card.querySelectorAll("[data-rt]");
  for(var i=0;i<els.length;i++){
   var t=els[i].getAttribute("data-rt");
   els[i].style.display=(kind==="all"||t===kind)?"":"none";
  }
  var rows=card.querySelectorAll(".lbtns");
  for(var r=0;r<rows.length;r++){
   var kids=rows[r].querySelectorAll("[data-rt]"),vis=0;
   for(var q=0;q<kids.length;q++){if(kids[q].style.display!=="none")vis++}
   rows[r].style.display=(kids.length&&!vis)?"none":"";
  }
 }
 function build(card,qn){
  if(card.getAttribute("data-rchips"))return;
  var c=counts(card);
  if(c.all<3){card.setAttribute("data-rchips","1");return}
  card.setAttribute("data-rchips","1");
  var box=document.createElement("div");box.className="rchips";
  var defs=[["all",T("الكل","All"),c.all],["lesson",T("الدروس","Lessons"),c.lesson],["pdf",T("الملفات","Files"),c.pdf],["video",T("الفيديو","Video"),c.video],["pack",T("الحزم","Packs"),c.pack]];
  for(var i=0;i<defs.length;i++){
   var d=defs[i];if(d[0]!=="all"&&!d[2])continue;
   var b=document.createElement("button");b.type="button";b.className="rchip"+(d[0]==="all"?" on":"");
   b.setAttribute("data-rk",d[0]);
   b.textContent=d[1];
   var n=document.createElement("b");n.textContent=d[2];b.appendChild(n);
   b.onclick=function(ev){ev.preventDefault();ev.stopPropagation();
    var kind=this.getAttribute("data-rk");
    var bs=box.querySelectorAll(".rchip");for(var z=0;z<bs.length;z++)bs[z].classList.toggle("on",bs[z]===this);
    apply(card,kind);
   };
   box.appendChild(b);
  }
  if(qn){
   var q=document.createElement("span");q.className="rchip";q.style.cursor="default";q.style.opacity=".75";
   q.textContent=T("أسئلة","Questions");
   var qb=document.createElement("b");qb.textContent=qn;q.appendChild(qb);
   box.appendChild(q);
  }
  var host=card.querySelector(".lpin")||card;
  host.insertBefore(box,host.firstChild);
 }
 var IDXP=null,IDXD=null;
 function idx(){if(!IDXP){try{IDXP=window.packIndex?window.packIndex():Promise.resolve(null)}catch(e){IDXP=Promise.resolve(null)}IDXP.then(function(d){IDXD=d||null}).catch(function(){});return IDXP}return IDXP}
 function subjOf(card){
  var b=card.querySelector("button[data-go]");
  var g=parseGo(b);return g&&g.s?String(g.s):""
 }
 function qcount(card,subj,ch){
  try{
   if(!IDXD)return 0;
   var chs=((IDXD.subjects||{})[subj]||{}).chapters||{};
   var pdef=chs[String(ch)];if(!pdef||!pdef.parts)return 0;
   var t=0;for(var k in pdef.parts){var b=pdef.parts[k]&&pdef.parts[k].bank;if(b&&b.items)t+=+b.items||0}
   return t;
  }catch(e){return 0}
 }
 function syncQ(){
  try{
   if(!IDXD)return;
   var cards=document.querySelectorAll("#tab-lessons .lcard[data-rchips]");
   for(var i=0;i<cards.length;i++){
    var card=cards[i],box=card.querySelector(".rchips");if(!box)continue;
    var subj=subjOf(card),ch=card.getAttribute("data-ch")||String(i+1);
    var n=qcount(card,subj,ch);
    var ex=box.querySelector("[data-rq]");
    if(n>0){
     if(!ex){
      ex=document.createElement("span");ex.className="rchip";ex.setAttribute("data-rq","1");
      ex.style.cursor="default";ex.style.opacity=".75";ex.textContent=T("أسئلة","Questions");
      var b=document.createElement("b");b.textContent=n;ex.appendChild(b);
      box.appendChild(ex);
     }else{var bb=ex.querySelector("b");if(bb)bb.textContent=n}
    }else if(ex){ex.parentNode.removeChild(ex)}
   }
  }catch(e){}
 }
 function run(){
  try{
   css();
   var cards=document.querySelectorAll("#tab-lessons .lcard");
   if(!cards.length)return;
   idx();
   syncQ();
   for(var i=0;i<cards.length;i++){
    var card=cards[i];
    tag(card);
    if(card.getAttribute("data-rchips"))continue;
    build(card,0);
   }
   syncQ();
  }catch(e){}
 }
 var t=null;
 function soon(){clearTimeout(t);t=setTimeout(run,120);setTimeout(run,500);setTimeout(run,1400)}
 try{new MutationObserver(soon).observe(document.documentElement,{childList:true,subtree:true})}catch(e){}
 document.addEventListener("click",soon,true);
 if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",function(){run();setInterval(run,1200)});else{run();setInterval(run,1200)}
})();
