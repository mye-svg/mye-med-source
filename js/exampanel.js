/* Performance panel + spaced wrong-answer review for the question bank.
   Reads the app's own practice history (localStorage.mmQB / mmQBF) and keeps a
   1 / 3 / 7 day review schedule in mmRV. Nothing here writes to app data. */
(function(){
 function ar(){try{return (document.documentElement.lang||"ar")!=="en"}catch(e){return true}}
 function T(a,e){return ar()?a:e}
 function ls(k,d){try{var v=localStorage[k];return v?JSON.parse(v):d}catch(e){return d}}
 function save(k,v){try{localStorage[k]=JSON.stringify(v)}catch(e){}}
 var DAY=86400000, STEPS=[1,3,7];
 var CSS=".epcard{margin:10px 0}"+
  ".epgrid{display:grid;grid-template-columns:repeat(4,1fr);gap:6px;margin:8px 0}"+
  ".epk{background:rgba(255,255,255,.04);border:1px solid rgba(255,255,255,.10);border-radius:10px;padding:8px;text-align:center}"+
  ".epk b{display:block;font-size:17px}"+
  ".epk small{font-size:10.5px;opacity:.7}"+
  ".eprow{border-top:1px solid rgba(255,255,255,.10);padding:8px 0;font-size:12.5px}"+
  ".epq{font-weight:600;margin-bottom:2px}"+
  ".epa{font-size:11.5px;opacity:.8}"+
  ".epbtn{font-size:11.5px;padding:4px 10px;border-radius:8px;border:1px solid rgba(255,255,255,.22);background:transparent;color:inherit;cursor:pointer;margin-top:4px}";
 function css(){if(document.getElementById("ep-css"))return;var s=document.createElement("style");s.id="ep-css";s.textContent=CSS;document.head.appendChild(s)}
 function findQ(id){
  try{
   var it=QBC.keys();
   for(var r=it.next();!r.done;r=it.next()){
    var arr=QBC.get(r.value)||[];
    for(var i=0;i<arr.length;i++){if(String(arr[i].id)===String(id))return arr[i]}
   }
  }catch(e){}
  return null;
 }
 function dueInfo(st,rv){
  var wrong=[],due=0,now=Date.now();
  for(var id in st){
   var e=st[id]||{};
   if(e.r!==0)continue;
   var r=rv[id];
   var d=r&&r.due?r.due:(e.ts||now)+STEPS[0]*DAY;
   if(d<=now)due++;
   wrong.push({id:id,ts:e.ts||0,n:e.n||0,due:d,step:r?r.step:0});
  }
  wrong.sort(function(a,b){return a.due-b.due});
  return {wrong:wrong,due:due};
 }
 function render(box){
  css();
  var st=ls("mmQB",{}),fl=ls("mmQBF",{}),rv=ls("mmRV",{});
  var tot=0,ok=0;
  for(var id in st){tot++;if(st[id]&&st[id].r===1)ok++}
  var d=dueInfo(st,rv);
  var acc=tot?Math.round(ok*100/tot):0;
  var h='<div class="epgrid">'+
   '<div class="epk"><b>'+tot+'</b><small>'+T("اتجاوب","Answered")+'</small></div>'+
   '<div class="epk"><b>'+acc+'%</b><small>'+T("صح","Correct")+'</small></div>'+
   '<div class="epk"><b>'+d.wrong.length+'</b><small>'+T("غلط","Wrong")+'</small></div>'+
   '<div class="epk"><b>'+d.due+'</b><small>'+T("مستحق مراجعة","Due today")+'</small></div>'+
   '</div>';
  if(!d.wrong.length){
   h+='<div class="eprow" style="opacity:.75">'+T("مفيش أسئلة غلط محفوظة لسه. ابدأ تدريب والغلط هيتجمع هنا.","No wrong answers saved yet. Start a practice session and mistakes collect here.")+'</div>';
  }else{
   h+='<div class="eprow" style="opacity:.8;border:0;padding-bottom:0">'+T("جدول المراجعة: ١ ثم ٣ ثم ٧ أيام.","Review schedule: 1, then 3, then 7 days.")+'</div>';
   var shown=0;
   for(var i=0;i<d.wrong.length&&shown<8;i++){
    var w=d.wrong[i];
    var q=findQ(w.id);
    var txt=q?(ar()?(q.qa||q.q):(q.q||q.qa)):("["+String(w.id)+"] "+T("افتح بنك المادة بتاعته لتحميل نص السؤال","open its subject bank to load the question"));
    var ans="";
    if(q){var o=(q.o&&q.o.length)?q.o:q.oa;if(o&&o.length){ans=String(o[typeof q.a==="number"?q.a:0]||"")}}
    var when=new Date(w.due).toLocaleDateString("ar-EG");
    var dueTxt=(w.due<=Date.now())?T("مستحق دلوقتي","due now"):(T("بعد ","in ")+when);
    h+='<div class="eprow"><div class="epq">'+esc(txt)+'</div>'+
       (ans?'<div class="epa">'+T("الصح: ","Correct: ")+esc(ans)+'</div>':'')+
       '<div class="epa">'+esc(dueTxt)+' · '+T("مرات الغلط ","wrong x")+(w.n||1)+'</div>'+
       '<button class="epbtn" data-epok="'+esc(String(w.id))+'">'+T("راجعته ✓","Reviewed ✓")+'</button></div>';
    shown++;
   }
   if(d.wrong.length>shown)h+='<div class="eprow" style="opacity:.6">'+T("وفيه ","and ")+(d.wrong.length-shown)+T(" غيرهم"," more")+'</div>';
  }
  box.innerHTML=h;
  var bs=box.querySelectorAll("[data-epok]");
  for(var b=0;b<bs.length;b++){
   bs[b].onclick=function(ev){ev.preventDefault();ev.stopPropagation();
    var id=this.getAttribute("data-epok");
    var rv2=ls("mmRV",{});var e=rv2[id]||{step:0};
    e.step=Math.min((e.step||0)+1,STEPS.length);
    e.due=Date.now()+(STEPS[Math.min(e.step,STEPS.length-1)]*DAY);
    rv2[id]=e;save("mmRV",rv2);render(box);
   };
  }
 }
 function esc(s){return String(s==null?"":s).replace(/[&<>"]/g,function(c){return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]})}
 function run(){
  try{
   css();
   var pane=document.getElementById("tab-bank");
   if(!pane)return;
   var box=document.getElementById("epcard");
   if(!box){
    var card=document.createElement("div");card.className="card wide epcard";card.id="epcard";
    var h=document.createElement("h3");h.textContent=T("📊 لوحة الأداء","📊 Performance");
    card.appendChild(h);
    var body=document.createElement("div");body.id="epbody";card.appendChild(body);
    pane.insertBefore(card,pane.firstChild);
    box=card;
   }
   var body2=document.getElementById("epbody");
   if(body2)render(body2);
  }catch(e){}
 }
 var t=null;function soon(){clearTimeout(t);t=setTimeout(run,150)}
 try{new MutationObserver(soon).observe(document.documentElement,{childList:true,subtree:true})}catch(e){}
 document.addEventListener("click",soon,true);
 if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",function(){run();setInterval(run,2500)});else{run();setInterval(run,2500)}
})();
