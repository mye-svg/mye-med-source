/* MYE_N per-option notes for the question bank and the lesson quiz.
   Generated data only: each line names another question whose correct answer is this option,
   plus a quoted lesson paragraph with its lesson id. Nothing here is authored medical text. */
(function(){
 var URL='/data/qwhy-1.json?v=2';
 window.__QW=null;
 function djb2(s){var x=5381;for(var i=0;i<s.length;i++){x=((x<<5)+x+s.charCodeAt(i))>>>0}return String(x)}
 window.__qwKey=function(q,opts){return djb2(String(q))};
 window.__qbKey=function(q,opts){try{var qe=Array.isArray(q.q)?q.q[0]:q.q;return djb2(String(qe))}catch(e){return ""}};
 function ar(){try{return (document.documentElement.lang||'ar')!=='en'}catch(e){return true}}
 function pick(qv){if(!qv)return '';if(typeof qv==='string')return qv;return ar()?(qv[1]||qv[0]||''):(qv[0]||qv[1]||'')}
 function wrap(qv){var q=pick(qv);if(!q)return '';return ar()?('ده الإجابة الصح على سؤال تاني: «'+q+'»'):('This is the correct answer to another question: \u201c'+q+'\u201d')}
 function tag(){return ar()?'مولّد — للمراجعة':'generated - review'}
 var CSS=[
  '.qb-why{margin:10px 0 2px;padding-top:8px;border-top:1px solid rgba(255,255,255,.12)}',
  '.qwrow{display:flex;gap:8px;align-items:flex-start;font-size:12.5px;line-height:1.65;color:rgba(255,255,255,.74);margin:6px 0}',
  '.qwrow .qwltr{flex:0 0 auto;font-weight:700;font-size:11px;line-height:1.6;padding:0 6px;border-radius:5px;background:rgba(255,255,255,.10);color:rgba(255,255,255,.9);direction:ltr}',
  '.qwrow .qwtx{flex:1 1 auto;min-width:0;overflow-wrap:anywhere}',
  '.qsrc{font-size:12.5px;line-height:1.7;margin:10px 0 0;padding:8px 10px;border-radius:8px;background:rgba(200,252,60,.07);border:1px solid rgba(200,252,60,.22)}',
  '.qsrc b{display:block;font-size:11px;opacity:.75;margin-bottom:4px;direction:ltr;text-align:start}',
  '.qsrc .qtx{display:block;direction:ltr;text-align:start}',
  '.qsrc .qtag{display:inline-block;font-size:10px;padding:1px 6px;border-radius:6px;background:rgba(200,252,60,.18);margin-top:6px;opacity:.9}'
 ].join('\n');
 function css(){try{if(document.getElementById('qwcss'))return;var s=document.createElement('style');s.id='qwcss';s.textContent=CSS;document.head.appendChild(s)}catch(e){}}
 function block(host,rec,btns,last,key){
  var container=host;
  if((container.className||"").indexOf("qb-why")<0){
   container=document.createElement("div");container.className="qb-why";
   if(key)container.setAttribute("data-qwk",key);
   if(last&&last.parentNode)last.parentNode.insertBefore(container,last.nextSibling);
  }
  var letters="ABCD";
  var n=btns?btns.length:(rec.w?rec.w.length:0);
  for(var i=0;i<n;i++){
   var line=wrap(rec.w&&rec.w[i]);if(!line)continue;
   var row=document.createElement("div");row.className="qwrow";
   var l=document.createElement("span");l.className="qwltr";l.textContent=letters.charAt(i)||String(i+1);
   var t=document.createElement("span");t.className="qwtx";t.textContent=line;
   t.setAttribute("dir",ar()?"rtl":"ltr");
   row.appendChild(l);row.appendChild(t);container.appendChild(row);
  }
  if(rec.p){
   var p=document.createElement("p");p.className="qsrc";
   var h=document.createElement("b");h.textContent="\ud83d\udcd6 "+rec.l;p.appendChild(h);
   var q2=document.createElement("span");q2.className="qtx";q2.textContent=rec.p;p.appendChild(q2);
   var g=document.createElement("span");g.className="qtag";g.textContent=tag();p.appendChild(g);
   container.appendChild(p);
  }
 }
 window.__qwFill=function(){
  css();
  if(!window.__QW)return;
  var boxes=document.querySelectorAll('.q[data-qk]');
  for(var b=0;b<boxes.length;b++){
   var box=boxes[b];
   var kk=box.getAttribute('data-qk');
   var exq=box.querySelector('.qb-why');
   if(exq && exq.getAttribute('data-qwk')===kk)continue;
   var rec=window.__QW[kk];if(!rec)continue;
   var btns=box.querySelectorAll('.opt');
   if(!btns.length)continue;
   var oldq=box.querySelectorAll('.qb-why');
   for(var zq=0;zq<oldq.length;zq++){try{oldq[zq].parentNode.removeChild(oldq[zq])}catch(e){}}
   var lb=btns[btns.length-1];
   box.setAttribute('data-qwf',kk);
   block(lb.parentNode,rec,btns,lb,kk);
  }
 };
 window.__QPD=window.__QPD||{};var DATA=window.__QPD,BUSY={};
 function loadPack(s){if(!s||BUSY[s])return;if(DATA[s]&&Object.keys(DATA[s]).length)return;BUSY[s]=1;
  fetch('/data/qwp/'+encodeURIComponent(s)+'.json?v=b1',{cache:'no-cache'}).then(function(r){return r.ok?r.json():null}).then(function(d){
    if(d&&Object.keys(d).length){DATA[s]=d}else{delete DATA[s]}
    BUSY[s]=0;try{window.__qbFill()}catch(e){}
  }).catch(function(){BUSY[s]=0;delete DATA[s]})};
 window.__qbFill=function(){
  css();
  var boxes=document.querySelectorAll('.qb-why[data-qwk]');
  for(var i=0;i<boxes.length;i++){
   var b=boxes[i];
   if(b.childNodes.length)continue;
   var k=b.getAttribute('data-qwk'),s=b.getAttribute('data-qbs')||'';
   if(!k)continue;
   if(!DATA[s]){loadPack(s);continue}
   var rec=DATA[s][k];if(!rec)continue;
   block(b,rec,null,k);
  }
 };
 function loadQuiz(){try{fetch(URL,{cache:'force-cache'}).then(function(r){return r.ok?r.json():null}).then(function(d){if(d){window.__QW=d;try{window.__qwFill()}catch(e){}}})}catch(e){}}
 var t=null;
 function run(){try{window.__qbFill()}catch(e){}try{window.__qwFill()}catch(e){}}
 function soon(){clearTimeout(t);t=setTimeout(run,80);setTimeout(run,260);setTimeout(run,700);setTimeout(run,1500);setTimeout(run,2600)}
 try{new MutationObserver(soon).observe(document.documentElement,{childList:true,subtree:true})}catch(e){}
 document.addEventListener('click',soon,true);
 function boot(){css();loadQuiz();try{fillPack()}catch(e){}
  setInterval(run,900);}
 if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',boot);else boot();
})();
/* ---- report a wrong question ---- */
(function(){
 function ar(){try{return (document.documentElement.lang||'ar')!=='en'}catch(e){return true}}
 function T(a,e){return ar()?a:e}
 function dev(){try{var k='mye_dev';var v=localStorage.getItem(k);if(!v){v='d'+Math.random().toString(36).slice(2,10);localStorage.setItem(k,v)}return v}catch(e){return 'anon'}}
 document.addEventListener('click',function(e){try{var b=e.target&&e.target.closest?e.target.closest('[data-qo]'):null;if(!b)return;window.__qpick=(b.textContent||'').trim()}catch(e){}},true);
 var CSS='.qrbtn{display:inline-block;margin:8px 0 0;font-size:11.5px;padding:4px 10px;border-radius:8px;border:1px solid rgba(255,255,255,.22);background:transparent;color:rgba(255,255,255,.75);cursor:pointer}'+
  '.qrov{position:fixed;inset:0;z-index:2147483000;background:rgba(0,0,0,.62);display:flex;align-items:center;justify-content:center;padding:16px}'+
  '.qrc{background:#0d1526;border:1px solid rgba(255,255,255,.18);border-radius:14px;max-width:420px;width:100%;padding:14px;color:#eaf2ff}'+
  '.qrc h3{margin:0 0 8px;font-size:15px}.qrc label{display:block;font-size:12px;margin:10px 0 4px;opacity:.8}'+
  '.qrc select,.qrc textarea{width:100%;padding:8px;border-radius:8px;border:1px solid rgba(255,255,255,.2);background:#101a2e;color:#eaf2ff;font-size:13px}'+
  '.qrc .row{display:flex;gap:8px;margin-top:12px}.qrc button{flex:1;padding:9px;border-radius:9px;border:0;font-size:13px;cursor:pointer}'+
  '.qrc .ok{background:#c8fc3c;color:#0b1220;font-weight:700}.qrc .no{background:rgba(255,255,255,.12);color:#eaf2ff}'+
  '.qrc .msg{font-size:12px;margin-top:8px;opacity:.85}';
 function css(){try{if(document.getElementById('qrcss'))return;var s=document.createElement('style');s.id='qrcss';s.textContent=CSS;document.head.appendChild(s)}catch(e){}}
 function open(card){
  css();
  var q='';try{var ps=card.querySelectorAll('p');for(var i=0;i<ps.length;i++){var tx=ps[i].textContent||'';if(tx.length>12&&/[?:؟]/.test(tx)){q=tx.trim();break}}}catch(e){}
  var picked='';try{picked=(window.__qpick||'').trim()}catch(e){}if(!picked){try{var btns=card.querySelectorAll('[data-qo]');for(var j=0;j<btns.length;j++){if(btns[j].disabled){picked=btns[j].textContent.trim();break}}}catch(e){}}
  var ov=document.createElement('div');ov.className='qrov';
  var c=document.createElement('div');c.className='qrc';
  var h=document.createElement('h3');h.textContent=T('بلّغ عن خطأ في السؤال','Report a problem with this question');c.appendChild(h);
  var l1=document.createElement('label');l1.textContent=T('نوع المشكلة','What is wrong');c.appendChild(l1);
  var sel=document.createElement('select');
  var opts=[[ 'wrong_answer', T('الإجابة الصح غلط','The correct answer is wrong')],
            [ 'wrong_option', T('اختيار غلط أو مكرر','An option is wrong or duplicated')],
            [ 'typo', T('غلطة كتابة','Typo or garbled text')],
            [ 'unclear', T('السؤال مش واضح','The question is unclear')],
            [ 'missing_image', T('الصورة ناقصة','The image is missing')],
            [ 'duplicate', T('السؤال مكرر','The question is a duplicate')],
            [ 'other', T('حاجة تانية','Something else')]];
  for(var o=0;o<opts.length;o++){var op=document.createElement('option');op.value=opts[o][0];op.textContent=opts[o][1];sel.appendChild(op)}
  c.appendChild(sel);
  var l2=document.createElement('label');l2.textContent=T('ملاحظة (اختياري)','Note (optional)');c.appendChild(l2);
  var ta=document.createElement('textarea');ta.rows=3;ta.maxLength=600;c.appendChild(ta);
  var row=document.createElement('div');row.className='row';
  var bno=document.createElement('button');bno.className='no';bno.textContent=T('إلغاء','Cancel');
  var bok=document.createElement('button');bok.className='ok';bok.textContent=T('ابعت','Send');
  row.appendChild(bno);row.appendChild(bok);c.appendChild(row);
  var msg=document.createElement('div');msg.className='msg';c.appendChild(msg);
  ov.appendChild(c);document.body.appendChild(ov);
  bno.onclick=function(){ov.remove()};
  ov.onclick=function(e){if(e.target===ov)ov.remove()};
  bok.onclick=function(){
   bok.disabled=true;msg.textContent=T('بيتبعت…','Sending…');
   var card2=card;
   var ck=card2.getAttribute('data-qbk')||'';var body={key:ck,subj:card2.getAttribute('data-qbs')||'',ch:card2.getAttribute('data-qbc')||'',q:q.slice(0,400),opt:picked.slice(0,200),reason:sel.value,note:ta.value.slice(0,600),lang:ar()?'ar':'en',dev:dev()};
   fetch('/report',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify(body)}).then(function(r){return r.json()}).then(function(j){
    if(j&&j.ok){msg.textContent=T('تم الإرسال، شكرًا.','Sent, thank you.');setTimeout(function(){ov.remove()},1200)}
    else{msg.textContent=T('مش قادر يتبعت دلوقتي. جرّب تاني بعدين.','Could not send right now. Try again later.');bok.disabled=false}
   }).catch(function(){msg.textContent=T('مش قادر يتبعت دلوقتي. جرّب تاني بعدين.','Could not send right now. Try again later.');bok.disabled=false});
  };
 }
 function add(){
  css();
  var cards=document.querySelectorAll('[data-qbk]');
  for(var i=0;i<cards.length;i++){
   var c=cards[i];if(c.getAttribute('data-qrb')==='1')continue;
   var answered=false;
   try{if(c.querySelector('svg.ok,svg.no')||c.querySelector('.card'))answered=true}catch(e){}
   if(!answered){try{var bs=c.querySelectorAll('[data-qo]');for(var j=0;j<bs.length;j++){if(bs[j].disabled){answered=true;break}}}catch(e){}}
   if(!answered)continue;
   c.setAttribute('data-qrb','1');
   var b=document.createElement('button');b.className='qrbtn';b.type='button';
   b.textContent='⚑ '+T('بلّغ عن خطأ','Report a problem');
   b.onclick=function(ev){ev.preventDefault();open(c)};
   var host=c.querySelector('.qb-why')||c;
   host.appendChild(b);
  }
 }
 setInterval(function(){try{add()}catch(e){}},900);
 document.addEventListener('click',function(){setTimeout(add,300);setTimeout(add,1200)},true);
})();
