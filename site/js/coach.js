/* =====================================================================
   COACH · المشرف — the student-facing study agent for MYE_N
   Deterministic. Reads the app's own stores. No network, no model,
   no server, no per-request cost.

   Contract
     COACH.survey(env)        student state: declared vs measured vs unmeasured
     COACH.intake(text,env)   {subjectId, examDate, days, chapter, missing[]}
     COACH.capacity(o)        pure arithmetic: does the scope fit the days
     COACH.plan(o)            a plan in the app's own mmSPlans shape
     COACH.repair(p,env)      re-spread what is left, one Arabic line, undoable
     COACH.fmt(n)             Arabic-Indic digits

   env = {
     store:    localStorage-like {getItem,setItem},
     now:      Date,
     index:    packs/index-core.json  {subjects:{sid:{chapters:{cid:{parts:{pid:{l,bank}}}}}},counts:{lessons,parts}},
     modules:  DATA.concat(ROUNDS)    [{id,n:{ar,en},s:[{id,n:{ar,en},c:[[en,ar]]}]}],
     lessons:  LESSONS                {"sub/ch/part":{t:{ar,en}}}
   }

   READS   mmMeta (.done .hist .last) · mmMockHist · mmQB · mmQBF · mmSr
           mmCards · mmDaily · mmXP (.hist) · mmTimer · mye_chipres
   WRITES  mmSPlans (one plan, the same store مذاكرتي reads) · mmCoach
   ===================================================================== */
