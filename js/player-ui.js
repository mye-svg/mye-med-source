/* MYE_N in-app player (video + audio) — wires the player mock into the app.
   Every entry point keeps the old behaviour as a fallback: if anything here
   throws or the media cannot load, the original action runs instead. */
(function () {
  if (window.MYEPLR) return;
  var CLS = 'myeplr-wrap';

  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"]/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c];
    });
  }

  function ytId(u) {
    var s = String(u || '');
    var m = s.match(/[?&]v=([\w-]{6,})/) || s.match(/youtu\.be\/([\w-]{6,})/) ||
            s.match(/\/embed\/([\w-]{6,})/) || s.match(/\/shorts\/([\w-]{6,})/);
    return m ? m[1] : '';
  }

  function uiTheme() {
    try { return document.documentElement.getAttribute('data-ui') || 'atlas'; } catch (e) { return 'atlas'; }
  }

  function close() {
    var w = document.getElementById(CLS);
    if (w) {
      var a = w.querySelector('audio');
      if (a) { try { a.pause(); } catch (e) {} }
      var f = w.querySelector('iframe');
      if (f) { try { f.src = 'about:blank'; } catch (e) {} }
      w.parentNode && w.parentNode.removeChild(w);
    }
    document.removeEventListener('keydown', onKey, true);
  }

  function onKey(e) { if (e.key === 'Escape') { close(); } }

  function chrome(o) {
    return '' +
      '<div class="plr-head">' +
        '<button class="plr-back" type="button" data-plr-close><span class="plr-ico">‹</span> ' +
          (o.back || 'رجوع') + '</button>' +
        '<nav class="plr-crumbs" dir="auto">' + (o.crumbs || '') + '</nav>' +
      '</div>' +
      '<h1 class="plr-title">' + esc(o.title || '') + '</h1>' +
      '<p class="plr-sub">' + esc(o.sub || '') + '</p>';
  }

  function bar(o) {
    var prev = o.onPrev ? '<button class="plr-btn" type="button" data-plr-prev>‹ ' + (o.prevLabel || 'Prev') + '</button>' : '';
    var next = o.onNext ? '<button class="plr-btn" type="button" data-plr-next>' + (o.nextLabel || 'Next') + ' ›</button>' : '';
    if (o.kind === 'audio') {
      var play = '<button class="plr-btn plr-btn-main" type="button" data-plr-play>' + (o.playLabel || 'Play') + '</button>';
      return '<div class="plr-bar">' + prev + play + next + '</div>';
    }
    if (!prev && !next) return '';
    return '<div class="plr-bar">' + prev +
      '<div class="plr-progress" role="progressbar" aria-valuenow="0" aria-valuemin="0" aria-valuemax="100"><i style="width:0%"></i></div>' +
      '<span class="plr-time"></span>' + next + '</div>';
  }

  function videoBody(o) {
    var id = ytId(o.src);
    var inner = id
      ? '<iframe class="plr-media" src="https://www.youtube-nocookie.com/embed/' + id + '?autoplay=1&rel=0" title="' +
        esc(o.title || 'Lesson video') + '" referrerpolicy="strict-origin-when-cross-origin" allow="accelerometer;autoplay;clipboard-write;encrypted-media;gyroscope;picture-in-picture;fullscreen" allowfullscreen></iframe>'
      : '<iframe class="plr-media" src="' + esc(o.src) + '" title="' + esc(o.title || 'Lesson video') + '" allowfullscreen></iframe>';
    return '<div class="plr-stage"><div class="plr-frame">' + inner + '</div></div>' + bar(o) + tools(o);
  }

  function tools(o) {
    var pdf = o.pdf ? '<a class="plr-chip" href="' + esc(o.pdf) + '" target="_blank" rel="noopener">PDF</a>' : '';
    return '<div class="plr-tools">' + pdf +
      '<button class="plr-chip" type="button" data-plr-expand>تكبير / Expand</button>' +
      '<button class="plr-chip plr-chip-wide" type="button" data-plr-close>إغلاق / Close</button></div>';
  }

  function audioBody(o) {
    o.kind = 'audio';
    return '<div class="plr-stage plr-stage-audio">' +
        '<div class="plr-art"><span class="plr-art-ico">♪</span><span class="plr-art-cap">' + esc(o.art || 'Audio') + '</span></div>' +
        '<div class="plr-audio">' +
          '<audio class="plr-media-a" controls autoplay preload="metadata" src="' + esc(o.src) + '"></audio>' +
          '<div class="plr-scrub"><i style="width:0%"></i></div>' +
          '<div class="plr-audio-row"><span class="plr-time">00:00</span>' +
            '<span class="plr-speed"><b class="on" data-rate="1">1×</b><b data-rate="1.25">1.25×</b><b data-rate="1.5">1.5×</b><b data-rate="2">2×</b></span>' +
          '</div>' +
        '</div>' +
      '</div>' + bar(o) + tools(o);
  }

  function wire(w, o) {
    w.addEventListener('click', function (e) {
      var t = e.target;
      if (t === w || (t.closest && t.closest('[data-plr-close]'))) { close(); return; }
      if (t.closest && t.closest('[data-plr-prev]') && o.onPrev) { var p = o.onPrev; close(); p(); return; }
      if (t.closest && t.closest('[data-plr-next]') && o.onNext) { var n = o.onNext; close(); n(); return; }
      var ex = t.closest && t.closest('[data-plr-expand]');
      if (ex) {
        var box = w.querySelector('.myeplr-panel');
        if (box) { box.classList.toggle('myeplr-max'); }
        return;
      }
      var pl = t.closest && t.closest('[data-plr-play]');
      if (pl) {
        var au = w.querySelector('audio');
        if (au) {
          try {
            if (au.paused) { au.play(); pl.textContent = 'Pause'; }
            else { au.pause(); pl.textContent = 'Play'; }
          } catch (e) {}
        }
        return;
      }
      var rate = t.closest && t.closest('[data-rate]');
      if (rate) {
        var a = w.querySelector('audio');
        if (a) { try { a.playbackRate = parseFloat(rate.getAttribute('data-rate')); } catch (e) {} }
        [].forEach.call(w.querySelectorAll('[data-rate]'), function (b) { b.classList.remove('on'); });
        rate.classList.add('on');
      }
    });
    var a = w.querySelector('audio');
    if (a) {
      var upd = function () {
        var d = a.duration || 0, c = a.currentTime || 0;
        var pc = d ? Math.round(c / d * 100) : 0;
        var s = w.querySelector('.plr-scrub i'); if (s) s.style.width = pc + '%';
        var t = w.querySelector('.plr-time');
        if (t) t.textContent = fmt(c) + (d ? ' / ' + fmt(d) : '');
      };
      a.addEventListener('timeupdate', upd);
      a.addEventListener('loadedmetadata', upd);
      a.addEventListener('error', function () { if (o.onFail) { close(); o.onFail(); } });
      a.addEventListener('ended', function () { var pb = w.querySelector('[data-plr-play]'); if (pb) pb.textContent = 'Play'; });
    }
    document.addEventListener('keydown', onKey, true);
  }

  function fmt(s) {
    s = Math.max(0, Math.floor(s || 0));
    var m = Math.floor(s / 60), r = s % 60;
    return (m < 10 ? '0' : '') + m + ':' + (r < 10 ? '0' : '') + r;
  }

  function open(o) {
    o = o || {};
    if (!o.src) return false;
    close();
    var w = document.createElement('div');
    w.id = CLS;
    w.setAttribute('data-ui', uiTheme());
    w.style.cssText = 'position:fixed;inset:0;z-index:99997;background:rgba(0,0,0,.72);display:flex;align-items:flex-start;justify-content:center;overflow:auto;padding:12px';
    var body = o.kind === 'audio' ? audioBody(o) : videoBody(o);
    var bg = uiTheme() === 'studio' ? '#0B0C0F' : 'var(--bg,#F7F5F0)';
    w.innerHTML = '<div class="myeplr-panel plr" data-kind="' + (o.kind === 'audio' ? 'audio' : 'video') + '" ' +
      'style="width:100%;max-width:860px;background:' + bg + ';border-radius:14px;padding:10px 12px 16px;margin:auto">' +
      chrome(o) + body + '</div>';
    document.body.appendChild(w);
    try { wire(w, o); } catch (e) { close(); throw e; }
    return true;
  }

  function openVideo(u, title, extra) {
    var o = { kind: 'video', src: u, title: title || '', sub: (extra && extra.sub) || '', crumbs: (extra && extra.crumbs) || '' };
    if (extra) { o.pdf = extra.pdf; o.onPrev = extra.onPrev; o.onNext = extra.onNext; o.onFail = extra.onFail; }
    return open(o);
  }

  function openAudio(src, title, extra) {
    var o = { kind: 'audio', src: src, title: title || '', sub: (extra && extra.sub) || '', art: (extra && extra.art) || 'Audio' };
    if (extra) { o.onPrev = extra.onPrev; o.onNext = extra.onNext; o.onFail = extra.onFail; }
    return open(o);
  }

  window.MYEPLR = { open: open, openVideo: openVideo, openAudio: openAudio, close: close };

  /* 1) the app's own video overlay */
  try {
    var _yv = window.openYv;
    if (typeof _yv === 'function') {
      window.openYv = function (u, title) {
        try { if (openVideo(u, title)) return; } catch (e) {}
        try { _yv(u); } catch (e) {}
      };
    }
  } catch (e) {}

  /* 2) window.open for media URLs */
  try {
    var _wo = window.open;
    window.open = function (u) {
      try {
        var s = String(u || '');
        if (/(youtube\.com|youtu\.be)/.test(s)) { if (openVideo(s, '')) return null; }
        else if (/\.(mp3|m4a|ogg|wav|mp4)(\?|#|$)/i.test(s)) { if (openAudio(s, '')) return null; }
      } catch (e) {}
      return _wo.apply(window, arguments);
    };
  } catch (e) {}

  /* 3) video buttons and links, capture phase so the app's own handler does not also fire */
  document.addEventListener('click', function (e) {
    try {
      var t = e.target && e.target.closest ? e.target.closest('[data-mmurl],[data-vid],a[href]') : null;
      if (!t) return;
      var mm = (t.getAttribute && t.getAttribute('data-mmurl')) || '';
      var vid = t.getAttribute && t.getAttribute('data-vid');
      var href = (t.getAttribute && t.getAttribute('href')) || '';
      var u = mm || (vid ? ('https://www.youtube.com/watch?v=' + vid) : (/(youtube\.com|youtu\.be)/.test(href) ? href : ''));
      if (!u) return;
      var label = '';
      try {
        var row = t.closest('.plrow');
        var pn = row && row.querySelector('.pln');
        label = ((pn ? pn.textContent : (row ? row.textContent : '')) || '').replace(/\s+/g, ' ').trim().slice(0, 70);
      } catch (x) {}
      if (!label) label = (t.getAttribute('aria-label') || t.textContent || '').replace(/\s+/g, ' ').trim().slice(0, 70);
      if (openVideo(u, label)) { e.preventDefault(); e.stopPropagation(); }
    } catch (err) {}
  }, true);

  /* 4) inline <audio controls> players */
  document.addEventListener('click', function (e) {
    try {
      var a = e.target && e.target.closest ? e.target.closest('audio[controls]') : null;
      if (!a || !a.src) return;
      var label = '';
      try { label = (a.closest('.card,li,section') || {}).textContent || ''; label = label.trim().slice(0, 90); } catch (x) {}
      if (openAudio(a.src, label)) { try { a.pause(); } catch (x) {} e.preventDefault(); e.stopPropagation(); }
    } catch (err) {}
  }, true);
  /* 5) the app's own file opener, wrapped once it appears */
  try {
    var n = 0;
    var iv = setInterval(function () {
      try {
        if (window.MMFiles && typeof window.MMFiles.openUrl === 'function' && !window.MMFiles.__plrWrapped) {
          var _ou = window.MMFiles.openUrl;
          window.MMFiles.openUrl = function (u) {
            try {
              var s2 = String(u || '');
              if (/(youtube\.com|youtu\.be)/.test(s2)) { if (openVideo(s2, '')) return; }
              else if (/\.(mp3|m4a|ogg|wav|mp4)(\?|#|$)/i.test(s2)) { if (openAudio(s2, '')) return; }
            } catch (e) {}
            return _ou.apply(this, arguments);
          };
          window.MMFiles.__plrWrapped = 1;
          clearInterval(iv);
        }
        if (++n > 60) clearInterval(iv);
      } catch (e) { clearInterval(iv); }
    }, 500);
  } catch (e) {}
})();
