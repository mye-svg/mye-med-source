'use strict';
// THIN BUILD (option B): no bundled site copy. Always loads the live site;
// a friendly offline retry page is shown when there is no connection.
const { app, BrowserWindow, session, shell, net, dialog, ipcMain, nativeImage, Menu } = require('electron');
const path = require('path');
const { pathToFileURL } = require('url');

const ASSETS_DIR = path.join(__dirname, 'assets');
const APP_HOST = 'mye-med.pages.dev';

// W13: the only way an external URL is ever handed to the OS. http(s) only; anything
// else (file:, javascript:, ms-msdt:, custom schemes) is dropped silently, never logged.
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

function offlineResponse() {
  return net.fetch(pathToFileURL(path.join(ASSETS_DIR, 'offline.html')).toString());
}

async function appFetch(req) {
  try {
    const ac = new AbortController();
    const t = setTimeout(() => ac.abort(), 8000);
    const res = await net.fetch(req, { bypassCustomProtocolHandlers: true, signal: ac.signal });
    clearTimeout(t);
    if (res.ok) return res;
    return offlineResponse();
  } catch (e) {
    return offlineResponse();
  }
}


// ---- Auto-update of this shell (installer from GitHub Releases, tag win-latest) ----
// The site itself always loads live. This only updates the desktop shell. Any failure is ignored.
function setupUpdater(win) {
  // MSIX / Microsoft Store build: the shell is updated through the Store, never by
  // downloading an NSIS installer. Return before touching electron-updater.
  return;
  if (!app.isPackaged) return;
  let autoUpdater;
  try { ({ autoUpdater } = require('electron-updater')); } catch (e) { return; }
  try {
    try { autoUpdater.setFeedURL({ provider: 'generic', url: 'https://github.com/mye-svg/mye-med/releases/download/win-latest' }); } catch (e) {}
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


// ---- live site version check (works even when electron-updater cannot) ----
function verNum(v){ return String(v||'').replace(/[^0-9.]/g,'').split('.').map(function(x){return parseInt(x,10)||0}) }
function verGt(a,b){ const A=verNum(a),B=verNum(b); for(let i=0;i<Math.max(A.length,B.length);i++){ const x=A[i]||0,y=B[i]||0; if(x!==y) return x>y } return false }
async function siteVersionCheck(win){
  try{
    const r = await net.fetch('https://' + APP_HOST + '/version.json?t=' + Date.now(), { cache: 'no-store' });
    if(!r.ok) return;
    const j = await r.json();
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
      autoHideMenuBar: true,
      backgroundColor: '#0b1120',
      webPreferences: { contextIsolation: true, nodeIntegration: false, sandbox: true, spellcheck: false, preload: path.join(__dirname, 'preload.js') }
    });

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
        if (u.hostname !== APP_HOST) { __safeOpen(url); return { action: 'deny' }; }
      } catch (e) {}
      return { action: 'allow' };
    });
    win.webContents.on('will-navigate', (e, url) => {
      try {
        if (url.startsWith('mye-restart:')) { e.preventDefault(); app.emit('mm-restart'); return; }
        if (url.startsWith('mye-open:')) { e.preventDefault(); __safeOpenMye(decodeURIComponent(url.slice(9))); return; }
        const u = new URL(url);
        if (u.hostname !== APP_HOST) { e.preventDefault(); __safeOpen(url); }
      } catch (e2) {}
    });

    try { win.webContents.setUserAgent(win.webContents.getUserAgent() + ' mye-med/' + app.getVersion()); } catch (e) {}
    win.loadURL('https://' + APP_HOST + '/');
    setupUpdater(win);
    win.webContents.on('did-finish-load', () => { injectVersionBadge(win); });
    setTimeout(() => siteVersionCheck(win), 6000);
    setInterval(() => siteVersionCheck(win), 6 * 60 * 60 * 1000);
  });

  app.on('window-all-closed', () => { app.quit(); });
}
