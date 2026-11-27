import os,tempfile
W=os.environ.get('MYE_WORK') or os.path.join(tempfile.gettempdir(),'mye')
import sys,re,gzip,base64,json,os
T=sys.argv[1]
def gz(b): return base64.b64encode(gzip.compress(b,9)).decode()
def rd(p): return open(p,'rb').read()
# ---- data chunks
x={'eye':gz(rd(f'{W}/zan/out_eye.glb')),'brainn':gz(rd(f'{W}/zan/out_brain.glb')),'female':gz(rd(f'{W}/zan/out_body.glb')),'QL':gz(rd(f'{W}/zan/qlinks.json'))}
open(f'{T}/data/a3dx-0.js','w').write('window.__D=window.__D||{};__D.A3DX=__D.A3DX||{};Object.assign(__D.A3DX,'+json.dumps(x)+');')
s=open(f'{T}/index.html',encoding='utf-8').read()
def rep(a,b,cnt=1):
    global s
    assert s.count(a)==cnt,(a[:70],s.count(a))
    s=s.replace(a,b)
# ---- chunk registry
rep('var QPDF,SPDF,SPART,A3DSYS,A3DGLB,A3DNAMES,MGZ;','var QPDF,SPDF,SPART,A3DSYS,A3DGLB,A3DNAMES,A3DX,MGZ;')
rep('"data/a3dsys-3.js"]','"data/a3dsys-3.js","data/a3dx-0.js"]')
rep('A3D:["A3DSYS","A3DGLB","A3DNAMES"]','A3D:["A3DSYS","A3DGLB","A3DNAMES","A3DX"]')
# ---- UI buttons
rep('<button id="a3d-quiz" class="btn sec">${ar?"🎯 اختبر نفسي":"🎯 Quiz yourself"}</button>','<button id="a3d-quiz" class="btn sec">${ar?"🎯 اختبر نفسي":"🎯 Quiz yourself"}</button><button id="a3d-locate" class="btn sec">${ar?"📍 أين هو؟":"📍 Locate it"}</button><button id="a3d-female" class="btn sec">${ar?"♀ جسم أنثى (مرجعي)":"♀ Female (reference)"}</button>')
rep('<button class="btn sec" data-sys="lenf">🕸 ${ar?"العقد اللمفية":"Lymph nodes"}</button>','<button class="btn sec" data-sys="lenf">🕸 ${ar?"العقد اللمفية":"Lymph nodes"}</button><button class="btn sec" data-sys="eye">👁 ${ar?"العين بالتفصيل":"Eye detail"}</button><button class="btn sec" data-sys="brainn">🧠 ${ar?"نوى المخ العميقة":"Deep brain nuclei"}</button>')
rep('<button id="a3d-hide" class="btn sec"','<button id="a3d-rq" class="btn sec" style="padding:6px 10px;font-size:13px;display:none">❓ <span id="a3d-rqn"></span></button><button id="a3d-hide" class="btn sec"')
# license note
rep('Study-only anatomy, not a clinical reference; male body only, and lymphatic vessels are not modeled (nodes only)."}</p>','Study-only anatomy, not a clinical reference; the main atlas is male only, and lymphatic vessels are not modeled (nodes only)."}</p><p class="note" dir="ltr">Human Reference Atlas 3D reference organs (HuBMAP / NIH NIAID; Browne K, Schlehlein H et al.; female v1.5 and the Allen Human Reference Atlas brain), CC BY 4.0, https://doi.org/10.48539/HBM352.BTSQ.586. Used for the female reference body, the eye detail layer and the deep brain nuclei layer. Changes: meshes selected, simplified, recompressed and renamed; the eye and brain nuclei were repositioned to fit the male atlas (approximate placement). The female model is an illustrative reference with a partial skeleton and no muscles. Non-commercial assets kept in the atlas (the user chose to keep them; the app is free and non-commercial, so it must stay non-commercial while they are included): the inner ear (cochlea, vestibule), Anatomy of the Inner Ear by University of Dundee School of Medicine, CC BY-NC-SA 4.0; the kidney (kidney, renal pelvis), Kidney by Lissie Cowley, CC BY-NC 4.0; both included via Z-Anatomy (CC BY-SA 4.0). NC-SA material stays under CC BY-NC-SA 4.0.</p>')
# ---- Draco for layers + new layer sources
rep('const loader=new THREE.GLTFLoader();\n   loader.parse(buf,"",gltf=>{','const loader=new THREE.GLTFLoader();if(window.__a3dDraco)loader.setDRACOLoader(window.__a3dDraco);\n   loader.parse(buf,"",gltf=>{')
rep('const buf=(await gzB64U8(A3DSYS[key])).buffer;','const buf=(await gzB64U8(A3DSYS[key]||A3DX[key])).buffer;')
rep('loader.setDRACOLoader(draco);\n  loader.parse(glb','loader.setDRACOLoader(draco);window.__a3dDraco=draco;\n  loader.parse(glb')
rep('lymph:','lymph:') if False else None
rep('lenf:{type:"lymph",ar:"العقد اللمفية",en:"Lymph nodes"}}','lenf:{type:"lymph",ar:"العقد اللمفية",en:"Lymph nodes"},eye:{type:"eye",ar:"العين",en:"Eye (detail)"},brainn:{type:"brainnuc",ar:"نوى المخ العميقة",en:"Deep brain nuclei"}}')
# layer meshes: normals + sysKey + mode visibility
rep('ch.userData.type=info.type;ch.userData.name=nm;','if(ch.geometry&&!ch.geometry.attributes.normal)ch.geometry.computeVertexNormals();ch.userData.sysKey=key;ch.userData.type=info.type;ch.userData.name=nm;')
rep('if(st){st.visible=!st.visible;st.meshes.forEach(o=>{o.visible=st.visible});','if(st){st.visible=!st.visible;st.meshes.forEach(o=>{o.visible=st.visible&&!femaleMode});')
rep('    scene.add(m);\n    if(meshes.length===0){fail();return}','    scene.add(m);if(femaleMode)meshes.forEach(o=>{o.visible=false});\n    if(meshes.length===0){fail();return}')
# visibility function
rep('function a3dRefreshVis(){clickableObjects.forEach(o=>{o.visible=isolatedUuid?o.uuid===isolatedUuid:!hiddenObjects.has(o)});updateHiddenList()}','function a3dRefreshVis(){clickableObjects.forEach(o=>{const ud=o.userData||{};const isF=ud.type==="female";const modeOK=femaleMode?isF:!isF;const sk=ud.sysKey&&sysLoaded[ud.sysKey];const layOK=!(sk&&!sk.visible);o.visible=modeOK&&layOK&&(isolatedUuid?o.uuid===isolatedUuid:!hiddenObjects.has(o))});updateHiddenList()}')
rep(' const sysLoaded={};',' const sysLoaded={};let femaleMode=false,locate=null,QLD=null,femaleGrp=null;')
# click: only visible objects, locate mode
rep('const hits=raycaster.intersectObjects(clickableObjects,false);','const hits=raycaster.intersectObjects(clickableObjects.filter(o=>o.visible),false);')
rep(' function handleObjectClick(object){\n  if(quiz)return;',' function handleObjectClick(object){\n  if(locate){locateAnswer(object);return}\n  if(quiz)return;')
# related questions button in info panel
rep('  $("#a3d-panel").classList.remove("hidden");\n }','  rqUpdate(object);\n  $("#a3d-panel").classList.remove("hidden");\n }')
# inject new feature code before the "v7.4" marker
FEAT=r'''
 // ===== v8.9: female reference body, locate mode, related questions =====
 const qkey=n=>String(n||"").replace(/\s*\(.*?\)/g,"").replace(/\*/g,"").replace(/\.(l|r)$/i,"").replace(/\.\d+$/,"").replace(/_/g," ").replace(/\s+/g," ").trim().toLowerCase();
 (async()=>{try{if(typeof A3DX!=="undefined"&&A3DX.QL)QLD=JSON.parse(new TextDecoder().decode(await gzB64U8(A3DX.QL)))}catch(e){QLD=null}})();
 function rqFor(o){if(!QLD)return[];const k=qkey((o.userData&&o.userData.name)||o.name);return QLD.L[k]||[]}
 function rqUpdate(o){const b=$("#a3d-rq");if(!b)return;const l=rqFor(o);if(!l.length){b.style.display="none";return}b.style.display="";$("#a3d-rqn").textContent=(lang==="ar"?"أسئلة مرتبطة (":"Related questions (")+l.length+")";b.onclick=()=>rqOpen(l,0,(o.userData&&o.userData.name)||o.name)}
 function rqOpen(l,i,title){
  const qb=$("#a3d-quizbox");if(!qb||!QLD)return;qb.style.display="block";const ar=lang==="ar";
  const q=QLD.Q[l[i]];const opts=ar?q[3]:q[2];
  qb.innerHTML=`<div class="card" style="cursor:default"><b>${ar?"أسئلة مرتبطة بـ":"Questions about"} <span dir="ltr">${esc(qkey(title))}</span></b> <span dir="ltr" style="float:left">${i+1} / ${l.length}</span><p style="margin:8px 0">${esc(ar?q[1]:q[0])}</p><div class="row" style="flex-wrap:wrap;gap:6px">`+opts.map((n2,j)=>`<button class="btn sec" data-rqi="${j}" style="font-size:13px;text-align:start">${esc(n2)}</button>`).join("")+`</div><div id="a3d-rqfb" style="margin-top:8px;font-size:13px;line-height:1.6"></div><div class="row" style="margin-top:8px;gap:6px"><button class="btn sec" id="a3d-rqprev" ${i?"":"disabled"}>‹</button><button class="btn sec" id="a3d-rqnext" ${i<l.length-1?"":"disabled"}>›</button><button class="btn sec" id="a3d-rqclose">${ar?"إغلاق":"Close"}</button></div><p class="note" style="font-size:11.5px;margin-top:6px">${ar?"مسودات مراجعة تعليمية، ليست بروتوكولات علاجية، ولم يتم التحقق منها سريريا. المصدر:":"Educational lecture-review drafts, not prescribing protocols; not clinically verified. From:"} <span dir="ltr">${esc(q[7])}</span></p></div>`;
  qb.querySelectorAll("[data-rqi]").forEach(b=>b.onclick=()=>{const ok=+b.dataset.rqi===q[4];qb.querySelectorAll("[data-rqi]").forEach(x=>{x.disabled=true;if(+x.dataset.rqi===q[4])x.style.outline="2px solid #2fd3a0"});b.style.outline=ok?"2px solid #2fd3a0":"2px solid #ff6b6b";$("#a3d-rqfb").innerHTML=(ok?`<b style="color:#2fd3a0">✓ ${ar?"صحيح":"Correct"}</b> `:`<b style="color:#ff6b6b">✗ ${ar?"خطأ":"Wrong"}</b> `)+esc(ar?q[6]:q[5])});
  const pv=$("#a3d-rqprev"),nx=$("#a3d-rqnext");if(pv)pv.onclick=()=>rqOpen(l,i-1,title);if(nx)nx.onclick=()=>rqOpen(l,i+1,title);$("#a3d-rqclose").onclick=()=>{qb.style.display="none"};
 }
 // female reference body
 async function toggleFemale(){
  const btn=$("#a3d-female");
  if(femaleMode){femaleMode=false;btn.classList.remove("active");visibleTypes.delete("female");if(femaleGrp)femaleGrp.visible=false;clickableObjects.forEach(o=>{o.visible=true});if(highlightedObject){unhighlightObject(highlightedObject);highlightedObject=null}closeInfoPanel();if(locate)locateEnd();a3dRefreshVis();return}
  if(!femaleGrp){
   btn.disabled=true;const oldT=btn.textContent;btn.textContent="⏳";
   try{
    const buf=(await gzB64U8(A3DX.female)).buffer;const loader=new THREE.GLTFLoader();if(window.__a3dDraco)loader.setDRACOLoader(window.__a3dDraco);
    const gltf=await new Promise((res,rej)=>loader.parse(buf,"",res,rej));
    const m=gltf.scene;const jn=(gltf.parser&&gltf.parser.json&&gltf.parser.json.nodes)||[];
    const bb=new THREE.Box3().setFromObject(m);m.position.sub(bb.getCenter(new THREE.Vector3()));
    scene.add(m);femaleGrp=m;
    m.traverse(ch=>{if(!ch.isMesh)return;let nm=ch.name||"";try{const as=gltf.parser.associations&&gltf.parser.associations.get(ch);if(as&&as.nodes!==undefined&&jn[as.nodes]&&jn[as.nodes].name)nm=jn[as.nodes].name}catch(e){}
     if(ch.geometry&&!ch.geometry.attributes.normal)ch.geometry.computeVertexNormals();
     ch.userData.type="female";ch.userData.name=nm;ch.userData.nameDetail=lang==="ar"?"النموذج الأنثوي المرجعي (HRA)":"Female reference model (HRA)";
     ch.userData.wikiLink="https://en.wikipedia.org/wiki/Special:Search?search="+encodeURIComponent(qkey(nm));
     if(/^skin$/i.test(nm)){ch.material=ch.material.clone();ch.material.transparent=true;ch.material.opacity=0.16;ch.material.depthWrite=false;ch.userData.skin=true;return}
     clickableObjects.push(ch);originalPositions.set(ch.uuid,ch.position.clone());nmApply(ch)});
    btn.disabled=false;btn.textContent=oldT;
   }catch(e){btn.disabled=false;btn.textContent=oldT;$(".a3d-msg").style.display="";$(".a3d-msg").textContent=(lang==="ar"?"تعذر تحميل النموذج الأنثوي.":"Could not load the female model.");try{console.warn("a3d female",e&&e.message)}catch(_){}return}
  }
  femaleMode=true;femaleGrp.visible=true;btn.classList.add("active");visibleTypes.add("female");if(quiz)endQuiz();a3dRefreshVis();
  try{const bb=new THREE.Box3().setFromObject(femaleGrp);const c=bb.getCenter(new THREE.Vector3()),sz=bb.getSize(new THREE.Vector3());controls.target.copy(c);const d=Math.max(sz.x,sz.y,sz.z)*1.3;camera.position.set(c.x,c.y+sz.y*0.1,c.z+d);controls.update()}catch(e){}
 }
 {const fb=$("#a3d-female");if(fb)fb.onclick=toggleFemale}
 // locate mode
 function locateEnd(){locate=null;const b=$("#a3d-locate");if(b){b.classList.remove("active");b.textContent=lang==="ar"?"📍 أين هو؟":"📍 Locate it"}const qb=$("#a3d-quizbox");if(qb)qb.style.display="none";if(highlightedObject){unhighlightObject(highlightedObject);highlightedObject=null}}
 function locateStart(){
  if(quiz)endQuiz();
  const pool=clickableObjects.filter(o=>o.visible&&((o.userData&&o.userData.name)||o.name)&&!movedObjects.has(o.uuid));
  if(pool.length<4)return;
  locate={score:0,total:0,pool:pool,cur:null,wait:false,seen:new Set()};
  const b=$("#a3d-locate");b.classList.add("active");b.textContent=lang==="ar"?"📍 إنهاء":"📍 End locate";
  closeInfoPanel();locateNext();
 }
 function locateNext(){
  if(!locate)return;
  const pool=locate.pool.filter(o=>o.visible&&!locate.seen.has(o.uuid));
  if(!pool.length){locate.seen.clear();return locateNext()}
  const o=pool[Math.floor(Math.random()*pool.length)];locate.seen.add(o.uuid);locate.cur=o;locate.wait=false;
  if(highlightedObject){unhighlightObject(highlightedObject);highlightedObject=null}
  locateBox("");
 }
 function locateBox(fb){
  const qb=$("#a3d-quizbox");if(!qb||!locate)return;qb.style.display="block";const ar=lang==="ar";const nm=qkey((locate.cur.userData&&locate.cur.userData.name)||locate.cur.name);
  const nmShow=((locate.cur.userData&&locate.cur.userData.name)||locate.cur.name).replace(/\.(l|r)$/i,m=>m.toLowerCase()===".l"?(ar?" (يسار)":" (left)"):(ar?" (يمين)":" (right)")).replace(/_/g," ");
  qb.innerHTML=`<div class="card" style="cursor:default"><b>${ar?"المس موضع:":"Tap where this is:"}</b> <span dir="ltr" style="font-size:16px;font-weight:700">${esc(nmShow)}</span> <span dir="ltr" style="float:left">${locate.score} / ${locate.total}</span><div class="row" style="margin-top:8px;gap:6px"><button class="btn sec" id="a3d-lhint" style="font-size:12px">${ar?"أرني":"Show me"}</button><button class="btn sec" id="a3d-lskip" style="font-size:12px">${ar?"تخطي":"Skip"}</button></div><div id="a3d-lfb" style="margin-top:6px">${fb}</div></div>`;
  const h=$("#a3d-lhint");if(h)h.onclick=()=>{if(locate.wait)return;locate.total++;locateReveal(false,null)};const s=$("#a3d-lskip");if(s)s.onclick=()=>{if(!locate.wait)locateNext()};
 }
 function locateReveal(ok,tapped){
  locate.wait=true;const ar=lang==="ar";const cur=locate.cur;
  if(highlightedObject){unhighlightObject(highlightedObject);highlightedObject=null}
  if(!cur.userData.originalMaterial)cur.userData.originalMaterial=cur.material;
  cur.material=cur.material.clone();cur.material.emissive=new THREE.Color(ok?0x16a34a:0xff0000);cur.material.emissiveIntensity=ok?0.6:0.5;highlightedObject=cur;
  try{const c=new THREE.Box3().setFromObject(cur).getCenter(new THREE.Vector3());controls.target.copy(c)}catch(e){}
  const tn=tapped?((tapped.userData&&tapped.userData.name)||tapped.name):"";
  locateBox(ok?`<b style="color:#2fd3a0">✓ ${ar?"صحيح!":"Correct!"}</b>`:`<b style="color:#ff6b6b">✗ ${tn?(ar?"لقد لمست: ":"You tapped: ")+`<span dir="ltr">${esc(tn)}</span> · `:""}${ar?"الصحيح هو المحدد":"the highlighted one is correct"}</b>`);
  setTimeout(()=>{if(locate&&locate.cur===cur)locateNext()},ok?1100:2200);
 }
 function locateAnswer(object){
  if(!locate||locate.wait)return;
  const a=qkey((object.userData&&object.userData.name)||object.name),b=qkey((locate.cur.userData&&locate.cur.userData.name)||locate.cur.name);
  locate.total++;const ok=object===locate.cur||(a===b&&((object.userData&&object.userData.name)||"").replace(/.*\.(l|r)$/i,"$1")===((locate.cur.userData&&locate.cur.userData.name)||"").replace(/.*\.(l|r)$/i,"$1"));
  if(ok)locate.score++;locateReveal(ok,object);
 }
 {const lb=$("#a3d-locate");if(lb)lb.onclick=()=>{locate?locateEnd():locateStart()}}
'''
rep(' // ===== v7.4: opacity + cross-section + quiz =====',FEAT+' // ===== v7.4: opacity + cross-section + quiz =====')
open(f'{T}/index.html','w',encoding='utf-8').write(s)
print('ok')
