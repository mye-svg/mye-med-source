'use strict';
// THIN BUILD (option B): no bundled site copy. Always loads the live site;
// a friendly offline retry page is shown when there is no connection.
const { app, BrowserWindow, session, shell, net, dialog, ipcMain, nativeImage, Menu } = require('electron');
const path = require('path');
const { pathToFileURL } = require('url');

const ASSETS_DIR = path.join(__dirname, 'assets');
const APP_HOST = 'mye-med.pages.dev';

// Which variant this shell is. The packaging step sets it: win-build.yml rewrites this one
// line to 'store' for the MSIX build. It is a line in the file on purpose - the Store build
// must not download and run its own installer (a packaged app that does installs a second,
// unpackaged copy beside itself, and the Store delivers updates to packaged apps anyway).
// It used to be a bare `return;` at the top of setupUpdater, which read like a bug.
const BUILD_VARIANT = 'installer';   // 'installer' | 'store'


function iconFile() { return path.join(app.getPath('userData'), 'app-icon.json'); }
function savedIcon() { try { const j = JSON.parse(require('fs').readFileSync(iconFile(), 'utf8')); return /^[0-5]$/.test(String(j.id)) ? String(j.id) : '0'; } catch (e) { return '0'; } }
function iconImage(id) {
  const fs = require('fs');
  if (!/^[1-5]$/.test(String(id))) return null;
  const c = [path.join(process.resourcesPath || '', 'app.asar.unpacked', 'assets', 'app-' + id + '.png'), path.join(ASSETS_DIR, 'app-' + id + '.png')];
  for (const f of c) { try { if (fs.existsSync(f)) { const im = nativeImage.createFromPath(f); if (!im.isEmpty()) return im; } } catch (e) {} }
  return null;
}
function winIcon() {
  const im = iconImage(savedIcon()); if (im) return im;
  const fs = require('fs');
  const c = [path.join(process.resourcesPath || '', 'app.asar.unpacked', 'assets', 'icon.ico'), path.join(process.resourcesPath || '', 'app.asar.unpacked', 'assets', 'icon-512.png'), path.join(ASSETS_DIR, 'icon-512.png')];
  for (const f of c) { try { if (fs.existsSync(f)) return f; } catch (e) {} }
  return undefined;
}


// The only way an external URL is handed to the OS. http(s) only; file:, javascript:, ms-msdt:
// and custom schemes are dropped silently rather than opened.
function __safeOpen(raw) {
  try {
    const u = new URL(String(raw));
    if (u.protocol === 'https:' || u.protocol === 'http:') { shell.openExternal(u.href); return true; }
  } catch (e) {}
  return false;
}
// mye-open: links are only ever our own site or GitHub, over https.
const MYE_OPEN_HOSTS = new Set(['mye-med.pages.dev', 'github.com', 'www.github.com']);
function __safeOpenMye(raw) {
  try {
    const u = new URL(String(raw));
    if (u.protocol === 'https:' && MYE_OPEN_HOSTS.has(u.hostname)) { shell.openExternal(u.href); return true; }
  } catch (e) {}
  return false;
}

function offlineResponse() {
  return net.fetch(pathToFileURL(path.join(ASSETS_DIR, 'offline.html')).toString());
}

async function appFetch(req) {
  try {
    const ac = new AbortController();
    const t = setTimeout(() => ac.abort(), 30000);
    const res = await net.fetch(req, { bypassCustomProtocolHandlers: true, signal: ac.signal });
    clearTimeout(t);
    if (res.ok) return res;
    // only real navigations get the offline page; data/JSON/API requests must see the real status
    try { if (req && req.mode === 'navigate') return offlineResponse(); } catch (e2) {}
    return res;
  } catch (e) {
    try { if (req && req.mode === 'navigate') return offlineResponse(); } catch (e3) {}
    return new Response('', { status: 504, statusText: 'Upstream error' });
  }
}


