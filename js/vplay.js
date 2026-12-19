/* In-app video player. Embeds YouTube only (never rehosts), labels the source and the
   channel, and degrades to a plain "video unavailable" panel when the embed refuses. */
(function(){
 function ar(){try{return (document.documentElement.lang||"ar")!=="en"}catch(e){return true}}
 function T(a,e){return ar()?a:e}
 function vid(u){
  try{
   var m=/[?&]v=([A-Za-z0-9_-]{6,})/.exec(u);if(m)return m[1];
   m=/youtu\.be\/([A-Za-z0-9_-]{6,})/.exec(u);if(m)return m[1];
   m=/youtube\.com\/embed\/([A-Za-z0-9_-]{6,})/.exec(u);if(m)return m[1];
   m=/youtube\.com\/shorts\/([A-Za-z0-9_-]{6,})/.exec(u);if(m)return m[1];
  }catch(e){}
  return "";
 }
 function list(u){try{var m=/[?&]list=([A-Za-z0-9_-]+)/.exec(u);return m?m[1]:""}catch(e){return ""}}
 var CSS="#vplay{position:fixed;inset:0;z-index:2147483000;background:rgba(0,0,0,.78);display:flex;align-items:center;justify-content:center;padding:10px}"+
  "#vplay .vpbox{width:100%;max-width:860px;background:#0d0d0f;border:1px solid rgba(255,255,255,.14);border-radius:14px;overflow:hidden}"+
  "#vplay .vphd{display:flex;align-items:center;gap:8px;padding:8px 10px}"+
  "#vplay .vptt{font-size:12.5px;flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;opacity:.85}"+
  "#vplay .vpcl{font-size:12px;padding:4px 10px;border-radius:8px;border:1px solid rgba(255,255,255,.22);background:transparent;color:inherit;cursor:pointer}"+
  "#vplay .vpfr{position:relative;width:100%;padding-top:56.25%;background:#000}"+
  "#vplay iframe,#vplay .vpfr>div{position:absolute;inset:0;width:100%;height:100%;border:0}"+
  "#vplay .vpmeta{display:flex;align-items:center;gap:6px;padding:6px 10px;font-size:11px;opacity:.75;flex-wrap:wrap}"+
  "#vplay .vpch{font-weight:600;opacity:.95}"+
  "#vplay .vptag{border:1px solid rgba(255,255,255,.25);border-radius:999px;padding:1px 7px}"+
  "#vplay .vpna{position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:10px;background:#0b0b0d;color:#e8e8e8;font-size:13px;text-align:center;padding:16px}"+
  "#vplay .vpna a{color:inherit;text-decoration:underline;font-size:12px;opacity:.8}";
 function css(){if(document.getElementById("vplay-css"))return;var s=document.createElement("style");s.id="vplay-css";s.textContent=CSS;document.head.appendChild(s)}
 function close(){
  var o=document.getElementById("vplay");if(!o)return;
  try{if(window.__vplayer&&window.__vplayer.destroy)window.__vplayer.destroy()}catch(e){}
  window.__vplayer=null;
  var f=o.querySelector("iframe");if(f)f.src="about:blank";
  o.parentNode.removeChild(o);
  document.removeEventListener("keydown",onkey);
 }
 function onkey(e){if(e.key==="Escape")close()}
 function channel(meta,u){
  try{
   fetch("https://www.youtube.com/oembed?url="+encodeURIComponent(u)+"&format=json",{mode:"cors"}).then(function(r){return r.ok?r.json():null}).then(function(j){
    if(!j||!j.author_name)return;
    var el=meta.querySelector(".vpch");
    if(el){el.textContent=j.author_name;meta.style.display=""}
   }).catch(function(){});
  }catch(e){}
 }
 function open(u,title,chName){
  css();close();
  var id=vid(u);if(!id)return false;
  var l=list(u);
  var o=document.createElement("div");o.id="vplay";
  var box=document.createElement("div");box.className="vpbox";
  var hd=document.createElement("div");hd.className="vphd";
  var tt=document.createElement("div");tt.className="vptt";tt.textContent=title||T("فيديو الدرس","Lesson video");hd.appendChild(tt);
  var cl=document.createElement("button");cl.type="button";cl.className="vpcl";cl.textContent=T("إغلاق ✕","Close ✕");cl.onclick=close;hd.appendChild(cl);
  box.appendChild(hd);
  var meta=document.createElement("div");meta.className="vpmeta";
  var ch=document.createElement("span");ch.className="vpch";ch.textContent=chName||"";meta.appendChild(ch);
  if(!chName)meta.style.display="none";
  var tag=document.createElement("span");tag.className="vptag";tag.textContent=T("من يوتيوب","From YouTube");meta.appendChild(tag);
  box.appendChild(meta);
  var fr=document.createElement("div");fr.className="vpfr";box.appendChild(fr);
  var ft=document.createElement("div");ft.className="vpmeta";
  var a=document.createElement("a");a.href=u;a.target="_blank";a.rel="noopener";a.textContent=T("افتح على يوتيوب ↗","Open on YouTube ↗");
  ft.appendChild(a);box.appendChild(ft);
  o.appendChild(box);document.body.appendChild(o);
  o.onclick=function(e){if(e.target===o)close()};
  document.addEventListener("keydown",onkey);
  if(chName)channel(meta,u);else channel(meta,u);
  var vars={autoplay:1,rel:0,playsinline:1};
  if(l)vars.list=l;
  var mounted=false;
  function plain(){
   if(mounted)return;mounted=true;
   var f=document.createElement("iframe");
   f.src="https://www.youtube.com/embed/"+id+"?autoplay=1&rel=0"+(l?"&list="+l:"");
   f.allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture";
   f.allowFullscreen=true;f.setAttribute("referrerpolicy","strict-origin-when-cross-origin");
   fr.appendChild(f);
  }
  function unavailable(){
   try{if(window.__vplayer&&window.__vplayer.destroy)window.__vplayer.destroy()}catch(e){}
   var box2=document.createElement("div");box2.className="vpna";
   var m=document.createElement("div");m.textContent=T("الفيديو مش متاح حاليًا.","This video is not available right now.");
   var a2=document.createElement("a");a2.href=u;a2.target="_blank";a2.rel="noopener";a2.textContent=T("افتحه على يوتيوب ↗","Open it on YouTube ↗");
   box2.appendChild(m);box2.appendChild(a2);fr.appendChild(box2);
  }
  function api(cb){
   if(window.YT&&window.YT.Player)return cb();
   if(!document.getElementById("ytapi")){
    var s=document.createElement("script");s.id="ytapi";s.src="https://www.youtube.com/iframe_api";document.head.appendChild(s);
    var prev=window.onYouTubeIframeAPIReady;
    window.onYouTubeIframeAPIReady=function(){try{prev&&prev()}catch(e){};cb()};
   }else{
    var n=0,t=setInterval(function(){if(window.YT&&window.YT.Player){clearInterval(t);cb()}else if(++n>20){clearInterval(t);plain()}},250);
   }
  }
  try{
   api(function(){
    try{
     var host=document.createElement("div");fr.appendChild(host);
     window.__vplayer=new window.YT.Player(host,{videoId:id,playerVars:vars,events:{
      onError:function(){unavailable()},
      onReady:function(){mounted=true}
     }});
    }catch(e){plain()}
   });
   setTimeout(function(){if(!mounted&&!fr.querySelector("iframe")&&!fr.querySelector(".vpna"))plain()},4500);
  }catch(e){plain()}
  return true;
 }
 function partLink(key){
  try{
   var P=(typeof PARTLINKS!=="undefined")?PARTLINKS:(window.PARTLINKS||null);
   if(!P||!P[key])return "";
   var arr=P[key];
   for(var i=0;i<arr.length;i++){var u=String(arr[i].u||"");if(u&&!arr[i].q&&vid(u))return u}
   for(var j=0;j<arr.length;j++){var u2=String(arr[j].u||"");if(u2&&vid(u2))return u2}
  }catch(e){}
  return "";
 }
 document.addEventListener("click",function(e){
  try{
   var mb=e.target&&e.target.closest?e.target.closest("[data-mmvid]"):null;
   if(mb){
    var k=mb.getAttribute("data-mmvid")||"";
    var pu=partLink(k);
    if(pu){e.preventDefault();e.stopPropagation();open(pu,T("فيديو الدرس","Lesson video"),"");return}
   }
   var a=e.target&&e.target.closest?e.target.closest("a[href]"):null;
   if(!a)return;
   var u=a.getAttribute("href")||"";
   if(!/youtube\.com|youtu\.be/i.test(u))return;
   if(/[?&]search_query=|youtube\.com\/results/i.test(u))return;
   if(!vid(u))return;
   e.preventDefault();e.stopPropagation();
   open(u,(a.textContent||"").replace(/^[▶🔎]\s*/,"").trim(),a.getAttribute("data-vch")||"");
  }catch(err){}
 },true);
 window.__vplay=open;
})();
