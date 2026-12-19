/* mmreader-store.js — annotation store on top of the app's existing /api/sync blob.
 *
 * The app (home page) already keeps one JSON blob per student: {fav,done,tabs,del}
 * behind GET/PUT https://mye-med-auth.../api/sync with a bearer token and a 190000
 * character guard. Annotations live INSIDE that same blob under `ann`, one subtree
 * per document, so nothing new is provisioned and last-write-wins per item still holds.
 *
 * Wire-up in the app:
 *   var store = MMReaderStore.adapter(window.SYNC, docKey); // reuses SYNC.api()
 *   new MMReader({store: store, docKey: "spdf:anat/1/1/en", ...});
 *
 * Read path: GET -> JSON.parse(blob) -> blob.ann[docKey]. A blob written before this
 * feature simply has no `ann` key and reads as empty. Each document entry is either
 * plain ({v:1,ann:[],bm:[],pos:n}) or gzipped ({z:"gzip",d:"<base64>"}). Both are
 * read; new writes use gzip when the platform has CompressionStream.
 */
(function(){
  var DOC_VERSION=1;

  function b64encode(bytes){
    var s="",i,n=bytes.length,CH=0x8000;
    for(i=0;i<n;i+=CH){ s+=String.fromCharCode.apply(null,bytes.subarray(i,i+CH)); }
    return btoa(s);
  }
  function b64decode(str){
    var bin=atob(str),out=new Uint8Array(bin.length),i;
    for(i=0;i<bin.length;i++) out[i]=bin.charCodeAt(i);
    return out;
  }
  function hasGzip(){ return typeof CompressionStream==="function" && typeof DecompressionStream==="function"; }
  async function gzip(str){
    var cs=new CompressionStream("gzip");
    var buf=await new Response(new Blob([str]).stream().pipeThrough(cs)).arrayBuffer();
    return b64encode(new Uint8Array(buf));
  }
  async function gunzip(b64){
    var ds=new DecompressionStream("gzip");
    var buf=await new Response(new Blob([b64decode(b64)]).stream().pipeThrough(ds)).arrayBuffer();
    return new TextDecoder().decode(buf);
  }

  var EMPTY=function(){ return {v:DOC_VERSION,ann:{},bm:{},pos:{}}; };

  function Store(opts){
    this.o=opts||{};
    this.docKey=this.o.docKey||"";
    this._pending=null; this._state=null;
  }
  /* one document entry, decoded; cached in memory for the session */
  Store.prototype.readDoc=async function(){
    var self=this;
    if(this._state) return this._state;
    var blob=null;
    try{ blob=await this.o.get(); }catch(e){ this._state=EMPTY(); this._offline=true; return this._state; }
    var entry=blob && blob.ann && blob.ann[this.docKey];
    if(!entry){ this._state=EMPTY(); return this._state; }
    if(entry.z==="gzip"){
      try{ this._state=JSON.parse(await gunzip(entry.d)); }
      catch(e){ this._state=EMPTY(); }
    } else {
      this._state=entry;
    }
    if(!this._state||this._state.v!==DOC_VERSION){ this._state=EMPTY(); }
    return this._state;
  };
  Store.prototype.writeDoc=async function(state){
    var self=this;
    if(this._offline) return;                      // read failed: keep local only
    this._state=state;
    clearTimeout(this._pending);
    this._pending=setTimeout(function(){ self.flush(); },600);
  };
  Store.prototype.flush=async function(){
    var self=this;
    try{
      var blob=(await this.o.get())||{};
      blob.ann=blob.ann||{};
      blob.ann[this.docKey]=hasGzip() ? {z:"gzip",d:await gzip(JSON.stringify(this._state))}
                                      : this._state;
      await this.o.put(blob);
      this._lastError=null;
    }catch(e){ this._lastError=e; }
  };

  /* MMReader expects this interface (load/save/set/bookmark/position) */
  function adapter(sync, docKey){
    var st=new Store({
      docKey:docKey,
      get:async function(){ var r=await sync.api("GET"); var o={}; if(r&&r.blob){ try{ o=JSON.parse(r.blob); }catch(e){} } return o; },
      put:async function(obj){ return sync.api("PUT",{blob:JSON.stringify(obj)}); }
    });
    var state=null, loading=st.readDoc().then(function(s){ state=s; return s; });
    var save=function(){ if(state) st.writeDoc(state); };
    return {
      ready:loading,
      load:function(){ return state||EMPTY(); },
      save:function(s){ state=s; save(); },
      set:function(k,list){ state.ann=state.ann||{}; state.ann[k]=list; save(); },
      bookmark:function(k,pages){ state.bm=state.bm||{}; state.bm[k]=pages; save(); },
      position:function(k,p){ state.pos=state.pos||{}; state.pos[k]=p; save(); },
      flush:function(){ return st.flush(); },
      lastError:function(){ return st._lastError; }
    };
  }

  window.MMReaderStore={adapter:adapter,Store:Store,gzip:gzip,gunzip:gunzip,hasGzip:hasGzip,EMPTY:EMPTY};
})();
