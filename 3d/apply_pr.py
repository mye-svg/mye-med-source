import sys,json
T=sys.argv[1]
s=open(f'{T}/index.html',encoding='utf-8').read()
def rep(a,b):
    global s
    assert s.count(a)==1,(a[:60],s.count(a))
    s=s.replace(a,b)
eps={"updated":"2026-11-27","groups":json.loads('[{"id": "adam", "ar": "آدم", "en": "Adam"}, {"id": "idris", "ar": "إدريس", "en": "Idris"}, {"id": "nuh", "ar": "نوح", "en": "Nuh"}, {"id": "hud", "ar": "هود", "en": "Hud"}, {"id": "salih", "ar": "صالح", "en": "Salih"}, {"id": "ibrahim", "ar": "إبراهيم", "en": "Ibrahim"}, {"id": "lut", "ar": "لوط", "en": "Lut"}, {"id": "ismail", "ar": "إسماعيل", "en": "Ismail"}, {"id": "ishaq", "ar": "إسحاق", "en": "Ishaq"}, {"id": "yaqub", "ar": "يعقوب", "en": "Yaqub"}, {"id": "yusuf", "ar": "يوسف", "en": "Yusuf"}, {"id": "ayyub", "ar": "أيوب", "en": "Ayyub"}, {"id": "shuaib", "ar": "شعيب", "en": "Shuaib"}, {"id": "musa", "ar": "موسى وهارون", "en": "Musa and Harun"}, {"id": "dawud", "ar": "داود", "en": "Dawud"}, {"id": "sulayman", "ar": "سليمان", "en": "Sulayman"}, {"id": "yunus", "ar": "يونس", "en": "Yunus"}, {"id": "zakariya", "ar": "زكريا ويحيى", "en": "Zakariya and Yahya"}, {"id": "isa", "ar": "عيسى", "en": "Isa"}, {"id": "muhammad", "ar": "السيرة النبوية (محمد ﷺ)", "en": "Seerah (Muhammad ﷺ)"}]'),"episodes":[{"g":"muhammad","n":1,"ar":"السيرة النبوية 1: من المولد إلى غار حراء","en":"Seerah 1: From the birth to the cave of Hira","dur":"8:19","size_mb":35.7,"url":"https://github.com/mye-svg/mye-med/releases/download/prophets-v1/seerah-ep01-mawlid.mp4","src_ar":"القرآن الكريم، تفسير ابن كثير، تاريخ الطبري، الأحاديث الصحيحة","src_en":"Quran, Ibn Kathir, Tabari, authentic (sahih) hadith"}],"planned":35}
json.dump(eps,open(f'{T}/data/prophets.json','w'),ensure_ascii=False)
# menu item (Quran & Sunnah group)
rep('["scroll",ar?"مكتبة التفسير":"Tafsir library",\'{"p":"tafsirlib"}\']]]','["scroll",ar?"مكتبة التفسير":"Tafsir library",\'{"p":"tafsirlib"}\'],["phones",ar?"قصص الأنبياء":"Prophet stories",\'{"p":"prophets"}\']]]')
rep(' if(v.p==="anat3d")h=anat3dHTML();',' if(v.p==="anat3d")h=anat3dHTML();\n if(v.p==="prophets")h=await prophetsHTML(v);')
CODE=r'''
/* ===== Prophet stories (p:"prophets"): in-app video player, episodes from data/prophets.json ===== */
window.PROPHETS={data:null,cur:0};
async function prophetsHTML(v){
 const ar=true;
 if(!PROPHETS.data){try{PROPHETS.data=await (await fetch("data/prophets.json?v="+Date.now(),{cache:"no-store"})).json()}catch(e){PROPHETS.data={episodes:[],planned:35}}}
 const D=PROPHETS.data,E=D.episodes||[];
 const n0=Math.max(0,Math.min(E.length-1,v.e!=null?+v.e:(+localStorage.mmProphLast||0)));PROPHETS.cur=n0;
 const e0=E[n0];
 let pos={};try{pos=JSON.parse(localStorage.mmProphPos||"{}")}catch(e){}
 const rowsA=E.map((e,i)=>{const p=pos[i]||0,tot=(e.dur||"0:0").split(":").reduce((a,x)=>a*60+(+x),0)||1,pc=Math.min(100,Math.round(p*100/tot)),on=i===n0;
  return `<button class="card" style="display:flex;align-items:center;gap:12px;text-align:start;width:100%;margin:8px 0;padding:10px;border-radius:14px;${on?"border:2px solid #d4a64a;background:rgba(212,166,74,.10)":""}" onclick="PROPHETS.play(${i})"><span style="width:42px;height:42px;border-radius:50%;background:#d4a64a;color:#1b1405;display:flex;align-items:center;justify-content:center;font-weight:800;flex:none">${on?"▶":e.n}</span><span style="flex:1;min-width:0"><b style="display:block;line-height:1.45">${esc(ar?e.ar:e.en)}</b><small style="color:var(--muted)">${esc(e.dur)} · ${e.size_mb} MB${pc>3?` · ${ar?"تمت مشاهدة":"watched"} ${pc}%`:""}</small>${pc>3?`<span style="display:block;height:3px;background:rgba(128,128,128,.25);border-radius:3px;margin-top:5px"><span style="display:block;height:3px;width:${pc}%;background:#d4a64a;border-radius:3px"></span></span>`:""}</span></button>`});
 const left=Math.max(0,(D.planned||35)-E.length);
 const GR=D.groups||[];const gcur=(E[n0]||{}).g;
 const grp=GR.map(g=>{const ids=E.map((e,i)=>e.g===g.id?i:-1).filter(i=>i>=0);
  if(!ids.length)return `<div style="display:flex;align-items:center;gap:12px;margin:6px 0;padding:10px 12px;border-radius:14px;border:1px dashed rgba(128,128,128,.45);opacity:.6"><span style="font-size:20px">🔒</span><b style="flex:1">${esc(ar?g.ar:g.en)}</b><small>${ar?"قريبا":"soon"}</small></div>`;
  return `<details ${g.id===gcur?"open":""} style="margin:8px 0;border-radius:14px;border:1px solid rgba(212,166,74,.5);padding:4px 10px"><summary style="cursor:pointer;padding:8px 0;font-weight:800;font-size:16px">🌙 ${esc(ar?g.ar:g.en)} <small style="font-weight:400;color:var(--muted)">· ${ids.length} ${ar?"حلقة":"ep."}</small></summary>${ids.map(i=>rowsA[i]).join("")}</details>`}).join("");
 const soon="";
 return `<div dir="rtl" style="text-align:right"><div class="row"><button class="btn sec" id="back">← ${t("back")}</button></div>`+crumbs([[t("home"),{p:"home"}],[ar?"قصص الأنبياء":"Prophet stories"]])+
 `<div style="margin:10px 0;padding:18px 16px;border-radius:18px;background:linear-gradient(135deg,#0f3d2e,#1b6b4f 60%,#d4a64a);color:#fff;text-align:center"><div style="font-size:38px;line-height:1">🌙</div><h2 style="margin:8px 0 4px;color:#fff !important;background:none">${ar?"قصص الأنبياء":"Prophet stories"}</h2><div style="font-size:13px;opacity:.92">${ar?"سلسلة فيديو قصيرة بالتلاوة والمصادر على الشاشة":"A short video series with recitation and sources on screen"}</div><div style="margin-top:8px;font-size:12px;opacity:.85">${E.length} / ${D.planned||35} ${ar?"حلقة":"episodes"}</div></div>
 ${e0?`<div id="pr-box" style="max-width:420px;margin:12px auto"><video id="pr-vid" controls playsinline preload="metadata" src="${PROPHETS.src(e0)}#t=0.1" data-direct="${e0.url}" style="width:100%;max-height:70vh;aspect-ratio:9/16;background:#000;border-radius:16px;box-shadow:0 6px 24px rgba(0,0,0,.35)"></video><div style="margin-top:8px;font-size:16px"><b>${e0.n}. ${esc(ar?e0.ar:e0.en)}</b></div><div style="display:flex;gap:6px;margin:8px 0;flex-wrap:wrap"><button class="btn sec" onclick="PROPHETS.speed(-1)">⏪ 10s</button><button class="btn sec" onclick="PROPHETS.speed(1)">10s ⏩</button><button class="btn sec" id="pr-sp" onclick="PROPHETS.rate()">1×</button></div><div id="pr-err" style="display:none;color:#ff6b6b;font-size:13px;margin-top:4px"></div><div style="font-size:12.5px;padding:8px 10px;border-radius:10px;background:rgba(128,128,128,.12)">📚 ${ar?"المصادر: ":"Sources: "}${esc(ar?e0.src_ar:e0.src_en)}</div></div>`:`<p class="note">${ar?"لا توجد حلقات بعد.":"No episodes yet."}</p>`}
 <h3 style="margin-top:16px">${ar?"الأنبياء (بالترتيب الزمني)":"Prophets (chronological)"}</h3>${grp}
 <p class="note" style="font-size:12px;line-height:1.7;margin-top:12px">${ar?"التلاوة: الشيخ مشاري العفاسي، من موقع everyayah.com (مجانية للاستخدام غير التجاري). المحتوى للتعلم والتثقيف، راجع المصادر الأصلية. يحتاج اتصالا بالإنترنت للمشاهدة.":"Recitation: Sheikh Mishary Alafasy via everyayah.com (free for non-commercial use). Educational content; refer to the original sources. Needs an internet connection to watch."}</p></div>`;
}
PROPHETS.src=function(e){const m=/prophets-v1\/([A-Za-z0-9._-]+\.mp4)$/.exec(e.url||"");return m?"pv?f="+m[1]:e.url};
PROPHETS.speed=function(d){const v=document.getElementById("pr-vid");if(v)v.currentTime=Math.max(0,v.currentTime+d*10)};
PROPHETS.rate=function(){const v=document.getElementById("pr-vid");if(!v)return;const R=[1,1.25,1.5,0.75];const i=(R.indexOf(v.playbackRate)+1)%R.length;v.playbackRate=R[i];document.getElementById("pr-sp").textContent=R[i]+"×"};
document.addEventListener("ended",ev=>{const vd=ev.target;if(!vd||vd.id!=="pr-vid")return;const E=(PROPHETS.data||{}).episodes||[];if(PROPHETS.cur+1<E.length)PROPHETS.play(PROPHETS.cur+1)},true);
PROPHETS.play=function(i){try{localStorage.mmProphLast=i}catch(e){}go({p:"prophets",e:i})};
document.addEventListener("loadedmetadata",ev=>{const vd=ev.target;if(!vd||vd.id!=="pr-vid")return;try{const k=JSON.parse(localStorage.mmProphPos||"{}")[PROPHETS.cur];if(k&&k>2&&k<vd.duration-3)vd.currentTime=k}catch(e){}},true);
document.addEventListener("timeupdate",ev=>{const vd=ev.target;if(!vd||vd.id!=="pr-vid")return;try{const o=JSON.parse(localStorage.mmProphPos||"{}");o[PROPHETS.cur]=Math.floor(vd.currentTime);localStorage.mmProphPos=JSON.stringify(o)}catch(e){}},true);
document.addEventListener("error",ev=>{const vd=ev.target;if(!vd||vd.id!=="pr-vid")return;if(!vd.dataset.fb&&vd.dataset.direct){vd.dataset.fb=1;vd.src=vd.dataset.direct;return}const m=document.getElementById("pr-err");if(m){m.style.display="";m.textContent=(lang==="ar"?"تعذر تشغيل الفيديو. تحقق من الاتصال بالإنترنت ثم أعد المحاولة.":"The video could not play. Check your connection and try again.")}},true);
'''
rep('function anat3dHTML(){',CODE+'function anat3dHTML(){')
open(f'{T}/index.html','w',encoding='utf-8').write(s)
print('ok')
