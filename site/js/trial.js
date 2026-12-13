/* Trial gate for paid parts.
 *
 * Three states, and the price always comes from /pay/config - never from this file:
 *   price   - no session, or the trial ended: show the plans the server sends
 *   open    - an active entitlement (trial or paid): the part renders as usual
 *   blocked - the server refused (device already used another trial, or storage failed)
 *
 * The server is the only judge. If it cannot be reached, the answer is "blocked", because a
 * gate that opens when it cannot check is not a gate.
 */
(function () {
  var API = 'https://medmaster-bot.mye-med.workers.dev';
  var DEV_KEY = 'myeTrialDev';
  var paidKeys = null, paidLoading = null;

  function device() {
    try {
      var d = localStorage.getItem(DEV_KEY);
      if (!d || d.length < 12) {
        d = (crypto.randomUUID ? crypto.randomUUID() : String(Date.now()) + Math.random().toString(16).slice(2)).replace(/-/g, '');
        localStorage.setItem(DEV_KEY, d);
      }
      return d;
    } catch (e) { return ''; }
  }

  function token() {
    try {
      var keys = ['myeTok', 'token', 'authToken', 'mye_token'];
      for (var i = 0; i < keys.length; i++) { var v = localStorage.getItem(keys[i]); if (v) return v; }
    } catch (e) {}
    return '';
  }

  function loadPaid() {
    if (paidKeys) return Promise.resolve(paidKeys);
    if (paidLoading) return paidLoading;
    paidLoading = fetch('data/paid-parts.json?t=' + Date.now(), { cache: 'no-store' })
      .then(function (r) { return r.ok ? r.json() : { parts: [] }; })
      .then(function (j) { paidKeys = (j && j.parts) || []; return paidKeys; })
      .catch(function () { paidKeys = []; return paidKeys; });
    return paidLoading;
  }

  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }

  function screen(inner) {
    var el = document.getElementById('trialScreen');
    if (!el) {
      el = document.createElement('div');
      el.id = 'trialScreen';
      el.setAttribute('dir', 'rtl');
      el.style.cssText = 'position:fixed;inset:0;z-index:9999;overflow:auto;background:var(--bg,#0b1d23);color:var(--fg,#e2e8f0);padding:18px;font-family:inherit';
      document.body.appendChild(el);
    }
    el.innerHTML = '<div style="max-width:640px;margin:24px auto">' + inner + '</div>';
    el.style.display = 'block';
    return el;
  }

  function close() { var el = document.getElementById('trialScreen'); if (el) el.style.display = 'none'; }

  function plansHTML(cfg) {
    var p = (cfg && cfg.plans) || {};
    var order = ['month', 'term', 'year'];
    var rows = order.filter(function (k) { return p[k]; }).map(function (k) {
      var x = p[k];
      return '<div style="display:flex;justify-content:space-between;border-bottom:1px solid rgba(255,255,255,.12);padding:10px 0">'
        + '<b>' + esc(x.ar || k) + '</b><span>' + esc(x.price) + ' جنيه / ' + esc(x.days) + ' يوم</span></div>';
    }).join('');
    if (!rows) return '<div style="padding:12px 0;color:#fbbf24">' + esc((cfg && cfg.note) || 'غير متاح دلوقتي.') + '</div>';
    return rows;
  }

  function priceScreen(cfg, note) {
    return screen('<h2 style="margin:0 0 6px">بنك الأسئلة — للمشتركين</h2>'
      + '<p style="opacity:.85;margin:0 0 14px">المكتبة مجانية بالكامل. بنك الأسئلة بشرح كل سؤال بيتفتح باشتراك، وأول ٣ أيام علينا.</p>'
      + (note ? '<p style="color:#fbbf24;margin:0 0 12px">' + esc(note) + '</p>' : '')
      + plansHTML(cfg)
      + (cfg && cfg.unavailable ? '' : '<p style="opacity:.7;font-size:13px;margin-top:14px">الدفع: ' + esc((cfg && cfg.note) || '') + '</p>')
      + '<button id="trialBack" style="margin-top:14px;padding:10px 16px;border-radius:10px;border:0;background:#0d9488;color:#fff">رجوع</button>')
      .querySelector('#trialBack').onclick = close;
  }

  function trialScreen(cfg, until) {
    var el = screen('<h2 style="margin:0 0 6px">التجربة شغالة</h2>'
      + '<p style="opacity:.85">كل الأجزاء المدفوعة وبنك الأسئلة مفتوحين لحد <b>' + esc(new Date(until).toLocaleString('ar-EG')) + '</b>.</p>'
      + '<p style="opacity:.7;font-size:13px">بعد كده بيتقفلوا، واللي نزّلته بيفضل معاك.</p>'
      + '<button id="trialGo" style="margin-top:12px;padding:10px 16px;border-radius:10px;border:0;background:#0d9488;color:#fff">افتح الجزء</button>');
    el.querySelector('#trialGo').onclick = close;
  }

  function config() {
    return fetch(API + '/pay/config', { cache: 'no-store' }).then(function (r) { return r.json(); }).catch(function () { return null; });
  }

  // returns 'free' (not a paid part), 'open', or 'blocked'
  function gate(key) {
    return loadPaid().then(function (list) {
      if (list.indexOf(key) < 0) return 'free';
      var t = token();
      if (!t) return config().then(function (cfg) { priceScreen(cfg); return 'blocked'; });
      return fetch(API + '/trial/start', {
        method: 'POST',
        headers: { 'content-type': 'application/json', authorization: 'Bearer ' + t },
        body: JSON.stringify({ device: device() })
      }).then(function (r) { return r.json().then(function (j) { return { s: r.status, j: j }; }); })
        .then(function (x) {
          if (x.s === 200 && x.j.active) { trialScreen(null, x.j.until); return 'open'; }
          return config().then(function (cfg) {
            var note = x.j && x.j.error === 'device_used' ? 'التجربة اتاخدت قبل كده على الجهاز ده.'
              : x.j && x.j.error === 'trial_used' ? 'تجربتك خلصت.' : '';
            priceScreen(cfg, note);
            return 'blocked';
          });
        })
        .catch(function () { priceScreen(null, 'مش قادرين نتأكد من الاشتراك دلوقتي.'); return 'blocked'; });
    });
  }

  window.MyeTrial = { gate: gate, device: device, close: close };
})();
