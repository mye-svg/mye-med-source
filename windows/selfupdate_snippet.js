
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
    const r = await net.fetch('https://'+APP_HOST+'/version.json?t='+Date.now(),{cache:'no-store'});
    if(!r.ok) return;
    const j = await r.json();
    const remote = String(j.winver||j.version||'');
    if(!remote || !verGt(remote, app.getVersion())) return;
    const url = String(j.exe||''); if(!url) return;
    const expSize = Number(j.winsize||0), expMd5 = String(j.winmd5||'').toLowerCase();
    const oldExe = process.env.PORTABLE_EXECUTABLE_FILE || process.execPath;
    if(!oldExe || !/\.exe$/i.test(oldExe)) return;
    _updRunning = true;
    const tmp = path.join(os.tmpdir(), 'mye-med-update-' + remote + '.exe');
    updToast(win, '\u062c\u0627\u0631\u064a \u062a\u0646\u0632\u064a\u0644 \u0627\u0644\u062a\u062d\u062f\u064a\u062b ' + remote + ' ...', 0);
    const res = await net.fetch(url, { cache: 'no-store' });
    if(!res.ok || !res.body){ _updRunning=false; return; }
    const total = Number(res.headers.get('content-length') || expSize || 0);
    const hash = crypto.createHash('md5');
    const out = fs.createWriteStream(tmp);
    const reader = res.body.getReader();
    let got = 0, last = -1;
    while(true){
      const step = await reader.read();
      if(step.done) break;
      const buf = Buffer.from(step.value);
      hash.update(buf); out.write(buf); got += buf.length;
      if(total){ const p = Math.floor(got*100/total); if(p!==last){ last=p; if(p%10===0) updToast(win, '\u062c\u0627\u0631\u064a \u062a\u0646\u0632\u064a\u0644 \u0627\u0644\u062a\u062d\u062f\u064a\u062b ' + remote + ' ...', p); } }
    }
    await new Promise(function(ok){ out.end(ok) });
    const md5 = hash.digest('hex');
    if(expSize && got !== expSize){ _updRunning=false; updToast(win, '\u0641\u0634\u0644 \u0627\u0644\u062a\u062d\u0645\u064a\u0644 (\u0627\u0644\u062d\u062c\u0645 \u063a\u064a\u0631 \u0645\u0637\u0627\u0628\u0642)', -1); return; }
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
