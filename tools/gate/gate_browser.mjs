// Browser half of the MYE_N pre-publish gate.
// Checks 6 (console errors, broken images) and 8 (mobile layout overlap + screenshot).
// Exit 0 = pass, 1 = fail.  Usage: node gate_browser.mjs [base_url] [screenshot_path]
import { createRequire } from 'module';
const require = createRequire('/tmp/pp/');
const puppeteer = require('puppeteer-core');

const BASE = (process.argv[2] || 'https://mye-med.pages.dev').replace(/\/$/, '');
const SHOT = process.argv[3] || '/tmp/gate-mobile.png';
const W = ms => new Promise(r => setTimeout(r, ms));
const fails = [], oks = [], warns = [];

const browser = await puppeteer.launch({
  executablePath: '/usr/bin/google-chrome',
  headless: 'new',
  args: ['--no-sandbox', '--disable-dev-shm-usage'],
});

// ---- check 6: desktop-ish load, console errors + broken images ----
{
  const p = await browser.newPage();
  const errs = [];
  const detail = [];   // full detail for every console error: args, source file/line, stack
  const pending = [];
  p.on('pageerror', e => { errs.push('pageerror: ' + e.message); detail.push({ kind: 'pageerror', message: e.message, stack: (e.stack || '').split('\n').slice(0, 6) }); });
  p.on('console', m => {
    if (m.type() !== 'error') return;
    const t = m.text();
    if (BASE !== 'https://mye-med.pages.dev') {
      // preview domains are not in the bot worker's CORS allowlist: those failures are artifacts
      if (/medmaster-bot\.mye-med\.workers\.dev|CORS policy|net::ERR_FAILED|Failed to load resource/.test(t)) return;
    }
    errs.push('console: ' + t.slice(0, 200));
    const loc = m.location() || {};
    pending.push((async () => {
      const args = [];
      try {
        for (const a of m.args()) {
          args.push(await a.evaluate(x => { try { return typeof x === 'object' ? JSON.stringify(x).slice(0, 600) : String(x).slice(0, 600); } catch (e) { return '<<unserializable>>'; } }));
        }
      } catch (e) { args.push('<<args unavailable: ' + e.message + '>>'); }
      detail.push({ kind: 'console', text: t, file: loc.url || '', line: loc.lineNumber, column: loc.columnNumber, args });
    })());
  });
  const r = await p.goto(BASE + '/', { waitUntil: 'load', timeout: 45000 });
  await W(4500);
  const broken = await p.evaluate(() => [...document.images]
    .filter(i => i.complete && i.naturalWidth === 0)
    .map(i => i.currentSrc || i.src).slice(0, 10));
  if (r.status() === 200) oks.push('[browser] home status 200'); else fails.push('[browser] home status ' + r.status());
  await Promise.all(pending);
  try { (await import('fs')).writeFileSync('/tmp/gate-console.json', JSON.stringify(detail, null, 1)); } catch (e) {}
  if (errs.length === 0) oks.push('[browser] console errors 0');
  else fails.push('[browser] console errors ' + errs.length + ': ' + errs.slice(0, 4).join(' | ')
    + (detail.length ? ' || detail: ' + detail.slice(0, 2).map(d => d.kind === 'pageerror' ? ('pageerror ' + d.message + ' @ ' + (d.stack[1] || '').trim()) : ('console ' + (d.args || []).join(',') + ' @ ' + d.file + ':' + d.line)).join(' || ') : ''));
  if (broken.length === 0) oks.push('[browser] broken images 0'); else fails.push('[browser] broken images ' + broken.length + ': ' + broken.join(', '));
  await p.close();
}

