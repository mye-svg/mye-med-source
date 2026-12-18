/* MYE_N - the glass verification surface for the site's own email sign-in.
   18 Dec 2026. The flow and its endpoints stay exactly as they are (#auth-code, #auth-verify,
   /api/auth/email/verify); this only replaces how the six digits are shown and entered. The real
   input keeps the value, so autofill, paste and the existing verify handler keep working. */
(function(){
  if (window.__mmCodeSkin) return; window.__mmCodeSkin = 1;
  function build(){
    var inp = document.getElementById('auth-code');
    if (!inp || inp.__boxed) return;
    inp.__boxed = 1;
    var wrap = document.createElement('div'); wrap.className = 'mmcs-boxes';
    for (var i = 0; i < 6; i++) { var b = document.createElement('div'); b.className = 'bx'; wrap.appendChild(b); }
    inp.style.cssText += ';position:absolute;left:-9999px;top:0;width:1px;height:1px;opacity:0;border:0';
    inp.parentNode.insertBefore(wrap, inp.nextSibling);
    function paint(){
      var v = (inp.value || '').replace(/\D/g, '').slice(0, 6);
      if (inp.value !== v) inp.value = v;
      var bs = wrap.children;
      for (var i = 0; i < 6; i++) {
        bs[i].textContent = i < v.length ? v[i] : '';
        bs[i].className = 'bx' + (i < v.length ? ' filled' : '') + (i === v.length && v.length < 6 ? ' on' : '');
      }
      var ok = document.getElementById('auth-verify');
      if (ok) ok.classList.toggle('mmcs-ready', v.length === 6);
    }
    wrap.addEventListener('click', function(){ try { inp.focus(); } catch (e) {} });
    inp.addEventListener('input', paint);
    inp.addEventListener('keyup', paint);
    inp.addEventListener('change', paint);
    setInterval(paint, 500);
    var step = document.getElementById('em-step2');
    if (step) step.classList.add('mmcs-card');
    paint();
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', build); else build();
  setInterval(build, 700);
})();
