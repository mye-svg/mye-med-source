// Panel: versions override + GitHub delete (locked). Tokens only in env, never sent to the browser.
const REPO='mye-svg/mye-med',MEDIA='mye-svg/mye-med-media';
const LOCK=['content-v1','prophets-v1','masters-2026-11-26'];
const J=(o,s=200)=>new Response(JSON.stringify(o),{status:s,headers:{'content-type':'application/json','cache-control':'no-store'}});
const H=(t)=>({authorization:'Bearer '+t,'user-agent':'mye-ctl','accept':'application/vnd.github+json'});
const gh=(t,url,init={})=>fetch(url.startsWith('http')?url:'https://api.github.com'+url,{...init,headers:{...H(t),...(init.headers||{})}});
const locked=(tag)=>LOCK.includes(String(tag||'').toLowerCase());
const utf=(s)=>btoa(unescape(encodeURIComponent(s)));
const unutf=(b)=>decodeURIComponent(escape(atob(b.replace(/\n/g,''))));
const DL='https://github.com/mye-svg/mye-med/releases/download/';
async function allReleases(t){let out=[];for(let pg=1;pg<=5;pg++){const r=await gh(t,'/repos/'+REPO+'/releases?per_page=100&page='+pg);if(!r.ok)throw new Error('GitHub releases '+r.status);const j=await r.json();out=out.concat(j);if(j.length<100)break}return out}
async function getCfg(t){const r=await gh(t,'/repos/'+MEDIA+'/contents/config/version.json');if(r.status===404)return{v:null,sha:null};if(!r.ok)throw new Error('GitHub '+r.status);const j=await r.json();return{v:JSON.parse(unutf(j.content)),sha:j.sha}}
async function putFile(t,path,obj,sha,msg){const b={message:msg,content:utf(JSON.stringify(obj,null,1))};if(sha)b.sha=sha;const r=await gh(t,'/repos/'+MEDIA+'/contents/'+path,{method:'PUT',body:JSON.stringify(b)});if(!r.ok)throw new Error('write '+path+' '+r.status)}
async function urlOk(u){try{let r=await fetch(u,{method:'HEAD',redirect:'follow'});if(r.status===405||r.status===403)r=await fetch(u,{method:'GET',redirect:'follow',headers:{range:'bytes=0-0'}});return r.status===200||r.status===206}catch(e){return false}}
export async function ghadmin(c,p,authOk){
  if(!authOk)return J({ok:false},401);
  const env=c.env,m=c.request.method;
  const TM=env.GH_MEDIA_TOKEN,TR=env.GH_REL_TOKEN;
  try{
    // ---- versions
    if(p==='ver/get'){
      if(!TM)return J({ok:false,error:'GH_MEDIA_TOKEN missing'},503);
      let eff=null;try{eff=await (await fetch('https://mye-med.pages.dev/version.json?x='+Date.now(),{cache:'no-store'})).json()}catch(e){}
      const {v}=await getCfg(TM);
      let prev=null;try{const r=await gh(TM,'/repos/'+MEDIA+'/contents/config/version.prev.json');if(r.ok)prev=JSON.parse(unutf((await r.json()).content))}catch(e){}
      return J({ok:true,effective:eff,override:v,prev:prev});
    }
    if(p==='ver/set'&&m==='POST'){
      if(!TM)return J({ok:false,error:'GH_MEDIA_TOKEN missing'},503);
      const b=await c.request.json();const nv={};
      const rx=/^\d{1,3}\.\d{1,3}\.\d{1,3}$/;
      if(!rx.test(b.version||''))return J({ok:false,error:'رقم النسخة لازم يكون زي 9.0.16'},400);
      if(b.winver&&!rx.test(b.winver))return J({ok:false,error:'رقم نسخة ويندوز غلط'},400);
      for(const k of ['apk','exe']){if(!b[k]||!String(b[k]).startsWith(DL))return J({ok:false,error:'لينك '+k+' لازم يبدأ بـ '+DL},400)}
      const checks=await Promise.all([urlOk(b.apk),urlOk(b.exe)]);
      if(!checks[0])return J({ok:false,error:'لينك الأندرويد مش بيفتح (مش 200). متحفظش نسخة لينكها مكسور.'},400);
      if(!checks[1])return J({ok:false,error:'لينك ويندوز مش بيفتح (مش 200).'},400);
      nv.version=b.version;nv.apk=b.apk;nv.exe=b.exe;nv.winver=b.winver||b.version;nv.ts=new Date().toISOString();
      const {v,sha}=await getCfg(TM);
      if(v){let ps=null;try{const r=await gh(TM,'/repos/'+MEDIA+'/contents/config/version.prev.json');if(r.ok)ps=(await r.json()).sha}catch(e){}await putFile(TM,'config/version.prev.json',v,ps,'prev version')}
      await putFile(TM,'config/version.json',nv,sha,'set version '+nv.version);
      return J({ok:true,saved:nv});
    }
    if(p==='ver/restore'&&m==='POST'){
      const {v,sha}=await getCfg(TM);
      const r=await gh(TM,'/repos/'+MEDIA+'/contents/config/version.prev.json');if(!r.ok)return J({ok:false,error:'مفيش نسخة سابقة محفوظة'},404);
      const prev=JSON.parse(unutf((await r.json()).content));
      await putFile(TM,'config/version.json',prev,sha,'restore previous version');
      return J({ok:true,restored:prev});
    }
    if(p==='ver/reset'&&m==='POST'){
      const {v,sha}=await getCfg(TM);if(!sha)return J({ok:true,already:true});
      const r=await gh(TM,'/repos/'+MEDIA+'/contents/config/version.json',{method:'DELETE',body:JSON.stringify({message:'reset to site default',sha})});
      if(!r.ok)return J({ok:false,error:'GitHub '+r.status},502);
      return J({ok:true});
    }
    if(p==='content/overview'){
      const r=await fetch('https://mye-med.pages.dev/content-index.json?x='+Date.now(),{headers:{'user-agent':'mye-ctl'},cache:'no-store'});if(!r.ok)return J({ok:false,error:'index '+r.status},502);
      const idx=await r.json();const out=[];
      for(const [id,sv] of Object.entries(idx.subjects||{})){const chs=[];for(const [cn,cv] of Object.entries(sv.chapters||{})){const ps=Object.entries(cv.parts||{}).map(([pn,pv])=>({n:pn,lessons:(pv.lessons||[]).length,q:pv.bank&&pv.bank.items||0,ex:pv.bank&&pv.bank.exams||0}));chs.push({c:cn,t:cv.title||null,parts:ps})}out.push({id:id,pg:/^pg/.test(id)||id==='postgrad',chapters:chs})}
      return J({ok:true,subjects:out});
    }
    if(p==='panel/runs'||p==='panel/update'){
      const TA=env.GH_ACT_TOKEN;if(!TA)return J({ok:false,error:'GH_ACT_TOKEN missing'},503);
      const base='/repos/'+MEDIA+'/actions/workflows/panel-deploy.yml/';
      if(p==='panel/update'){
        if(m!=='POST')return J({ok:false},405);
        const r=await gh(TA,base+'dispatches',{method:'POST',body:JSON.stringify({ref:'main',inputs:{note:'from panel'}})});
        if(r.status!==204)return J({ok:false,error:'GitHub '+r.status},502);
        return J({ok:true});
      }
      const r=await gh(TA,base+'runs?per_page=5');if(!r.ok)return J({ok:false,error:'GitHub '+r.status},502);const j=await r.json();
      let src=null;try{const f=await gh(TA,'/repos/'+MEDIA+'/commits?path=panel-src&per_page=1');if(f.ok){const c=(await f.json())[0];if(c)src={sha:c.sha.slice(0,7),date:c.commit.committer.date,msg:c.commit.message}}}catch(e){}
      return J({ok:true,src:src,runs:(j.workflow_runs||[]).map(x=>({id:x.id,status:x.status,conclusion:x.conclusion,created:x.created_at,url:x.html_url}))});
    }
    if(p==='build/run'||p==='build/runs'){
      const TA=env.GH_ACT_TOKEN;if(!TA)return J({ok:false,error:'GH_ACT_TOKEN missing'},503);
      const WF={android:'build-android.yml',windows:'build-windows.yml'};
      if(p==='build/run'){
        if(m!=='POST')return J({ok:false},405);
        const b=await c.request.json();
        if(!WF[b.target])return J({ok:false,error:'نوع البناء غلط'},400);
        if(b.confirm!==true)return J({ok:false,error:'لازم تأكيد صريح'},400);
        if(!/^\d{1,3}\.\d{1,3}\.\d{1,3}$/.test(b.version||''))return J({ok:false,error:'رقم النسخة لازم يكون زي 9.0.16'},400);
        const rel=b.release===true;
        const inputs={version:b.version,release:rel?'true':'false'};
        if(b.target==='android'&&b.base_version){if(!/^\d{1,3}\.\d{1,3}\.\d{1,3}$/.test(b.base_version))return J({ok:false,error:'رقم النسخة الأساسية غلط'},400);inputs.base_version=b.base_version}
        const r=await gh(TA,'/repos/'+MEDIA+'/actions/workflows/'+WF[b.target]+'/dispatches',{method:'POST',body:JSON.stringify({ref:'main',inputs})});
        if(r.status!==204){let t='';try{t=(await r.text()).slice(0,200)}catch(e){}return J({ok:false,error:'GitHub '+r.status+' '+t},502)}
        return J({ok:true,target:b.target,version:b.version,release:rel});
      }
      const out={};
      for(const k of Object.keys(WF)){const r=await gh(TA,'/repos/'+MEDIA+'/actions/workflows/'+WF[k]+'/runs?per_page=5');if(!r.ok){out[k]={error:'GitHub '+r.status};continue}const j=await r.json();out[k]=(j.workflow_runs||[]).map(x=>({id:x.id,status:x.status,conclusion:x.conclusion,created:x.created_at,title:x.display_title,url:x.html_url}))}
      return J({ok:true,runs:out});
    }
    if(p==='ios/check'){
      const S='https://mye-med.pages.dev/';const out=[];const add=(n,ok,d)=>out.push({n,ok,d});
      try{const r=await fetch(S+'?x='+Date.now(),{cache:'no-store'});const h=await r.text();add('الصفحة بتفتح (HTTPS)',r.ok,'HTTP '+r.status);add('أيقونة الآيفون (apple-touch-icon)',/rel="apple-touch-icon"/.test(h),'');add('وضع التطبيق الكامل (apple-mobile-web-app-capable)',/apple-mobile-web-app-capable/.test(h),'')}catch(e){add('الصفحة بتفتح',false,String(e.message||e))}
      try{const r=await fetch(S+'site.webmanifest',{cache:'no-store'});const j=await r.json();add('manifest',r.ok&&j.display==='standalone','display='+j.display+'، أيقونات '+(j.icons||[]).length)}catch(e){add('manifest',false,String(e.message||e))}
      try{const r=await fetch(S+'sw.js',{cache:'no-store'});add('service worker (شغل أوفلاين وتحديث تلقائي)',r.ok,'HTTP '+r.status)}catch(e){add('service worker',false,String(e.message||e))}
      try{const r=await fetch(S+'icon-192.png',{method:'HEAD'});add('ملف الأيقونة',r.ok,'HTTP '+r.status)}catch(e){add('ملف الأيقونة',false,String(e.message||e))}
      let build=null;try{build=(await (await fetch(S+'build.json?x='+Date.now(),{cache:'no-store'})).json()).build}catch(e){}
      return J({ok:true,checks:out,build:build,url:S});
    }
    // ---- GitHub list / delete
    if(p==='gh/list'){
      if(!TR)return J({ok:false,error:'GH_REL_TOKEN missing on this project'},503);
      const rel=(await allReleases(TR)).map(x=>({id:x.id,tag:x.tag_name,name:x.name||x.tag_name,draft:x.draft,pre:x.prerelease,locked:locked(x.tag_name),assets:(x.assets||[]).map(a=>({id:a.id,name:a.name,size:a.size}))}));
      let media=[];if(TM){const r=await gh(TM,'/repos/'+MEDIA+'/contents/media');if(r.ok)media=(await r.json()).map(f=>({id:f.name,name:f.name,size:f.size}))}
      return J({ok:true,locks:LOCK,releases:rel,media:media});
    }
    if(p==='gh/delete'&&m==='POST'){
      const b=await c.request.json();const dry=!!b.dry;
      if(b.kind==='asset'||b.kind==='release'){
        if(!TR)return J({ok:false,error:'GH_REL_TOKEN missing'},503);
        const rels=await allReleases(TR);let tag=null,what=null,expect=null,detail=null;
        if(b.kind==='asset'){
          for(const r of rels){const a=(r.assets||[]).find(x=>String(x.id)===String(b.id));if(a){tag=r.tag_name;what={type:'ملف في release',name:a.name,size:a.size,release:tag};expect=a.name}}
        }else{
          const r=rels.find(x=>String(x.id)===String(b.id));if(r){tag=r.tag_name;what={type:'release كامل',name:tag,assets:(r.assets||[]).length,release:tag,files:(r.assets||[]).map(a=>a.name)};expect=tag}
        }
        if(!what||!tag)return J({ok:false,error:'مش لاقي العنصر ده (ممكن اتمسح). حدّث القائمة.'},404);
        if(locked(tag))return J({ok:false,locked:true,error:'🔒 ممنوع: الـ release "'+tag+'" محمي (محتوى التطبيق). الزرار مش هيمسحه.'},403);
        if(dry)return J({ok:true,dry:true,what,confirm_text:expect});
        if(String(b.confirm||'')!==expect)return J({ok:false,error:'اكتب الاسم بالظبط للتأكيد: '+expect},400);
        const url=b.kind==='asset'?'/repos/'+REPO+'/releases/assets/'+encodeURIComponent(b.id):'/repos/'+REPO+'/releases/'+encodeURIComponent(b.id);
        const r=await gh(TR,url,{method:'DELETE'});
        if(r.status!==204)return J({ok:false,error:'GitHub '+r.status},502);
        return J({ok:true,deleted:what});
      }
      if(b.kind==='media'){
        if(!TM)return J({ok:false,error:'GH_MEDIA_TOKEN missing'},503);
        const name=String(b.id||'');if(!/^[a-z0-9]+\.(jpg|png|webp|gif|mp4|webm)$/.test(name))return J({ok:false,error:'اسم ملف غلط'},400);
        const fr=await gh(TM,'/repos/'+MEDIA+'/contents/media/'+name);if(!fr.ok)return J({ok:false,error:'الملف مش موجود'},404);const f=await fr.json();
        const what={type:'ملف وسائط (ريبو خاص) ويتشال من المنشور كمان',name:name,size:f.size};
        if(dry)return J({ok:true,dry:true,what,confirm_text:name});
        if(String(b.confirm||'')!==name)return J({ok:false,error:'اكتب الاسم بالظبط للتأكيد: '+name},400);
        // unpublish/remove from manifest first
        const mr=await gh(TM,'/repos/'+MEDIA+'/contents/manifest.json');
        if(mr.ok){const mj=await mr.json();const man=JSON.parse(unutf(mj.content));const n0=man.items.length;man.items=man.items.filter(x=>x.file!=='media/'+name);if(man.items.length!==n0)await putFile(TM,'manifest.json',man,mj.sha,'remove '+name)}
        const d=await gh(TM,'/repos/'+MEDIA+'/contents/media/'+name,{method:'DELETE',body:JSON.stringify({message:'delete '+name,sha:f.sha})});
        if(!d.ok)return J({ok:false,error:'GitHub '+d.status},502);
        return J({ok:true,deleted:what});
      }
      return J({ok:false,error:'kind غلط'},400);
    }
    return J({ok:false,error:'unknown'},404);
  }catch(e){return J({ok:false,error:String(e.message||e)},500)}
}
