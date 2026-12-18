/* MYE_N panel — approved mockup structure layered on the real panel. Real data only. */
(function(){
  function el(t,c,h){var e=document.createElement(t); if(c)e.className=c; if(h!=null)e.innerHTML=h; return e;}
  function fmt(n){return (n==null?'—':String(Math.round(n)).replace(/\B(?=(\d{3})+(?!\d))/g,','));}
  var DAYS=['الأحد','الاثنين','الثلاثاء','الأربعاء','الخميس','الجمعة','السبت'];
  var MONTHS=['يناير','فبراير','مارس','أبريل','مايو','يونيو','يوليو','أغسطس','سبتمبر','أكتوبر','نوفمبر','ديسمبر'];
  var ICON={
    'نظرة عامة':'<rect x="3" y="3" width="7" height="7" rx="2"/><rect x="14" y="3" width="7" height="7" rx="2"/><rect x="3" y="14" width="7" height="7" rx="2"/><rect x="14" y="14" width="7" height="7" rx="2"/>',
    'المشتركون':'<path d="M16 20v-2a4 4 0 0 0-4-4H7a4 4 0 0 0-4 4v2"/><circle cx="9.5" cy="7" r="3.4"/>',
    'التقويم':'<rect x="3" y="5" width="18" height="16" rx="3"/><path d="M8 3v4M16 3v4M3 10h18"/>',
    'طلبات الدفع':'<rect x="2.5" y="6" width="19" height="13" rx="3"/><path d="M2.5 10.5h19"/>',
    'أكواد التفعيل':'<path d="M20.5 12.5 12 21l-9-9V4h8z"/><circle cx="8" cy="8" r="1.4"/>',
    'البلاغات':'<path d="M12 3 2.8 20h18.4L12 3z"/><path d="M12 9v5M12 17h.01"/>',
    'الأقسام والدروس':'<path d="M4 5.5A2.5 2.5 0 0 1 6.5 3H20v15H6.5A2.5 2.5 0 0 0 4 20.5z"/><path d="M4 20.5V5.5"/>',
    'المكتبة والفيديو':'<rect x="3" y="4" width="18" height="14" rx="3"/><path d="M10 8l5 3-5 3z"/>',
    'التحديثات':'<path d="M12 3v12"/><path d="M7 10l5 5 5-5"/><path d="M4 21h16"/>',
    'رسائل البوت':'<path d="M21 12a8 8 0 1 1-3.2-6.4L21 4l-1.2 3.4A8 8 0 0 1 21 12z"/>',
    'فحص وإصلاح':'<path d="M14.7 6.3a4 4 0 0 1 5 5L9 22H2v-7z"/>',
    'الأمان':'<path d="M12 3l8 4v6c0 5-3.5 7.5-8 8-4.5-.5-8-3-8-8V7z"/>'
  };
  function icon(t){ var p=ICON[t]; return p? '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">'+p+'</svg>' : '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><circle cx="12" cy="12" r="3"/></svg>'; }

  function target(){ try{ var v=localStorage.getItem('mye_monthTarget'); return v? Number(v):null; }catch(e){ return null; } }
  function setTarget(v){ try{ localStorage.setItem('mye_monthTarget', String(v)); }catch(e){} }

  function sidebar(){
    if(document.getElementById('sb')) return;
    var nav=document.getElementById('nav');
    var a=el('aside','sb'); a.id='sb';
    a.appendChild(el('div','sb-top','<div class="dots"><i style="background:#ff5f57"></i><i style="background:#febc2e"></i><i style="background:#28c840"></i></div><div class="sb-title">لوحة MYE_N</div><div class="collapse" id="collapseBtn" role="button" tabindex="0"><span>اطوِ</span><svg viewBox="0 0 24 24"><path d="M15 6l-6 6 6 6"/></svg></div>'));
    a.appendChild(el('div','user','<div class="av">م</div><div class="txt"><b>محمد يوسف</b><span>لوحة التحكم</span></div>'));
    a.appendChild(el('div','searchrow','<div class="search"><input id="sbSearch" placeholder="ابحث عن قسم…" style="border:0;background:transparent;outline:none;color:inherit;font:inherit;width:100%"></div>'));
    if(nav){
      var holder=el('div','sbnav'); holder.id='sbnav';
      [].slice.call(nav.querySelectorAll('a')).forEach(function(x){
        var t=(x.textContent||'').trim();
        x.classList.add('r');
        x.innerHTML='<i class="ic">'+icon(t)+'</i><span class="lbl">'+t+'</span>';
        holder.appendChild(x);
      });
      a.appendChild(holder);
    }
    document.body.insertBefore(a, document.body.firstChild);
    document.body.classList.add('hasSb');
    a.querySelector('#collapseBtn').addEventListener('click',function(){
      a.classList.toggle('mini'); document.body.classList.toggle('sbmini');
    });
    var s=a.querySelector('#sbSearch');
    s.addEventListener('input',function(){
      var q=(s.value||'').trim();
      [].slice.call(a.querySelectorAll('a.r')).forEach(function(x){ x.style.display=(!q||(x.textContent||'').indexOf(q)>=0)?'':'none'; });
    });
  }

  function dial(pct, target){
    var r=54, c=Math.PI*r, fill=Math.max(0,Math.min(1,pct||0))*c;
    var txt = target? (Math.round(pct*100)+'%') : 'غير محدد';
    return '<svg viewBox="0 0 140 84" class="dial">'
      +'<path d="M16 70a54 54 0 0 1 108 0" fill="none" stroke="rgba(201,249,78,.18)" stroke-width="12" stroke-linecap="round"/>'
      +'<path d="M16 70a54 54 0 0 1 108 0" fill="none" stroke="var(--acc)" stroke-width="12" stroke-linecap="round" stroke-dasharray="'+fill.toFixed(1)+' '+c.toFixed(1)+'"/>'
      +'<text x="70" y="62" text-anchor="middle" class="dialtxt">'+txt+'</text></svg>';
  }

  function blocks(stats,counts,pay){
    var wrap=document.querySelector('.wrap'); if(!wrap||document.getElementById('heroHead')) return;
    var now=new Date();
    var top=el('div','topbar');
    top.innerHTML='<div class="crumb">لوحة التحكم <span>/</span> <b>نظرة عامة</b></div>'
      +'<div class="topsearch">ابحث عن مشترك، كود، بلاغ…</div>'
      +'<div class="datepill">'+DAYS[now.getDay()]+'، '+now.getDate()+' '+MONTHS[now.getMonth()]+' · '+now.toLocaleTimeString('ar-EG',{hour:'2-digit',minute:'2-digit'})+'</div>'
      +'<div class="chip"><i></i> مباشر</div>';
    wrap.insertBefore(top, wrap.firstChild);

    var dev=(stats&&stats.devices)||{};
    var hr=now.getHours(), greet=hr<12?'صباح الخير':'مساء الخير';
    var bits=[];
    if(dev.activeToday!=null) bits.push(fmt(dev.activeToday)+' جهاز نشط النهاردة');
    if(dev.total!=null) bits.push(fmt(dev.total)+' جهاز إجمالي');
    if(counts&&counts.parts!=null) bits.push(fmt(counts.parts)+' جزء');
    var head=el('div','head'); head.id='heroHead';
    head.innerHTML='<div><div class="eyebrow">'+DAYS[now.getDay()]+' · '+now.getDate()+' '+MONTHS[now.getMonth()]+' '+now.getFullYear()+'</div>'
      +'<h1>'+greet+'، محمد</h1><div class="sub">'+bits.join('<s></s>')+'</div></div>';
    wrap.insertBefore(head, top.nextSibling);

    /* real revenue: payment requests marked done, inside the current month */
    var reqs=(pay&&pay.reqs)||[];
    var m0=new Date(now.getFullYear(),now.getMonth(),1).getTime();
    var done=reqs.filter(function(r){ return r && r.status==='done' && Number(r.ts||0)>=m0; });
    var monthTotal=done.reduce(function(s,r){ return s+Number(r.price||0); },0);
    var pending=reqs.filter(function(r){ return r && r.status==='new'; }).length;
    var tgt=target();
    var pct=tgt? monthTotal/tgt : 0;

    var content=el('div','content');
    var row1=el('div','row1');
    var rev=el('div','card');
    rev.innerHTML='<div class="clabel">إيرادات الاشتراكات · الشهر ده</div>'
      +'<div class="big">'+fmt(monthTotal)+' <small>ج.م</small></div>'
      +'<div class="sub">من '+done.length+' طلب دفع معتمد في '+MONTHS[now.getMonth()]+'.'
      +(pending?(' و'+pending+' طلب لسه مستني قرار.'):'')+'</div>';
    var g=el('div','card');
    g.innerHTML='<div class="clabel">هدف الشهر</div>'
      +'<div class="gaugewrap">'+dial(pct,tgt)+'</div>'
      +'<div class="gsub">'+(tgt? ('تم تحقيق <b>'+fmt(monthTotal)+'</b> من هدف '+fmt(tgt)+' ج.م') : 'مفيش هدف متسجل. اكتب الرقم وسجّله.')+'</div>'
      +'<div class="row" style="margin-top:8px"><input id="targetInput" type="number" min="0" placeholder="هدف الشهر (ج.م)" value="'+(tgt||'')+'"><button type="button" id="targetSave">حفظ الهدف</button></div>'
      +'<div class="msg" id="targetMsg"></div>';
    row1.appendChild(rev); row1.appendChild(g); content.appendChild(row1);

    var row2=el('div','row2');
    function kpi(t,v,n){var c=el('div','card kpi');c.innerHTML='<div class="khead">'+t+'</div><div class="knum">'+v+'</div><div class="foot-note">'+n+'</div>';return c;}
    row2.appendChild(kpi('أجهزة نشطة النهاردة',fmt(dev.activeToday),'من سجل الأجهزة'));
    row2.appendChild(kpi('إجمالي الأجهزة',fmt(dev.total),dev.byKind?('موقع '+fmt(dev.byKind.site||0)+' · تطبيق '+fmt(dev.byKind.app||0)+' · ويندوز '+fmt(dev.byKind.win||0)):''));
    row2.appendChild(kpi('طلبات دفع مستنية',fmt(pending),'من طلبات الدفع'));
    content.appendChild(row2);
    wrap.insertBefore(content, head.nextSibling);

    var save=document.getElementById('targetSave');
    if(save) save.addEventListener('click',function(){
      var v=Number(document.getElementById('targetInput').value||0);
      var m=document.getElementById('targetMsg');
      if(!v){ m.textContent='اكتب رقم أكبر من صفر.'; return; }
      setTarget(v);
      m.textContent='الهدف اتسجل على الجهاز ده.';
      var p=monthTotal/v;
      g.querySelector('.gaugewrap').innerHTML=dial(p,v);
      g.querySelector('.gsub').innerHTML='تم تحقيق <b>'+fmt(monthTotal)+'</b> من هدف '+fmt(v)+' ج.م';
    });
  }

  async function go(){
    try{ document.documentElement.setAttribute('data-theme','dark'); }catch(e){}
    var stats=null,counts=null,pay=null;
    try{ var r=await fetch('api/stats',{cache:'no-store'}); if(r.ok) stats=await r.json(); }catch(e){}
    try{ var r2=await fetch('api/tree',{cache:'no-store'}); if(r2.ok){ var j=await r2.json(); counts=(j.tree&&j.tree.counts)||null; } }catch(e){}
    try{ var r3=await fetch('api/pay/state',{cache:'no-store'}); if(r3.ok) pay=await r3.json(); }catch(e){}
    sidebar(); blocks(stats,counts,pay);
  }
  if(document.readyState==='loading') document.addEventListener('DOMContentLoaded',go); else go();
})();

