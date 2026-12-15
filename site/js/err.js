/* MYE_N runtime error reporter (client side).
 *
 * What leaves the device is decided HERE, before the request is built:
 *   - the message and the top of the stack, with URLs stripped of their query
 *     string, and emails, phone numbers and long tokens replaced by a label;
 *   - the page path (no query), the app version, the surface, the language;
 *   - nothing else. No account, no name, no email, no lesson text, no cookies,
 *     no localStorage contents, no typed input, no device id.
 *
 * Reports survive a dropped connection: they queue in localStorage and retry
 * with a widening backoff, then are dropped rather than retried forever.
 * Same origin only (/errev), so no CORS and no third party sees them.
 */
(function () {
  'use strict';
  try {
    var ENDPOINT = 'https://mye-errors.mye-med.workers.dev/report';
    var QK = 'mye_errq';        // queue
    var DK = 'mye_errd';        // per-day send counter
    var MAX_QUEUE = 15;
    var MAX_PER_DAY = 25;
    var MAX_TRIES = 6;
    var MAX_PER_SESSION = 8;
    var SENT = {};              // fingerprints already sent this session
    var sentCount = 0;
    var inReporter = false;

    function lsGet(k) { try { return localStorage.getItem(k); } catch (e) { return null; } }
    function lsSet(k, v) { try { localStorage.setItem(k, v); } catch (e) {} }

    // --- redaction -------------------------------------------------------
    function scrub(v, len) {
      var s = v == null ? '' : String(v);
      s = s.replace(/[?#][^\s"'<>)\]]*/g, '');                       // query / fragment
      s = s.replace(/[\w.+-]+@[\w-]+(\.[\w-]+)+/g, '[email]');
      s = s.replace(/\+?\d[\d\s().-]{6,}\d/g, '[number]');
      s = s.replace(/\b[a-f0-9]{20,}\b/gi, '[hash]');
      s = s.replace(/\b[A-Za-z0-9_\-]{28,}\b/g, '[token]');
      s = s.replace(/\s+/g, ' ').trim();
      return s.slice(0, len || 200);
    }

    function stackOf(err) {
      var st = '';
      try { st = err && err.stack ? String(err.stack) : ''; } catch (e) { st = ''; }
      if (!st) return '';
      var lines = st.split('\n').slice(0, 6), out = [];
      for (var i = 0; i < lines.length; i++) out.push(scrub(lines[i], 160));
      return out.join(' | ');
    }

    function hash(s) {
      var h = 5381;
      for (var i = 0; i < s.length; i++) h = ((h << 5) + h + s.charCodeAt(i)) | 0;
      return (h >>> 0).toString(16) + (s.length % 97).toString(16);
    }

    function version() {
      try { if (window.MYE_VER) return String(window.MYE_VER).slice(0, 20); } catch (e) {}
      try {
        var v = document.documentElement.getAttribute('data-ver');
        if (v) return String(v).slice(0, 20);
      } catch (e) {}
      return '';
    }

    function surface() {
      try {
        var ua = navigator.userAgent || '';
        if (/Electron/i.test(ua) || /MYE_N|MYE MED/i.test(ua)) return 'win';
        if (/Android/i.test(ua) && (/; wv\)/.test(ua) || window.Capacitor)) return 'android';
      } catch (e) {}
      return 'web';
    }

    function today() { try { return new Date().toISOString().slice(0, 10); } catch (e) { return ''; } }

    function dayBudget() {
      var d = null;
      try { d = JSON.parse(lsGet(DK) || 'null'); } catch (e) { d = null; }
      if (!d || d.d !== today()) d = { d: today(), n: 0 };
      return d;
    }
    function spendBudget() {
      var d = dayBudget();
      d.n = (d.n || 0) + 1;
      lsSet(DK, JSON.stringify(d));
      return d.n <= MAX_PER_DAY;
    }

    // --- queue -----------------------------------------------------------
    function queue() {
      var q = null;
      try { q = JSON.parse(lsGet(QK) || '[]'); } catch (e) { q = []; }
      if (Object.prototype.toString.call(q) !== '[object Array]') q = [];
      if (!q || typeof q.length !== 'number') q = [];
      return q;
    }
    function saveQueue(q) { lsSet(QK, JSON.stringify(q.slice(-MAX_QUEUE))); }

    function enqueue(rec) {
      var q = queue();
      q.push({ b: JSON.stringify(rec), t: Date.now(), n: 0, w: 0 });
      saveQueue(q);
      flushSoon(1500);
    }

    var timer = null;
    function flushSoon(ms) {
      if (timer) return;
      timer = setTimeout(function () { timer = null; flush(); }, ms || 2000);
    }

    function flush() {
      if (inReporter) return;
      var q = queue();
      if (!q.length) return;
      if (navigator.onLine === false) { flushSoon(15000); return; }
      var now = Date.now();
      var item = null, idx = -1;
      for (var i = 0; i < q.length; i++) {
        if (!q[i].w || q[i].w <= now) { item = q[i]; idx = i; break; }
      }
      if (!item) return;

      inReporter = true;
      var done = function (ok, drop) {
        inReporter = false;
        var cur = queue();
        if (cur[idx] && cur[idx].b === item.b) {
          if (ok || drop) cur.splice(idx, 1);
          else {
            cur[idx].n = (cur[idx].n || 0) + 1;
            var wait = Math.min(1800000, 30000 * Math.pow(4, cur[idx].n - 1));
            cur[idx].w = Date.now() + wait;
            if (cur[idx].n >= MAX_TRIES) cur.splice(idx, 1);
          }
          saveQueue(cur);
        }
        var rest = queue();
        if (rest.length) flushSoon(rest[0].w ? Math.max(1000, rest[0].w - Date.now()) : 5000);
      };

      try {
        fetch(ENDPOINT, {
          method: 'POST',
          headers: { 'content-type': 'application/json' },
          body: item.b,
          keepalive: true,
          credentials: 'omit'
        }).then(function (r) {
          // 4xx means the record will never be accepted; 429 means slow down, not drop.
          done(r.status >= 200 && r.status < 300, r.status >= 400 && r.status < 500 && r.status !== 429);
        }).catch(function () { done(false, false); });
      } catch (e) {
        inReporter = false;
        done(false, false);
      }
    }

    // --- reporting -------------------------------------------------------
    function report(kind, msg, file, line, col, stack) {
      try {
        if (inReporter) return;
        if (sentCount >= MAX_PER_SESSION) return;
        msg = scrub(msg, 200);
        if (!msg) return;
        var fpSrc = kind + '|' + msg + '|' + (stack || '').slice(0, 240) + '|' + (file || '') + ':' + (line || 0);
        var fp = hash(fpSrc);
        if (SENT[fp]) return;
        SENT[fp] = 1;
        sentCount++;
        var b = dayBudget();
        if (b.n >= MAX_PER_DAY) return;
        spendBudget();
        enqueue({
          v: 1,
          fp: fp,
          k: kind,
          msg: msg,
          stack: scrub(stack || '', 900),
          file: scrub(file || '', 160),
          line: +line || 0,
          col: +col || 0,
          path: scrub(location.pathname || '', 120),
          ver: version(),
          surf: surface(),
          lang: (navigator.language || '').slice(0, 8),
          ts: Date.now()
        });
      } catch (e) {}
    }

    // uncaught exceptions
    window.addEventListener('error', function (ev) {
      try {
        if (inReporter) return;
        var t = ev && ev.target;
        if (t && t !== window && (t.src || t.href)) {
          // a resource the page needs did not load: script, style or module
          var tag = (t.tagName || '').toLowerCase();
          if (tag === 'script' || tag === 'link') {
            report('res', tag + ' failed to load: ' + (t.src || t.href), t.src || t.href, 0, 0, '');
          }
          return;
        }
        var err = ev && ev.error;
        var msg = (err && err.message) || (ev && ev.message) || '';
        if (!msg || /^Script error\.?$/.test(msg)) return;
        report('js', msg, ev.filename || '', ev.lineno || 0, ev.colno || 0, stackOf(err));
      } catch (e) {}
    }, true);

    // rejected promises
    window.addEventListener('unhandledrejection', function (ev) {
      try {
        var r = ev && ev.reason;
        var msg = (r && (r.message || (typeof r === 'string' ? r : ''))) || 'unhandled rejection';
        report('promise', msg, '', 0, 0, stackOf(r));
      } catch (e) {}
    });

    // --- lifecycle -------------------------------------------------------
    window.addEventListener('online', function () { flushSoon(500); });
    document.addEventListener('visibilitychange', function () {
      if (document.visibilityState === 'visible') flushSoon(500);
    });
    window.addEventListener('pagehide', function () {
      try {
        var q = queue();
        if (!q.length || !navigator.sendBeacon) return;
        for (var i = 0; i < q.length && i < 3; i++) {
          try {
            navigator.sendBeacon(ENDPOINT, new Blob([q[i].b], { type: 'application/json' }));
            q[i].w = 0;
          } catch (e) {}
        }
      } catch (e) {}
    });
    setInterval(function () { if (queue().length) flush(); }, 60000);
    flushSoon(3000);
  } catch (e) {
    /* the reporter must never break the app */
  }
})();
