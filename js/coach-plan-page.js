/* COACH PLAN IN مذاكرتي — 18 Dec 2026
   Puts the المشرف plan where the student was told it lives: inside مذاكرتي, on its plan screen.
   Reads and writes the same store مذاكرتي already uses (mmSPlans), nothing else.
   Loads only when coach.js is present, i.e. behind the same flag as the coach itself.
   No network, no model, no cost. If a saved plan cannot be read, it says so and offers a new
   plan; it never deletes or rewrites a plan it does not understand. */
(function () {
  'use strict';
  if (!window.COACH) return;

  var C = function () { return window.COACH; };
  var env = function () { return window.__coachEnv ? window.__coachEnv() : null; };
  var esc = function (s) {
    return String(s == null ? '' : s).replace(/[&<>"]/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c];
    });
  };
  var f = function (n) { try { return C().fmt(n); } catch (e) { return String(n); } };
  var iso = function (d) {
    return d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0');
  };
  var WD = ['الأحد', 'الاثنين', 'الثلاثاء', 'الأربعاء', 'الخميس', 'الجمعة', 'السبت'];
  var MO = ['يناير', 'فبراير', 'مارس', 'أبريل', 'مايو', 'يونيو', 'يوليو', 'أغسطس', 'سبتمبر', 'أكتوبر', 'نوفمبر', 'ديسمبر'];
  function niceDate(s) {
    var p = String(s || '').split('-');
    if (p.length !== 3) return String(s || '');
    var d = new Date(+p[0], +p[1] - 1, +p[2]);
    return WD[d.getDay()] + ' ' + f(+p[2]) + ' ' + MO[+p[1] - 1];
  }

  /* ---------- the store ---------- */
  function plans() { try { return JSON.parse(localStorage.mmSPlans || '[]') || []; } catch (e) { return []; } }
  function savePlans(a) { try { localStorage.mmSPlans = JSON.stringify(a); return true; } catch (e) { return false; } }
  function savePlan(p) {
    var a = plans(), i = -1;
    for (var k = 0; k < a.length; k++) if (a[k] && a[k].id === p.id) { i = k; break; }
    if (i >= 0) a[i] = p; else a.unshift(p);
    return savePlans(a);
  }
  function coachPlan() {
    var p = plans().filter(function (x) { return x && x.src === 'coach'; });
    if (!p.length) return null;
    p.sort(function (a, b) { return String(b.start || '').localeCompare(String(a.start || '')); });
    return p[0];
  }

  /* A plan is readable when it has days with a date. Everything else is read defensively:
     items may be missing, may be `lessons` from an older shape, or may be plain strings. */
  function readable(p) {
    if (!p || !Array.isArray(p.days) || !p.days.length) return false;
    return p.days.every(function (d) { return d && typeof d.date === 'string'; });
  }
  function dayItems(d) {
    if (!d) return [];
    var a = d.items || d.lessons;
    return Array.isArray(a) ? a : [];
  }

  /* ---------- lesson names, from the app's own index ---------- */
  var titleCache = {};
  var partCache = {};
  function chapterTitles(sid, ch) {
    var key = sid + '/' + ch;
    if (titleCache[key]) return titleCache[key];
    var out = [], pids = [], e = env();
    try {
      var parts = ((e.index.subjects || {})[sid] || {}).chapters[ch].parts || {};
      Object.keys(parts).map(Number).sort(function (a, b) { return a - b; }).forEach(function (pid) {
        (parts[pid].lessons || []).forEach(function (l) {
          out.push(l.title_ar || l.title_en || ('جزء ' + pid + ' · درس ' + l.n));
          pids.push(pid);
        });
      });
    } catch (err) { out = []; }
    if (out.length) { titleCache[key] = out; partCache[key] = pids; }
    return out;
  }
  function itemName(it) {
    if (it == null) return '';
    if (typeof it === 'string') return it;
    var e = env();
    var byKey = e && e.lessons && e.lessons[(it.s || '') + '/' + it.ch + '/' + ((it.i || 0) + 1)];
    if (byKey && byKey.t) return byKey.t.ar || byKey.t.en;
    var list = chapterTitles(it.s, it.ch);
    if (list[it.i]) return list[it.i];
    /* no title from the app: name the chapter and part, never a bare lesson number */
    var pids = partCache[(it.s || '') + '/' + it.ch] || [];
    var pid = pids[it.i];
    return 'الفصل ' + f(it.ch || 0) + (pid != null ? ' · جزء ' + f(pid) : '') + ' · درس ' + f((it.i || 0) + 1);
  }

  /* ---------- styles, in the app's own clothes ---------- */
  var CSS = '' +
    '.cpl{border:1px solid #1b1a20;border-radius:12px;padding:14px 15px;margin:12px 0;background:rgba(255,255,255,.012);color:#f3f3f2}' +
    '.cpl h4{margin:0 0 6px;font-size:16px;color:#c8fc3c;font-weight:700}' +
    '.cpl .pills{display:flex;flex-wrap:wrap;gap:6px;margin:8px 0 10px}' +
    '.cpl .pill{border:1px solid #232026;border-radius:999px;padding:3px 9px;font-size:12px;color:#cfcfca;background:#0f0e12}' +
    '.cpl .nt{font-size:12.5px;line-height:1.8;color:#f4d97a;margin:-4px 0 10px}' +
    '.cpl .vd{font-size:13px;line-height:1.8;color:#c8fc3c}' +
    '.cpl .sv{border:1px solid #1b1a20;border-radius:10px;padding:10px 12px;margin:10px 0}' +
    '.cpl .sv b{font-size:12px;color:#9d9a94;display:block;margin-bottom:6px;font-weight:600}' +
    '.cpl .srow{display:flex;flex-wrap:wrap;gap:5px}' +
    '.cpl .s{border:1px solid #232026;border-radius:8px;padding:4px 8px;font-size:11.5px;color:#cfcdc8}' +
    '.cpl .fix{border:1px solid #3b3416;background:#14120a;border-radius:10px;padding:11px 12px;margin:10px 0}' +
    '.cpl .fixt{font-size:13px;color:#f4d97a;font-weight:700;margin-bottom:5px}' +
    '.cpl .fixtxt{font-size:13px;line-height:1.8;color:#efe9d6}' +
    '.cpl .acts{display:flex;gap:7px;margin-top:9px;flex-wrap:wrap}' +
    '.cpl .b1,.cpl .b2,.cpl .b3{border-radius:999px;padding:6px 13px;font-size:12.5px;font-family:inherit;background:transparent;cursor:pointer}' +
    '.cpl .b1{border:1px solid #c8fc3c;color:#c8fc3c}' +
    '.cpl .b2{border:1px solid #2a2730;color:#b9b7b2}' +
    '.cpl .b3{border:1px solid #232026;color:#f3f3f2}' +
    '.cpl .day{border:1px solid #1b1a20;border-radius:10px;margin:8px 0;padding:11px 12px}' +
    '.cpl .day.rev{border-color:#3b3416;background:#12100a}' +
    '.cpl .day.done{opacity:.55}' +
    '.cpl .dh{display:flex;align-items:center;gap:9px}' +
    '.cpl .bg{width:28px;height:28px;border-radius:50%;border:1px solid #c8fc3c;color:#c8fc3c;display:flex;align-items:center;justify-content:center;font-size:12px;font-weight:700;flex:none}' +
    '.cpl .day.rev .bg{border-color:#f4d97a;color:#f4d97a}' +
    '.cpl .dm{flex:1;display:flex;flex-direction:column;line-height:1.3}' +
    '.cpl .dm b{font-size:13px}' +
    '.cpl .dm span{font-size:11px;color:#8d8b86}' +
    '.cpl .dc{font-size:11px;color:#8d8b86;white-space:nowrap}' +
    '.cpl .ls{margin-top:9px;display:flex;flex-direction:column;gap:6px}' +
    '.cpl .li{display:flex;align-items:flex-start;gap:8px;font-size:12.5px;line-height:1.5;color:#e8e7e3}' +
    '.cpl .li i{width:5px;height:5px;border-radius:50%;background:#c8fc3c;margin-top:7px;flex:none}' +
    '.cpl .more{text-align:center;font-size:11.5px;color:#8d8b86;border:1px dashed #26232c;border-radius:9px;padding:8px;margin:9px 0}' +
    '.cpl .lg{border-right:2px solid #232026;padding-right:10px;margin-right:2px}' +
    '.cpl .lgi{font-size:12px;color:#cfcdc8;line-height:1.7;margin-bottom:8px}' +
    '.cpl .lgi span{display:block;font-size:10.5px;color:#8d8b86;margin-top:2px}' +
    '.cpl .bad{font-size:12.5px;color:#f4d97a;line-height:1.7}';

  function ensureCss() {
    if (document.getElementById('cplCss')) return;
    var s = document.createElement('style');
    s.id = 'cplCss'; s.textContent = CSS;
    (document.head || document.documentElement).appendChild(s);
  }

  /* ---------- the block ---------- */
  function blockHTML(p, rep) {
    var cap = p.capacity || {};
    var chips = [];
    if (p.exam) chips.push('الامتحان ' + niceDate(p.exam).replace(/^[^ ]+ /, '') + ' · باقي ' + f(Math.max(0, Math.round((new Date(p.exam + 'T00:00:00') - new Date()) / 86400000))) + ' يوم');
    if (typeof cap.lessons === 'number') chips.push(f(cap.lessons) + ' درسًا في النطاق');
    if (p.perDay && typeof p.perDay.lessons === 'number') chips.push(f(p.perDay.lessons) + ' دروس في اليوم');
    if (typeof cap.minutesPerDay === 'number') chips.push(f(cap.minutesPerDay) + ' دقيقة يوميًا');

    var verdict = (typeof cap.lessons === 'number' && cap.lessons > 0 && p.verdict) ? p.verdict : '';

    var sv = '';
    try {
      var s = C().survey(env()) || {};
      var d = s.declared || {}, m = s.measured || {};
      var act = m.activity || {}, qz = m.quiz || {}, qs = m.questions || {}, rv = m.review || {};
      sv = '<div class="sv"><b>اللي المشرف شافه في التطبيق قبل ما يخطط</b><div class="srow">' +
        '<span class="s">دروس متعلّمة ' + f(d.lessonsDone || 0) + '</span>' +
        '<span class="s">كويزات ' + f(qz.attempts || 0) + '</span>' +
        '<span class="s">امتحان تجريبي ' + f((m.mock || {}).exams || 0) + '</span>' +
        '<span class="s">مراجعة مستحقة ' + f(rv.due || 0) + '</span>' +
        '<span class="s">أسئلة محلولة ' + f(qs.answered || 0) + '</span>' +
        '<span class="s">مش متقاس: وقت الدرس · الإكمال التلقائي</span>' +
        '</div></div>';
    } catch (e) { sv = ''; }

    var fix = '';
    if (rep && (rep.changed || rep.needsDecision) && rep.line && (p.log || []).length !== acked) {
      fix = '<div class="fix"><div class="fixt">المشرف عدّل الخطة</div><div class="fixtxt">' + esc(rep.line) + '</div>' +
        '<div class="acts">' + (rep.changed ? '<button class="b1" data-cpl="keep">تمام</button><button class="b2" data-cpl="undo">رجّع زي ما كانت</button>' : '<button class="b2" data-cpl="new">اختار نطاق أصغر</button>') + '</div></div>';
    }

    var today = iso(new Date());
    var rows = [], shown = 0, skipped = 0;
    (p.days || []).forEach(function (d, i) {
      var isToday = d.date === today;
      var done = !!(p.done && p.done[i]);
      var keep = isToday || shown < 3 || d.rev || (p.days.length - i) <= 3;
      if (!keep) { skipped++; return; }
      shown++;
      var items = dayItems(d);
      var list = items.slice(0, 6).map(function (it) {
        return '<div class="li"><i></i><span>' + esc(itemName(it)) + '</span></div>';
      }).join('');
      if (items.length > 6) list += '<div class="li" style="color:#8d8b86">و' + f(items.length - 6) + ' كمان</div>';
      rows.push('<div class="day' + (d.rev ? ' rev' : '') + (done ? ' done' : '') + '">' +
        '<div class="dh"><span class="bg">' + (d.rev ? '↻' : f(i + 1)) + '</span>' +
        '<div class="dm"><b>' + (d.rev ? 'يوم مراجعة' : niceDate(d.date)) + '</b>' +
        '<span>' + (d.rev ? 'مراجعة اللي فات' : f(items.length) + ' دروس') + (isToday ? ' · النهاردة' : '') + '</span></div>' +
        '<div class="dc">' + f(d.questions || 0) + ' سؤال · ' + f(d.cards || 0) + ' كروت</div></div>' +
        (list ? '<div class="ls">' + list + '</div>' : '') +
        (d.rev ? '' : '<div class="acts"><button class="b2" data-cpl="done" data-day="' + i + '">' + (done ? 'شيل علامة خلصت' : 'خلصت اليوم ده') + '</button></div>') +
        '</div>');
    });
    var more = skipped ? '<div class="more">… و' + f(skipped) + ' يوم كمان في الخطة …</div>' : '';

    var log = '';
    if ((p.log || []).length) {
      log = '<div class="sv"><b>سجل التغييرات</b><div class="lg">' + p.log.slice(-3).reverse().map(function (e) {
        return '<div class="lgi">«' + esc(e.line || '') + '»<span>' + esc(niceDate(String(e.at || '').slice(0, 10))) + (e.perDayBefore && e.perDayAfter ? ' · من ' + f(e.perDayBefore) + ' لـ' + f(e.perDayAfter) + ' في اليوم' : '') + '</span></div>';
      }).join('') + '</div></div>';
    }

    return '<div class="cpl" id="cplBlock">' +
      '<h4>خطتك · ' + esc(p.title || '') + (p.chapters && p.chapters.length ? ' · الفصل ' + p.chapters.map(f).join(' و') : '') + '</h4>' +
      (chips.length ? '<div class="pills">' + chips.map(function (c) { return '<span class="pill">' + esc(c) + '</span>'; }).join('') + '</div>' : '') +
      (verdict ? '<div class="vd">' + esc(verdict) + '</div>' : '') +
      (p.scope && p.scope.note ? '<div class="nt">' + esc(p.scope.note) + '</div>' : '') +
      sv + fix + rows.join('') + more + log +
      '<div class="acts"><button class="b3" data-cpl="open">افتح المشرف</button><button class="b2" data-cpl="new">خطة جديدة</button></div>' +
      '</div>';
  }

  function badHTML() {
    return '<div class="cpl" id="cplBlock"><h4>فيه خطة محفوظة بشكل مش قادر أقراه</h4>' +
      '<div class="bad">الخطة دي اتعملت بنسخة قديمة من التطبيق، ومش هعدّل فيها من غير أمرك. اعمل خطة جديدة والمشرف هيبنيها من حالتك الحالية.</div>' +
      '<div class="acts"><button class="b1" data-cpl="new">اعمل خطة جديدة</button></div></div>';
  }

  /* ---------- mounting ---------- */
  function planScreen() {
    var mzk = document.getElementById('mzk');
    if (!mzk) return null;
    var head = mzk.querySelector('.mzk-h');
    var txt = head ? head.textContent : '';
    if (txt.indexOf('خطة المذاكرة') < 0) return null;
    var wrap = mzk.querySelector('.mzk-wrap');
    return wrap || mzk;
  }

  var busy = false;
  var acked = 0;   /* how many log entries the student has already seen and accepted */

  function mount() {
    var host = planScreen();
    if (!host) return;

    var p = coachPlan();
    if (!p) { var gone = document.getElementById('cplBlock'); if (gone) gone.remove(); return; }

    ensureCss();

    var html, rep = null;
    if (!readable(p)) html = badHTML();
    else {
      try { rep = C().repair(p, env()); } catch (e) { rep = null; }
      if (rep && rep.changed) savePlan(p);
      html = blockHTML(p, rep);
    }

    /* the signature is taken AFTER the repair, so the render that carries the banner is the
       same state the next tick sees; otherwise the banner would vanish on the next mutation. */
    var sig = p.id + '|' + (p.days || []).length + '|' + JSON.stringify(p.done || {}) + '|' +
      (p.log || []).length + '|' + readable(p) + '|' + acked;
    /* a repair that just happened must be drawn even when the stored state now matches what is
       on screen: the banner is the whole point of that draw. */
    var force = !!(rep && rep.changed);
    var old = document.getElementById('cplBlock');
    /* same plan, same state, same place: nothing to redraw. This is what stops the observer
       from waking itself on its own insert. */
    if (!force && old && old.dataset.sig === sig && old.parentNode === host) return;
    if (old) old.remove();

    var box = document.createElement('div');
    box.innerHTML = html;
    var node = box.firstChild;
    node.dataset.sig = sig;

    /* the hub keeps the scroll offset it had when the student tapped the tile, which leaves the
       screen's own title tucked under the top bar. Opening a screen should start at its top. */
    if (!document.getElementById('cplBlock') && window.scrollY > 0 && window.scrollY < 400) {
      window.scrollTo(0, 0);
    }

    var sub = host.querySelector('.mzk-sub');
    if (sub && sub.parentNode === host) sub.parentNode.insertBefore(node, sub.nextSibling);
    else host.insertBefore(node, host.firstChild);

    /* the hub's own empty block says "ارفع ملف الأول"; with a plan on screen that is wrong */
    var empty = host.querySelector('.mzk-empty');
    if (empty) empty.style.display = 'none';

    node.addEventListener('click', function (ev) {
      var b = ev.target.closest ? ev.target.closest('[data-cpl]') : null;
      if (!b || busy) return;
      var act = b.getAttribute('data-cpl');
      var cur = coachPlan();
      busy = true;
      try {
        if (act === 'open' && typeof window.go === 'function') window.go({ p: 'coach' });
        else if (act === 'new' && typeof window.go === 'function') window.go({ p: 'coach' });
        else if (act === 'keep') { acked = (cur && cur.log ? cur.log.length : acked); mount(); }
        else if (act === 'undo' && cur) { C().undoRepair(cur); savePlan(cur); mount(); }
        else if (act === 'done' && cur) {
          var i = +b.getAttribute('data-day');
          cur.done = cur.done || {};
          if (cur.done[i]) delete cur.done[i]; else cur.done[i] = 1;
          savePlan(cur); mount();
        }
      } finally { busy = false; }
    });
  }

  function boot() {
    var app = document.getElementById('app');
    if (!app) return setTimeout(boot, 400);
    new MutationObserver(function () { setTimeout(mount, 60); })
      .observe(app, { childList: true, subtree: true });
    mount();
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
  else boot();
})();