// ---- Auto-update of this shell (installer from GitHub Releases, tag win-latest) ----
// The site itself always loads live. This only updates the desktop shell. Any failure is ignored.
function setupUpdater(win) {
  if (BUILD_VARIANT === 'store') {
    // Set by the packaging step. The Store delivers updates to a packaged app, so this shell
    // must not fetch or run an installer of its own.
    try { require('fs').appendFileSync(path.join(app.getPath('userData'), 'updater.log'), new Date().toISOString() + ' store build: self-update disabled by BUILD_VARIANT\n'); } catch (e) {}
    return;
  }
  if (!app.isPackaged) return;
  let autoUpdater;
  try { ({ autoUpdater } = require('electron-updater')); } catch (e) { return; }
  try {
    try { autoUpdater.setFeedURL({ provider: 'generic', url: 'https://mye-med.pages.dev/exe' }); } catch (e) {}
    autoUpdater.autoDownload = true;
    autoUpdater.autoInstallOnAppQuit = true;
    autoUpdater.on('error', (err) => { try { require('fs').appendFileSync(path.join(app.getPath('userData'), 'updater.log'), new Date().toISOString() + ' ' + String(err && err.message || err).slice(0, 300) + '\n'); } catch (e) {} });
    autoUpdater.on('download-progress', (p) => {
      try {
        const pc = Math.max(0, Math.min(100, Math.floor(Number(p && p.percent) || 0)));
        win.webContents.executeJavaScript("(function(){try{var o=document.getElementById('mm-upd-prog');if(!o){o=document.createElement('div');o.id='mm-upd-prog';o.style.cssText='position:fixed;right:16px;bottom:16px;z-index:2147483647;background:#0f766e;color:#fff;padding:10px 14px;border-radius:10px;font:14px sans-serif;box-shadow:0 4px 14px rgba(0,0,0,.35);min-width:240px';o.innerHTML='<div id=\\'mm-upd-t\\' style=\\'margin-bottom:6px\\'></div><div style=\\'height:8px;background:rgba(255,255,255,.3);border-radius:6px;overflow:hidden\\'><div id=\\'mm-upd-b\\' style=\\'height:100%;width:0%;background:#fff;border-radius:6px;transition:width .3s\\'></div></div>';document.body.appendChild(o)}document.getElementById('mm-upd-t').textContent='Downloading update ' + " + pc + " + '% / \\u062c\\u0627\\u0631\\u064a \\u062a\\u062d\\u0645\\u064a\\u0644 \\u0627\\u0644\\u062a\\u062d\\u062f\\u064a\\u062b';document.getElementById('mm-upd-b').style.width=" + pc + " + '%'}catch(e){}})()").catch(() => {});
      } catch (e) {}
    });
    autoUpdater.on('update-downloaded', (info) => {
      try {
        const v = String(info && info.version || '').replace(/[^0-9.]/g, '');
        win.webContents.executeJavaScript("(function(){try{var q=document.getElementById('mm-upd-prog');if(q)q.remove();var o=document.getElementById('mm-upd-toast');if(o)o.remove();var d=document.createElement('div');d.id='mm-upd-toast';d.style.cssText='position:fixed;right:16px;bottom:16px;z-index:2147483647;background:#0f766e;color:#fff;padding:10px 14px;border-radius:10px;font:14px sans-serif;box-shadow:0 4px 14px rgba(0,0,0,.35);display:flex;gap:10px;align-items:center';d.innerHTML='<span>\\u2705 Updated to v" + v + ". It applies when you close the app. / \\u062a\\u0645 \\u0627\\u0644\\u062a\\u062d\\u062f\\u064a\\u062b</span><a href=\\'mye-restart://now\\' style=\\'background:#fff;color:#0f766e;padding:4px 10px;border-radius:8px;text-decoration:none;font-weight:700\\'>Restart</a>';document.body.appendChild(d);setTimeout(function(){d.remove()},20000)}catch(e){}})()").catch(() => {});
      } catch (e) {}
    });
    app.on('mm-restart', () => { try { autoUpdater.quitAndInstall(true, true); } catch (e) {} });
    // Check every 3 minutes. Each check fetches only latest.yml (about 350 bytes); the installer is
    // downloaded once. Skip while a check or download is running, and stop once an update is downloaded.
    let busy = false, ready = false;
    autoUpdater.on('update-downloaded', () => { ready = true; });
    autoUpdater.on('download-progress', () => { busy = true; });
    const check = () => {
      if (busy || ready) return;
      busy = true;
      try { autoUpdater.checkForUpdates().then(() => { busy = false; }).catch(() => { busy = false; }); } catch (e) { busy = false; }
    };
    autoUpdater.on('update-not-available', () => { busy = false; });
    autoUpdater.on('error', () => { busy = false; });
    setTimeout(check, 15000);
    setInterval(check, 3 * 60 * 1000);
  } catch (e) {}
}


