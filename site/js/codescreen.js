/* MYE_N - the six-box code surface for the site's email sign-in.
   18 Dec 2026. The boxes are part of the auth template now (#mmcsBoxes inside #em-step2); this
   file only mirrors the real input (#auth-code) into them and lights the verify button. It binds
   once per render and re-binds after a re-render, with no injection and no interval painting. */
(function(){
  if (window.__mmCodeSkin) return; window.__mmCodeSkin = 1;
  function bind(){
    var inp = document.getElementById('auth-code');
    var wrap = document.getElementById('mmcsBoxes');
    if (!inp || !wrap || inp.__bound) return;
    inp.__bound = 1;
    function paint(){
      var v = (inp.value || '').replace(/\D/g, '').slice(0, 6);
      if (inp.value !== v) inp.value = v;
      var bs = wrap.children;
      for (var i = 0; i < bs.length; i++) {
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
    var step = document.getElementById('em-step2');
    if (step) step.classList.add('mmcs-card');
    paint();
  }
  var mo = new MutationObserver(function(){ bind(); });
  document.addEventListener('DOMContentLoaded', function(){
    bind();
    try { mo.observe(document.body, { childList: true, subtree: true }); } catch (e) {}
  });
  if (document.readyState !== 'loading') { bind(); try { mo.observe(document.body, { childList: true, subtree: true }); } catch (e) {} }
})();
