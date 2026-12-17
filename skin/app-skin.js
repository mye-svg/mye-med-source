/* MYE_N — app restyle behaviour: dark theme, hero band, collapsible desktop rail.
   Nothing is removed: the rail clones the app's own sections and clicks through to them. */
(function(){
  var DAYS=['الأحد','الاثنين','الثلاثاء','الأربعاء','الخميس','الجمعة','السبت'];
  var MONTHS=['يناير','فبراير','مارس','أبريل','مايو','يونيو','يوليو','أغسطس','سبتمبر','أكتوبر','نوفمبر','ديسمبر'];

  function dark(){
    try{ document.documentElement.style.colorScheme='dark'; }catch(e){}
    try{ document.body.classList.add('dark'); }catch(e){}
  }

  function hero(){
    if(document.getElementById('myeskinHero')) return;
    var main=document.querySelector('main'); if(!main) return;
    var now=new Date(), hr=now.getHours();
    var greet=hr<12?'صباح الخير':'مساء الخير';
    var on=document.querySelector('.fchips .chip.on');
    var sub=on?((on.getAttribute('data-count')||'')+' في '+on.textContent.trim()):'';
    var d=document.createElement('div'); d.className='myeskin-hero'; d.id='myeskinHero';
    d.innerHTML='<div><div class="heyebrow">'+DAYS[now.getDay()]+' · '+now.getDate()+' '+MONTHS[now.getMonth()]+' '+now.getFullYear()+'</div>'
      +'<h1>'+greet+'، محمد</h1>'+(sub?'<div class="hsub">'+sub+'</div>':'')+'</div>'
      +'<button type="button" class="hpill" id="myeskinGo">ابدأ</button>';
    main.insertBefore(d, main.firstChild);
    var go=document.getElementById('myeskinGo');
    if(go) go.addEventListener('click',function(){
      var t=document.getElementById('prHome')||document.querySelector('.home-shortcut-action');
      if(t) t.click();
    });
  }

  function label(node){
    var sp=[].slice.call(node.querySelectorAll(':scope > span')).filter(function(s){return s.className.indexOf('dd3')<0 && s.className.indexOf('ic')<0 && (s.textContent||'').trim()});
    return sp.length? sp[0].textContent.trim() : (node.textContent||'').replace(/\s+/g,' ').trim();
  }

  function sig(){
    var secs=document.querySelectorAll('.home-shortcut-action').length;
    var fams=[].slice.call(document.querySelectorAll('.fchips .chip')).map(function(c){return label(c)+'='+c.getAttribute('data-count')}).join('|');
    return secs+'#'+fams;
  }

  function item(orig, badgeText){
    var b=document.createElement('button');
    b.type='button'; b.className='ar-item';
    var ic=orig.querySelector('.ic svg');
    b.innerHTML='<span class="ar-ic">'+(ic?ic.outerHTML:'')+'</span><span class="ar-lbl"></span>'
      +(badgeText?'<span class="ar-badge">'+badgeText+'</span>':'');
    b.querySelector('.ar-lbl').textContent=label(orig);
    b.title=label(orig);
    b.addEventListener('click',function(){ orig.click(); });
    return b;
  }

  function rail(){
    var want = window.innerWidth>=980;
    var have=document.getElementById('appRail');
    if(!want){ if(have) have.remove(); document.body.classList.remove('hasRail','railmini'); return; }
    var s=sig();
    if(have && have.getAttribute('data-sig')===s) return;
    if(have) have.remove();
    var secs=[].slice.call(document.querySelectorAll('.home-shortcut-action'));
    var fams=[].slice.call(document.querySelectorAll('.fchips .chip'));
    if(!secs.length && !fams.length) return;

    var a=document.createElement('aside'); a.id='appRail'; a.setAttribute('data-sig',s);
    var top=document.createElement('div'); top.className='ar-top';
    top.innerHTML='<div class="ar-brand">MYE<b>_N</b></div><button type="button" id="arBtn" aria-label="اطوِ القائمة"><svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M15 6l-6 6 6 6"/></svg></button>';
    a.appendChild(top);

    var sc=document.createElement('div'); sc.className='ar-scroll';
    if(secs.length){
      var h1=document.createElement('div'); h1.className='ar-h'; h1.textContent='الأقسام'; sc.appendChild(h1);
      secs.forEach(function(x){ sc.appendChild(item(x)); });
    }
    if(fams.length){
      var h2=document.createElement('div'); h2.className='ar-h'; h2.textContent='المواد'; sc.appendChild(h2);
      fams.forEach(function(x){
        var n=String(x.getAttribute('data-count')||'').match(/\d+/);
        sc.appendChild(item(x, n?n[0]:''));
      });
    }
    a.appendChild(sc);

    var ver=document.createElement('div'); ver.className='ar-foot';
    var vt=[].slice.call(document.querySelectorAll('div,span')).map(function(e){return (e.textContent||'')}).filter(function(t){return /MYE_N v\d/.test(t) && t.length<120});
    ver.textContent=vt.length? vt[vt.length-1].trim() : 'MYE_N';
    a.appendChild(ver);

    document.body.appendChild(a);
    document.body.classList.add('hasRail');
    if(localStorage.getItem('myeRailMini')==='1'){ a.classList.add('mini'); document.body.classList.add('railmini'); }
    document.getElementById('arBtn').addEventListener('click',function(){
      var mini=!a.classList.contains('mini');
      a.classList.toggle('mini',mini);
      document.body.classList.toggle('railmini',mini);
      fabs();
      try{ localStorage.setItem('myeRailMini', mini?'1':'0'); }catch(e){}
    });
  }

  function fabs(){
    var w = document.body.classList.contains('railmini')? 90 : 262;
    ['.myer-fab','.mye-art-fab','#adhkarBtn','#mmNetBn','#mutFab'].forEach(function(sel){
      [].slice.call(document.querySelectorAll(sel)).forEach(function(f){
        if(!document.body.classList.contains('hasRail')){ f.style.removeProperty('right'); return; }
        f.style.setProperty('right', w+'px','important');
      });
    });
  }

  function apply(){ dark(); hero(); rail(); fabs(); }

  if(document.readyState==='loading') document.addEventListener('DOMContentLoaded',apply); else apply();
  window.addEventListener('resize',function(){ rail(); });
  setInterval(function(){ try{ rail(); fabs(); }catch(e){} }, 1500);
})();