// ---- manifest signature (RSA-SHA256 over the exact bytes of version.json) ----
// The hash the updater checks lives inside the manifest it just downloaded, so a
// rewritten manifest could carry a matching hash. The signature is the only part of
// that file we can prove we did not write, so an unverifiable manifest is refused.
const MANIFEST_PUBKEY_PEM = [
  '-----BEGIN PUBLIC KEY-----\n',
  'MIIBojANBgkqhkiG9w0BAQEFAAOCAY8AMIIBigKCAYEA0FM72X3Jp8bz/aN12/ff\n',
  'gUvCDltE7gZc6gPmBmeoUs0G/eOaOCS1SBIkptE1ik/Y1rdcfaYtiCFzlR3qgP3C\n',
  '6ZM5B93WjGNcfuDiwQqVkQLkFh/oZYnduvxVoKv9OcvZgptJriAoPayicu5wd4dw\n',
  '18bZnfQ+iKP1B4xd6s3mlcy5FXLdK8O84paZ8PkTcZpVTDxhybNhvVYLUDGFznrU\n',
  'crun4zc3Kmo4746ZodLxmF+Ks86aUB22H0ZPGX3zSToJWaVTDIpJbDKOJCexYcQ7\n',
  'XI5TsoPzGrDTCWlQ/gNAK8NYkqOPRouKB6LiVNdaIQZ3S1In7RTuRNVgGVRgNCdF\n',
  'F6X39uzutwQ0J96oCTeYAYeJ5ev9WY7RmZ0kGyykWl56X4anCKbI6UI1p/pAzHhF\n',
  '9Rs7kcyGvuo1J4NWchbwYW1+IrGLZs+rJl4XOWo6kqj68beAxxHwQNYep+9nCOLR\n',
  'ocXHcbyFKa447JbgNovjGbjzZ4KFsvvLGktPGtiDliVNAgMBAAE=\n',
  '-----END PUBLIC KEY-----\n'].join('\n');
// Ed25519 key shipped since 9.0.85. Kept only as a fallback so an install that
// still carries it can verify a manifest signed during the transition.
function verifyRsa(rawBuf, sigB64){
  try{
    const crypto = require('crypto');
    const sig = Buffer.from(String(sigB64||'').trim(), 'base64');
    if(!sig.length) return false;
    return crypto.verify('sha256', Buffer.from(rawBuf), crypto.createPublicKey(MANIFEST_PUBKEY_PEM), sig) === true;
  }catch(e){ return false }
}

// A small fetch with a deadline. Manifest and signature reads get 10 s: they are a few KB, and a
// hung read is worse than a fast refusal. Page loads keep the 30 s above, and the installer
// download is not capped - it is a large file streamed with progress, and a timeout there would
// abort an update that is working.
async function fetchTimed(url, ms) {
  const ac = new AbortController();
  const t = setTimeout(() => ac.abort(), ms);
  try {
    return await net.fetch(url, { cache: 'no-store', signal: ac.signal });
  } finally {
    clearTimeout(t);
  }
}

async function getSig(name){
  const r = await fetchTimed('https://' + APP_HOST + '/' + name + '?t=' + Date.now(), 10000);
  return r.ok ? String(await r.text()) : '';
}
async function verifyManifestSig(rawBuf){
  // RSA-3072 is the current key; fall back to the 9.0.85 Ed25519 key so a
  // transition-period manifest can still be verified by either side.
  try{
    return verifyRsa(rawBuf, await getSig('version.json.rsa.sig'));
  }catch(e){ return false }
}

