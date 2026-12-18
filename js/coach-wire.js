/* COACH WIRING - 17 Dec 2026
   Loads the coach module (js/coach.js, from the assistant lane, unmodified) behind a flag.
   THE FLAG IS OFF BY DEFAULT. It was turned on for an apex test on 17 Dec 2026 and turned back off
   the same evening. The zero-lesson plan that test produced was the app's index not being loaded
   yet when the plan was asked for: coach.js answers that with reason 'no-index' and its own hint.
   submit now waits for the index and retries once, and a scope that is genuinely empty shows the
   module's hint and saves nothing. With the flag off this file returns before doing anything:
   no reads, no card, no route.

   Turn it on for one device:   localStorage.mmCoach="1"   then reload
   or for one visit:            https://mye-med.pages.dev/?coach=1

   What it adds, and nothing else:
     - a home card with the repair line, when a coach plan exists;
     - go({p:'coach'}) renders the intake/survey/capacity/plan screen;
     - saving a plan upserts mmSPlans by id, the store مذاكرتي already reads.
   It does NOT tick lessons, does NOT record lesson open/close times, and does NOT show the
   pace estimate: that number is a placeholder and is deliberately absent from this UI. */
(function () {
  var ON = function () {
    try {
      return localStorage.getItem('mmCoach') === '1' || /[?&]coach=1\b/.test(location.search);
    } catch (e) { return false; }
  };
  window.__coachOn = ON;
  if (!ON()) return;

  var $ = function (id) { return document.getElementById(id); };
  var esc = function (s) {
    return String(s == null ? '' : s).replace(/[&<>"]/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c];
    });
  };
  var C = function () { return window.COACH; };
  var env = function () { return window.__coachEnv ? window.__coachEnv() : null; };
  var view = function () { return window.__coachView ? window.__coachView() : null; };
  var plans = function () {
    try { return JSON.parse(localStorage.mmSPlans || '[]'); } catch (e) { return []; }
  };
  var savePlans = function (a) {
    try { localStorage.mmSPlans = JSON.stringify(a); return true; } catch (e) { return false; }
  };

  /* The app fetches packs/index-core.json in the background, so a student can reach this screen
     before env().index exists. Waiting beats reporting an empty scope that is only empty because
     the index has not arrived. One retry, then the module's own hint. */
  var idxTries = 0;
  function waitForIndex(then) {
    var t = 0;
    var tick = setInterval(function () {
      var e = env();
      if (e && e.index && e.index.subjects) { clearInterval(tick); then(true); return; }
      if (++t >= 25) { clearInterval(tick); then(false); }
    }, 400);
  }

  /* ---------- the home card ---------- */
  function coachPlan() {
    var p = plans().filter(function (x) { return x && x.src === 'coach'; });
    if (!p.length) return null;
    return p.sort(function (a, b) { return String(b.start || '').localeCompare(String(a.start || '')); })[0];
  }

  function dropCard() { var c = $('coachCard'); if (c) c.remove(); }

  /* what the card says when nothing needed repairing: today's share of the plan */
  function todayLine(p) {
    var t = new Date();
    var iso = t.getFullYear() + '-' + String(t.getMonth() + 1).padStart(2, '0') + '-' + String(t.getDate()).padStart(2, '0');
    var d = null;
    (p.days || []).forEach(function (x) { if (x && x.date === iso) d = x; });
    var scope = (p.scope && p.scope.lessons) || 0;
    if (!d) return 'خطتك ' + (scope ? scope + ' درسًا' : '') + (p.exam ? ' لحد ' + p.exam : '') + ' — افتح المشرف تشوف الأيام.';
    if (d.rev) return 'النهاردة مراجعة · ' + (d.questions || 0) + ' سؤال.';
    return 'النهاردة ' + dayItems(d).length + ' دروس · ' + (d.questions || 0) + ' سؤال.';
  }

  function homeCard() {
    if (!view() || view().p !== 'home') { dropCard(); return; }
    var p = coachPlan();
    var line = '';
    if (p && C() && env() && !(p.capacity && p.capacity.lessons === 0)) {
      try {
        var r = C().repair(p, env());
        if (r && r.changed) {
          line = r.line || '';
          var all = plans().map(function (x) { return x.id === p.id ? p : x; });
          savePlans(all);
        } else if (r && r.needsDecision) {
          line = r.line || '';
        }
      } catch (e) { line = ''; }
      if (!line && p) line = todayLine(p);
    }
    var card = $('coachCard');
    if (!card) {
      card = document.createElement('div');
      card.id = 'coachCard';
      card.className = 'card';
      card.style.cssText = 'margin:14px;border-radius:0';
      card.innerHTML = '<h3 style="margin:0 0 6px">المشرف · Coach</h3>' +
        '<div class="note" data-cline style="margin:0 0 10px;font-size:13px;line-height:1.5"></div>' +
        '<button class="btn" data-copen>افتح المشرف</button>';
      var app = $('app');
      if (!app) return;
      app.appendChild(card);
      card.querySelector('[data-copen]').onclick = function () { go({ p: 'coach' }); };
    }
    var l = card.querySelector('[data-cline]');
    if (l) l.textContent = line || (p ? '' : 'مفيش خطة لسه. المشرف بيبني خطة على اللي التطبيق عارفه فعلاً.');
  }

  var pending = 0;
  var mo = new MutationObserver(function () {
    clearTimeout(pending);
    pending = setTimeout(homeCard, 120);
  });

  /* ---------- the screen ---------- */
  function screen(html) {
    var app = $('app');
    if (!app) return;
    app.innerHTML = html;
  }

  function head(title) {
    return '<div style="display:flex;align-items:center;gap:10px;margin:0 0 12px">' +
      '<button class="btn sec" id="cBack">← رجوع</button>' +
      '<h2 style="margin:0;font-size:19px">' + esc(title) + '</h2></div>';
  }

  function bindBack() {
    var b = $('cBack');
    if (b) b.onclick = function () { go({ p: 'home' }); };
  }

  function surveyBlock(sv) {
    var d = sv.declared || {}, m = sv.measured || {}, u = sv.unmeasured || [];
    var rows = function (o) {
      return Object.keys(o).map(function (k) {
        var v = o[k];
        var shown = (v === null || v === undefined || (typeof v === 'object' && !Object.keys(v).length))
          ? '<span style="opacity:.55">—</span>' : esc(typeof v === 'object' ? JSON.stringify(v) : v);
        return '<tr><td style="padding:4px 8px;opacity:.8">' + esc(k) + '</td><td style="padding:4px 8px">' + shown + '</td></tr>';
      }).join('');
    };
    return '<div class="card" style="border-radius:0;margin:0 0 12px">' +
      '<div class="note" style="font-size:12px;opacity:.75;margin-bottom:6px">معلَن (اللي أنت علّمته)</div>' +
      '<table style="width:100%;font-size:13px">' + rows(d) + '</table>' +
      '<div class="note" style="font-size:12px;opacity:.75;margin:10px 0 6px">متقاس (من اللي التطبيق سجّله)</div>' +
      '<table style="width:100%;font-size:13px">' + rows(m) + '</table>' +
      (u.length ? '<div class="note" style="font-size:12px;opacity:.75;margin:10px 0 4px">مش متقاس</div>' +
        '<div style="font-size:13px">' + u.map(function (x) { return '<div>· ' + esc(x) + ' <span style="opacity:.55">EMPTY</span></div>'; }).join('') + '</div>' : '') +
      '</div>';
  }

  /* A day's lessons live on `items` (the shape coach.js repair() reads); older plans carried
     `lessons`. Read both, and only as an array, so the count is never NaN or "undefined". */
  function dayItems(d) {
    var a = d && (d.items || d.lessons);
    return Array.isArray(a) ? a : [];
  }

  function planBlock(p) {
    var cap = p.capacity || {};
    var placed = 0;
    (p.days || []).forEach(function (d) { if (!d.rev) placed += dayItems(d).length; });
    /* The verdict is the module's own sentence, and it prints only over a plan that holds lessons.
       A verdict shown over an empty scope would be a claim the plan cannot support. */
    var verdict = (placed > 0 && typeof cap.lessons === 'number' && cap.lessons > 0 && p.verdict) ? p.verdict : '';
    var facts = [];
    if (typeof cap.studyDays === 'number') facts.push('أيام الدراسة ' + cap.studyDays);
    if (typeof cap.revisionDays === 'number') facts.push('مراجعة ' + cap.revisionDays);
    if (typeof cap.perDayCapacity === 'number') facts.push('طاقة اليوم ' + cap.perDayCapacity + ' دروس');
    if (typeof cap.lessons === 'number') facts.push('دروس في النطاق ' + cap.lessons);
    if (!p.fits && (p.unplaced || []).length) facts.push('خارج الخطة ' + p.unplaced.length + ' عنصر');
    var days = (p.days || []).map(function (d) {
      return '<tr><td style="padding:3px 8px">' + esc(d.date) + '</td><td style="padding:3px 8px">' +
        (d.rev ? 'مراجعة' : esc(String(dayItems(d).length) + ' دروس')) + '</td><td style="padding:3px 8px">' +
        esc(String(d.questions || 0)) + '</td><td style="padding:3px 8px">' + esc(String(d.cards || 0)) + '</td></tr>';
    }).join('');
    return '<div class="card" style="border-radius:0;margin:0 0 12px">' +
      (verdict
        ? '<div style="font-size:15px;line-height:1.6;margin-bottom:8px">' + esc(verdict) + '</div>'
        : '<div class="note" style="font-size:13px;line-height:1.6;margin-bottom:8px">الخطة دي فيها ' +
          esc(String(placed)) + ' دروس متوزعة. مفيش حكم على الطاقة هنا.</div>') +
      (facts.length ? '<div class="note" style="font-size:13px;line-height:1.6">' + esc(facts.join(' · ')) + '</div>' : '') +
      '<table style="width:100%;font-size:13px;margin-top:10px"><tr style="opacity:.7"><th align="start">اليوم</th><th align="start">دروس</th><th align="start">أسئلة</th><th align="start">كروت</th></tr>' +
      days + '</table></div>';
  }

  function subjOptions() {
    var e = env(), out = ['<option value="">— اختار —</option>'];
    if (!e || !e.modules) return out.join('');
    (e.modules || []).forEach(function (m) {
      (m.s || []).forEach(function (s) {
        var nm = (s.n && (s.n.ar || s.n.en)) || s.id;
        out.push('<option value="' + esc(s.id) + '">' + esc(nm) + '</option>');
      });
    });
    return out.join('');
  }

  function renderForm(msg) {
    screen(head('المشرف · خطة') +
      '<div class="card" style="border-radius:0;margin:0 0 12px">' +
      '<div class="note" style="font-size:13px;line-height:1.6;margin-bottom:8px">اكتب طلبك بالعامية: المادة، الفصل، ويوم الامتحان. مثال: «باثولوجي فصل ٤ و٥، الامتحان ٧/١، ساعتين في اليوم».</div>' +
      '<textarea id="cText" rows="3" style="width:100%;box-sizing:border-box;padding:10px;font-size:14px;background:transparent;color:inherit;border:1px solid rgba(140,189,181,.4);border-radius:0"></textarea>' +
      '<div style="display:flex;gap:8px;margin-top:10px;flex-wrap:wrap;align-items:center">' +
      '<label class="note" style="font-size:13px">المادة <select id="cSubj" class="btn sec" style="padding:6px 8px">' + subjOptions() + '</select></label>' +
      '<label class="note" style="font-size:13px">دقايق في اليوم <select id="cMin" class="btn sec" style="padding:6px 8px"><option>60</option><option selected>90</option><option>120</option></select></label>' +
      '<button class="btn" id="cGo">اعمل الخطة</button></div>' +
      (msg ? '<div class="note" style="margin-top:10px;font-size:13px;line-height:1.6">' + esc(msg) + '</div>' : '') +
      '</div>');
    bindBack();
    $('cGo').onclick = submit;
  }

  function submit() {
    var e = env(), k = C();
    if (!e || !k) return renderForm('المشرف مش محمّل.');
    var txt = ($('cText') && $('cText').value || '').trim();
    var min = Number($('cMin') && $('cMin').value) || 90;
    var got;
    try { got = k.intake(txt, e); } catch (err) { return renderForm('مش فاهم الطلب. اكتب المادة ويوم الامتحان.'); }
    /* the picker wins over the sentence: a student who chose the subject should never be told the
       subject is missing because of how he spelled it. The sentence still supplies the chapter and
       the date, and only what neither supplies is reported as missing. */
    var picked = ($('cSubj') && $('cSubj').value) || '';
    if (picked) got.subjectId = picked;
    var missing = ((got && got.missing) || []).filter(function (x) { return !(x === 'subject' && picked); });
    if (missing.length) {
      return renderForm('ناقص: ' + missing.map(function (x) { return x === 'date' ? 'يوم الامتحان' : 'المادة'; }).join(' و ') + '.');
    }
    buildPlan(got, min, e, k);
  }

  /* The plan, from the module, with its own capacity and verdict. Kept out of submit so the
     index retry can run it again with the request it already parsed. */
  function buildPlan(got, min, e, k) {
    e = e || env(); k = k || C();
    if (!e || !k) return renderForm('المشرف مش محمّل.');
    var idx = e.index || {};
    var subj = (idx.subjects || {})[got.subjectId] || {};
    /* the sentence can name several chapters (فصل ٤ و٥): use all of them */
    var chs = (got.chapters && got.chapters.length)
      ? got.chapters.slice()
      : got.chapter ? [Number(got.chapter)]
      : Object.keys(subj.chapters || {}).map(Number).sort(function (a, b) { return a - b; });
    var p;
    try {
      p = k.plan({
        env: e, now: new Date(), subjectId: got.subjectId, chapters: chs,
        examDate: got.examDate, minutesPerDay: min, minutesPerLesson: 18,
        questionsTarget: 360, cardsPerDay: 8, weak: []
      });
    } catch (err) { return renderForm('مش قدرت أبني خطة: ' + (err && err.message || err)); }
    /* coach.js returns, rather than throws, when the scope holds no lessons. Nothing is saved in
       that case: a stored empty plan would put a coach card on the home screen with no plan behind
       it, and the student would be looking at a plan that is not there. */
    if (p && p.error === 'scopeEmpty') {
      if (p.reason === 'no-index' && idxTries < 1) {
        idxTries++;
        renderForm(p.hint || 'المنهج لسه بيحمّل.');
        waitForIndex(function (ready) { if (ready) buildPlan(got, min); });
        return;
      }
      return renderForm(p.hint || 'مفيش دروس في النطاق ده.');
    }
    if (!p || !p.days || !p.days.length) return renderForm('الخطة طلعت فاضية. جرّب نطاق أو وقت تاني.');
    idxTries = 0;
    p.src = 'coach';
    var sv;
    try { sv = k.survey(e) || {}; } catch (err) { sv = {}; }
    var all = plans().filter(function (x) { return x && x.id !== p.id; });
    all.push(p);
    savePlans(all);
    screen(head('المشرف · خطة') + surveyBlock(sv) + planBlock(p) +
      '<div style="display:flex;gap:8px;flex-wrap:wrap"><button class="btn sec" id="cAgain">خطة تانية</button></div>' +
      '<div class="note" style="font-size:12px;opacity:.6;margin-top:12px">الخطة محفوظة في المشرف، وهتلاقيها هنا كل مرة تفتحه. معدل السرعة مش معروض هنا لأنه تقدير.</div>');
    bindBack();
    $('cAgain').onclick = function () { renderForm(''); };
  }

  window.__coachUI = function () {
    if (!C()) { screen('<div class="card" style="margin:14px">coach.js مش محمّل.</div>'); return; }
    var p = coachPlan();
    if (p) {
      var sv = {};
      try { sv = C().survey(env()) || {}; } catch (e) { sv = {}; }
      screen(head('المشرف · خطة') + surveyBlock(sv) + planBlock(p) +
        '<div style="display:flex;gap:8px;flex-wrap:wrap"><button class="btn sec" id="cAgain">خطة جديدة</button></div>');
      bindBack();
      $('cAgain').onclick = function () { renderForm(''); };
      return;
    }
    renderForm('');
  };

  /* the plan screen inside مذاكرتي: a separate file so it can be read on its own */
  function loadPlanPage() {
    if (document.getElementById('coachPlanPage')) return;
    var s = document.createElement('script');
    s.id = 'coachPlanPage';
    s.src = '/js/coach-plan-page.js?v=1';
    document.head.appendChild(s);
  }

  /* start watching once the app has a root */
  function boot() {
    var app = $('app');
    if (!app) return setTimeout(boot, 400);
    mo.observe(app, { childList: true, subtree: false });
    homeCard();
    loadPlanPage();
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
  else boot();
})();