/* phone drawer: one menu button in the top bar, the rail slides in from the inline start edge. */
(function(){
  if(window.__myeSbMob) return; window.__myeSbMob=1;
  function addBtn(){
    var bar=document.querySelector('.topbar'); if(!bar||document.getElementById('sbMobBtn')) return;
    var b=document.createElement('button');
    b.id='sbMobBtn'; b.type='button'; b.setAttribute('aria-label','القائمة');
    b.innerHTML='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M4 7h16"/><path d="M4 12h16"/><path d="M4 17h16"/></svg>';
    b.addEventListener('click',function(e){ e.stopPropagation(); document.body.classList.toggle('sbmob-open'); });
    bar.insertBefore(b, bar.firstChild);
  }
  document.addEventListener('click', function(e){
    if(!document.body.classList.contains('sbmob-open')) return;
    var t=e.target;
    if(t.closest && t.closest('aside#sb')) return;
    if(t.id==='sbMobBtn') return;
    document.body.classList.remove('sbmob-open');
  }, true);
  window.addEventListener('resize', function(){ if(window.innerWidth>980) document.body.classList.remove('sbmob-open'); });
  if(document.readyState==='loading') document.addEventListener('DOMContentLoaded', addBtn); else addBtn();
  setInterval(addBtn, 1500);
})();
