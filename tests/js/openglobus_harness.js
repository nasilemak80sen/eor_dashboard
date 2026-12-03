const vm = require("vm"), fs = require("fs");
const script = fs.readFileSync(process.argv[2], "utf8");

function makeEl(){ const handlers={}; return {
  classList:{ _s:new Set(), add(c){this._s.add(c)}, remove(c){this._s.delete(c)}, has(c){return this._s.has(c)} },
  textContent:"", innerHTML:"", style:{}, handlers,
  addEventListener(t,f){handlers[t]=f}, appendChild(){} }; }

async function scenario(name, mockImport, {expectOk, expectText}){
  const els = {}; const logs=[]; const errors=[];
  const doc = {
    getElementById:(id)=> els[id] || (els[id]=makeEl()),
    querySelector:(sel)=> (sel==="#globus canvas" && !globalThis.__noCanvas) ? (els.canvas||(els.canvas=makeEl())) : null,
    createElement:()=>makeEl(), head:{appendChild(el){els.__css=(els.__css||0)+1}},
  };
  const state = {started:false, entities:[], flies:[], clicks:null, resized:0, urls:[]};
  const win = { setTimeout, clearTimeout, requestAnimationFrame:(f)=>setTimeout(f,0),
                addEventListener(){}, dispatchEvent(){} };
  const ctx = { document:doc, window:win, console:{error:(...a)=>errors.push(a.join(" ")), info(){}, log(){}},
                encodeURIComponent, Promise, Number, Math, String, Object, Set, Event:function(){}, setTimeout, clearTimeout,
                globalThis:null };
  ctx.globalThis = ctx; ctx.__mock = mockImport(state);
  vm.createContext(ctx);
  vm.runInContext(script, ctx);
  // Poll for the expected end state instead of sleeping a fixed time, so a
  // slow or busy machine cannot make the check flaky. A real failure still
  // fails once the 3 s limit is reached.
  const deadline = Date.now() + 3000;
  while (Date.now() < deadline) {
    const cur = els.status;
    const done = cur && (expectOk
      ? (cur.classList.has("hidden") && state.started)
      : (!cur.classList.has("hidden") && cur.innerHTML.includes(expectText)));
    if (done) break;
    await new Promise(r => setTimeout(r, 20));
  }
  const st = els.status;
  const hidden = st.classList.has("hidden");
  const ok = expectOk ? (hidden && state.started) : (!hidden && st.innerHTML.includes(expectText));
  console.log((ok?"PASS":"FAIL")+"  "+name, expectOk ? `(started=${state.started}, entities=${state.entities.length}, css=${els.__css||0})` : `\n      -> ${st.innerHTML.replace(/<[^>]+>/g," ").trim()}`);
  if(!ok){ console.log("  errors:", errors, "status:", st.innerHTML); process.exitCode=1; }
  return {state, els, ctx};
}

function goodModule(state){
  class Entity{ constructor(o){ this.o=o; } }
  class LonLat{ constructor(lon,lat,h){ this.lon=lon; this.lat=lat; this.h=h; } }
  class Vector{ constructor(n,o){ this.e=[]; } addTo(p){ this.p=p; } setEntities(e){ this.e=e; state.entities=e; } getEntities(){ return this.e; } }
  class OpenStreetMap{ constructor(n,o){} }
  class GlobusRgbTerrain{}
  class Globe{ constructor(o){
      this.opts=o; state.globeOpts=o;
      this.planet={camera:{flyLonLat:(ll,o)=>state.flies.push([ll.lon,ll.lat,ll.h])}};
      this.renderer={ events:{on:(t,f)=>{ state.clicks=f; }}, addControl(){}, isInitialized:()=>true, resize(){ state.resized++; } };
  } start(){ state.started=true; } }
  return {Globe,GlobusRgbTerrain,OpenStreetMap,Vector,Entity,LonLat,control:{KeyboardNavigation:class{}}};
}
(async()=>{
  // 1. happy path - the mock records every URL the page asks to import
  const r = await scenario("primary host loads, globe starts, markers created",
    (s)=> async (url)=>{ s.urls.push(url); return goodModule(s); }, {expectOk:true});
  const {state, els} = r;

  // 1a. the URL handed to import() must be a real, complete address
  const url = state.urls[0] || "";
  const urlOk = /^https:\/\/[a-z0-9.-]+\.[a-z]{2,}\/.+\/og\.es\.js$/.test(url) && !/[<>{}]|%7B|scrubbed/.test(url);
  console.log((urlOk?"PASS":"FAIL")+"  first CDN address is complete and well formed ("+url+")");
  if(!urlOk) process.exitCode=1;

  // 1b. the marker image must carry a real SVG namespace
  const marker = state.entities[0].o.billboard.src;
  const svgText = decodeURIComponent(marker.split(",").slice(1).join(","));
  const svgOk = svgText.includes('xmlns="http:' + '//www.w3.org/2000/svg"');
  console.log((svgOk?"PASS":"FAIL")+"  marker SVG has the correct namespace");
  if(!svgOk) process.exitCode=1;

  // exercise click -> details -> fly -> reset (these used Entity/LonLat at module scope in the buggy version)
  state.clicks({pickingObject:{properties:{name:"Angsi",latitude:4.3,longitude:103.1,value:120,value_label:"CR",details:{Field:"Angsi"}}}});
  const detailsOk = els.details.classList.has("visible") && els.detailName.textContent==="Angsi" && state.flies.length>=1;
  console.log((detailsOk?"PASS":"FAIL")+"  marker click shows detail panel and flies to location (flies="+state.flies.length+")");
  els.resetView.handlers.click(); els.flyTo.handlers.click();
  console.log(((!els.details.classList.has("visible")&&state.flies.length>=2)?"PASS":"FAIL")+"  reset globe / close detail work (flies="+state.flies.length+")");
  console.log((state.globeOpts.msaa===0 && state.globeOpts.layers.length===1?"PASS":"FAIL")+"  safe WebGL pipeline options applied");
  if(!detailsOk) process.exitCode=1;

  // 2. first host rejects -> fallback to second
  let calls=0;
  await scenario("falls back to next CDN when first host fails",
    (s)=> async (url)=>{ calls++; if(calls===1) throw new Error("Failed to fetch dynamically imported module"); return goodModule(s); }, {expectOk:true});
  console.log((calls===2?"PASS":"FAIL")+"  exactly one fallback attempt (calls="+calls+")"); if(calls!==2) process.exitCode=1;

  // 3. bundle missing Entity -> rejected, next host used
  calls=0;
  await scenario("rejects a bundle that lacks Entity and tries the next host",
    (s)=> async (url)=>{ calls++; const m=goodModule(s); if(calls===1) delete m.Entity; return m; }, {expectOk:true});

  // 4. all hosts fail -> readable error
  await scenario("all hosts fail -> readable error, no crash",
    (s)=> async (url)=>{ throw new Error("blocked by proxy"); }, {expectOk:false, expectText:"All OpenGlobus asset hosts failed"});

  globalThis.__noCanvas=true;
  // 5. no canvas (WebGL disabled) -> readable error
  await scenario("no WebGL canvas -> readable error",
    (s)=> async (url)=>{ const m=goodModule(s); m.Globe=class{ constructor(){ this.planet={}; } }; return m; }, {expectOk:false, expectText:"no WebGL canvas"});
})();
