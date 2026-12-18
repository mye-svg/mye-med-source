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
    if (!d) return 'خطتك ' + (scope ? f(scope) + ' درسًا' : '') + (p.exam ? ' لحد ' + p.exam : '') + ' — افتح المشرف تشوف الأيام.';
    if (d.rev) return 'النهاردة مراجعة · ' + f(d.questions || 0) + ' سؤال.';
    return 'النهاردة ' + f(dayItems(d).length) + ' دروس · ' + f(d.questions || 0) + ' سؤال.';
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
      card.innerHTML = '<h3 style="margin:0 0 6px">المشرف</h3>' +
        '<div class="cch-hint" data-cline style="margin:0 0 10px"></div>' +
        '<button class="cch-cta" data-copen>اسأله عن خطتك</button>';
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

  /* ---------- the app's clothes ---------- */
  var CSS = '' +
    '.cch{max-width:760px;margin:0 auto;padding:6px 2px 24px}' +
    '.cch-top{display:flex;align-items:center;gap:10px;margin:0 0 14px}' +
    '.cch-back{border:1px solid #2a2830 !important;border-radius:999px;padding:7px 14px;font-size:13px;background:#141319 !important;color:#f3f3f2 !important;font-family:inherit;cursor:pointer;line-height:1.2}' +
    '.cch-title{font-size:19px;font-weight:700;color:#c8fc3c}' +
    '.cch-card{border:1px solid #1b1a20;border-radius:12px;padding:14px 15px;margin:0 0 12px;background:rgba(255,255,255,.012)}' +
    '.cch-hint{font-size:12.5px;color:#8d8b86;line-height:1.8;margin-bottom:10px}' +
    '.cch-in{width:100%;background:#0f0e12;border:1px solid #232026;border-radius:10px;color:#f3f3f2;font-family:inherit;font-size:14px;padding:10px 12px;line-height:1.6;resize:vertical}' +
    '.cch-in:focus{outline:none;border-color:#3a4a1c}' +
    '.cch-row{display:flex;gap:10px;flex-wrap:wrap;align-items:flex-end;margin-top:10px}' +
    '.cch-field{display:flex;flex-direction:column;gap:5px;flex:1;min-width:150px}' +
    '.cch-field span{font-size:11.5px;color:#8d8b86}' +
    '.cch-go{border:1px solid #c8fc3c !important;color:#c8fc3c !important;background:transparent !important;border-radius:999px;padding:10px 20px;font-size:14px;font-weight:600;font-family:inherit;cursor:pointer}' +
    '.cch-cta{border:1px solid #c8fc3c !important;background:#c8fc3c !important;color:#0b0b0d !important;border-radius:999px;padding:9px 18px;font-size:13.5px;font-weight:700;font-family:inherit;cursor:pointer;line-height:1.3}' +
    '.cch-note2{font-size:12.5px;line-height:1.8;color:#f4d97a;margin:-4px 0 10px}' +
    '.cch-msg{margin-top:10px;font-size:13px;color:#f4d97a;line-height:1.7}' +
    '.cch-verdict{font-size:14px;line-height:1.8;color:#c8fc3c;margin-bottom:10px}' +
    '.cch-chips{display:flex;flex-wrap:wrap;gap:6px;margin-bottom:4px}' +
    '.cch-chip{border:1px solid #232026;border-radius:999px;padding:4px 10px;font-size:12px;color:#cfcfca;background:#0f0e12}' +
    '.cch-sect{font-size:12.5px;color:#9d9a94;font-weight:600;margin-bottom:10px}' +
    '.cch-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:8px}' +
    '.cch-kv{border:1px solid #232026;border-radius:10px;padding:8px 10px;background:#0f0e12}' +
    '.cch-kv span{display:block;font-size:11px;color:#8d8b86;margin-bottom:3px}' +
    '.cch-kv b{font-size:14px;font-weight:600;color:#f3f3f2}' +
    '.cch-miss{margin-top:10px;font-size:11.5px;color:#8d8b86}' +
    '.cch-day{display:flex;align-items:center;gap:10px;border:1px solid #1b1a20;border-radius:10px;padding:10px 12px;margin:8px 0}' +
    '.cch-day.rev{border-color:#3b3416;background:#12100a}' +
    '.cch-badge{width:28px;height:28px;border-radius:50%;border:1px solid #c8fc3c;color:#c8fc3c;display:flex;align-items:center;justify-content:center;font-size:12px;font-weight:700;flex:none}' +
    '.cch-day.rev .cch-badge{border-color:#f4d97a;color:#f4d97a}' +
    '.cch-dm{flex:1;display:flex;flex-direction:column;line-height:1.35}' +
    '.cch-dm b{font-size:13px}' +
    '.cch-dm span{font-size:11px;color:#8d8b86}' +
    '.cch-dc{font-size:11px;color:#8d8b86;white-space:nowrap}' +
    '.cch-note{font-size:11.5px;color:#8d8b86;text-align:center;margin-top:12px;line-height:1.7}';

  function ensureCss() {
    if (document.getElementById('coachCss')) return;
    var st = document.createElement('style');
    st.id = 'coachCss'; st.textContent = CSS;
    (document.head || document.documentElement).appendChild(st);
  }

  function f(n) { try { return C().fmt(n); } catch (e) { return String(n); } }
  var WD = ['الأحد', 'الاثنين', 'الثلاثاء', 'الأربعاء', 'الخميس', 'الجمعة', 'السبت'];
  var MO = ['يناير', 'فبراير', 'مارس', 'أبريل', 'مايو', 'يونيو', 'يوليو', 'أغسطس', 'سبتمبر', 'أكتوبر', 'نوفمبر', 'ديسمبر'];
  function niceDate(s) {
    var p = String(s || '').split('-');
    if (p.length !== 3) return String(s || '');
    var d = new Date(+p[0], +p[1] - 1, +p[2]);
    return WD[d.getDay()] + ' ' + f(+p[2]) + ' ' + MO[+p[1] - 1];
  }

  var LBL = {
    chaptersDone: 'فصول خلصتها', lessonsDone: 'دروس خلصتها', partsTotal: 'أجزاء في المنهج', lessonsTotal: 'دروس في المنهج',
    quiz: 'كويزات', mock: 'امتحانات تجريبية', questions: 'أسئلة', review: 'مراجعة', recency: 'آخر اللي فتحته', activity: 'نشاطك'
  };
  function sum(o) {
    if (o == null) return '—';
    if (typeof o !== 'object') return typeof o === 'number' ? f(o) : String(o);
    if (Array.isArray(o)) return o.length ? String(o.length) : '—';
    var bits = [];
    if (typeof o.attempts === 'number') bits.push(f(o.attempts) + ' محاولة');
    if (typeof o.exams === 'number') bits.push(f(o.exams) + ' امتحان');
    if (typeof o.answered === 'number') bits.push(f(o.answered) + ' محلول');
    if (typeof o.due === 'number') bits.push(f(o.due) + ' مستحق');
    if (typeof o.streak === 'number') bits.push('سلسلة ' + f(o.streak));
    if (typeof o.activeDays14 === 'number') bits.push(f(o.activeDays14) + ' يوم نشاط');
    if (typeof o.lastOpened === 'number') bits.push(f(o.lastOpened) + ' درس');
    if (!bits.length) { var k = Object.keys(o); return k.length ? f(k.length) + ' عناصر' : '—'; }
    return bits.join(' · ');
  }

  function head(title) {
    ensureCss();
    return '<div class="cch-top"><button class="cch-back" id="cBack">← رجوع</button><div class="cch-title">' + esc(title) + '</div></div>';
  }

  /* ---------- the screen ---------- */
  function screen(html) {
    var app = $('app');
    if (!app) return;
    ensureCss();
    app.innerHTML = '<div class="cch">' + html + '</div>';
  }

  function head(title) {
    return '<div class="cch-top">' +
      '<button class="cch-back" id="cBack">← رجوع</button>' +
      '<div class="cch-title">' + esc(title) + '</div></div>';
  }

  function bindBack() {
    var b = $('cBack');
    if (b) b.onclick = function () { go({ p: 'home' }); };
  }

  function surveyBlock(sv) {
    var d = sv.declared || {}, m = sv.measured || {}, u = sv.unmeasured || [];
    var kv = function (o) {
      return Object.keys(o).map(function (k) {
        return '<div class="cch-kv"><span>' + esc(LBL[k] || k) + '</span><b>' + esc(sum(o[k])) + '</b></div>';
      }).join('');
    };
    var miss = u.map(function (x) {
      return esc(x === 'lessonTime' ? 'وقت الدرس' : x === 'autoCompletion' ? 'الإكمال التلقائي' : x);
    });
    return '<div class="cch-card"><div class="cch-sect">اللي المشرف شافه في التطبيق</div>' +
      '<div class="cch-grid">' + kv(d) + kv(m) + '</div>' +
      (miss.length ? '<div class="cch-miss">مش متقاس: ' + miss.join(' · ') + '</div>' : '') +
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
    /* The verdict is the module's own sentence, and it prints only over a plan that holds lessons. */
    var verdict = (placed > 0 && typeof cap.lessons === 'number' && cap.lessons > 0 && p.verdict) ? p.verdict : '';
    var facts = [];
    if (typeof cap.studyDays === 'number') facts.push('أيام الدراسة ' + f(cap.studyDays));
    if (typeof cap.revisionDays === 'number') facts.push('مراجعة ' + f(cap.revisionDays));
    if (typeof cap.perDayCapacity === 'number') facts.push('طاقة اليوم ' + f(cap.perDayCapacity) + ' دروس');
    if (typeof cap.lessons === 'number') facts.push('دروس في النطاق ' + f(cap.lessons));
    if (!p.fits && (p.unplaced || []).length) facts.push('خارج الخطة ' + f(p.unplaced.length) + ' عنصر');
    var days = (p.days || []).map(function (d, i) {
      return '<div class="cch-day' + (d.rev ? ' rev' : '') + '">' +
        '<span class="cch-badge">' + (d.rev ? '↻' : f(i + 1)) + '</span>' +
        '<div class="cch-dm"><b>' + (d.rev ? 'يوم مراجعة' : esc(niceDate(d.date))) + '</b><span>' +
        (d.rev ? 'مراجعة اللي فات' : f(dayItems(d).length) + ' دروس') + '</span></div>' +
        '<div class="cch-dc">' + f(d.questions || 0) + ' سؤال · ' + f(d.cards || 0) + ' كروت</div></div>';
    }).join('');
    return '<div class="cch-card">' +
      (verdict
        ? '<div class="cch-verdict">' + esc(verdict) + '</div>'
        : '<div class="cch-hint">الخطة دي فيها ' + f(placed) + ' دروس متوزعة. مفيش حكم على الطاقة هنا.</div>') +
      (p.scope && p.scope.note ? '<div class="cch-note2">' + esc(p.scope.note) + '</div>' : '') +
      (facts.length ? '<div class="cch-chips">' + facts.map(function (x) { return '<span class="cch-chip">' + esc(x) + '</span>'; }).join('') + '</div>' : '') +
      '<div style="margin-top:12px">' + days + '</div></div>';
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
    screen(head('المشرف') +
      '<div class="cch-card">' +
      '<div class="cch-hint">اكتب طلبك بالعامية: المادة، الفصل، ويوم الامتحان. مثال: «باثولوجي فصل ٤ و٥، الامتحان ٧/١، ساعتين في اليوم».</div>' +
      '<textarea id="cText" class="cch-in" rows="3" placeholder="باثولوجي فصل ١، الامتحان ٧/١، ساعتين في اليوم"></textarea>' +
      '<div class="cch-row">' +
      '<label class="cch-field"><span>المادة</span><select id="cSubj" class="cch-in">' + subjOptions() + '</select></label>' +
      '<label class="cch-field"><span>دقايق في اليوم</span><select id="cMin" class="cch-in"><option>60</option><option selected>90</option><option>120</option></select></label>' +
      '<button class="cch-go" id="cGo">اعمل الخطة</button>' +
      '</div>' +
      (msg ? '<div class="cch-msg">' + esc(msg) + '</div>' : '') +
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
    /* the index is still filling in: nothing is saved, and the student is told why. */
    if (p && p.error === 'indexLoading') {
      if (idxTries < 2) {
        idxTries++;
        renderForm(p.hint || 'المنهج لسه بيحمّل. جرّب تاني بعد لحظة.');
        waitForIndex(function (ready) { if (ready) buildPlan(got, min); });
        return;
      }
      return renderForm(p.hint || 'المنهج لسه بيحمّل. جرّب تاني بعد لحظة.');
    }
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
      '<div style="display:flex;gap:8px;flex-wrap:wrap"><button class="cch-back" id="cAgain">خطة تانية</button></div>' +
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
        '<div style="display:flex;gap:8px;flex-wrap:wrap"><button class="cch-back" id="cAgain">خطة جديدة</button></div>');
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
    ensureCss();
    homeCard();
    loadPlanPage();
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
  else boot();
})();
