/* MYE_N shared PDF reader component.
   One reader for lessons (spdf/spart), the organized library (mmLib) and USMLE books (mmViewer).
   Needs: window.pdfjsLib (pdf.js 4+/5 build) and mmreader.css.
   Storage is pluggable; the app passes an adapter that writes into the student's account. */
(function(){
"use strict";
/* palette deliberately avoids the two colours the books already print:
   salmon-orange on key terms and pale yellow on "Worked example" bands.
   Legacy keys y/o are aliased so nothing already stored breaks. */
/* twelve colours. The five quick picks sit in the bar; the rest open from the palette button.
   The book already prints salmon-orange on key terms and pale yellow on "Worked example" bands,
   so the two warm colours here are dark enough to tint over those instead of covering them,
   and they carry a lower alpha. Legacy keys y/o point at those same two dark colours. */
var COL_ORDER=["b","g","v","p","t","i","l","r","y","o","n","s"];
var QUICK=["b","g","v","p","t"];
var COLS={b:"#7fbcf7",g:"#7bd88f",v:"#b39ddb",p:"#f49ac1",t:"#4db6ac",
          i:"#6f86e8",l:"#b6d95c",r:"#d1544f",y:"#b58900",o:"#c2410c",n:"#b08968",s:"#9fb0b6"};
var COL_ALPHA={y:0.42,o:0.42};
var ICON={
 palette:'<circle cx="12" cy="12" r="8.5"/><circle cx="9" cy="9" r="1.6" fill="currentColor"/><circle cx="15" cy="9" r="1.6" fill="currentColor"/><circle cx="9" cy="15" r="1.6" fill="currentColor"/>',
 back:'<path d="M15 5l-7 7 7 7"/>',
 bookmark:'<path d="M7 4h10v16l-5-4-5 4z"/>',
 search:'<circle cx="11" cy="11" r="6.5"/><path d="M16 16l4 4"/>',
 toc:'<path d="M9 6h11M9 12h11M9 18h11"/><circle cx="5" cy="6" r="1.2" fill="currentColor"/><circle cx="5" cy="12" r="1.2" fill="currentColor"/><circle cx="5" cy="18" r="1.2" fill="currentColor"/>',
 more:'<circle cx="6" cy="12" r="1.4" fill="currentColor"/><circle cx="12" cy="12" r="1.4" fill="currentColor"/><circle cx="18" cy="12" r="1.4" fill="currentColor"/>',
 moon:'<path d="M20 14.5A8 8 0 0 1 9.5 4 8.2 8.2 0 1 0 20 14.5z"/>',
 note:'<path d="M4 20h3.5L18 9.5 14.5 6 4 16.5z"/><path d="M13 7.5 16.5 11"/>',
 copy:'<rect x="9" y="9" width="11" height="11" rx="2"/><path d="M6 15V6a2 2 0 0 1 2-2h9"/>',
 play:'<path d="M8 5.5v13l11-6.5z"/>',
 pause:'<path d="M8 5v14M16 5v14"/>'
};
function svg(p){return '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'+p+'</svg>';}
function esc(s){return String(s==null?"":s).replace(/[&<>"']/g,function(c){return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c];});}
var AR_RE=/[\u0600-\u06FF\u0750-\u077F\uFB50-\uFDFF\uFE70-\uFEFF]/;

/* ---------- text helpers ---------- */
function nfkc(s){try{return s.normalize("NFKC");}catch(e){return s;}}
function hasArabic(s){return AR_RE.test(s);}
/* Build a searchable string for one page from pdf.js text content, with a char->item map.
   Arabic comes back as presentation forms in visual order, so lines are ordered right-to-left
   and NFKC'd back to base letters; a match is mapped back through the same map to draw it. */
function pageText(tc){
  var items=tc.items.filter(function(it){return it.str&&it.str.length;});
  var lines={},key,i;
  for(i=0;i<items.length;i++){
    var it=items[i], tr=it.transform||[1,0,0,1,0,0];
    key=Math.round(tr[5]*2)/2;                 /* baseline */
    (lines[key]=lines[key]||[]).push({it:it,x:tr[4],y:tr[5],w:it.width||0,h:it.height||Math.abs(tr[3])||10});
  }
  var out={text:"",map:[],rtl:false,items:items};
  var ks=Object.keys(lines).map(Number).sort(function(a,b){return b-a;}); /* top line first */
  ks.forEach(function(k){
    var ln=lines[k], ara=ln.some(function(o){return hasArabic(o.it.str);});
    ln.sort(function(a,b){return ara? b.x-a.x : a.x-b.x;});
    var prev=null, lineStr="";
    ln.forEach(function(o){
      var s=nfkc(o.it.str);
      if(prev){
        var gap=(ara? prev.x-o.x-o.w : o.x-(prev.x+prev.w));
        if(gap>Math.max(1.2,(o.h||10)*0.18)) { lineStr+=" "; out.map.push(null); }
      }
      for(var c=0;c<s.length;c++) out.map.push(o);
      lineStr+=s; prev=o;
      if(ara) out.rtl=true;
    });
    out.text+=lineStr+"\n"; out.map.push(null);
  });
  return out;
}
function findInPage(pt,q){
  if(!pt||!q) return [];
  var hay=pt.text.toLowerCase(), needle=q.toLowerCase(), res=[], i=0;
  while((i=hay.indexOf(needle,i))>=0){
    var a=i,b=i+needle.length, seen=[], seenKeys={};
    for(var c=a;c<b;c++){var o=pt.map[c]; if(o){var k=Math.round(o.x)+"|"+Math.round(o.y)+"|"+Math.round(o.w); if(!seenKeys[k]){seenKeys[k]=1;seen.push(o);}}}
    res.push({at:a,text:pt.text.slice(a,b),items:seen});
    i=b;
  }
  return res;
}
/* a readable snippet around a hit: ~40 characters either side, cut at word boundaries,
   line's own character order kept (the text is already in logical order per line) */
function pageGuard(v){
  if(isFinite(v)) return v;
  try{ console.error("mmr: non-finite page", v, new Error().stack); }catch(e){}
  return 1;
}
function snippet(pt,at,len,S){
  S=S||42;
  var T=pt.text, s=Math.max(0,at-S), e=Math.min(T.length,at+len+S), lead=false, trail=false;
  var nl1=T.lastIndexOf("\n",at-1); if(nl1>=0) s=Math.max(s,nl1+1);
  var nl2=T.indexOf("\n",at+len); if(nl2>=0) e=Math.min(e,nl2);
  if(s>0){
    var i=s; while(i<at && !/\s/.test(T[i])) i++;
    if(i<at){ s=i; lead=true; }
    while(s<at && /\s/.test(T[s])) s++;
  }
  if(e<T.length){
    var j=e; while(j>at+len && !/\s/.test(T[j-1])) j--;
    if(j>at+len){ e=j; trail=true; }
    while(e>at+len && /\s/.test(T[e-1])) e--;
  }
  var clean=function(x){return x.replace(/\s+/g," ");};
  return { pre:(lead?"… ":"")+clean(T.slice(s,at)),
           hit:clean(T.slice(at,at+len)),
           post:clean(T.slice(at+len,e))+(trail?" …":"") };
}
function rectsFromItems(items,view){
  var x0=view[0],y0=view[1],x1=view[2],y1=view[3],W=x1-x0,H=y1-y0;
  return items.map(function(o){
    return [ +((o.x-x0)/W).toFixed(4), +((y1-(o.y+(o.h||10)))/H).toFixed(4),
             +((o.w||1)/W).toFixed(4), +(((o.h||10))/H).toFixed(4) ];
  });
}
/* merge fragments that sit on one baseline with a small gap; keep table columns apart */
function mergeRects(rs){
  if(!rs.length) return rs;
  var rows={};
  rs.forEach(function(r){
    var k=Math.round(r[1]*200)/200;
    (rows[k]=rows[k]||[]).push(r);
  });
  var out=[];
  Object.keys(rows).forEach(function(k){
    var row=rows[k].slice().sort(function(a,b){return a[0]-b[0];});
    var cur=row[0].slice();
    for(var i=1;i<row.length;i++){
      var r=row[i], gap=r[0]-(cur[0]+cur[2]);
      if(gap < 0.6*Math.max(r[3],cur[3])){
        cur[2]=Math.max(cur[0]+cur[2], r[0]+r[2])-cur[0];
        cur[3]=Math.max(cur[3],r[3]);
        cur[1]=Math.min(cur[1],r[1]);
      } else { out.push(cur); cur=r.slice(); }
    }
    out.push(cur);
  });
  return out;
}

/* ---------- default store (device only; the app swaps in the account store) ---------- */
function localStore(key){
  var K=key||"mmAnn1";
  function read(){try{return JSON.parse(localStorage.getItem(K)||"")||{v:1,ann:{},bm:{},pos:{}};}catch(e){return {v:1,ann:{},bm:{},pos:{}};}}
  function write(s){try{localStorage.setItem(K,JSON.stringify(s));}catch(e){}}
  return {
    load:read, save:write,
    set:function(docKey,list){var s=read();s.ann[docKey]=list;write(s);},
    bookmark:function(docKey,pages){var s=read();s.bm[docKey]=pages;write(s);},
    position:function(docKey,p){var s=read();s.pos[docKey]=p;write(s);}
  };
}

/* ---------- the reader ---------- */
function Reader(opts){
  var self=this;
  this.o=opts||{};
  this.pdfjs=this.o.pdfjs||window.pdfjsLib;
  this.docKey=this.o.docKey||"doc";
  this.store=this.o.store||localStore(this.o.storeKey);
  this.state=this.store.load();
  this.zoom=1; this.page=1; this.theme=this.o.theme||"light"; this.brightness=1; this.blue=false;
  this.pageCache={}; this.tmpRects=null; this.barRects=null; this.barKind="hl"; this.barCol="b";
  this.speaking=false; this.voice=null;
  this._build();
}
Reader.prototype._ssGuard=function(e){
  /* the app prevents selectstart globally to feel native; inside the reader that
     makes text unselectable, which is the whole feature. Stop it at the root. */
  if(this.el&&this.el.contains(e.target)) e.stopPropagation();
};
Reader.prototype._build=function(){
  var o=this.o, self=this;
  var el=document.createElement("div");
  el.className="mmr"+(o.theme==="dark"?" dark":"");
  el.innerHTML=
   '<div class="mmr-top">'+
     '<button class="mmr-btn" data-a="close">'+svg(ICON.back)+'</button>'+
     '<div class="mmr-tb"><b>'+esc(o.title||"")+'</b><small>'+esc(o.sub||"")+'</small></div>'+
     '<button class="mmr-btn" data-a="bm">'+svg(ICON.bookmark)+'</button>'+
     '<button class="mmr-btn" data-a="search">'+svg(ICON.search)+'</button>'+
     '<button class="mmr-btn" data-a="toc">'+svg(ICON.toc)+'</button>'+
     '<button class="mmr-btn" data-a="more">'+svg(ICON.more)+'</button>'+
   '</div>'+
   '<div class="mmr-stage"><div class="mmr-page"><canvas></canvas><div class="mmr-ann"></div>'+
     '<div class="mmr-text"></div><div class="mmr-blue"></div></div>'+
     '</div>'+
   '<div class="mmr-bar">'+
       '<span style="display:flex;gap:8px;align-items:center">'+
         '<button class="act" data-a="copy">'+svg(ICON.copy)+'</button>'+
         '<button class="act" data-a="note">'+svg(ICON.note)+'</button>'+
         '<button class="act" data-a="st"><span class="gl st">S</span></button>'+
         '<button class="act" data-a="ul"><span class="gl ul">A</span></button>'+
       '</span><span class="sep"></span>'+
       '<span style="display:flex;gap:8px;align-items:center" class="cols">'+
         QUICK.map(function(k){return '<button class="dot" data-col="'+k+'" style="background:'+COLS[k]+'"></button>';}).join("")+
         '<button class="act palt" data-a="cols">'+svg(ICON.palette)+'</button>'+
       '</span>'+
     '</div>'+
   '<div class="mmr-foot">'+
     '<div class="mmr-zoom"><button data-a="zout">−</button><button data-a="zin">+</button></div>'+
     '<div class="mmr-slider"><i></i><b></b></div>'+
     '<button class="mmr-btn mmr-nav" data-a="prev" aria-label="previous page">\u2039</button>'+
     '<div class="mmr-pnum" data-a="jump" title="jump to page" style="cursor:pointer">1 / 1</div>'+
     '<input class="mmr-jump" type="number" inputmode="numeric" min="1" style="display:none;width:64px;padding:2px 6px;border-radius:8px;border:1px solid rgba(127,127,127,.45);background:transparent;color:inherit;font:inherit">'+
     '<button class="mmr-btn mmr-nav" data-a="next" aria-label="next page">\u203a</button>'+
     '<button class="mmr-btn" data-a="theme">'+svg(ICON.moon)+'</button>'+
   '</div>'+
   '<div class="mmr-sheet"></div>';
  document.body.appendChild(el);
  this.el=el;
  var __j2=el.querySelector(".mmr-jump");
  if(__j2){ __j2.addEventListener("change",function(){ var n=parseInt(__j2.value,10); __j2.style.display="none"; if(isFinite(n)&&n>=1) self.goto(n); });
            __j2.addEventListener("blur",function(){ __j2.style.display="none"; });
            __j2.addEventListener("keydown",function(e){ if(e.key==="Enter"){ e.preventDefault(); __j2.blur(); } }); }
  this.stage=el.querySelector(".mmr-stage");
  this.pageEl=el.querySelector(".mmr-page");
  this.cv=el.querySelector("canvas");
  this.annEl=el.querySelector(".mmr-ann");
  this.txtEl=el.querySelector(".mmr-text");
  this.barEl=el.querySelector(".mmr-bar");
  this.sheetEl=el.querySelector(".mmr-sheet");
  this.footEl=el.querySelector(".mmr-foot");
  this._bind();
  /* first open on this device: say that text can be selected. The flag is set when the hint is
     actually shown, not when it is scheduled - the reader can be built twice in a row (the app
     destroys and rebuilds it), and a flag set by the first build would eat the hint for good. */
  setTimeout(function(){
    try{ if(!localStorage.getItem("mmr:hint1") && self.el && self.el.isConnected) self.hint(true); }catch(e){}
  },1400);
  window.addEventListener("selectstart",this._ssGuard.bind(this),true);
};
Reader.prototype._bind=function(){
  var self=this;
  this.el.addEventListener("click",function(e){
    var t=e.target.closest("[data-a],[data-col],[data-page]");
    if(!t) return;
    if(t.dataset.col){ self.barCol=t.dataset.col; self._markCols(); if(self.sheetEl.classList.contains("show")&&self.sheetEl.querySelector(".mmr-pal")) self._closeSheet(); self._createFromSelection("hl"); return; }
    if(t.dataset.page){ self.goto(+t.dataset.page); self._closeSheet(); return; }
    var a=t.dataset.a;
    if(a==="close") self.destroy();
    else if(a==="bm") self.toggleBookmark();
    else if(a==="search") self.openSearch();
    else if(a==="toc") self.openToc();
    else if(a==="cols") self.openColors();
    else if(a==="more") self.openMore();
    else if(a==="theme") self.openThemes();
    else if(a==="zin"){ self.zoom=Math.min(self.zoom+0.25,4); self.render(); }
    else if(a==="zout"){ self.zoom=Math.max(self.zoom-0.25,0.5); self.render(); }
    else if(a==="ul") self._createFromSelection("ul");
    else if(a==="st") self._createFromSelection("st");
    else if(a==="note") self._createFromSelection("hl",true);
    else if(a==="copy") self._copySelection();
    else if(a==="prev") self.goto(self.page-1);
    else if(a==="next") self.goto(self.page+1);
    else if(a==="jump"){ var __j=self.el.querySelector(".mmr-jump"); if(__j){ __j.style.display="inline-block"; __j.value=String(self.page); try{__j.focus(); __j.select&&__j.select();}catch(e){} } }
  });
  this._rsz=null;
  window.addEventListener("resize",function(){
    clearTimeout(self._rsz); self._rsz=setTimeout(function(){ if(self.pdf) self.render(); },200);
  });
  this.stage.addEventListener("mouseup",function(){ setTimeout(function(){ self._afterSelection(); },10); });
  this.stage.addEventListener("touchend",function(){ setTimeout(function(){ self._afterSelection(); },60); });
  /* a long press that starts a selection ends the touch stream with touchcancel, not touchend,
     and dragging the selection handles never fires touchend at all: selectionchange is the only
     event a finger reliably delivers. debounced because it fires on every handle move. */
  this.stage.addEventListener("touchcancel",function(){ setTimeout(function(){ self._afterSelection(); },60); });
  document.addEventListener("selectionchange",this._sc=function(){
    if(!self.el||!self.el.isConnected) return;
    clearTimeout(self._sct);
    self._sct=setTimeout(function(){ self._afterSelection(); },140);
  });
  this.stage.addEventListener("click",function(e){
    if(e.target.closest(".mmr-bar")) return;
    var sel=window.getSelection();
    if(sel&&String(sel).trim().length) return;      /* a selection is a selection, not a tap */
    var hit=self._hitTest(e);
    if(hit) self.openAnnotation(hit);
  });
  document.addEventListener("keydown",this._key=function(e){
    if(e.key==="Escape"){ if(self.sheetEl.classList.contains("show")) self._closeSheet(); else self.destroy(); }
    if(e.key==="ArrowLeft") self.goto(self.page+1);
    if(e.key==="ArrowRight") self.goto(self.page-1);
  });
};
Reader.prototype._markCols=function(){
  var self=this;
  this.el.querySelectorAll(".mmr-bar .dot, .mmr-pal .sw").forEach(function(d){ d.classList.toggle("on", d.dataset.col===self.barCol); });
};

Reader.prototype.open=async function(){
  var self=this;
  this.el.querySelector(".mmr-pnum").textContent="…";
  var buf=this.o.data;
  if(!buf&&this.o.url){ var r=await fetch(this.o.url,{credentials:"same-origin"}); if(!r.ok) throw new Error("http "+r.status); buf=await r.arrayBuffer(); }
  this.pdf=await this.pdfjs.getDocument({data:buf,
    standardFontDataUrl:this.o.standardFontDataUrl||"/pdf5/standard_fonts/",
    cMapUrl:this.o.cMapUrl, cMapPacked:!!this.o.cMapUrl,
    useSystemFonts:this.o.useSystemFonts!==false}).promise;
  var saved=this.state.pos[this.docKey];
  this.page=Math.min(Math.max(1, this.o.startPage||saved||1), this.pdf.numPages);
  this._markBookmark();
  await this.render();
  return this;
};

Reader.prototype._fitScale=async function(p){
  var vp=p.getViewport({scale:1});
  var avail=Math.min(this.stage.clientWidth, window.innerWidth)-28;
  return Math.max(0.2, avail/vp.width);
};

Reader.prototype.render=async function(){
  var self=this, p=await this.pdf.getPage(this.page);
  var fit=await this._fitScale(p);
  var scale=fit*this.zoom;
  var vp=p.getViewport({scale:scale});
  var dpr=this.o.dpr||Math.min(window.devicePixelRatio||1,2.5);
  /* draw every page into a FRESH canvas: pdf.js does not clear the target, and reusing a
     context that has already been drawn into leaves ghosted glyphs at the old metrics */
  var nc=document.createElement("canvas");
  nc.width=Math.round(vp.width*dpr); nc.height=Math.round(vp.height*dpr);
  nc.style.width=vp.width+"px"; nc.style.height=vp.height+"px";
  var ro={canvasContext:nc.getContext("2d"),viewport:vp};
  if(dpr!==1) ro.transform=[dpr,0,0,dpr,0,0];
  await p.render(ro).promise;
  if(this.cv&&this.cv.parentNode===this.pageEl){ this.pageEl.replaceChild(nc,this.cv); }
  else { this.pageEl.insertBefore(nc,this.pageEl.firstChild); }
  this.cv=nc;
  this.cv.style.width=vp.width+"px"; this.cv.style.height=vp.height+"px";
  this.pageEl.style.width=vp.width+"px"; this.pageEl.style.height=vp.height+"px";
  this._scale=scale; this._vp=vp;
  /* text layer */
  this.txtEl.innerHTML="";
  this.txtEl.style.setProperty("--scale-factor",scale);
  this._tl=new this.pdfjs.TextLayer({textContentSource:p.streamTextContent(),container:this.txtEl,viewport:vp});
  await this._tl.render();
  this._applyFilter();
  this._drawAnn();
  this._paintTmp();
  var pn=this.el.querySelector(".mmr-pnum");
  pn.textContent=this.page+" / "+this.pdf.numPages;
  var pct=(this.page-1)/Math.max(1,this.pdf.numPages-1)*100;
  this.el.querySelector(".mmr-slider i").style.width=pct+"%";
  this.el.querySelector(".mmr-slider b").style.right=pct+"%";
  this.stage.scrollTop=0;
  this.state.pos[this.docKey]=this.page; this.store.position(this.docKey,this.page);
  this._markBookmark();
  return this;
};

Reader.prototype._finishRender=function(){
  this._applyFilter(); this._drawAnn(); this._paintTmp();
  this.el.querySelector(".mmr-pnum").textContent=this.page+" / "+this.pdf.numPages;
  return this;
};
Reader.prototype.goto=function(n){ if(!this.pdf) return; n=+n; if(!isFinite(n)){ try{console.error("mmr: goto(non-finite)",n,new Error().stack);}catch(e){} return; } n=Math.min(Math.max(1,n),this.pdf.numPages); if(n===this.page) return; this.page=n; this.render(); };

/* ---------- annotations ---------- */
Reader.prototype.anns=function(){ var pg=pageGuard(this.page); return (this.state.ann[this.docKey]||[]).filter(function(a){return a.p===pg;}); };
Reader.prototype._allAnns=function(){ return this.state.ann[this.docKey]||[]; };
Reader.prototype._save=function(list){ this.state.ann[this.docKey]=list; this.store.set(this.docKey,list); };
Reader.prototype._drawAnn=function(){
  var self=this, el=this.annEl; el.innerHTML="";
  this.anns().forEach(function(a){
    var col=COLS[a.c]||COLS.b;
    (a.r||[]).forEach(function(r){
      var d=document.createElement("i");
      d.className=a.k==="ul"?"ul":a.k==="st"?"st":"hl";
      d.style.left=(r[0]*100)+"%"; d.style.top=(r[1]*100)+"%";
      d.style.width=(r[2]*100)+"%"; d.style.height=(r[3]*100)+"%";
      if(a.k==="hl"){ d.style.background=col; d.style.opacity=String(COL_ALPHA[a.c]||0.55); }
      else { d.style.color=col; }
      el.appendChild(d);
    });
    if(a.n){
      var last=(a.r||[]).slice(-1)[0];
      if(last){
        var b=document.createElement("b"); b.className="note";
        b.style.left="calc("+((last[0]+last[2])*100)+"% - 20px)";
        b.style.top=((last[1]+last[3])*100)+"%";
        b.innerHTML=svg('<path d="M5 6h14v9l-3 3H5z"/>');
        el.appendChild(b);
      }
    }
  });
};
Reader.prototype._hitTest=function(e){
  var box=this.pageEl.getBoundingClientRect();
  var x=(e.clientX-box.left)/box.width, y=(e.clientY-box.top)/box.height;
  var list=this.anns();
  for(var i=list.length-1;i>=0;i--){
    var a=list[i];
    for(var j=0;j<(a.r||[]).length;j++){
      var r=a.r[j];
      if(x>=r[0]-0.01&&x<=r[0]+r[2]+0.01&&y>=r[1]-0.01&&y<=r[1]+r[3]+0.01) return a;
    }
  }
  return null;
};
Reader.prototype._selRects=function(){
  var sel=window.getSelection();
  if(!sel||!sel.rangeCount||!String(sel).trim()) return null;
  var range=sel.getRangeAt(0);
  if(!this.txtEl.contains(range.commonAncestorContainer)) return null;
  var box=this.pageEl.getBoundingClientRect();
  var rs=[].slice.call(range.getClientRects()).filter(function(r){return r.width>1&&r.height>1;})
    .map(function(r){
      return [ +((r.left-box.left)/box.width).toFixed(4), +((r.top-box.top)/box.height).toFixed(4),
               +(r.width/box.width).toFixed(4), +(r.height/box.height).toFixed(4) ];
    });
  if(!rs.length) return null;
  return {rects:mergeRects(rs), text:String(sel).slice(0,400)};
};
Reader.prototype._afterSelection=function(){
  var s=this._selRects();
  if(!s){ this.barEl.classList.remove("show"); return; }
  this.barRects=s.rects; this.barText=s.text;
  /* The bar sits in the band above the foot bar: one fixed place, next to the controls the thumb
     already uses, and never on top of the paragraph that was just selected. */
  var footH=this.footEl?this.footEl.offsetHeight:58;
  this.barEl.style.top="";
  this.barEl.style.bottom=(footH+8)+"px";
  this.barEl.classList.add("show");
  this._markCols();
  this._keepSelectionClear();
};
/* if the selection sits where the bar now is, scroll the page up until it clears it. The bar is
   fixed, the rects are page-relative, so scrolling does not disturb what we stored. */
Reader.prototype._keepSelectionClear=function(){
  if(!this.barRects||!this.barRects.length) return;
  var stageR=this.stage.getBoundingClientRect();
  var pageR=this.pageEl.getBoundingClientRect();
  var barH=this.barEl.offsetHeight||47;
  var limit=stageR.bottom-barH-14;
  var selBottom=Math.max.apply(null,this.barRects.map(function(r){return r[1]+r[3];}));
  var selBottomPx=pageR.top+selBottom*pageR.height;
  if(selBottomPx>limit) this.stage.scrollTop+=(selBottomPx-limit);
};
Reader.prototype._createFromSelection=function(kind,withNote){
  var self=this, rs=this.barRects;
  if(!rs) return;
  var a={ i:"a"+Date.now().toString(36), p:pageGuard(this.page), k:kind, c:this.barCol,
          r:rs, q:(this.barText||"").slice(0,200), t:Date.now() };
  var list=this._allAnns(); list.push(a); this._save(list);
  this.barEl.classList.remove("show");
  try{ window.getSelection().removeAllRanges(); }catch(e){}
  this._drawAnn();
  if(withNote) this.openAnnotation(a,true);
};
Reader.prototype._copySelection=function(){
  var t=this.barText||""; if(!t) return;
  var clean=nfkc(t).replace(/[\u200e\u200f\u202a-\u202e]/g,"").replace(/\s+/g," ").trim();
  var done=function(){ self.toast("اتنسخ"); };
  var self=this;
  if(navigator.clipboard&&navigator.clipboard.writeText) navigator.clipboard.writeText(clean).then(done,done);
  else { try{ var ta=document.createElement("textarea"); ta.value=clean; document.body.appendChild(ta); ta.select(); document.execCommand("copy"); ta.remove(); done(); }catch(e){} }
  this.barEl.classList.remove("show");
};
Reader.prototype.openAnnotation=function(a,isNew){
  var self=this, col=COLS[a.c]||COLS.b;
  this.sheetEl.innerHTML='<div class="mmr-grab"></div>'+
   '<div class="mmr-shh"><span style="width:11px;height:11px;border-radius:3px;background:'+col+';display:inline-block"></span>'+
     '<b>'+(a.k==="ul"?"تسطير":a.k==="st"?"شطب":a.k==="note"?"ملاحظة":"تظليل")+'</b><span>· صفحة '+a.p+'</span></div>'+
   '<textarea class="mmr-ta" placeholder="اكتب ملاحظتك هنا">'+esc(a.n||"")+'</textarea>'+
   '<div class="mmr-row"><button class="mmr-pri" data-x="save">حفظ الملاحظة</button>'+
     '<button class="mmr-sec" data-x="copy">نسخ النص</button>'+
     '<button class="mmr-del" data-x="del">حذف</button></div>';
  this.sheetEl.classList.add("show");
  var ta=this.sheetEl.querySelector(".mmr-ta");
  if(isNew) setTimeout(function(){ ta.focus(); },60);
  this.sheetEl.querySelector('[data-x="save"]').onclick=function(){
    a.n=ta.value.trim(); self._save(self._allAnns()); self._drawAnn(); self._closeSheet();
  };
  this.sheetEl.querySelector('[data-x="copy"]').onclick=function(){
    var t=nfkc(a.q||"").replace(/[\u200e\u200f\u202a-\u202e]/g,"").replace(/\s+/g," ").trim();
    if(navigator.clipboard&&navigator.clipboard.writeText) navigator.clipboard.writeText(t);
    self.toast("اتنسخ");
  };
  this.sheetEl.querySelector('[data-x="del"]').onclick=function(){
    var list=self._allAnns().filter(function(x){return x.i!==a.i;});
    self._save(list); self._drawAnn(); self._closeSheet();
  };
};

/* ---------- bookmarks ---------- */
Reader.prototype._bm=function(){ return this.state.bm[this.docKey]||[]; };
Reader.prototype._markBookmark=function(){
  var on=this._bm().indexOf(this.page)>=0;
  this.el.querySelector('[data-a="bm"]').classList.toggle("on",on);
};
Reader.prototype.toggleBookmark=function(){
  var list=this._bm().slice(), i=list.indexOf(this.page);
  if(i>=0) list.splice(i,1); else list.push(this.page);
  list.sort(function(a,b){return a-b;});
  this.state.bm[this.docKey]=list; this.store.bookmark(this.docKey,list);
  this._markBookmark(); this.toast(i>=0?"اتشالت العلامة":"اتحطت علامة · صفحة "+this.page);
};

/* ---------- search ---------- */
Reader.prototype._pageText=async function(n){
  if(this.pageCache[n]) return this.pageCache[n];
  var p=await this.pdf.getPage(n), tc=await p.getTextContent();
  var pt=pageText(tc); pt.view=p.view; this.pageCache[n]=pt; return pt;
};
Reader.prototype.searchAll=async function(q,onProgress){
  var out=[], n;
  for(n=1;n<=this.pdf.numPages;n++){
    var pt=await this._pageText(n);
    var hits=findInPage(pt,q);
    hits.forEach(function(h){ out.push({page:n,text:h.text,items:h.items,view:pt.view,snip:snippet(pt,h.at,h.text.length)}); });
    if(onProgress&&n%10===0) onProgress(n,this.pdf.numPages,out.length);
    if(out.length>=200) break;
  }
  return out;
};
Reader.prototype.openSearch=function(){
  var self=this;
  this.sheetEl.innerHTML='<div class="mmr-grab"></div>'+
   '<div class="mmr-search">'+svg(ICON.search)+'<input placeholder="ابحث في الدرس…" value="'+esc(this._lastQ||"")+'"></div>'+
   '<div class="mmr-lbl" data-res>اكتب كلمة وابدأ البحث</div><div data-list></div>';
  this.sheetEl.classList.add("show");
  var inp=this.sheetEl.querySelector("input"), list=this.sheetEl.querySelector("[data-list]"),
      lbl=this.sheetEl.querySelector("[data-res]"), t=null;
  inp.focus();
  inp.oninput=function(){
    clearTimeout(t); var q=inp.value.trim(); self._lastQ=q;
    if(q.length<2){ list.innerHTML=""; lbl.textContent="اكتب حرفين على الأقل"; return; }
    lbl.textContent="بيدوّر…";
    t=setTimeout(async function(){
      var hits=await self.searchAll(q,function(n,total,c){ lbl.textContent="بيدوّر… "+n+" / "+total; });
      lbl.textContent=hits.length? hits.length+" نتيجة في "+self.pdf.numPages+" صفحة" : "مفيش نتائج";
      list.innerHTML=hits.slice(0,60).map(function(h,i){
        var sn=h.snip||{pre:"",hit:h.text,post:""};
        return '<div class="mmr-res"><button class="mmr-chip" data-page="'+h.page+'">'+h.page+'</button>'+
               '<p dir="auto">'+esc(sn.pre)+'<em>'+esc(sn.hit)+'</em>'+esc(sn.post)+'</p></div>';
      }).join("");
      self._hits=hits;
      list.querySelectorAll(".mmr-res").forEach(function(row,idx){
        row.onclick=function(){ self._jumpToHit(hits[idx]); };
      });
    },320);
  };
  if(this._lastQ) inp.oninput();
};
Reader.prototype._jumpToHit=function(h){
  var self=this;
  this.page=h.page;
  this.render().then(function(){
    self.tmpRects=rectsFromItems(h.items,h.view);
    self._paintTmp();
    self._closeSheet();
    self.toast("صفحة "+h.page);
  });
};
Reader.prototype._paintTmp=function(){
  var old=this.annEl.querySelectorAll(".tmp"); old.forEach(function(o){o.remove();});
  if(!this.tmpRects) return;
  this.tmpRects.forEach(function(r){
    var d=document.createElement("i"); d.className="tmp hl";
    d.style.left=(r[0]*100)+"%"; d.style.top=(r[1]*100)+"%";
    d.style.width=(r[2]*100)+"%"; d.style.height=(r[3]*100)+"%";
    d.style.background="#ffd54f"; d.style.opacity=".55";
    this.annEl.appendChild(d);
  },this);
};

/* ---------- contents / thumbnails / themes / more ---------- */
Reader.prototype.openToc=async function(){
  var self=this, out=null;
  try{ out=await this.pdf.getOutline(); }catch(e){}
  var html='<div class="mmr-grab"></div><div class="mmr-lbl">الفهرس</div>';
  /* resolve every destination BEFORE drawing the list. a contents row that cannot lead anywhere
     is not shown at all, because a row that does nothing looks exactly like a row that worked. */
  var rows=[];
  if(out&&out.length){
    var flat=[]; (function walk(items,d){ items.forEach(function(it){ flat.push([d,it]); if(it.items&&it.items.length) walk(it.items,d+1); }); })(out,0);
    for(var i=0;i<flat.length;i++){
      var it=flat[i][1], d=it.dest, pg=0;
      try{
        if(typeof d==="string") d=await this.pdf.getDestination(d);
        if(d&&d.length){
          /* a destination's first item is either a page Ref or a plain 0-based index.
             the index form is what this app's own lesson PDFs use, and getPageIndex only
             accepts a Ref, so asking it about a number throws and the entry looked dead. */
          var f=d[0];
          if(typeof f==="number") pg=f+1;
          else if(f&&typeof f==="object") pg=(await this.pdf.getPageIndex(f))+1;
        }
      }catch(e){ pg=0; }
      if(pg>0&&pg<=this.pdf.numPages) rows.push({d:flat[i][0],t:it.title||"",p:pg});
    }
  }
  if(!rows.length) html+='<div class="mmr-item">'+((out&&out.length)?'الفهرس موجود في الملف بس مش بيوصّل لصفحات في النسخة دي':'الملف ملهوش فهرس')+'</div>';
  else html+=rows.map(function(r,i){
    return '<button class="mmr-item" data-toc="'+i+'">'+'—'.repeat(r.d)+' '+esc(r.t)+
      '<span style="margin-inline-start:auto;color:var(--mmr-muted);font-size:11px">ص '+r.p+'</span></button>';
  }).join("");
  html+='<div class="mmr-lbl">صفحات</div><div class="mmr-thumbs" data-thumbs></div>';
  this.sheetEl.innerHTML=html; this.sheetEl.classList.add("show");
  this.sheetEl.querySelectorAll("[data-toc]").forEach(function(b){
    b.onclick=function(){
      var r=rows[+b.dataset.toc];
      if(!r) return;
      self.goto(r.p); self._closeSheet();
    };
  });
  this._thumbs(this.sheetEl.querySelector("[data-thumbs]"));
};
Reader.prototype._thumbs=async function(box){
  var self=this, total=this.pdf.numPages, max=Math.min(total,60);
  for(var n=1;n<=max;n++){
    var p=await this.pdf.getPage(n), vp=p.getViewport({scale:0.22});
    var b=document.createElement("button"); b.dataset.page=n;
    var c=document.createElement("canvas"); c.width=vp.width; c.height=vp.height;
    var s=document.createElement("span"); s.textContent=n;
    b.appendChild(c); b.appendChild(s); box.appendChild(b);
    try{ await p.render({canvasContext:c.getContext("2d"),viewport:vp}).promise; }catch(e){}
    b.onclick=function(){ self.goto(+this.dataset.page); self._closeSheet(); };
    if(n%6===0 && !box.isConnected) return;
  }
};
Reader.prototype.openThemes=function(){
  var self=this;
  this.sheetEl.innerHTML='<div class="mmr-grab"></div><div class="mmr-lbl">وضع القراءة</div>'+
   '<div class="mmr-themes">'+
     '<button data-th="light">نهاري</button><button data-th="sepia">سيپيا</button>'+
     '<button data-th="dark">ليلي</button><button data-th="black">أسود</button></div>'+
   '<div class="mmr-lbl">سطوع الصفحة</div><input class="mmr-range" type="range" min="40" max="130" value="100" data-br>'+
   '<div class="mmr-lbl">فلتر الضوء الأزرق</div><button class="mmr-sec" data-blue>تشغيل / إيقاف</button>'+
   '<div class="mmr-lbl">قراءة صوتية</div><div class="mmr-speak"><button class="big" data-speak>'+svg(ICON.play)+'</button>'+
     '<small data-vinfo>بيقرا بصوت الجهاز</small></div>';
  this.sheetEl.classList.add("show");
  this.sheetEl.querySelectorAll("[data-th]").forEach(function(b){
    b.onclick=function(){ self.setTheme(b.dataset.th); self.sheetEl.querySelectorAll("[data-th]").forEach(function(x){x.classList.toggle("on",x===b);}); };
  });
  this.sheetEl.querySelector("[data-br]").oninput=function(){ self.brightness=this.value/100; self._applyFilter(); };
  this.sheetEl.querySelector("[data-blue]").onclick=function(){ self.blue=!self.blue; self.el.querySelector(".mmr-blue").classList.toggle("on",self.blue); };
  this.sheetEl.querySelector("[data-speak]").onclick=function(){ self.toggleSpeech(this); };
  this.sheetEl.querySelector('[data-th="'+this.theme+'"]').classList.add("on");
};
Reader.prototype.setTheme=function(t){
  this.theme=t;
  this.el.classList.toggle("dark", t==="dark"||t==="black");
  this._applyFilter();
};
Reader.prototype._applyFilter=function(){
  var f=[];
  if(this.theme==="sepia") f.push("sepia(.35)");
  if(this.theme==="dark") f.push("invert(1) hue-rotate(180deg)");
  if(this.theme==="black") f.push("invert(1) hue-rotate(180deg) contrast(1.15) brightness(.85)");
  if(this.brightness!==1) f.push("brightness("+this.brightness+")");
  var v=f.length?f.join(" "):"none";
  this.cv.style.filter=v;
  this.annEl.style.filter=v;
  this.txtEl.style.filter="none";
};
Reader.prototype.openMore=function(){
  var self=this, all=this._allAnns(), bm=this._bm();
  this.sheetEl.innerHTML='<div class="mmr-grab"></div>'+
   '<div class="mmr-lbl">تعليقاتي في هذا الملف ('+all.length+')</div>'+
   (all.length? all.map(function(a){
      return '<button class="mmr-item" data-ann="'+a.i+'">'+svg('<path d="M7 4h10v16l-5-4-5 4z"/>')+
        '<span style="flex:1">صفحة '+a.p+' · '+(a.k==="ul"?"تسطير":a.k==="st"?"شطب":a.k==="note"?"ملاحظة":"تظليل")+' · '+esc((a.q||"").slice(0,40))+'</span></button>';
    }).join("") : '<div class="mmr-item">لسه مفيش تعليقات</div>')+
   '<div class="mmr-lbl">العلامات ('+bm.length+')</div>'+
   (bm.length? '<div class="mmr-row">'+bm.map(function(pg){ return '<button class="mmr-sec" data-bmpage="'+pg+'">صفحة '+pg+'</button>'; }).join("")+'</div>'
     : '<div class="mmr-item">لسه مفيش علامات — دوس علامة الكتاب في الشريط عشان تحفظ الصفحة</div>')+
   '<div class="mmr-lbl">مساعدة</div>'+
   '<div class="mmr-row"><button class="mmr-sec" data-x="hint">إزاي أظلل أو أضيف ملاحظة؟</button></div>'+
   '<div class="mmr-lbl">أدوات الملف</div>'+'<div class="mmr-row"><button class="mmr-sec" data-x="tools">دمج · تقسيم · ضغط · كلمة سر</button></div>'+
   '<div class="mmr-lbl">تصدير</div>'+
   '<div class="mmr-row"><button class="mmr-sec" data-x="json">تصدير التعليقات (JSON)</button>'+
     '<button class="mmr-sec" data-x="txt">تصدير كنص</button></div>'+
   '<div class="mmr-row"><button class="mmr-sec" data-x="share">مشاركة</button></div>';
  this.sheetEl.classList.add("show");
  this.sheetEl.querySelectorAll("[data-ann]").forEach(function(b){
    b.onclick=function(){
      var a=all.filter(function(x){return x.i===b.dataset.ann;})[0];
      if(!a) return; self.page=a.p; self.render().then(function(){ self.openAnnotation(a); });
    };
  });
  this.sheetEl.querySelectorAll("[data-bmpage]").forEach(function(b){
    b.onclick=function(){ self.goto(+b.dataset.bmpage); self._closeSheet(); };
  });
  this.sheetEl.querySelector('[data-x="json"]').onclick=function(){ self.exportJSON(); };
  this.sheetEl.querySelector('[data-x="txt"]').onclick=function(){ self.exportTXT(); };
  this.sheetEl.querySelector('[data-x="share"]').onclick=function(){ self.share(); };
  var tb=this.sheetEl.querySelector('[data-x="tools"]'); if(tb) tb.onclick=function(){ self.openTools(); };
  var hb=this.sheetEl.querySelector('[data-x="hint"]'); if(hb) hb.onclick=function(){ self._closeSheet(); self.hint(); };
};
Reader.prototype.openColors=function(){
  var self=this;
  this.sheetEl.innerHTML='<div class="mmr-grab"></div>'+
   '<div class="mmr-lbl">كل الألوان — '+COL_ORDER.length+'</div>'+
   '<div class="mmr-pal">'+COL_ORDER.map(function(k){
      return '<button class="sw" data-col="'+k+'" style="background:'+COLS[k]+'"></button>';
   }).join("")+'</div>'+
   '<div class="mmr-lbl" style="padding-top:14px">الألوان الدافية (البرتقالي والأصفر) أغمق من طبعة الكتاب عشان العلامة المطبوعة تفضل باينة تحتها.</div>';
  this.sheetEl.classList.add("show");
  this._markCols();
};
Reader.prototype.openTools=function(){
  var self=this;
  this.sheetEl.innerHTML='<div class="mmr-grab"></div>'+
   '<div class="mmr-lbl">أدوات الملف — '+esc(this.o.title||"")+'</div>'+
   '<div class="mmr-item"><span style="flex:1">دمج ملفات<br><small style="color:var(--mmr-muted);font-size:11px">اختار ملفات PDF واطلع ملف واحد</small></span>'+
     '<button class="mmr-sec" data-t="merge">اختار</button></div>'+
   '<div class="mmr-item"><span style="flex:1">تقسيم / استخراج صفحات<br><small style="color:var(--mmr-muted);font-size:11px">من صفحة … لصفحة …</small></span>'+
     '<input class="mmr-mini" data-from type="number" min="1" value="1"><input class="mmr-mini" data-to type="number" min="1" value="'+this.pdf.numPages+'">'+
     '<button class="mmr-sec" data-t="split">نفّذ</button></div>'+
   '<div class="mmr-item"><span style="flex:1">ضغط الملف<br><small style="color:var(--mmr-muted);font-size:11px">تحويل الصفحات لصور بجودة أقل</small></span>'+
     '<button class="mmr-sec" data-t="compress">اضغط</button></div>'+
   '<div class="mmr-item"><span style="flex:1">حماية بكلمة سر<br><small style="color:var(--mmr-muted);font-size:11px">مش متاح لسه — بيتظبط في تحديث قادم</small></span>'+
     '<button class="mmr-sec" data-t="lock" style="opacity:.6">قريباً</button></div>'+
   '<div class="mmr-lbl" data-tinfo></div>';
  this.sheetEl.classList.add("show");
  var info=this.sheetEl.querySelector("[data-tinfo]");
  var lib=function(){ return window.PDFLib; };
  /* every outcome is said out loud. the toast sits over the page, so a message still reaches the
     student when the sheet is not in front of them: a tap must never look like nothing happened. */
  var say=function(m){ try{ if(info) info.textContent=m; }catch(e){} self.toast(m); };
  var need=function(){ say("الأداة دي محتاجة مكتبة كتابة PDF (pdf-lib) تتضاف للتطبيق الأول."); };
  var libReady=async function(){ if(window.PDFLib) return window.PDFLib; try{ if(window.__pdfLib){ say("بنجهّز أداة الـ PDF… لحظة"); await window.__pdfLib(); } }catch(e){} return window.PDFLib||null; };
  var busy=function(b,on){ if(!b) return; if(on){ b.dataset.lbl=b.textContent; b.textContent="…"; b.disabled=true; } else { b.textContent=b.dataset.lbl||b.textContent; b.disabled=false; } };
  var bytes=async function(){ return new Uint8Array(await (await fetch(self.o.url)).arrayBuffer()); };
  this.sheetEl.querySelector('[data-t="merge"]').onclick=async function(ev){
    if(!(await libReady())) return need();
    var btn=ev.currentTarget;
    var inp=document.createElement("input"); inp.type="file"; inp.accept="application/pdf"; inp.multiple=true;
    inp.onchange=async function(){
      busy(btn,true);
      try{
        var out=await lib().PDFDocument.create();
        var files=[].slice.call(inp.files);
        for(var i=0;i<files.length;i++){
          var src=await lib().PDFDocument.load(await files[i].arrayBuffer());
          var pages=await out.copyPages(src,src.getPageIndices());
          pages.forEach(function(p){ out.addPage(p); });
        }
        var b=await out.save();
        self._download(new Blob([b]),"merged-"+Date.now()+".pdf");
        say("تم دمج "+files.length+" ملف.");
      }catch(e){ say("مشكلة في الدمج: "+((e&&e.message)||e)); }
      busy(btn,false);
    };
    inp.click();
  };
  this.sheetEl.querySelector('[data-t="split"]').onclick=async function(ev){
    if(!(await libReady())) return need();
    var btn=ev.currentTarget;
    busy(btn,true);
    try{
      var from=+self.sheetEl.querySelector("[data-from]").value||1;
      var to=+self.sheetEl.querySelector("[data-to]").value||self.pdf.numPages;
      var src=await lib().PDFDocument.load(await bytes());
      var out=await lib().PDFDocument.create();
      var idx=[]; for(var p=from;p<=to;p++) if(p>=1&&p<=src.getPageCount()) idx.push(p-1);
      var pages=await out.copyPages(src,idx); pages.forEach(function(p){ out.addPage(p); });
      self._download(new Blob([await out.save()]),"pages-"+from+"-"+to+".pdf");
      say("تم استخراج "+idx.length+" صفحة.");
    }catch(e){ say("مشكلة في التقسيم: "+((e&&e.message)||e)); }
    busy(btn,false);
  };
  this.sheetEl.querySelector('[data-t="compress"]').onclick=async function(ev){
    if(!(await libReady())) return need();
    var btn=ev.currentTarget;
    busy(btn,true);
    try{
      var src=await lib().PDFDocument.load(await bytes());
      var out=await lib().PDFDocument.create();
      var n=src.getPageCount();
      for(var i=0;i<n;i++){
        /* render with pdf.js: a pdf-lib page has no getViewport and no render, which is why
           this row used to throw on the first page and leave the student with nothing */
        var pjs=await self.pdf.getPage(i+1);
        var vp=pjs.getViewport({scale:1.4});
        var cv=document.createElement("canvas");
        cv.width=Math.round(vp.width); cv.height=Math.round(vp.height);
        await pjs.render({canvasContext:cv.getContext("2d"),viewport:vp}).promise;
        var img=await out.embedJpg(cv.toDataURL("image/jpeg",0.62));
        var base=pjs.getViewport({scale:1});
        var np=out.addPage([base.width,base.height]);
        np.drawImage(img,{x:0,y:0,width:base.width,height:base.height});
        if(info) info.textContent="بضغط… "+(i+1)+" / "+n;
      }
      self._download(new Blob([await out.save()]),"compressed-"+Date.now()+".pdf");
      say("تم الضغط (جودة 62%).");
    }catch(e){ say("مشكلة في الضغط: "+((e&&e.message)||e)); }
    busy(btn,false);
  };
  this.sheetEl.querySelector('[data-t="lock"]').onclick=function(){
    /* pdf-lib cannot encrypt a document yet, so the row says so where the student is looking.
       it used to write that sentence into a sheet that closed on the tap: honest code, silent UI. */
    say("القفل بكلمة سر لسه مش متاح — المكتبة اللي بتبني الـPDF مابتشفّرش لسه. بيتظبط في تحديث قادم.");
  };
};
Reader.prototype.exportJSON=function(){
  var data={doc:this.docKey,title:this.o.title,exported:new Date().toISOString(),items:this._allAnns(),bookmarks:this._bm()};
  this._download(JSON.stringify(data,null,1),"mmr-annotations-"+Date.now()+".json","application/json");
};
Reader.prototype.exportTXT=function(){
  var self=this, lines=["# "+(this.o.title||this.docKey),""];
  this._allAnns().slice().sort(function(a,b){return a.p-b.p;}).forEach(function(a){
    lines.push("## صفحة "+a.p+" — "+(a.k==="ul"?"تسطير":a.k==="st"?"شطب":a.k==="note"?"ملاحظة":"تظليل"));
    if(a.q) lines.push("> "+nfkc(a.q).replace(/\s+/g," ").trim());
    if(a.n) lines.push("ملاحظة: "+a.n);
    lines.push("");
  });
  this._download(lines.join("\n"),"mmr-annotations-"+Date.now()+".txt","text/plain");
};
Reader.prototype._download=function(text,name,mime){
  try{
    var blob=(typeof Blob!=="undefined"&&text instanceof Blob)? text : new Blob([text],{type:(mime||"application/octet-stream")+";charset=utf-8"});
    var a=document.createElement("a"); a.href=URL.createObjectURL(blob); a.download=name;
    document.body.appendChild(a); a.click(); setTimeout(function(){URL.revokeObjectURL(a.href);a.remove();},3000);
    this.toast("اتنزّل الملف");
  }catch(e){ this.toast("التنزيل مش متاح"); }
};
Reader.prototype.share=function(){
  var self=this, text=this._allAnns().map(function(a){return "ص "+a.p+": "+(a.q||"")+(a.n?" — "+a.n:"");}).join("\n");
  if(navigator.share) navigator.share({title:this.o.title||"تعليقاتي",text:text}).catch(function(){});
  else this.toast("المشاركة مش متاحة على الجهاز ده");
};

/* ---------- read aloud (device voices only) ---------- */
Reader.prototype.toggleSpeech=async function(btn){
  var self=this;
  if(!("speechSynthesis" in window)){ this.toast("الجهاز ملهوش صوت قارئ"); return; }
  if(this.speaking){ window.speechSynthesis.cancel(); this.speaking=false; if(btn) btn.innerHTML=svg(ICON.play); return; }
  var vs=window.speechSynthesis.getVoices()||[];
  var local=vs.filter(function(v){return v.localService;});
  if(!local.length){
    var info=this.sheetEl.querySelector("[data-vinfo]");
    if(info) info.textContent="مفيش صوت على الجهاز — مفيش قراءة بدون إنترنت";
    return;                              /* never fall back to a network voice */
  }
  var pt=await this._pageText(this.page);
  var text=nfkc(pt.text).replace(/[\u200e\u200f\u202a-\u202e]/g," ").replace(/\s+/g," ").trim();
  if(!text) return;
  var ar=/[\u0600-\u06FF]/.test(text);
  var voice=local.filter(function(v){return ar? /ar/i.test(v.lang) : /^en/i.test(v.lang);})[0]||local[0];
  this.voice=voice;
  var sents=text.match(/[^.!?؟\n]+[.!?؟]?/g)||[text];
  this.speaking=true; if(btn) btn.innerHTML=svg(ICON.pause);
  var i=0;
  var speakNext=function(){
    if(!self.speaking||i>=sents.length){ self.speaking=false; if(btn) btn.innerHTML=svg(ICON.play); self.tmpRects=null; self._paintTmp(); return; }
    var u=new SpeechSynthesisUtterance(sents[i]); u.voice=voice; u.lang=voice.lang;
    u.onend=function(){ i++; speakNext(); };
    u.onerror=function(){ self.speaking=false; if(btn) btn.innerHTML=svg(ICON.play); };
    window.speechSynthesis.speak(u);
  };
  speakNext();
  var info=this.sheetEl.querySelector("[data-vinfo]");
  if(info) info.textContent="بيقرا بصوت الجهاز: "+voice.name;
};

/* ---------- misc ---------- */
Reader.prototype._closeSheet=function(){ this.sheetEl.classList.remove("show"); this.sheetEl.innerHTML=""; };
Reader.prototype.hint=function(auto){
  var self=this;
  if(!this.el||!this.el.isConnected) return;
  if(auto){ try{ localStorage.setItem("mmr:hint1","1"); }catch(e){} }
  try{ if(this._hintEl) this._hintEl.remove(); }catch(e){}
  var footH=this.footEl?this.footEl.offsetHeight:58;
  var t=document.createElement("div");
  t.className="mmr-hint";
  t.style.bottom=(footH+66)+"px";
  t.innerHTML='<b>عايز تظلل؟</b><span>دوس مطول على أي جملة في الصفحة، وبعدها هيظهر شريط الألوان تحت.</span>';
  t.onclick=function(){ t.remove(); self._hintEl=null; };
  this.el.appendChild(t); this._hintEl=t;
  clearTimeout(this._hintT);
  this._hintT=setTimeout(function(){ try{ t.remove(); }catch(e){} self._hintEl=null; },12000);
};
Reader.prototype.toast=function(m){
  var t=document.createElement("div");
  /* keep the message above an open sheet: a toast that lands under the sheet is the same
     silence in a different place */
  var _b=96;
  try{ if(this.sheetEl&&this.sheetEl.classList.contains("show")) _b=96+Math.round(this.sheetEl.getBoundingClientRect().height); }catch(e){}
  t.style.cssText="position:absolute;left:50%;bottom:"+_b+"px;transform:translateX(-50%);background:#0b2a2e;color:#fff;padding:9px 14px;border-radius:12px;font-size:12.5px;z-index:60";
  t.textContent=m; this.el.appendChild(t); setTimeout(function(){t.remove();},1800);
};
Reader.prototype.destroy=function(){
  try{ window.speechSynthesis&&window.speechSynthesis.cancel(); }catch(e){}
  document.removeEventListener("keydown",this._key);
  if(this._sc) document.removeEventListener("selectionchange",this._sc);
  clearTimeout(this._sct);
  if(this.o.onClose) try{this.o.onClose(this.state);}catch(e){}
  this.el.remove();
};
window.MMReader=Reader;
window.MMReaderUtils={pageText:pageText,findInPage:findInPage,mergeRects:mergeRects,COLS:COLS,localStore:localStore};
})();