// ---- live site version check (works even when electron-updater cannot) ----
function verNum(v){ return String(v||'').replace(/[^0-9.]/g,'').split('.').map(function(x){return parseInt(x,10)||0}) }
function verGt(a,b){ const A=verNum(a),B=verNum(b); for(let i=0;i<Math.max(A.length,B.length);i++){ const x=A[i]||0,y=B[i]||0; if(x!==y) return x>y } return false }
async function siteVersionCheck(win){
  try{
    const r = await fetchTimed('https://' + APP_HOST + '/version.json?t=' + Date.now(), 10000);
    if(!r.ok) return;
    const rawV = Buffer.from(await r.arrayBuffer());
    if(!(await verifyManifestSig(rawV))){ updToast(win, '\u0627\u0644\u062a\u062d\u062f\u064a\u062b \u0645\u0645\u0646\u0648\u0639: \u062a\u0648\u0642\u064a\u0639 version.json \u0644\u0645 \u064a\u062a\u062d\u0642\u0642', -1); return }
    let j; try{ j = JSON.parse(rawV.toString('utf8')) }catch(e){ return }
    const remote = String(j.winver || j.version || '');
    if(!remote || !verGt(remote, app.getVersion())) return;
    const url = String(j.exe || ('https://' + APP_HOST + '/exe/mye-med-windows-setup-' + verNum(remote).join('.') + '.exe'));
    const payload = JSON.stringify({ v: verNum(remote).join('.'), u: url });
    win.webContents.executeJavaScript(`(function(){try{
      var p=${payload};
      if(document.getElementById('mm-ver-banner'))return;
      var d=document.createElement('div');d.id='mm-ver-banner';
      d.style.cssText='position:fixed;left:16px;bottom:16px;z-index:2147483647;background:#0f766e;color:#fff;padding:10px 14px;border-radius:10px;font:14px system-ui,sans-serif;box-shadow:0 4px 14px rgba(0,0,0,.35);display:flex;gap:10px;align-items:center;max-width:92vw';
      d.innerHTML='<span>New version '+p.v+' / نسخة جديدة '+p.v+'</span><a id="mm-ver-go" style="background:#fff;color:#0f766e;padding:5px 12px;border-radius:8px;text-decoration:none;font-weight:700;white-space:nowrap">Download</a><span id="mm-ver-x" style="cursor:pointer;opacity:.8;font-weight:700">x</span>';
      document.body.appendChild(d);
      document.getElementById('mm-ver-go').addEventListener('click',function(e){e.preventDefault();location.href='mye-open:'+encodeURIComponent(p.u)});
      document.getElementById('mm-ver-x').addEventListener('click',function(){d.remove()});
    }catch(e){}})()`).catch(function(){});
  }catch(e){}
}
// ---- in-app silent self-update (no browser) ----
let _updRunning = false;
function updToast(win, text, pct){
  try{
    const payload = JSON.stringify({ t: String(text||''), p: (typeof pct==='number'?pct:-1) });
    win.webContents.executeJavaScript(`(function(){try{var p=${payload};
      var o=document.getElementById('mm-sup');
      if(!o){o=document.createElement('div');o.id='mm-sup';
      o.style.cssText='position:fixed;right:16px;bottom:16px;z-index:2147483647;background:#0f766e;color:#fff;padding:10px 14px;border-radius:10px;font:14px system-ui,sans-serif;box-shadow:0 4px 14px rgba(0,0,0,.35);min-width:240px';
      o.innerHTML='<div id="mm-sup-t" style="margin-bottom:6px"></div><div id="mm-sup-w" style="height:8px;background:rgba(255,255,255,.3);border-radius:6px;overflow:hidden"><div id="mm-sup-b" style="height:100%;width:0%;background:#fff;border-radius:6px;transition:width .3s"></div></div>';
      document.body.appendChild(o)}
      document.getElementById('mm-sup-t').textContent=p.t;
      var b=document.getElementById('mm-sup-b'),w=document.getElementById('mm-sup-w');
      if(p.p<0){w.style.display='none'}else{w.style.display='block';b.style.width=p.p+'%'}
    }catch(e){}})()`).catch(function(){});
  }catch(e){}
}
async function selfUpdate(win){
  if(_updRunning) return;
  const fs=require('fs'), os=require('os'), crypto=require('crypto');
  try{
    const r = await fetchTimed('https://'+APP_HOST+'/version.json?t='+Date.now(),10000);
    if(!r.ok) return;
    const rawV = Buffer.from(await r.arrayBuffer());
    if(!(await verifyManifestSig(rawV))){ updToast(win, '\u0627\u0644\u062a\u062d\u062f\u064a\u062b \u0645\u0645\u0646\u0648\u0639: \u062a\u0648\u0642\u064a\u0639 version.json \u0644\u0645 \u064a\u062a\u062d\u0642\u0642', -1); _updRunning=false; return }
    let j; try{ j = JSON.parse(rawV.toString('utf8')) }catch(e){ _updRunning=false; return }
    const remote = String(j.winver||j.version||'');
    if(!remote || !verGt(remote, app.getVersion())) return;
    const url = String(j.exe||''); if(!url) return;
    const expSize = Number(j.winsize||0), expMd5 = String(j.winmd5||'').toLowerCase(), expSha = String(j.winSha256||'').toLowerCase();
    const oldExe = process.env.PORTABLE_EXECUTABLE_FILE || process.execPath;
    if(!oldExe || !/\.exe$/i.test(oldExe)) return;
    _updRunning = true;
    const tmp = path.join(os.tmpdir(), 'mye-med-update-' + remote + '.exe');
    updToast(win, '\u062c\u0627\u0631\u064a \u062a\u0646\u0632\u064a\u0644 \u0627\u0644\u062a\u062d\u062f\u064a\u062b ' + remote + ' ...', 0);
    const res = await net.fetch(url, { cache: 'no-store' });
    if(!res.ok || !res.body){ _updRunning=false; return; }
    const total = Number(res.headers.get('content-length') || expSize || 0);
    const hash = crypto.createHash('md5');
    const hashSha = crypto.createHash('sha256');
    const out = fs.createWriteStream(tmp);
    const reader = res.body.getReader();
    let got = 0, last = -1;
    while(true){
      const step = await reader.read();
      if(step.done) break;
      const buf = Buffer.from(step.value);
      hash.update(buf); hashSha.update(buf); out.write(buf); got += buf.length;
      if(total){ const p = Math.floor(got*100/total); if(p!==last){ last=p; if(p%10===0) updToast(win, '\u062c\u0627\u0631\u064a \u062a\u0646\u0632\u064a\u0644 \u0627\u0644\u062a\u062d\u062f\u064a\u062b ' + remote + ' ...', p); } }
    }
    await new Promise(function(ok){ out.end(ok) });
    const md5 = hash.digest('hex');
    const sha = hashSha.digest('hex');
    if(expSize && got !== expSize){ _updRunning=false; updToast(win, '\u0641\u0634\u0644 \u0627\u0644\u062a\u062d\u0645\u064a\u0644 (\u0627\u0644\u062d\u062c\u0645 \u063a\u064a\u0631 \u0645\u0637\u0627\u0628\u0642)', -1); return; }
    if(!expSha){ _updRunning=false; updToast(win, '\u0627\u0644\u062a\u062d\u062f\u064a\u062b \u0645\u0645\u0646\u0648\u0639: \u0645\u0641\u064a\u0634 \u0628\u0635\u0645\u0629 sha256 \u0641\u064a version.json', -1); return; }
    if(sha !== expSha){ _updRunning=false; updToast(win, '\u0641\u0634\u0644 \u0627\u0644\u062a\u062d\u0642\u0642 (sha256)', -1); return; }
    if(expMd5 && md5 !== expMd5){ _updRunning=false; updToast(win, '\u0641\u0634\u0644 \u0627\u0644\u062a\u062d\u0642\u0642 (md5)', -1); return; }
    updToast(win, '\u0627\u0644\u062a\u062d\u062f\u064a\u062b ' + remote + ' \u062c\u0627\u0647\u0632 \u2014 \u0627\u0644\u062a\u0637\u0628\u064a\u0642 \u0647\u064a\u0642\u0641\u0644 \u0648\u064a\u0641\u062a\u062d \u0627\u0644\u0646\u0633\u062e\u0629 \u0627\u0644\u062c\u062f\u064a\u062f\u0629', 100);
    const cmdPath = path.join(os.tmpdir(), 'mye-med-apply-update.cmd');
    const L = ['@echo off','chcp 65001 >nul','timeout /t 3 /nobreak >nul',':retry',
      'copy /y "' + tmp + '" "' + oldExe + '" >nul 2>&1',
      'if errorlevel 1 (timeout /t 2 /nobreak >nul & goto retry)',
      'start "" "' + oldExe + '"','del "%~f0" >nul 2>&1',''];
    fs.writeFileSync(cmdPath, L.join('\r\n'), 'utf8');
    await new Promise(function(ok){ setTimeout(ok, 1500) });
    require('child_process').spawn('cmd.exe', ['/c', cmdPath], { detached: true, stdio: 'ignore' }).unref();
    setTimeout(function(){ app.quit() }, 500);
  }catch(e){ _updRunning = false; }
}

