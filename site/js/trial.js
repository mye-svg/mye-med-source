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

  /* The app stores the session in localStorage.mmAuth as {token,user}. token() above looks in
     other keys and always came back empty, so the price screen offered a sign-in button to
     visitors who were already signed in. This is a display check only: it does not change what
     the gate does. */
  function authUser() {
    try { var a = JSON.parse(localStorage.getItem('mmAuth') || 'null'); return !!(a && a.user); } catch (e) { return false; }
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
      el.style.cssText = 'position:fixed;inset:0;z-index:9999;overflow:auto;background:#071317!important;color:#e6f1ef!important;padding:18px;font-family:inherit';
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
      return '<div data-plan="' + esc(k) + '" style="display:flex;justify-content:space-between;border-bottom:1px solid rgba(255,255,255,.12);padding:10px 0;cursor:pointer;border-radius:8px">'
        + '<b>' + esc(x.ar || k) + '</b><span>' + esc(x.price) + ' جنيه / ' + esc(x.days) + ' يوم</span></div>';
    }).join('');
    if (!rows) return '<div style="padding:12px 0;color:#fbbf24">' + esc((cfg && cfg.note) || 'غير متاح دلوقتي.') + '</div>';
    return rows;
  }


  /* The price rows are the only place on this screen where a plan can be pointed at. Selecting
     one writes the same mmPayIntent the wall reads, so the wall opens on that plan instead of
     on its month default. */
  function bindPlans() {
    try {
      var el = document.getElementById('trialScreen'); if (!el) return;
      var cur = null; try { var i = JSON.parse(localStorage.getItem('mmPayIntent') || 'null'); cur = i && i.plan; } catch (e) {}
      var rows = el.querySelectorAll('[data-plan]');
      function paint() {
        for (var n = 0; n < rows.length; n++) {
          var on = rows[n].getAttribute('data-plan') === cur;
          rows[n].style.background = on ? 'rgba(45,212,191,.16)' : '';
          rows[n].style.padding = '10px 8px';
        }
      }
      for (var n = 0; n < rows.length; n++) {
        (function (row) {
          row.onclick = function () {
            cur = row.getAttribute('data-plan');
            try { localStorage.setItem('mmPayIntent', JSON.stringify({ plan: cur, ts: Date.now() })); } catch (e) {}
            paint();
          };
        })(rows[n]);
      }
      paint();
    } catch (e) {}
  }

  var BASE = 'display:block;width:100%;box-sizing:border-box;margin:0 0 12px;padding:16px 18px;border-radius:14px;font-family:inherit;font-size:17px;line-height:1.25;text-align:center;cursor:pointer;';
  var BTN = BASE + 'background:#0f766e!important;color:#ffffff!important;border:0!important;font-weight:700!important;';
  var BTN2 = BASE + 'background:transparent!important;color:#2dd4bf!important;border:2px solid #2dd4bf!important;font-weight:600!important;';
  var BTN3 = 'display:block;width:100%;box-sizing:border-box;margin:2px 0 0;padding:12px;background:transparent!important;border:0!important;color:#94a3b8!important;font-family:inherit;font-size:15px;text-decoration:underline;cursor:pointer;';
  function priceScreen(cfg, note, kind, retry) {
    var isPart = kind === 'part';
    var signed = !!token() || !!authUser();
    /* One surface at a time: if the pay wall is up, it goes away before the price
       screen draws, so the wall can never cover this screen. */
    try { var _pw = document.getElementById('mmPW'); if (_pw) { var _pc = document.getElementById('mmPClose'); if (_pc) _pc.click(); else _pw.parentNode.removeChild(_pw); } } catch (e) {}
    var el = screen('<h2 style="margin:0 0 6px;color:#e6f1ef">' + (isPart ? 'الجزء ده للمشتركين' : 'بنك الأسئلة — للمشتركين') + '</h2>'
      + (cfg && cfg.unavailable ? '' : '<p style="opacity:.85;margin:0 0 14px">'
          + (isPart ? 'الجزء ده بيتفتح باشتراك. باقي المكتبة مجانية، وأول أسبوع علينا.'
                    : 'المكتبة مجانية بالكامل. بنك الأسئلة بشرح كل سؤال بيتفتح باشتراك، وأول أسبوع علينا.') + '</p>')
      + (note ? '<p style="color:#fbbf24;margin:0 0 12px">' + esc(note) + '</p>' : '')
      + '<p id="trialWallet" style="display:none;color:#e6f1ef;margin:0 0 12px;font-weight:800;font-size:18px"></p>'
      + plansHTML(cfg)
      + '<div style="margin-top:18px">'
      + '<button id="trialStart" style="' + BTN + '">ابدأ الأسبوع المجاني</button>'
      + (signed ? '' : '<button id="trialSignin" style="' + BTN2 + '">سجّل الدخول / اعمل حساب</button>')
      + '<button id="trialSub" style="' + BTN2 + '">اشترك</button>'
      + '<button id="trialBack" style="' + BTN3 + '">رجوع</button>'
      + '</div><p id="trialMsg" style="color:#fbbf24;margin:10px 0 0;min-height:20px"></p><p id="trialSubMsg" style="color:#e2e8f0;background:rgba(15,118,110,.25);border:1px solid rgba(45,212,191,.5);border-radius:12px;padding:12px;margin:10px 0 0;font-size:14.5px;line-height:1.7;display:none"></p>');
    var q = function (id) { return el.querySelector('#' + id); };
    var msg = function (t) { var m = q('trialMsg'); if (m) m.textContent = t; };
    /* The number is public - the auth worker serves it to anonymous callers - so read that
       source here rather than /pay/config, which returns an empty wallet. The two walls must
       never disagree about where a student sends money. */
    try {
      fetch('https://mye-med-auth.mye-med.workers.dev/api/pay/public', { cache: 'no-store' })
        .then(function (r) { return r.json() })
        .then(function (p) {
          if (!p || !p.wallet) return;
          var w = q('trialWallet');
          if (w) { w.textContent = 'حوّل على فودافون كاش: ' + p.wallet; w.style.display = 'block'; }
        }).catch(function () {});
    } catch (e) {}
    // Close this overlay BEFORE routing. Routing under it left the new screen painted
    // underneath the price screen, so «اعمل حساب» looked like a dead button.
    var nav = function (o) { close(); if (window.__go) return window.__go(o); location.href = '/'; };
    if (q('trialSignin')) q('trialSignin').onclick = function () {
      /* Carry a return path the way /sub's sign-in button does, or authSave has nowhere
         to send the visitor and they end up on the account screen. */
      try { var _u = new URL(location.href); _u.searchParams.set('back', '/sub'); history.replaceState(null, '', _u.pathname + _u.search + _u.hash); } catch (e) {}
      nav({ p: 'auth' });
    };
    if (q('trialSub')) q('trialSub').onclick = function () {
      // The subscribe flow already ships inside the app: the #mmPay wall in index.html
      // reads the plans from /pay/config, shows the Vodafone Cash number, takes «دفعت»
      // (POST /pay/request -> the panel's requests list) and redeems the activation code
      // (POST /pay/redeem). {p:'pro'} was the Pro atlas, not a payment page.
      // The standalone subscribe page, its own URL, a full page load: the whole button
      // area is one tap target and nothing is drawn under this overlay.
      close();
      /* Finish the purchase where the plan is chosen and the wallet is shown: the in-app wall.
         /sub stays as the fallback only if the wall is not on this build. */
      try { if (typeof window.mmPayOpen === 'function') { window.mmPayOpen(); return } } catch (e) {}
      try { location.assign('/sub'); return } catch (e) {}
      // Only if the navigation itself is impossible: the in-app pay page is still there.
      if (typeof window.mmPayOpen === 'function') { try { window.mmPayOpen(); return } catch (e2) {} }
      var sm = q('trialSubMsg');
      if (sm) { sm.style.display = 'block';
        sm.textContent = 'الاشتراك بيتم بتحويل على فودافون كاش. سجّل الدخول الأول عشان يظهرلك رقم التحويل وخطوات الدفع وكود التفعيل.'; }
    };
    bindPlans();
    if (q('trialBack')) q('trialBack').onclick = close;
    if (q('trialStart')) q('trialStart').onclick = function () {
      if (!token()) { msg('سجّل الدخول الأول عشان تبدأ الأسبوع المجاني.'); nav({ p: 'auth' }); return; }
      var b = q('trialStart'); b.disabled = true; b.textContent = '...';
      fetch(API + '/trial/start', { method: 'POST', headers: { 'content-type': 'application/json', authorization: 'Bearer ' + token() }, body: JSON.stringify({ device: device() }) })
        .then(function (r) { return r.text().then(function (t) { var j = null; try { j = JSON.parse(t) } catch (e) {} return { s: r.status, j: j }; }); })
        .then(function (x) {
          if (x.s === 200 && x.j && x.j.active) { close(); if (retry) retry(); return; }
          b.disabled = false; b.textContent = 'ابدأ الأسبوع المجاني';
          /* A stranger tapping the free week is signed out, so the request carries an empty
             bearer and the worker answers 401. That is "sign in first", not a connection
             problem - telling them the connection failed is wrong on the one control that
             converts a stranger. */
          if (x.s === 401) { msg('سجّل الدخول الأول عشان تبدأ الأسبوع المجاني.'); return; }
          msg(x.j && x.j.error === 'device_used' ? 'التجربة اتاخدت قبل كده على الجهاز ده.'
            : x.j && x.j.error === 'trial_used' ? 'تجربتك خلصت.' : 'مش قادرين نبدأ التجربة دلوقتي.');
        })
        .catch(function () { b.disabled = false; b.textContent = 'ابدأ الأسبوع المجاني'; msg('مشكلة اتصال.'); });
    };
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

  // Which of these keys are paid? The list comes from data/paid-parts.json.
  // A key is paid if the list names it, or names its section:
  //   msk/2/1 is paid when msk is locked, so locking a subject locks every part inside it.
  function paidIn(list, keys) {
    for (var i = 0; i < keys.length; i++) {
      var k = String(keys[i]);
      if (list.indexOf(k) >= 0) return k;
      var pre = k.split('/')[0];
      if (pre && pre !== k && list.indexOf(pre) >= 0) return pre;
    }
    return null;
  }


  /* 18 Dec 2026: the paid list the gate reads is a static snapshot written by the deploy, so a
     section marked paid in the panel reaches a student at the next deploy, not at once. The hook
     below closes that gap without putting a Worker call back on the open path: when the snapshot
     says a section is free, the first time the student opens it we ask the Worker once, keep the
     answer for that section for ten minutes, and refuse if the live answer says paid. A cold
     open still makes no Worker call; opening a section costs at most one, once. */
  var _liveP = null;
  function livePaid() {
    if (_liveP) return _liveP;
    _liveP = fetch(API + '/pay/config', { cache: 'no-store' })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (j) { return (j && Array.isArray(j.paid)) ? j.paid : null; })
      .catch(function () { return null; });   // null means "could not ask", never "nothing is paid"
    return _liveP;
  }
  function liveKey(keys) { return 'myeLive:' + keys.slice().sort().join(','); }
  function liveKnown(keys) {
    try { var v = JSON.parse(sessionStorage.getItem(liveKey(keys)) || 'null');
      if (v && v.ts && (Date.now() - v.ts) < 600000) return v.v; } catch (e) {}
    return null;
  }
  function liveRemember(keys, v) {
    try { sessionStorage.setItem(liveKey(keys), JSON.stringify({ ts: Date.now(), v: v })); } catch (e) {}
  }

  // One answer for every way a part can be opened: 'free', 'open' or 'blocked'.
  // The server is still the only judge; if it cannot be reached the answer is 'blocked'.
  function gateAny(keys, retry) {
    if (!keys || !keys.length) return Promise.resolve('free');
    return loadPaid().then(function (list) {
      var hit = paidIn(list, keys);
      if (!hit) {
        var known = liveKnown(keys);
        if (known === 'paid') hit = 'live';
        else if (known === 'free') return 'free';
        else return livePaid().then(function (live) {
          if (!live) return 'free';                 // could not ask: keep the snapshot's answer
          var h2 = paidIn(live, keys);
          liveRemember(keys, h2 ? 'paid' : 'free');
          if (!h2) return 'free';
          return gatePaid(keys, retry);
        });
      }
      return gatePaid(keys, retry);
    });
  }

  function gatePaid(keys, retry) {
    return Promise.resolve().then(function () {
      var t = token();
      if (!t) return config().then(function (cfg) { priceScreen(cfg, null, 'part', retry); return 'blocked'; });
      return fetch(API + '/trial/start', {
        method: 'POST',
        headers: { 'content-type': 'application/json', authorization: 'Bearer ' + t },
        body: JSON.stringify({ device: device() })
      }).then(function (r) { return r.json().then(function (j) { return { s: r.status, j: j }; }); })
        .then(function (x) {
          if (x.s === 200 && x.j.active && x.j.owner) {
            // The owner account is always active. Say so once per session instead of
            // opening the part silently: an invisible bypass is how a test proves nothing.
            try { if (!sessionStorage.getItem('myeOwnerBadge')) { sessionStorage.setItem('myeOwnerBadge', '1');
              if (window.toast) window.toast('حساب المالك — الدخول مفتوح بدون اشتراك'); } } catch (e) {}
            return 'open';
          }
          if (x.s === 200 && x.j.active) { trialScreen(null, x.j.until); return 'open'; }
          return config().then(function (cfg) {
            var note = x.j && x.j.error === 'device_used' ? '\u0627\u0644\u062a\u062c\u0631\u0628\u0629 \u0627\u062a\u0627\u062e\u062f\u062a \u0642\u0628\u0644 \u0643\u062f\u0647 \u0639\u0644\u0649 \u0627\u0644\u062c\u0647\u0627\u0632 \u062f\u0647.'
              : x.j && x.j.error === 'trial_used' ? '\u062a\u062c\u0631\u0628\u062a\u0643 \u062e\u0644\u0635\u062a.' : '';
            priceScreen(cfg, note, 'part', retry);
            return 'blocked';
          });
        })
        .catch(function () { priceScreen(null, '\u0645\u0634 \u0642\u0627\u062f\u0631\u064a\u0646 \u0646\u062a\u0623\u0643\u062f \u0645\u0646 \u0627\u0644\u0627\u0634\u062a\u0631\u0627\u0643 \u062f\u0644\u0648\u0642\u062a\u064a.'); return 'blocked'; });
        });
  }

  function gate(key, retry) { return gateAny([key], retry); }

  // Every paid key under a subject, for the whole-subject files that carry no part number.
  function paidFor(subject) {
    return loadPaid().then(function (list) {
      var pre = String(subject || '') + '/';
      return list.filter(function (k) { return String(k).indexOf(pre) === 0; });
    });
  }

  // The student's own entitlement. Read once per page, never stored.
  var _entP = null;
  function ent() {
    if (_entP) return _entP;
    var t = token();
    if (!t) return Promise.resolve({ active: false });
    _entP = fetch(API + '/trial/me', { headers: { authorization: 'Bearer ' + t }, cache: 'no-store' })
      .then(function (r) { return r.json().then(function (j) { return { active: !!(j && j.active), until: (j && j.until) || 0 }; }); })
      .catch(function () { return { active: false }; });
    return _entP;
  }

  // 'free' | 'paid' | 'open' for one part key. Same two facts the gate uses:
  // data/paid-parts.json, and whether this student is entitled.
  function stateFor(key) {
    if (!key) return Promise.resolve('free');
    return loadPaid().then(function (list) {
      if (!paidIn(list, [key])) return 'free';
      return ent().then(function (e) { return e.active ? 'open' : 'paid'; });
    }).catch(function () { return 'paid'; });
  }

  // 'free' | 'paid' | 'open' for a whole section. A section card carries no part number, so
  // it is asked as a section: paid when the same file the gate reads lists the subject itself
  // (a bare subject key gates every part under it) or any part under it.
  function sectionState(subject) {
    if (!subject) return Promise.resolve('free');
    var s = String(subject), pre = s + '/';
    return loadPaid().then(function (list) {
      var hit = false;
      for (var i = 0; i < list.length; i++) {
        var k = String(list[i]);
        if (k === s || k.indexOf(pre) === 0) { hit = true; break; }
      }
      if (!hit) return 'free';
      return ent().then(function (e) { return e.active ? 'open' : 'paid'; });
    }).catch(function () { return 'paid'; });
  }

  window.MyeTrial = { gate: gate, gateAny: gateAny, paidFor: paidFor, stateFor: stateFor, sectionState: sectionState, device: device, close: close };
})();