// ---- check 8: mobile viewport, overlap + screenshot ----
{
  const p = await browser.newPage();
  await p.setViewport({ width: 390, height: 844, deviceScaleFactor: 2, isMobile: true, hasTouch: true });
  await p.goto(BASE + '/', { waitUntil: 'load', timeout: 45000 });
  await W(4000);
  await p.evaluate(() => {
    const kill = [...document.querySelectorAll('button')].filter(b => /^(got it|close|dismiss)/i.test((b.textContent || '').trim()));
    kill.forEach(b => { try { b.click() } catch (e) {} });
    [...document.querySelectorAll('[class*=modal],[class*=overlay],[id*=modal]')].forEach(e => { try { e.remove() } catch (x) {} });
  });
  await W(1200);
  // measure at the bottom of the page: content trapped under a fixed nav only shows there
  await p.evaluate(() => window.scrollTo(0, document.body.scrollHeight));
  await W(1500);
  const report = await p.evaluate(() => {
    const out = { overlaps: [], found: {} };
    const rect = el => { const r = el.getBoundingClientRect(); return { x: r.x, y: r.y, w: r.width, h: r.height, b: r.bottom, r: r.right }; };
    const inter = (a, b) => !(a.r <= b.x || b.r <= a.x || a.b <= b.y || b.b <= a.y);
    const nav = document.querySelector('#bn') || [...document.querySelectorAll('*')].find(e => {
      const s = getComputedStyle(e);
      return s.position === 'fixed' && e.getBoundingClientRect().bottom > innerHeight - 12 && e.getBoundingClientRect().height > 40 && e.getBoundingClientRect().width > innerWidth * 0.6;
    });
    out.found.nav = !!nav;
    if (!nav) return out;
    const nr = rect(nav);
    // any interactive row/element that sits under the nav band
    const cands = [...document.querySelectorAll('button,a,select,input,[role=button],.chip,.tab')];
    for (const el of cands) {
      if (nav.contains(el)) continue;
      const cs = getComputedStyle(el);
      if (cs.visibility === 'hidden' || cs.display === 'none') continue;
      const r = rect(el);
      if (r.w === 0 || r.h === 0) continue;
      if (inter(nr, r)) out.overlaps.push({ tag: el.tagName, id: el.id, cls: (el.className || '').toString().slice(0, 40), text: (el.textContent || '').trim().slice(0, 30), y: Math.round(r.y) });
    }
    out.overlaps = out.overlaps.slice(0, 12);
    // floating buttons must not sit on top of content cards / filter chips
    out.floaters = [];
    const fabs = ['myer-fab', 'mye-art-fab', 'adhkarBtn', 'mmhome'].map(id => document.getElementById(id)).filter(Boolean);
    const targets = [...document.querySelectorAll('.hchips button, .chips button, #app .card')];
    for (const f of fabs) {
      const fr = rect(f);
      for (const t of targets) {
        const cs2 = getComputedStyle(t);
        if (cs2.visibility === 'hidden' || cs2.display === 'none') continue;
        const tr = rect(t);
        if (tr.w === 0 || tr.h === 0) continue;
        if (inter(fr, tr)) out.floaters.push({ fab: f.id, text: (t.textContent || '').trim().slice(0, 24) });
      }
    }
    out.floaters = out.floaters.slice(0, 10);
    return out;
  });
  await p.screenshot({ path: SHOT, fullPage: false });
  if (!report.found.nav) warns.push('[mobile] bottom nav not found (selector heuristic) - screenshot only');
  if (report.overlaps.length === 0) oks.push('[mobile] no elements under the bottom nav');
  else fails.push('[mobile] ' + report.overlaps.length + ' element(s) overlapped by bottom nav: ' +
    report.overlaps.map(o => `${o.tag}${o.id ? '#' + o.id : ''} "${o.text}"`).join(' | '));
  if (!report.floaters || report.floaters.length === 0) oks.push('[mobile] floating buttons clear of content');
  else fails.push('[mobile] floating button(s) over content: ' + report.floaters.map(o => `${o.fab} over "${o.text}"`).join(' | '));
  oks.push('[mobile] screenshot ' + SHOT);
  await p.close();
}

await browser.close();
console.log('='.repeat(64));
console.log('GATE (browser)  base=' + BASE);
console.log('='.repeat(64));
oks.forEach(m => console.log('  PASS  ' + m));
warns.forEach(m => console.log('  WARN  ' + m));
fails.forEach(m => console.log('  FAIL  ' + m));
console.log('-'.repeat(64));
console.log(`PASS ${oks.length} | FAIL ${fails.length} | WARN ${warns.length}`);
console.log('RESULT: ' + (fails.length ? 'BLOCKED - do not publish' : 'OK - safe to publish'));
process.exit(fails.length ? 1 : 0);
