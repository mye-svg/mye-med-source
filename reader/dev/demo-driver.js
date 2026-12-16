/* test driver: opens the reader on a real lesson and walks it into a state for a screenshot */
window.demo=async function(o){
  o=o||{};
  var key=o.key||"spdf:anat/1/1/en";
  var store=MMReaderUtils.localStore("demoStore:"+key);
  if(o.reset) store.save({v:1,ann:{},bm:{},pos:{}});
  var R=new MMReader({pdfjs:window.__pdfjs,url:o.url||"eng.pdf",docKey:key,
     title:o.title||"التشريح — الفصل الأول",sub:o.sub||"جزء 1 — الكتف والإبط",
     dpr:o.dpr,notl:o.notl,store:store,startPage:o.page||3,theme:o.theme||"light",
     standardFontDataUrl:"standard_fonts/"});
  await R.open();
  window.R=R;
  await new Promise(function(r){requestAnimationFrame(function(){setTimeout(r,120);});});
  if(!o.norep) await R.render();
  var sleep=function(ms){return new Promise(function(r){setTimeout(r,ms);});};
  if(o.select){
    await sleep(60);
    var spans=[].slice.call(R.txtEl.querySelectorAll("span"));
    var a=-1,b=-1;
    for(var i=0;i<spans.length;i++){ if(spans[i].textContent.indexOf(o.select)>0||spans[i].textContent.trim().indexOf(o.select.split(" ")[0])>=0){ a=i; break; } }
    if(a>=0){
      var phrase=o.select, need=phrase.length, acc=spans[a].textContent.length, end=a;
      while(acc<need && end+1<spans.length){ end++; acc+=spans[end].textContent.length+1; }
      var r=document.createRange();
      r.setStart(spans[a].firstChild, Math.max(0,spans[a].textContent.indexOf(o.select.split(" ")[0])));
      var last=spans[end], take=Math.min(last.textContent.length, Math.max(1, need-(acc-last.textContent.length)));
      r.setEnd(last.firstChild, take);
      var sel=getSelection(); sel.removeAllRanges(); sel.addRange(r);
      R._afterSelection();
    }
  }
  if(o.anns){
    var list=[];
    o.anns.forEach(function(a,i){
      list.push({i:"a"+i,p:a.p,k:a.k||"hl",c:a.c||"y",r:a.r,q:a.q||"",n:a.n||"",t:Date.now()-i*1000});
    });
    R._save(list); R._drawAnn();
  }
  if(o.noteFor!==undefined){
    var a=R._allAnns()[o.noteFor]; if(a) R.openAnnotation(a,true);
  }
  if(o.search){
    R.openSearch();
    await sleep(30);
    var inp=R.sheetEl.querySelector("input"); inp.value=o.search;
    inp.oninput(); await sleep(2500);
  }
  if(o.probe){
    var probe=async function(opts,label){
      var pdf=await window.__pdfjs.getDocument(Object.assign({data:await (await fetch('eng.pdf')).arrayBuffer()},opts)).promise;
      var pg=await pdf.getPage(3); var vp=pg.getViewport({scale:0.676});
      var c=document.createElement('canvas'); c.width=Math.round(vp.width); c.height=Math.round(vp.height);
      c.style.cssText='position:fixed;left:0;top:0;z-index:99999;border:2px solid red';
      document.body.appendChild(c);
      await pg.render({canvasContext:c.getContext('2d'),viewport:vp}).promise;
      c.dataset.label=label;
    };
    await probe({},'plain');
    // pixel-compare reader canvas against a fresh plain render in the same document
    try{
      var pdf2=await window.__pdfjs.getDocument({data:await (await fetch('eng.pdf')).arrayBuffer()}).promise;
      var pg2=await pdf2.getPage(R.pageNum||3); var vp2=pg2.getViewport({scale:R._scale});
      var ref=document.createElement('canvas'); ref.width=R.cv.width; ref.height=R.cv.height;
      await pg2.render({canvasContext:ref.getContext('2d'),viewport:vp2}).promise;
      var A=R.cv.getContext('2d').getImageData(0,0,ref.width,ref.height).data;
      var B=ref.getContext('2d').getImageData(0,0,ref.width,ref.height).data;
      var diff=0, inkA=0, inkB=0;
      for(var i=0;i<A.length;i+=4){ var a=A[i]<200?1:0, b=B[i]<200?1:0; inkA+=a; inkB+=b; if(a!==b) diff++; }
      (document.getElementById('cmpout')||document.body.appendChild(Object.assign(document.createElement('pre'),{id:'cmpout'}))).textContent='CMP diff='+diff+' inkA='+inkA+' inkB='+inkB+' w='+ref.width+' h='+ref.height+' scale='+R._scale.toFixed(4);
      var cv2=document.createElement('canvas'); cv2.width=ref.width; cv2.height=ref.height;
      cv2.style.cssText='position:fixed;left:0;top:0;z-index:99998';
      document.body.appendChild(cv2); cv2.getContext('2d').drawImage(ref,0,0);
      var put=function(id,url){var p=document.createElement('pre');p.id=id;p.textContent=url;document.body.appendChild(p);};
      put('d_ref',ref.toDataURL('image/png'));
      put('d_read',R.cv.toDataURL('image/png'));
      // B: fresh canvas, SAME page object from the reader's document
      var pA=await R.pdf.getPage(R.page||3); var vpA=pA.getViewport({scale:R._scale});
      var cb=document.createElement('canvas'); cb.width=R.cv.width; cb.height=R.cv.height;
      await pA.render({canvasContext:cb.getContext('2d'),viewport:vpA}).promise;
      put('d_same',cb.toDataURL('image/png'));
      var dp=function(X,Y){var da=X.getContext('2d').getImageData(0,0,X.width,X.height).data, db=Y.getContext('2d').getImageData(0,0,Y.width,Y.height).data, n=0; for(var i=0;i<da.length;i+=4){ if(Math.abs(da[i]-db[i])>40) n++; } return n;};
      put('d_diffs','A_vs_B='+dp(R.cv,cb)+' A_vs_C='+dp(R.cv,ref)+' B_vs_C='+dp(cb,ref)+' dpr='+R.o.dpr+' devdpr='+window.devicePixelRatio+' cvw='+R.cv.width+' vpw='+vpA.width.toFixed(2)+' scale='+R._scale);
    }catch(e){ (document.body.appendChild(Object.assign(document.createElement('pre'),{id:'cmpout'}))).textContent='CMPERR '+e.message; }
  }
  if(o.ltr) R.barEl.style.direction='ltr';
  if(o.order){
    var put=function(t){var p=document.createElement('pre');p.id='ord';p.textContent=t;document.body.appendChild(p);};
    var acts=[].slice.call(R.barEl.querySelectorAll(".act")).map(function(b){return {a:b.dataset.a,x:Math.round(b.getBoundingClientRect().left)};}).sort(function(p,q){return p.x-q.x;});
    var dots=[].slice.call(R.barEl.querySelectorAll(".dot")).map(function(b){return {c:b.dataset.col,x:Math.round(b.getBoundingClientRect().left)};}).sort(function(p,q){return p.x-q.x;});
    var bs=getComputedStyle(R.barEl);
    var br=R.barEl.getBoundingClientRect(); put('barRect L='+Math.round(br.left)+' R='+Math.round(br.right)+' W='+Math.round(br.width)+' viewportW='+document.documentElement.clientWidth+' | barDir='+bs.direction+' flexDir='+bs.flexDirection+' | acts L->R: '+acts.map(function(b){return b.a+'@'+b.x;}).join(', ')+' | dots L->R: '+dots.map(function(b){return b.c+'@'+b.x;}).join(', ')+' | docDir='+getComputedStyle(document.documentElement).direction);
  }
  if(o.hidetext) R.txtEl.remove();
  if(o.hidecv) R.cv.style.display='none';
  if(o.more) R.openMore();
  if(o.tools) R.openTools();
  if(o.themes) R.openThemes();
  if(o.toc) await R.openToc();
  if(o.theme) R.setTheme(o.theme);
  if(o.zoom){ R.zoom=o.zoom; await R.render(); }
  return true;
};