(function (root) {
  'use strict';

  var MIN_PER_LESSON = 18;    /* fallback only, used when there is no history */
  var REVISION_SHARE = 0.15;  /* share of days held back for revision */

  /* ---------- helpers ---------- */
  function fmt(n) { return String(n).replace(/[0-9]/g, function (d) { return '٠١٢٣٤٥٦٧٨٩'[+d]; }); }

  /* Arabic count agreement: 1 واحد · 2 مثنى · 3-10 جمع · 11+ مفرد منصوب */
  function arCount(n, one, two, few, many) {
    if (n === 0) return 'لا ' + few;
    if (n === 1) return one;
    if (n === 2) return two;
    if (n >= 3 && n <= 10) return fmt(n) + ' ' + few;
    return fmt(n) + ' ' + many;
  }
  function arLessons(n) { return arCount(n, 'درس واحد', 'درسان', 'دروس', 'درسًا'); }
  /* after حوالي / محتاج the dual is genitive: درسين */
  function arLessonsGen(n) { return n === 2 ? 'درسين' : arLessons(n); }
  function arDays(n) { return arCount(n, 'يوم واحد', 'يومان', 'أيام', 'يومًا'); }
  function arDaysList(list) {
    var l = list.map(fmt);
    if (l.length === 1) return 'يوم ' + l[0];
    if (l.length === 2) return 'يومي ' + l[0] + ' و' + l[1];
    return 'أيام ' + l.slice(0, -1).join(' و') + ' و' + l[l.length - 1];
  }

  function jget(store, k, d) { try { var v = JSON.parse(store.getItem(k)); return v === null ? d : v; } catch (e) { return d; } }
  function jset(store, k, v) { try { store.setItem(k, JSON.stringify(v)); } catch (e) {} }
  function iso(d) { return d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0'); }
  function dayStart(d) { var x = new Date(d.getTime()); x.setHours(0, 0, 0, 0); return x; }
  function daysBetween(a, b) { return Math.round((dayStart(b) - dayStart(a)) / 86400000); }
  function pct(a, b) { return b ? Math.round(a / b * 100) : null; }
  function clone(o) { return JSON.parse(JSON.stringify(o)); }

  /* ---------- key shapes the app already uses ---------- */
  function chapterKey(m, s, c) { return m + '/' + s + '/' + c; }
  function lessonKey(sid, ch, p) { return 'les/' + sid + '/ch' + ch + '/p' + p; }
  function splitChapter(k) { var p = String(k).split('/'); return p.length === 3 ? { m: p[0], s: p[1], c: p[2] } : null; }
  function splitLesson(k) { var m = /^les\/([^/]+)\/ch(\d+)\/p(\d+)$/.exec(String(k)); return m ? { s: m[1], ch: +m[2], p: +m[3] } : null; }

  /* ---------- names, only from the app's own tables ---------- */
  function subjectName(env, sid) {
    var list = env.modules || [];
    for (var i = 0; i < list.length; i++) {
      var subs = list[i].s || [];
      for (var j = 0; j < subs.length; j++) if (subs[j].id === sid) return subs[j].n || { ar: sid, en: sid };
    }
    return { ar: sid, en: sid };
  }
  function chapterName(env, sid, c) {
    var list = env.modules || [];
    for (var i = 0; i < list.length; i++) {
      var subs = list[i].s || [];
      for (var j = 0; j < subs.length; j++) {
        if (subs[j].id === sid) {
          var pair = (subs[j].c || [])[+c - 1];
          if (pair) return { ar: pair[1] || pair[0], en: pair[0] };
        }
      }
    }
    return { ar: 'فصل ' + c, en: 'Chapter ' + c };
  }
  function chapterLabel(env, key) {
    var p = splitChapter(key); if (!p) return String(key);
    return chapterName(env, p.s, p.c).ar;
  }

  /* ---------- content maths from the served index ----------
     Two index files are served and they do NOT share a shape:
       packs/index-core.json     part.l = lesson count, part.bank.items = questions
       packs/content-index.json  part.lessons = [ {n,title_en,...} ], part.bank.items = questions
     The app falls back from the first to the second, so both are read here.
     When the two disagree about a part, the array wins (it lists the lessons a student actually opens)
     and the disagreement is reported rather than hidden. */
  function partLessons(p) {
    var loaded = (p && Array.isArray(p.lessons)) ? p.lessons.length : null;
    var declared = (p && typeof p.l === 'number') ? p.l : null;
    /* the app's own declared count wins when the two disagree: it is the number the student
       sees in the curriculum. the loaded list is reported, never silently preferred. */
    if (declared != null) return { n: declared, src: 'l', declared: declared, loaded: loaded };
    if (loaded != null) return { n: loaded, src: 'lessons', declared: null, loaded: loaded };
    return { n: 0, src: 'none', declared: null, loaded: null };
  }
  function partQuestions(p) {
    if (!p) return 0;
    if (p.bank && typeof p.bank.items === 'number') return p.bank.items;
    if (typeof p.questions === 'number') return p.questions;
    if (Array.isArray(p.questions)) return p.questions.length;
    return 0;
  }

  function scopeStats(env, sid, chapters) {
    var idx = (env && env.index) || {};
    var sub = (idx.subjects || {})[sid] || {};
    var chs = sub.chapters || {};
    var ids = chapters && chapters.length ? chapters.map(String) : Object.keys(chs);
    var out = {
      ok: false, subjectId: sid, chapters: ids.slice(), parts: 0, lessons: 0, questions: 0,
      partsWithBank: 0, perChapter: [], lessonsSource: 'none', disagreement: 0, missingParts: 0,
      declaredLessons: 0, loadedLessons: 0, partsWithoutLessons: 0, complete: false,
      reason: null
    };
    if (!idx.subjects) { out.reason = 'no-index'; return out; }
    if (!sub.chapters) { out.reason = 'unknown-subject'; return out; }

    ids.forEach(function (cid) {
      var parts = (chs[cid] || {}).parts || {};
      if (!chs[cid]) out.missingParts++;
      var row = { chapter: +cid, parts: 0, lessons: 0, questions: 0 };
      Object.keys(parts).forEach(function (pid) {
        var p = parts[pid] || {};
        var L = partLessons(p);
        row.parts++;
        row.lessons += L.n;
        if (L.src !== 'none') out.lessonsSource = L.src;
        if (L.declared != null) out.declaredLessons += L.declared;
        if (L.loaded != null) out.loadedLessons += L.loaded;
        if (L.loaded == null) out.partsWithoutLessons++;
        if (L.declared != null && L.loaded != null && L.declared !== L.loaded) out.disagreement++;
        row.questions += partQuestions(p);
        if (partQuestions(p)) out.partsWithBank++;
      });
      out.parts += row.parts; out.lessons += row.lessons; out.questions += row.questions;
      out.perChapter.push(row);
    });
    out.ok = out.parts > 0 && out.lessons > 0;
    /* complete = every part has actually loaded its lessons. a count without a list means the
       index is still filling in, and a plan built on it would be built on a number that grows. */
    out.complete = out.ok && out.partsWithoutLessons === 0;
    if (!out.parts) out.reason = 'no-parts';
    else if (!out.lessons) out.reason = 'no-lessons';
    else if (!out.complete) out.reason = 'index-loading';
    return out;
  }

  /* ---------- survey: read the real state, never describe it ---------- */
  function survey(env) {
    var store = env.store, now = env.now || new Date();
    var meta = jget(store, 'mmMeta', {});
    meta.done = meta.done || {}; meta.hist = meta.hist || {}; meta.last = meta.last || [];
    var counts = (env.index || {}).counts || {};

    var chapterDone = 0, lessonDone = 0;
    Object.keys(meta.done).forEach(function (k) {
      if (!meta.done[k]) return;
      if (splitLesson(k)) lessonDone++;
      else if (splitChapter(k)) chapterDone++;
    });

    var hist = meta.hist, quizRows = [], attempts = 0;
    Object.keys(hist).forEach(function (k) {
      var arr = hist[k] || [];
      if (!arr.length || k === 'builtin') return;
      var last5 = arr.slice(-5);
      var sc = last5.reduce(function (a, r) { return a + (r.sc || 0); }, 0);
      var n = last5.reduce(function (a, r) { return a + (r.n || 0); }, 0);
      attempts += arr.length;
      quizRows.push({ key: k, label: chapterLabel(env, k), attempts: arr.length, lastAt: arr[arr.length - 1].d || null, pct: pct(sc, n), sc: sc, n: n });
    });
    quizRows.sort(function (a, b) { return (b.lastAt || 0) - (a.lastAt || 0); });
    var weakest = quizRows.filter(function (r) { return r.pct !== null && r.n >= 8; })
      .sort(function (a, b) { return a.pct - b.pct; })[0] || null;

    var mock = jget(store, 'mmMockHist', []) || [];
    var perLesson = [];
    if (mock.length) {
      var lastMock = mock[mock.length - 1] || {};
      var les = lastMock.les || {};
      Object.keys(les).forEach(function (k) {
        var pair = les[k] || [0, 0];
        perLesson.push({ key: k, label: k.split('|').slice(1).join(' '), ok: pair[0], total: pair[1], pct: pct(pair[0], pair[1]) });
      });
      perLesson.sort(function (a, b) { return (a.pct || 0) - (b.pct || 0); });
    }

    var qb = jget(store, 'mmQB', {}) || {};
    var qbKeys = Object.keys(qb), qbWrong = 0;
    qbKeys.forEach(function (id) { if (qb[id] && qb[id].r === 0) qbWrong++; });
    var flags = Object.keys(jget(store, 'mmQBF', {}) || {}).length;

    var sr = jget(store, 'mmSr', {}) || {}, cards = jget(store, 'mmCards', {}) || {};
    var due = 0, srTotal = 0;
    Object.keys(sr).forEach(function (id) {
      var st = sr[id] || {}; srTotal++;
      if (st.due && st.due <= now.getTime()) due++;
    });
    var mistakeDecks = Object.keys(cards).filter(function (d) { return /أخطاء الاختبارات|Quiz mistakes/.test(d); }).length;

    var recents = (meta.last || []).slice(0, 6).map(function (k) { return { key: k, label: chapterLabel(env, k) }; });
    var chipres = jget(store, 'mye_chipres', {}) || {};

    var xp = jget(store, 'mmXP', {}) || {}, xhist = xp.hist || [];
    var cut = now.getTime() - 14 * 86400000;
    var recent = xhist.filter(function (h) { return (h.t || 0) >= cut; });
    var active = {};
    recent.forEach(function (h) { var k = iso(new Date(h.t)); active[k] = (active[k] || 0) + 1; });
    var daily = jget(store, 'mmDaily', {}) || {};
    var timer = jget(store, 'mmTimer', {}) || {};
    var studyDays = Object.keys(active).length;
    var quizEvents = recent.filter(function (h) { return /^quiz:/.test(String(h.w || '')); }).length;

    /* pace: only when there is enough history to mean anything */
    var paceLessonsPerDay = null, paceBasis = 0;
    if (studyDays >= 3) { paceBasis = studyDays; paceLessonsPerDay = Math.max(1, Math.round((quizEvents / studyDays) * 0.6)); }

    return {
      at: now.toISOString(),
      declared: { chaptersDone: chapterDone, lessonsDone: lessonDone, partsTotal: counts.parts || 0, lessonsTotal: counts.lessons || 0 },
      measured: {
        quiz: { chaptersWithHistory: quizRows.length, attempts: attempts, recent: quizRows.slice(0, 5), weakest: weakest },
        mock: { exams: mock.length, lastAt: mock.length ? mock[mock.length - 1].ts : null, perLesson: perLesson.slice(0, 8) },
        questions: { answered: qbKeys.length, wrong: qbWrong, flagged: flags },
        review: { due: due, scheduled: srTotal, mistakeDecks: mistakeDecks },
        recency: { lastOpened: recents, chipRecents: Object.keys(chipres).length },
        activity: {
          streak: daily.streak || 0, activeDays14: studyDays, xpEvents14: recent.length,
          lessonsPerDay: paceLessonsPerDay, paceBasisDays: paceBasis,
          focusSessions: Object.keys(timer).length
        }
      },
      unmeasured: ['lessonTime', 'autoCompletion'],
      notes: [
        'done marks are declared by the student, not measured',
        paceLessonsPerDay === null ? 'no pace yet: fewer than three active days in the last two weeks' : null
      ].filter(Boolean)
    };
  }

  /* ---------- intake ---------- */
  var AR_DIGITS = { '٠': 0, '١': 1, '٢': 2, '٣': 3, '٤': 4, '٥': 5, '٦': 6, '٧': 7, '٨': 8, '٩': 9 };
  function toLatin(s) { return String(s).replace(/[٠-٩]/g, function (d) { return AR_DIGITS[d]; }); }

  /* --- normalisation: the student types باثولوجي, the app stores الباثولوجي --- */
  function normAr(s) {
    return String(s == null ? '' : s)
      .replace(/[\u064B-\u0652\u0670\u0640]/g, '')
      .replace(/[\u0623\u0625\u0622\u0671]/g, '\u0627')
      .replace(/\u0649/g, '\u064A').replace(/\u0629/g, '\u0647')
      .replace(/[^0-9a-zA-Z\u0600-\u06FF\s]/g, ' ')
      .replace(/\s+/g, ' ').trim().toLowerCase();
  }
  /* the article is optional in speech: الباثولوجي / باثولوجي */
  function stripAl(s) { return String(s).replace(/(^|\s)\u0627\u0644/g, '$1').trim(); }
  /* the names students actually say, mapped to the app's own subject ids */
  var SUBJ_ALIAS = {
    'اناتومي': 'anat', 'انترومي': 'anat', 'اناجومي': 'anat',
    'فسيو': 'phys', 'فيسيو': 'phys', 'فارما': 'pharm', 'فارم': 'pharm',
    'باثو': 'pat', 'ميكرو': 'micro', 'هستو': 'hist', 'بايو': 'bio',
    'باراسيت': 'parasit', 'فورنسيك': 'forensic', 'كوميونيتي': 'community'
  };
  var MONTHS = { 'يناير': 1, 'فبراير': 2, 'مارس': 3, 'أبريل': 4, 'ابريل': 4, 'مايو': 5, 'يونيو': 6, 'يوليو': 7, 'أغسطس': 8, 'اغسطس': 8, 'سبتمبر': 9, 'أكتوبر': 10, 'اكتوبر': 10, 'نوفمبر': 11, 'ديسمبر': 12 };

  function parseExamDate(text, now) {
    var t = toLatin(text), today = dayStart(now), m, d;
    if ((m = /(\d{1,3})\s*(?:يوم|أيام|ايام)/.exec(t))) { d = new Date(today); d.setDate(d.getDate() + (+m[1])); return { date: d, how: 'days' }; }
    if ((m = /(\d{1,2})\s*(?:اسبوع|أسبوع|اسابيع|أسابيع)/.exec(t))) { d = new Date(today); d.setDate(d.getDate() + (+m[1]) * 7); return { date: d, how: 'weeks' }; }
    if ((m = /(\d{1,2})\s*(?:\/|-)\s*(\d{1,2})/.exec(t))) {
      d = new Date(today.getFullYear(), (+m[2]) - 1, (+m[1]));
      if (d < today) d.setFullYear(d.getFullYear() + 1);
      return { date: d, how: 'explicit' };
    }
    if ((m = /(\d{1,2})\s*([ء-ي]{3,})/.exec(t)) && MONTHS[m[2]]) {
      d = new Date(today.getFullYear(), MONTHS[m[2]] - 1, (+m[1]));
      if (d < today) d.setFullYear(d.getFullYear() + 1);
      return { date: d, how: 'month-name' };
    }
    if (/بكرة|بكره/.test(t)) { d = new Date(today); d.setDate(d.getDate() + 1); return { date: d, how: 'tomorrow' }; }
    if (/الاسبوع الجاي|الأسبوع الجاي|الاسبوع القادم|الأسبوع القادم/.test(t)) { d = new Date(today); d.setDate(d.getDate() + 7); return { date: d, how: 'next-week' }; }
    return null;
  }

  function matchSubject(text, env) {
    var t = stripAl(normAr(text));
    var words = t.split(' ');
    var best = null, bestLen = 0;
    (env.modules || []).forEach(function (m) {
      (m.s || []).forEach(function (s) {
        [s.n && s.n.ar, s.n && s.n.en, s.id].filter(Boolean).forEach(function (nm) {
          var n = stripAl(normAr(nm));
          var min = nm === s.id ? 4 : 3;
          if (n.length >= min && t.indexOf(n) >= 0 && n.length > bestLen) { best = s.id; bestLen = n.length; }
        });
        /* a word he typed that the subject's own name starts with: باثو → باثولوجي */
        stripAl(normAr(s.n && s.n.ar)).split(' ').forEach(function (w) {
          if (w.length < 4) return;
          words.forEach(function (tw) {
            if (tw.length >= 4 && w.indexOf(tw) === 0 && tw.length > bestLen) { best = s.id; bestLen = tw.length; }
          });
        });
      });
    });
    if (!best) for (var i = 0; i < words.length; i++) if (SUBJ_ALIAS[words[i]]) return SUBJ_ALIAS[words[i]];
    return best;
  }

  var ORD = { 'الاول':1,'الأول':1,'الثاني':2,'التانى':2,'الثالث':3,'التالت':3,'الرابع':4,'الرابع':4,'الخامس':5,'السادس':6,'السابع':7,'الثامن':8,'التاسع':9,'العاشر':10,'الحادي عشر':11,'الثاني عشر':12 };

  function parseChapters(text) {
    var t = toLatin(text), out = [];
    var re = /(?:\u0627\u0644\u0641\u0635\u0644|\u0641\u0635\u0644|\u0634\u0627\u0628\u062a\u0631|chapter)\s*((?:\d{1,2})(?:\s*(?:\u0648|and|,|&|\/|-)\s*\d{1,2})*)/g, m;
    while ((m = re.exec(t))) {
      String(m[1]).split(/\D+/).forEach(function (x) {
        var n = +x;
        if (n >= 1 && n <= 40 && out.indexOf(n) < 0) out.push(n);
      });
    }
    if (!out.length) {
      var w = /(?:\u0627\u0644\u0641\u0635\u0644|\u0641\u0635\u0644|\u0634\u0627\u0628\u062a\u0631)\s+([\u0621-\u064A]{3,}(?:\s+[\u0621-\u064A]{2,})?)/.exec(String(text));
      if (w) {
        var key = w[1].trim();
        if (ORD[key]) out.push(ORD[key]);
        else {
          var parts = key.split(/\s+/);
          for (var i = parts.length; i > 0; i--) { var k2 = parts.slice(0, i).join(' '); if (ORD[k2]) { out.push(ORD[k2]); break; } }
        }
      }
    }
    return out.slice(0, 12);
  }
  function parseChapter(text) { var a = parseChapters(text); return a.length ? a[0] : null; }

  function intake(text, env) {
    var now = env.now || new Date();
    var sid = matchSubject(text, env);
    var exam = parseExamDate(text, now);
    var days = exam ? daysBetween(now, exam.date) : null;
    return {
      text: String(text || ''),
      subjectId: sid,
      subjectName: sid ? subjectName(env, sid) : null,
      examDate: exam ? iso(exam.date) : null,
      examHow: exam ? exam.how : null,
      days: days,
      chapter: (function(){var a=parseChapters(text);return a.length?a[0]:null})(),
      chapters: parseChapters(text),
      missing: [sid ? null : 'subject', exam ? null : 'date'].filter(Boolean)
    };
  }

  /* ---------- capacity: pure arithmetic, the verdict lives here ---------- */
  function capacity(o) {
    var lessons = Math.max(0, o.lessons || 0);
    var days = Math.max(1, o.days || 1);
    var minutes = Math.max(5, o.minutesPerDay || 90);
    var perLesson = Math.max(1, o.minutesPerLesson || MIN_PER_LESSON);
    var revisionDays = Math.max(1, Math.round(days * REVISION_SHARE));
    var studyDays = Math.max(1, days - revisionDays);
    var perDayCapacity = Math.floor(minutes / perLesson);
    var capacityLessons = perDayCapacity * studyDays;
    var neededPerDay = Math.ceil(lessons / studyDays);
    var neededMinutes = Math.ceil((lessons * perLesson) / studyDays);
    return {
      lessons: lessons, days: days, studyDays: studyDays, revisionDays: revisionDays,
      minutesPerDay: minutes, minutesPerLesson: perLesson,
      perDayCapacity: perDayCapacity, capacityLessons: capacityLessons,
      neededPerDay: neededPerDay, neededMinutes: neededMinutes,
      empty: lessons === 0,
      /* a zero scope is not a fit: nothing to plan is not a plan that works */
      fits: lessons > 0 && lessons <= capacityLessons,
      coveragePct: lessons ? Math.min(100, Math.round(capacityLessons / lessons * 100)) : 100,
      shortfall: Math.max(0, lessons - capacityLessons)
    };
  }

  /* a one-line verdict in Arabic, the sentence screen 3 prints */
  function verdict(cap) {
    if (cap.empty) return 'مفيش دروس في النطاق المختار، فمفيش خطة تتوزّع. اختار مادة أو فصول تانية.';
    if (cap.fits) {
      return 'الخطة تنفع: ' + arLessons(cap.lessons) + ' على ' + fmt(cap.studyDays) + ' يوم مذاكرة، حوالي ' + arLessonsGen(Math.ceil(cap.lessons / cap.studyDays)) + ' في اليوم، وداخل الـ' +
        fmt(cap.minutesPerDay) + ' دقيقة اللي عندك.';
    }
    return 'الخطة مش هتوصّل: ' + arLessons(cap.lessons) + ' على ' + fmt(cap.studyDays) + ' يوم مذاكرة يعني ' + arLessonsGen(cap.neededPerDay) + ' في اليوم، حوالي ' +
      fmt(Math.floor(cap.neededMinutes / 60)) + ' ساعة و' + fmt(cap.neededMinutes % 60) +
      ' دقيقة. عندك ' + fmt(cap.minutesPerDay) + ' دقيقة، يعني الخطة تغطي ' +
      fmt(cap.capacityLessons) + ' درس من ' + fmt(cap.lessons) + '، وناقص ' + fmt(cap.shortfall) + '.';
  }

  /* ---------- plan: numbered days, never more than the day can hold ---------- */
  function spread(list, slots) {
    var out = [], per = Math.ceil(list.length / Math.max(1, slots)), i = 0;
    for (var d = 0; d < slots; d++) { out.push(list.slice(i, i + per)); i += per; }
    return out;
  }

  function plan(o) {
    var env = o.env, now = o.now || new Date();
    if (!o.examDate) throw new Error('plan needs an exam date');
    var examDate = new Date(o.examDate + 'T00:00:00');
    var days = Math.max(2, daysBetween(now, examDate));
    var revisionDays = Math.max(1, Math.round(days * REVISION_SHARE));
    var studyDays = Math.max(1, days - revisionDays);

    var stats = scopeStats(env, o.subjectId, o.chapters);
    if (!stats.ok && o.scopeLessons == null) {
      /* a plan of zero lessons is not a plan. say what is missing instead. */
      return {
        error: 'scopeEmpty', reason: stats.reason, subjectId: o.subjectId, chapters: stats.chapters,
        hint: stats.reason === 'no-index'
          ? 'المنهج لسه بيحمّل. جرّب تاني بعد لحظة.'
          : stats.reason === 'unknown-subject'
            ? 'مش لاقي المادة دي في المنهج.'
            : 'مش لاقي دروس في الفصول المختارة.'
      };
    }
    /* the index is still filling in: planning now would place a number that is about to grow.
       refuse, and say why, instead of quietly planning on the smaller number. */
    if (stats.reason === 'index-loading' && o.scopeLessons == null) {
      return {
        error: 'indexLoading', reason: 'index-loading', subjectId: o.subjectId, chapters: stats.chapters,
        declared: stats.declaredLessons, loaded: stats.loadedLessons,
        hint: 'المنهج لسه بيحمّل في التطبيق (' + arLessons(stats.declaredLessons) + ' في الفصول دي، '
          + (stats.loadedLessons ? 'المحمّل منهم ' + arLessons(stats.loadedLessons) : 'ولا درس محمّل بعد')
          + '). مش هبني خطة على رقم لسه بيكبر. جرّب تاني بعد لحظة.'
      };
    }
    var scopeLessons = o.scopeLessons != null ? o.scopeLessons : stats.lessons;
    var cap = capacity({ lessons: scopeLessons, days: days, minutesPerDay: o.minutesPerDay, minutesPerLesson: o.minutesPerLesson });

    /* the plan places what the day can hold. The rest is reported, not hidden. */
    var placeable = o.force ? scopeLessons : Math.min(scopeLessons, cap.capacityLessons);
    /* what a day actually holds: the scope spread over the days, never above the ceiling */
    var perDayTarget = Math.min(cap.perDayCapacity, Math.ceil(placeable / studyDays));

    var chapters = stats.perChapter.slice();
    var weak = (o.weak || []).reduce(function (a, k) { a[String(k)] = 1; return a; }, {});
    chapters.sort(function (a, b) { return (weak[b.chapter] ? 1 : 0) - (weak[a.chapter] ? 1 : 0) || a.chapter - b.chapter; });

    var pool = [];
    chapters.forEach(function (c) {
      for (var i = 0; i < c.lessons; i++) pool.push({ t: 'lesson', s: o.subjectId, ch: c.chapter, i: i });
    });
    var items = pool.slice(0, placeable);

    var questionsTarget = o.questionsTarget || 0;
    var qPerDay = studyDays && questionsTarget ? Math.max(4, Math.round(questionsTarget / studyDays)) : 0;
    var cardsPerDay = o.cardsPerDay || 0;

    var rows = spread(items, studyDays).map(function (list, idx) {
      var d = new Date(now.getTime()); d.setDate(d.getDate() + idx);
      return { date: iso(d), items: list, lessons: list.length, questions: qPerDay, cards: cardsPerDay };
    });
    for (var r = 0; r < revisionDays; r++) {
      var d2 = new Date(now.getTime()); d2.setDate(d2.getDate() + studyDays + r);
      rows.push({ date: iso(d2), rev: 1, items: [], lessons: 0, questions: Math.round(qPerDay * 1.5), cards: cardsPerDay });
    }

    return {
      id: 'coach' + now.getTime(),
      kind: 'coach', src: 'coach', open: true,
      title: o.title || subjectName(env, o.subjectId).ar,
      subjectId: o.subjectId,
      exam: iso(examDate), start: iso(now),
      chapters: stats.chapters,
      days: rows, done: {},
      capacity: cap,
      fits: cap.fits,
      unplaced: Math.max(0, scopeLessons - items.length),
      scope: {
        lessons: scopeLessons, questions: stats.questions, parts: stats.parts,
        chapters: stats.chapters.length, lessonsSource: stats.lessonsSource, disagreement: stats.disagreement,
        declared: stats.declaredLessons, loaded: stats.loadedLessons,
        note: (stats.declaredLessons && stats.loadedLessons && stats.declaredLessons !== stats.loadedLessons)
          ? 'التطبيق بيعدّ ' + arLessons(stats.declaredLessons) + ' في الفصول دي، والمحمّل منه ' + arLessons(stats.loadedLessons) + '. الخطة مبنية على العدد المعلن.'
          : null
      },
      perDay: { lessons: perDayTarget, questions: qPerDay, cards: cardsPerDay },
      verdict: verdict(cap),
      log: []
    };
  }

  /* ---------- repair: notice drift, re-spread, say what changed ---------- */
  function repair(p, env) {
    var now = (env && env.now) || new Date();
    var today = iso(dayStart(now));
    var idx = -1;
    for (var i = 0; i < p.days.length; i++) if (p.days[i].date === today) { idx = i; break; }
    if (idx < 0) return { changed: false, plan: p, line: null, needsDecision: false };

    var behind = 0, missed = [];
    for (var j = 0; j < idx; j++) {
      if (p.days[j].rev || p.done[j]) continue;
      behind += (p.days[j].items || []).length;
      missed.push(j + 1);
    }
    if (!behind) return { changed: false, plan: p, line: null, needsDecision: false };

    var snapshot = clone(p.days);          /* taken before anything moves */
    var before = (p.perDay && p.perDay.lessons) || null;

    var slots = [];
    for (var k = idx; k < p.days.length; k++) if (!p.days[k].rev) slots.push(k);

    /* everything still undone: the days ahead, plus what the missed days still owe */
    var left = [];
    for (var m2 = 0; m2 < p.days.length; m2++) {
      if (p.days[m2].rev) continue;
      if (m2 < idx && p.done[m2]) continue;
      left = left.concat(p.days[m2].items || []);
    }

    var capPerDay = (p.capacity && p.capacity.perDayCapacity) || Math.ceil(left.length / Math.max(1, slots.length));
    var perDay = Math.ceil(left.length / Math.max(1, slots.length));

    /* the days that were missed are marked either way, so the student sees them */
    for (var m3 = 0; m3 < missed.length; m3++) p.days[missed[m3] - 1].missed = 1;

    /* if it cannot be absorbed, say so and leave the plan alone. never pile on silently. */
    if (perDay > capPerDay) {
      var lineOver = 'فوتت ' + arDaysList(missed) + ' (' + arLessons(behind) + '). الأيام الباقية مش هتلمّهم كلهم: محتاج ' +
        arLessonsGen(perDay) + ' في اليوم وده أكتر من طاقتك (' + fmt(capPerDay) + '). لازم نختار: نطاق أصغر أو وقت أكبر.';
      return { changed: false, plan: p, line: lineOver, needsDecision: true, shortfall: perDay - capPerDay, missed: missed };
    }

    for (var m4 = 0; m4 < missed.length; m4++) { p.days[missed[m4] - 1].items = []; p.days[missed[m4] - 1].lessons = 0; }
    slots.forEach(function (si, n) { p.days[si].items = left.slice(n * perDay, (n + 1) * perDay); p.days[si].lessons = p.days[si].items.length; });
    p.perDay = p.perDay || {};
    p.perDay.lessons = perDay;

    var line = 'فوتت ' + arDaysList(missed) + ' (' + arLessons(behind) + '). وزّعتهم على الأيام الباقية: بقى ' +
      arLessons(perDay) + ' في اليوم' + (before && before !== perDay ? ' بدل ' + fmt(before) : '') +
      '، والمراجعة زي ما هي.';

    var entry = {
      at: now.toISOString(), reason: 'missed:' + missed.join(','), moved: behind,
      perDayBefore: before, perDayAfter: perDay, overCapacity: false,
      line: line, undo: snapshot
    };
    p.log = p.log || [];
    p.log.push(entry);
    return { changed: true, plan: p, line: line, entry: entry, needsDecision: false };
  }

  /* undo the newest repair: restores the day layout it replaced */
  function undoRepair(p) {
    var e = (p.log || [])[p.log.length - 1];
    if (!e || !e.undo) return { changed: false, plan: p };
    p.days = e.undo;
    p.perDay.lessons = e.perDayBefore;
    p.log.pop();
    return { changed: true, plan: p };
  }

  /* ---------- store helpers the screens will call ---------- */
  function savePlan(store, p) {
    var a = jget(store, 'mmSPlans', []) || [];
    var i = -1;
    for (var k = 0; k < a.length; k++) if (a[k].id === p.id) { i = k; break; }
    if (i >= 0) a[i] = p; else a.unshift(p);
    jset(store, 'mmSPlans', a);
    return a;
  }
  function coachState(store) { return jget(store, 'mmCoach', { intake: null, survey: null, log: [] }); }
  function saveCoachState(store, s) { jset(store, 'mmCoach', s); }

  root.COACH = {
    version: '0.2.2',
    fmt: fmt, arLessons: arLessons, arDays: arDays, arDaysList: arDaysList,
    survey: survey, intake: intake,
    capacity: capacity, verdict: verdict,
    plan: plan, repair: repair, undoRepair: undoRepair,
    scopeStats: scopeStats, savePlan: savePlan,
    coachState: coachState, saveCoachState: saveCoachState,
    chapterKey: chapterKey, lessonKey: lessonKey
  };
})(typeof window !== 'undefined' ? window : globalThis);