async function injectVersionBadge(win){
  try{
    const payload = JSON.stringify({ v: app.getVersion() });
    await win.webContents.executeJavaScript(`(function(){try{
      var p=${payload};
      if(document.getElementById('mm-ver-badge'))return;
      var b=document.createElement('div');b.id='mm-ver-badge';
      b.title='MYE_N '+p.v;
      b.style.cssText='position:fixed;right:10px;bottom:8px;z-index:2147483646;background:rgba(15,118,110,.85);color:#fff;padding:3px 9px;border-radius:999px;font:11px system-ui,sans-serif;cursor:pointer;opacity:.75';
      b.textContent='MYE_N '+p.v;
      b.addEventListener('click',function(){try{window.myeDesktop&&window.myeDesktop.about&&window.myeDesktop.about()}catch(e){}});
      document.body.appendChild(b);
    }catch(e){}})()`);
  }catch(e){}
}

// keep the user data folder (progress, login) from before the rename
try { app.setPath('userData', path.join(app.getPath('appData'), 'MYE MED')); } catch (e) {}
const gotLock = app.requestSingleInstanceLock();
if (!gotLock) { app.quit(); }
else {
  app.on('second-instance', () => {
    const wins = BrowserWindow.getAllWindows();
    if (wins.length) { if (wins[0].isMinimized()) wins[0].restore(); wins[0].focus(); }
  });

  app.whenReady().then(() => {
    try { app.setAppUserModelId('com.myemed.desktop'); } catch (e) {}
    const ses = session.defaultSession;
    // permissions the web app needs on desktop (notifications, clipboard, fullscreen)
    try {
      ses.setPermissionRequestHandler((wc, perm, cb) => {
        var from = '';
        try { from = new URL(wc && wc.getURL ? wc.getURL() : '').hostname; } catch (e) { from = ''; }
        var allowed = ['notifications', 'fullscreen', 'clipboard-read', 'clipboard-sanitized-write', 'media'];
        cb(from === APP_HOST && allowed.indexOf(perm) !== -1);
      });
    } catch (e) {}
    // downloads: save into the user's Downloads folder and reveal the file when it lands
    try {
      ses.on('will-download', (ev, item) => {
        try { item.setSavePath(path.join(app.getPath('downloads'), item.getFilename())); } catch (e) {}
        item.once('done', (e2, state) => {
          try { if (state === 'completed') shell.showItemInFolder(item.getSavePath()); } catch (e) {}
        });
      });
    } catch (e) {}
    ses.protocol.handle('https', async (req) => {
      try {
        const u = new URL(req.url);
        if (u.hostname === APP_HOST && req.method === 'GET') return appFetch(req);
      } catch (e) {}
      return net.fetch(req, { bypassCustomProtocolHandlers: true });
    });

    const win = new BrowserWindow({
      width: 1280,
      height: 840,
      minWidth: 900,
      minHeight: 600,
      title: 'MYE_N ' + app.getVersion(),
      icon: winIcon(),
      autoHideMenuBar: false,
      backgroundColor: '#0b1120',
      webPreferences: { contextIsolation: true, nodeIntegration: false, sandbox: true, webSecurity: true, spellcheck: false, preload: path.join(__dirname, 'preload.js') }
    });

    // Never open an in-app popup from the shell: http(s) goes to the OS browser, anything else is dropped.
    try {
      win.webContents.setWindowOpenHandler(({ url }) => {
        try { const u = new URL(String(url)); if (/^https?:$/.test(u.protocol) && u.hostname !== APP_HOST) __safeOpen(u.toString()); } catch (e) {}
        return { action: 'deny' };
      });
      win.webContents.on('will-navigate', (ev, url) => {
        try {
          const u = new URL(String(url));
          if (u.protocol !== 'https:' || (u.hostname !== APP_HOST && !/^(localhost|127\.0\.0\.1)$/.test(u.hostname))) { ev.preventDefault(); if (/^https?:$/.test(u.protocol)) __safeOpen(u.toString()); }
        } catch (e) { ev.preventDefault(); }
      });
    } catch (e) {}

    // In-app browser window for sites that refuse to be shown inside a frame. http(s) only, never the app host.
    ipcMain.removeHandler('mye-about');
    ipcMain.handle('mye-about', () => { try { dialog.showMessageBox(win, { type: 'info', title: 'MYE_N', message: 'MYE_N ' + app.getVersion(), detail: 'Desktop build ' + app.getVersion() + '\nSite: https://' + APP_HOST }); } catch (e) {} return app.getVersion(); });
    ipcMain.removeHandler('mye-open-url');
    ipcMain.handle('mye-open-url', (ev, url) => {
      try {
        const u = new URL(String(url));
        if (!/^https?:$/.test(u.protocol) || u.hostname === APP_HOST) return false;
        const w = new BrowserWindow({
          parent: win, width: 1100, height: 800, minWidth: 600, minHeight: 400, title: u.hostname,
          icon: winIcon(), backgroundColor: '#ffffff',
          webPreferences: { contextIsolation: true, nodeIntegration: false, sandbox: true, spellcheck: false }
        });
        const nav = w.webContents;
        w.setMenu(Menu.buildFromTemplate([
          { label: '\u2190', click: () => { try { if (nav.canGoBack()) nav.goBack(); } catch (e) {} } },
          { label: '\u2192', click: () => { try { if (nav.canGoForward()) nav.goForward(); } catch (e) {} } },
          { label: '\u21BB', click: () => { try { nav.reload(); } catch (e) {} } },
          { label: 'Browser', click: () => { try { __safeOpen(nav.getURL()); } catch (e) {} } },
          { label: '\u2715', click: () => { try { w.close(); } catch (e) {} } }
        ]));
        nav.setWindowOpenHandler(({ url: n }) => { try { if (/^https?:/.test(n)) nav.loadURL(n); } catch (e) {} return { action: 'deny' }; });
        nav.on('page-title-updated', (e, t) => { try { w.setTitle(String(t).slice(0, 80)); } catch (e2) {} });
        w.loadURL(u.toString());
        return true;
      } catch (e) { return false; }
    });

    ipcMain.removeHandler('mye-set-icon');
    ipcMain.handle('mye-set-icon', (ev, id) => {
      id = String(id);
      if (!/^[0-5]$/.test(id)) return false;
      try { require('fs').writeFileSync(iconFile(), JSON.stringify({ id })); } catch (e) {}
      const im = iconImage(id) || nativeImage.createFromPath(path.join(ASSETS_DIR, 'icon-512.png'));
      BrowserWindow.getAllWindows().forEach(w => { try { w.setIcon(im); } catch (e) {} });
      return true;
    });


    ipcMain.removeHandler('mye-make-shortcut');
    ipcMain.handle('mye-make-shortcut', (ev, id) => {
      id = /^[0-5]$/.test(String(id)) ? String(id) : savedIcon();
      const fs = require('fs'); const out = { ok: false, created: [], updated: [], errors: [] };
      try {
        const src = id === '0' ? 'icon.ico' : 'app-' + id + '.ico';
        const cands = [path.join(process.resourcesPath || '', 'app.asar.unpacked', 'assets', src), path.join(ASSETS_DIR, src)];
        let ico = null; for (const f of cands) { try { if (fs.existsSync(f)) { ico = f; break; } } catch (e) {} }
        if (!ico) { out.errors.push('icon file missing'); return out; }
        const dir = path.join(app.getPath('userData'), 'icons'); fs.mkdirSync(dir, { recursive: true });
        const dst = path.join(dir, 'mye-' + id + '.ico'); fs.copyFileSync(ico, dst);
        const targets = [path.join(app.getPath('desktop'), 'MYE_N.lnk'), path.join(app.getPath('appData'), 'Microsoft', 'Windows', 'Start Menu', 'Programs', 'MYE_N.lnk')];
        for (const t of targets) {
          try {
            const had = fs.existsSync(t);
            const ok = shell.writeShortcutLink(t, had ? 'replace' : 'create', { target: process.execPath, cwd: path.dirname(process.execPath), icon: dst, iconIndex: 0, description: 'MYE_N', appUserModelId: 'com.myemed.desktop' });
            if (ok) (had ? out.updated : out.created).push(t); else out.errors.push('write failed ' + t);
          } catch (e) { out.errors.push(String(e && e.message || e)); }
        }
        out.ok = out.created.length + out.updated.length > 0;
      } catch (e) { out.errors.push(String(e && e.message || e)); }
      return out;
    });

    win.webContents.setWindowOpenHandler(({ url }) => {
      try {
        const u = new URL(url);
        if (u.hostname !== APP_HOST && (u.protocol === 'https:' || u.protocol === 'http:')) {
          __safeOpen(url);
          return { action: 'deny' };
        }
      } catch (e) {}
      return { action: 'allow' };
    });
    win.webContents.on('will-navigate', (e, url) => {
      try {
        if (url.startsWith('mye-restart:')) { e.preventDefault(); app.emit('mm-restart'); return; }
        if (url.startsWith('mye-open:')) { e.preventDefault(); try { __safeOpenMye(decodeURIComponent(url.slice(9))); } catch (er) {} return; }
        const u = new URL(url);
        if (u.hostname !== APP_HOST) { e.preventDefault(); __safeOpen(url); }
      } catch (e2) {}
    });

    try { win.webContents.setUserAgent(win.webContents.getUserAgent() + ' mye-med/' + app.getVersion()); } catch (e) {}
    // menu: open a file from this PC, zoom, check for updates
    try {
      Menu.setApplicationMenu(Menu.buildFromTemplate([
        { label: 'MYE_N', submenu: [
          { label: '\u0641\u062a\u062d \u0645\u0644\u0641 \u0645\u0646 \u0627\u0644\u062c\u0647\u0627\u0632\u2026', accelerator: 'CmdOrCtrl+O', click: async () => {
              try {
                const r = await dialog.showOpenDialog(win, { properties: ['openFile'], filters: [
                  { name: 'Documents', extensions: ['pdf', 'png', 'jpg', 'jpeg', 'doc', 'docx', 'xlsx', 'pptx', 'txt'] },
                  { name: 'All files', extensions: ['*'] } ] });
                if (!r.canceled && r.filePaths && r.filePaths[0]) { const err = await shell.openPath(r.filePaths[0]); if (err) dialog.showErrorBox('MYE_N', String(err)); }
              } catch (e) {}
            } },
          { type: 'separator' },
          { label: '\u0627\u0644\u062a\u062d\u0642\u0642 \u0645\u0646 \u0627\u0644\u062a\u062d\u062f\u064a\u062b', click: () => { try { selfUpdate(win); } catch (e) {} } },
          { label: '\u062d\u0648\u0644 MYE_N', click: () => { try { dialog.showMessageBox(win, { type: 'info', title: 'MYE_N', message: 'MYE_N ' + app.getVersion(), detail: 'Desktop build ' + app.getVersion() + '\nSite: https://' + APP_HOST }); } catch (e) {} } },
          { type: 'separator' },
          { role: 'quit', label: '\u062e\u0631\u0648\u062c' }
        ] },
        { label: '\u0639\u0631\u0636', submenu: [
          { role: 'reload', label: '\u0625\u0639\u0627\u062f\u0629 \u0627\u0644\u062a\u062d\u0645\u064a\u0644' },
          { type: 'separator' },
          { role: 'zoomIn', label: '\u062a\u0643\u0628\u064a\u0631' },
          { role: 'zoomOut', label: '\u062a\u0635\u063a\u064a\u0631' },
          { role: 'resetZoom', label: '\u062d\u062c\u0645 \u0637\u0628\u064a\u0639\u064a' },
          { type: 'separator' },
          { role: 'togglefullscreen', label: '\u0645\u0644\u0621 \u0627\u0644\u0634\u0627\u0634\u0629' }
        ] }
      ]));
    } catch (e) {}
    // Ctrl +/-/0 zoom, remembered across launches
    try {
      const zFile = path.join(app.getPath('userData'), 'zoom.json');
      const readZ = () => { try { return Number(JSON.parse(require('fs').readFileSync(zFile, 'utf8')).z) || 0; } catch (e) { return 0; } };
      const writeZ = (z) => { try { require('fs').writeFileSync(zFile, JSON.stringify({ z: z })); } catch (e) {} };
      win.webContents.setZoomLevel(readZ());
      win.webContents.on('before-input-event', (e, input) => {
        if (!input.control || input.type !== 'keyDown') return;
        const k = input.key;
        if (k !== '+' && k !== '=' && k !== '-' && k !== '0') return;
        let z = win.webContents.getZoomLevel();
        z = (k === '0') ? 0 : (k === '-' ? Math.max(z - 0.5, -3) : Math.min(z + 0.5, 4));
        win.webContents.setZoomLevel(z); writeZ(z); e.preventDefault();
      });
    } catch (e) {}
    win.loadURL('https://' + APP_HOST + '/');
    setupUpdater(win);
    win.webContents.on('did-finish-load', () => { injectVersionBadge(win); });
    setTimeout(() => selfUpdate(win), 6000);
    setInterval(() => selfUpdate(win), 60 * 60 * 1000);
  });

  app.on('window-all-closed', () => { app.quit(); });
}
