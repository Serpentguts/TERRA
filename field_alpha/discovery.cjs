"use strict";
const assert = require("node:assert/strict");
const {chromium} = require("playwright");
const path = require("node:path");
const root="http://127.0.0.1:8236/";
const allowed=new Set(["","life.js","fixtures.js","guide.js","portfolio.js","alpha.js","alpha.css","woodland.png"].map(k=>root+k));
const errors=[];
const pass=id=>console.log("PASS "+id);
async function fresh(browser,noGuide=false) {
  const ctx=await browser.newContext({viewport:{width:390,height:844},hasTouch:true,reducedMotion:"reduce"});
  ctx.setDefaultTimeout(5000);
  await ctx.route("**/*",route=>{
    const u=route.request().url();
    if(!allowed.has(u)) {errors.push("unapproved request");return route.abort();}
    if(noGuide && u===root+"fixtures.js") return route.abort();
    return route.continue();
  });
  ctx.on("page",page=>page.on("pageerror",err=>errors.push(err.message)));
  await ctx.addInitScript(()=>{
    Date.now=()=>Date.UTC(2026,3,17,12);
    let n=0;
    if(location.origin!=="http://127.0.0.1:8236") return;
    const prefix="fixture-"+Number(localStorage.getItem("page")||0);
    localStorage.setItem("page",String(Number(localStorage.getItem("page")||0)+1));
    crypto.randomUUID=()=>prefix+"-"+(++n);
    localStorage.setItem("terra.observations.v1","ordinary mock");
    localStorage.setItem("terra.inat.v1","inactive mock");
  });
  const page=await ctx.newPage();
  await page.goto(root);
  await page.locator("h1").waitFor();
  return page;
}
const read=p=>p.evaluate(()=>transact());
const seed=(p,data)=>p.evaluate(async next=>{state=await transact(next);render();},data);
const abort=p=>p.evaluate(()=>{
  const put=IDBObjectStore.prototype.put;
  IDBObjectStore.prototype.put=function(...args){
    IDBObjectStore.prototype.put=put;
    const r=put.apply(this,args);
    this.transaction.abort();
    return r;
  };
});
async function run(browser){
 const p=await fresh(browser), ctx=p.context();
 const click=s=>p.locator(s).click();
 const wait=s=>p.locator(s).waitFor();
 const go=async key=>{
   await click('nav a[href="#'+key+'"]');
   await wait('nav a[href="#'+key+'"][aria-current]');
   if(key==="profile") await wait("#edit");
 };
 const shot=async name=>{
   if(process.env.P0A1_SHOTS) await p.screenshot({path:path.join(process.env.P0A1_SHOTS,name+".png")});
 };
 const entry=async()=>{await click('main a[href^="#entry-"] >> nth=0');await wait("#name");};
 const save=async()=>{await click("#identify");await p.locator("h1").filter({hasText:"Field Journal"}).waitFor();};
 const find=async q=>{await p.fill("#name",q);await wait('#taxon-0');};
 const initial=await p.evaluate(async()=>{
   const ref=Guide.search("Moon cap");
   for(const mutate of [d=>delete d.version,d=>delete d.authorization,d=>delete d.attribution,
     d=>d.rows.push(d.rows[0]),d=>d.aliases[0].id="missing",d=>d.rows[0].parent=d.rows[0].id,
     d=>d.rows[0].scientific+="x",d=>d.checksum="wrong"]){
     const copy=structuredClone(releases[0]);mutate(copy);
     if(await Guide.activate(copy)) throw Error("invalid release accepted");
   }
   const saved=checksums.R1;delete checksums.R1;
   if(await Guide.activate(releases[0])) throw Error("absent digest");
   checksums.R1=saved;
   return [ref,Guide.search("Moon cap"), Guide.credit];
 });
 assert.deepEqual(initial[0],initial[1]);assert.equal(initial[0].length,2);
 assert.match(initial[2],/Fictional.*R1/);
 pass("T01");
 const lookup=()=>p.evaluate(()=>[" LUNEA   alba ","Lunéa alba","Lunavela ficta","moon CAP","Lun"].map(q=>Guide.search(q)));
 const results=await lookup();assert.deepEqual(results[0],results[1]);
 assert.equal(results[0][0].matched,"Lunéa alba");
 assert.equal(results[0][0].id,results[2][0].id);
 assert.equal(new Set(results[4].map(i=>i.id)).size,results[4].length);
 await p.reload();await wait("h1");assert.deepEqual(await lookup(),results);
 pass("T02");
 await ctx.setOffline(true);
 await go("capture");
 await p.getByRole("radio",{name:"Chanterelles"}).check();
 await p.fill("#note","Golden folds below a soft, wavy cap.");
 await p.getByText("Draft saved on this device").waitFor();
 await shot("Capture");
 await click("#save");await wait("#name");
 const one=await read(p);
 await find("Moon cap");assert.equal(await p.locator("[role=option]").count(),2);
 const text=await p.innerText("#matches");
 assert.match(text,/Plants/);assert.match(text,/Fungi/);
 await p.getByText("Propose a name",{exact:true}).evaluate(el=>el.scrollIntoView({block:"start"}));
 await shot("Search");
 await find("moo");await p.fill("#name","unlisted");
 assert.match(await p.innerText("#matchStatus"),/Not in/);
 await click("#unknown");await click("#cancel");await p.locator("h1").filter({hasText:"Field Journal"}).waitFor();
 assert.deepEqual(await read(p),one);
 pass("T03");
 await entry();
 await find("Lunea alba");
 await p.keyboard.press("ArrowDown");
 assert.equal(await p.getAttribute("#name","aria-activedescendant"),"taxon-0");
 assert.equal(await p.getAttribute("#name","aria-expanded"),"true");
 await p.keyboard.press("Escape");assert.equal(await p.getAttribute("#name","aria-expanded"),"false");
 await p.keyboard.press("Tab");assert.equal(await p.evaluate(()=>document.activeElement.id),"reason");
 await find("moon");await p.locator("#taxon-0").tap();await wait("#preview");
 await find("Lunea alba");await p.keyboard.press("ArrowDown");await p.keyboard.press("Enter");
 assert.match(await p.innerText("#preview"),/Lunéa alba/);assert.deepEqual(await read(p),one);
 pass("T04");
 await p.fill("#reason","Keep these clues");
 const preview=await p.innerText("#preview");
 await abort(p);
 await click("#pin");await wait("#notice");
 await click("#notice button");
 await p.getByText("Unpin discovery",{exact:true}).waitFor();
 await click("#pin");await p.getByText("Pin discovery",{exact:true}).waitFor();
 assert.equal(await p.inputValue("#reason"),"Keep these clues");
 assert.equal(await p.inputValue("#name"),"Lunavela ficta");
 assert.equal(await p.innerText("#preview"),preview);
 assert.deepEqual((await read(p)).entries,one.entries);
 pass("Pin preserves pending proposal");
 await p.fill("#reason","Shape suggests a match, underside unclear.");
 await save();
 for(const q of ["Spiral fern","","Lunea alba"]){
   await entry();
   if(q){await find(q);await click("#taxon-0");}else await click("#unknown");
   await save();
 }
 await ctx.setOffline(false);
 await p.reload();await p.locator("h1").filter({hasText:"Field Journal"}).waitFor();await entry();
 const saved=await read(p), obs=saved.entries[0];
 assert.equal(saved.entries.length,1);
 assert.deepEqual(obs.events.map(e=>e.label),["","Lunavela ficta","Vesperifolia spirula","","Lunavela ficta"]);
 assert.equal(obs.active,obs.events[4].id);
 assert.equal(obs.events[1].concept.matched,"Lunéa alba");
 assert.match(obs.events[1].reason,/unclear/);
 assert.equal(obs.photo,one.entries[0].photo);
 assert.equal(obs.note,one.entries[0].note);
 await p.locator(".timeline").evaluate(el=>el.previousElementSibling.previousElementSibling.scrollIntoView());await shot("History");
 pass("T05");
 const legacy={...obs,history:["A","","A"],name:"B"};
 delete legacy.events;delete legacy.active;
 await seed(p,{...saved,entries:[legacy]});
 const before=await read(p);
 await p.fill("#name","C");await abort(p);await click("#identify");await wait("#notice");
 assert.deepEqual(await read(p),before);
 await click("#notice button");await p.locator("h1").filter({hasText:"Field Journal"}).waitFor();
 const migrated=(await read(p)).entries[0];
 assert.deepEqual(migrated.events.map(e=>e.label),["A","","A","B","C"]);
 assert(migrated.events.slice(0,4).every(e=>e.time===null && e.source===null));
 assert.equal(migrated.id,obs.id);assert.equal(migrated.note,obs.note);
 pass("T06");
 await seed(p,saved);await entry();
 await find("Golden ridgecap");await click("#taxon-0");await save();await entry();
 const r1=await read(p);
 assert(await p.evaluate(async()=>{
   const retired=Guide.search("Golden ridgecap")[0];
   return retired.id==="gold" && await Guide.activate(releases[1]) &&
     Guide.search("Golden ridgecap").length===0 && Guide.search("Lunea alba")[0].scientific==="Lunavela nova";
 }));
 assert.deepEqual(await read(p),r1);
 assert.match(await p.innerText(".timeline"),/Golden ridgecap/);
 await find("Lunea alba");assert.match(await p.innerText("#matches"),/R2/);
 assert.match(await p.innerText(".timeline"),/R1/);
 pass("T07");
 const peer=await ctx.newPage();
 for(const winner of [p,peer]){
   await peer.goto(p.url());await Promise.all([peer.reload(),p.reload()]);
   const loser=winner===p?peer:p;
   await winner.fill("#name","Winner");await loser.fill("#name","Keep this text");
   await winner.fill("#reason","New clue");
   await winner.click("#identify");await winner.locator("h1").filter({hasText:"Field Journal"}).waitFor();
   await loser.click("#identify");await loser.waitForSelector("#notice");
   assert.equal(await loser.inputValue("#name"),"Keep this text");
   assert.equal((await read(winner)).entries[0].name,"Winner");
   await loser.reload();
   if(winner===p) await entry();
 }
 await peer.close();
 assert(await p.evaluate(async()=>{
   const target=state.entries[0], ev=proposal(target,"Uncertain",null,"");
   const next={...state,entries:[{...target,name:ev.label,active:ev.id,events:[...eventsOf(target),ev]}]};
   await transact(next,ev); // Intentionally drop the acknowledgement.
   const replay=await transact(next,ev);
   try {await transact(next,{...ev,reason:"changed"});return false;}catch(e){if(e.message!=="conflict") return false;}
   return replay.rev===state.rev+1 && replay.entries[0].events.filter(v=>v.id===ev.id).length===1;
 }));
 await p.reload();await wait("#name");
 pass("T08");
 const mirror=await ctx.newPage();
 await mirror.goto(root+"#journal");
 await mirror.waitForSelector(".row");
 for(const [writer,reader,label] of [[p,mirror,"New A"],[mirror,p,"New B"]]){
   if(writer===mirror) await writer.click(".row");
   await writer.fill("#name",label);
   await writer.click("#identify");
   await writer.waitForSelector(".row");
   await reader.locator(".row").filter({hasText:label}).waitFor();
 }
 await entry();
 await p.fill("#reason","Unfinished");
 await p.evaluate(()=>{window.changed=false;updates.addEventListener("message",()=>{window.changed=true;},{once:true});});
 await mirror.click(".row");await mirror.fill("#name","New C");await mirror.click("#identify");
 await p.waitForFunction(()=>window.changed);
 assert.equal(await p.inputValue("#reason"),"Unfinished");
 await click("#pin");await wait("#notice");
 assert.equal(await p.inputValue("#reason"),"Unfinished");
 assert.equal((await read(p)).entries[0].name,"New C");
 await mirror.close();await p.reload();await wait("#name");
 pass("Journal refresh and editor isolation");
 assert(await p.evaluate(async()=>{
   const original=state.entries[0];
   const roots=Guide.search("a"); // Exercise broad, unranked results as well.
   const rows=releases[0].rows.filter(r=>r.parent && r.id.length>1);
   const entries=rows.map(r=>{
     const item=Guide.search(r.scientific).find(x=>x.id===r.id);
     const entry={...original,id:r.id,name:item.scientific,events:[],measurement:{value:2,unit:"mm"}};
     const ev=proposal(entry,entry.name,item,"");
     return {...entry,active:ev.id,events:[ev]};
   });
   await transact({...state,entries});
   const round=await transact();
   return roots.length>0 && entries.length>=10 && entries.some(e=>!e.events[0].concept.rank) &&
     JSON.stringify(entries)===JSON.stringify(round.entries);
 }));
 await p.reload();await wait("h1");
 pass("T09");
 await seed(p,{...saved,entries:[obs,{...legacy,id:"note",photo:-1,name:"Moss along the bank",note:"private sentinel"},
   {...legacy,id:"fern",photo:1,name:"Spiral fern"}],draft:{note:"return here",photo:1}});
 await go("profile");await shot("Profile-private");
 assert.equal(await p.locator(".tiles").count(),0);
 await click("#edit");await p.fill("[name=nickname]","Cancel me");await click("#cancel");await wait("#edit");
 assert.equal(await p.innerText("h1"),"Rowan Moss");
 await click("#edit");
 await p.fill("[name=nickname]","Juniper Vale");
 await p.fill("[name=bio]","Sketching the shapes of fungi and young ferns. <b>Practice</b>");
 await p.selectOption("[name=avatar]","0");await p.selectOption("[name=cover]","2");
 for(const el of await p.locator("[name=visible],[name=interests][value=Mycology],[name=interests][value=Botany]").all()) await el.check();
 await p.check("[name=artifacts][value='Moss bed']");
 await click("form .primary");await wait("#edit");await p.reload();await wait("#edit");
 assert.equal(await p.innerText("h1"),"Juniper Vale");assert.equal(await p.locator(".folio p b").count(),0);
 assert.equal(await p.locator(".portrait .p0,.habitat .p2").count(),2);
 assert.equal(await p.locator("input[type=file]").count(),0);
 pass("P01");
 await click("#edit");
 for(const el of await p.locator("[name=visible]").all()) await el.uncheck();
 await click("form .primary");await wait("#edit");await go("explore");await p.goBack();await wait("#edit");
 assert.equal(await p.locator(".tiles,.tags,.folio p,.pinned").count(),0);
 assert.match(await p.innerText("main"),/unlocked/);
 assert.equal((await read(p)).entries.length,3);
 await click("#edit");
 await p.fill("[name=bio]","Sketching the shapes of fungi and young ferns on the woodland floor.");
 for(const el of await p.locator("[name=visible]").all()) await el.check();
 await click("form .primary");await wait("#edit");
 pass("P02");
 assert.equal(await p.locator(".tiles a").count(),3);
 for(const i of [0,1]){
   await p.locator(".tiles a").nth(i).click();await click("#pin");
   await p.getByText("Unpin discovery",{exact:true}).waitFor();await go("profile");
 }
 await p.locator("[data-first]").last().click();
 await p.waitForFunction(id=>document.querySelector("[data-pin]")?.dataset.pin===id,obs.id);
 assert.deepEqual((await read(p)).personal.pins,[obs.id,"note"]);
 await p.locator("[data-pin]").last().click();await p.waitForFunction(()=>document.querySelectorAll(".pinned").length===1);
 assert.deepEqual((await read(p)).personal.pins,[obs.id]);
 await p.locator("main a.primary").click();await wait(".draft");
 assert.equal(await p.locator(".row").count(),4);
 pass("P03");
 const snapshot=await read(p);
 const second=await ctx.newPage();await second.goto(root);await second.waitForSelector("h1");
 await second.evaluate(()=>{
   const tx=db.transaction("profile","readwrite"),store=tx.objectStore("profile");
   const r=store.get("practice");
   r.onsuccess=()=>{
     const value=r.result;
     value.entries[0].restricted=true;
     value.rev++;
     store.put(value,"practice");
     window.hold=true;
     function wait(){if(window.hold) store.get("gate").onsuccess=wait;}
     wait();
   };
 });
 await second.waitForFunction(()=>window.hold);
 await p.evaluate(()=>location.hash="profile");
 await p.getByText(/Opening private collection/).waitFor();
 assert.doesNotMatch(await p.innerText("main"),/Lunavela/);
 await second.evaluate(()=>window.hold=false);
 await wait("#edit");
 assert.equal(await p.locator(".pinned").count(),0);
 assert.doesNotMatch(await p.innerText("main"),/Lunavela/);
 assert.equal(await p.locator(".tiles .p0").count(),0);
 await second.close();
 const clean=await fresh(browser);
 await clean.goto(root+"#profile");await clean.waitForSelector("#edit");
 assert.doesNotMatch(await clean.innerText("main"),/Juniper|sentinel/);await clean.context().close();
 pass("P04");
 await seed(p,snapshot);await wait("#edit");
 assert.match(await p.innerText("main"),/Moss bed/);
 await click("#edit");await p.uncheck("[name=artifacts][value='Moss bed']");await click("form .primary");await wait("#edit");
 assert.doesNotMatch(await p.innerText("main"),/Moss bed/);
 assert.deepEqual((await read(p)).entries,snapshot.entries);
 pass("P05");
 await seed(p,snapshot);await wait("#edit");
 await shot("Profile");
 await p.locator(".tiles").evaluate(el=>el.scrollIntoView());
 await shot("Gallery");
 await click("#edit");await shot("Customize");await click("#cancel");await wait("#edit");
 for(const theme of [0,1,2]){
   await click("#edit");await p.selectOption("[name=theme]",String(theme));
   if(theme===2) await p.uncheck("[name=vines]");
   await click("form .primary");await wait(".tone"+theme);
   for(const [width,height] of [[320,700],[740,360]]){
     await p.setViewportSize({width,height});
     assert(await p.evaluate(()=>{
       document.documentElement.style.fontSize="200%";
       return document.documentElement.scrollWidth<=innerWidth && Array.from(document.querySelectorAll("main button,nav a,main a")).every(a=>a.offsetWidth>=44 && a.offsetHeight>=44);
     }));
   }
 }
 pass("L01");
 assert.equal(await p.locator(".sprig").count(),0);
 await p.emulateMedia({reducedMotion:"no-preference"});
 await p.evaluate(()=>document.documentElement.style.fontSize="");
 assert.equal(await p.evaluate(()=>document.getAnimations().length),0);
 await p.setViewportSize({width:390,height:844});
 await go("groups");await shot("Groups");
 assert.equal(await p.evaluate(()=>document.getAnimations().length),0);
 pass("L02");
 await ctx.setOffline(true);
 assert.equal(await p.locator("main>details").count(),5);
 for(const el of await p.locator("main>details").all()){
   await el.locator(":scope>summary").click();
   await el.locator("details summary").click();
   assert.equal(await el.locator("p:visible").count(),2);
   assert(await el.locator(".photo").getAttribute("aria-label"));
 }
 pass("G01");
 await click('main a[href="#community"]');await p.getByText("Skip exercise").click();
 await click('main a[href="#community"]');await click("#flower");await p.getByText(/Teaching card complete/).waitFor();
 const completed=await read(p);
 await click("#frond");assert.deepEqual(await read(p),completed);
 await go("terrarium");await shot("Terrarium");
 await go("groups");await click('main a[href="#community"]');await p.getByText(/Teaching card complete/).waitFor();
 pass("G02");
 await ctx.setOffline(false);await go("groups");
 assert.doesNotMatch(await p.innerText("body"),/sentinel|Juniper|member count/i);
 await click("#privacy");assert.doesNotMatch(await p.innerText("dialog"),/sentinel|Juniper/);await click("#close");
 assert.equal(await p.locator('main input,main textarea').count(),0);
 pass("G03");
 for(const [width,height] of [[320,690],[390,844],[430,850],[768,960],[740,360]]){
   await p.setViewportSize({width,height});
   for(const key of ["explore","groups","capture","terrarium","profile"]){
     await p.focus('nav a[href="#'+key+'"]');await p.keyboard.press("Enter");
     await wait('nav a[href="#'+key+'"][aria-current]');
     if(key==="profile") await wait("#edit");
     assert(await p.evaluate(()=>document.activeElement===main && document.documentElement.scrollWidth<=innerWidth));
   }
 }
 pass("N01");
 await p.setViewportSize({width:390,height:844});
 await click('main a[href="#journal"]');await wait(".draft");await shot("Journal");
 await click(".draft");await wait("#note");assert.equal(await p.inputValue("#note"),"return here");
 await go("explore");await shot("Explore");
 await click('main a[href="#journal"]');await wait(".draft");await entry();await p.goBack();await wait(".draft");
 for(const id of ["entry-missing","entry","profile-public"]){
   await p.evaluate(id=>location.hash=id,id);await p.waitForFunction(()=>document.querySelector("h1")?.textContent==="Explore");
 }
 pass("N02");
 for(const order of [["profile","groups","explore","capture","terrarium"],["terrarium","capture","explore","groups","profile"]]){
   for(const id of order){await go(id);await click("#journalLink");await wait(".draft");}
 }
 pass("N03-shortcuts");
 assert.deepEqual(await p.locator("nav a").allTextContents(),["Explore","Groups","Capture","Terrarium","Profile"]);
 assert.equal(await p.evaluate(()=>localStorage.getItem("terra.observations.v1")),"ordinary mock");
 pass("S01-navigation");
 await entry();await p.fill("#name","<img src='https://example.invalid/mock'>");
 assert.equal(await p.locator("main img").count(),0);
 assert(!p.url().includes("invalid"));
 for(const api of ["camera","gps","identify","weather","map","publish","inference","social","blockchain"]){
   assert.equal((await ctx.request.get(root+"api/"+api)).status(),404);
 }
 assert.deepEqual(errors,[]);
 pass("S02");
 const offline=await fresh(browser,true);
 await offline.goto(root+"#capture");await offline.fill("#note","Safe fallback");
 await offline.getByText("Draft saved on this device").waitFor();
 await offline.click("#save");await offline.waitForSelector("#name");
 assert.match(await offline.innerText("main"),/Guide unavailable/);
 await offline.fill("#name","Manual");
 const old=await read(offline);
 await offline.evaluate(()=>{
   const transaction=IDBDatabase.prototype.transaction;
   IDBDatabase.prototype.transaction=function(...args){
     IDBDatabase.prototype.transaction=transaction;
     throw new DOMException("Synthetic capacity denied","QuotaExceededError");
   };
 });
 await offline.click("#identify");await offline.waitForSelector("#notice");
 assert.match(await offline.innerText("#notice"),/Not saved/);
 assert.deepEqual(await read(offline),old);
 await offline.click("#notice button");
 await offline.getByText("Manual",{exact:true}).waitFor();
 await offline.evaluate(()=>{db.close();return new Promise((yes,no)=>{
   const req=indexedDB.deleteDatabase("terra-field-alpha-p0a");
   req.onsuccess=()=>yes();req.onerror=no;
 });});
 await offline.reload();await offline.getByText("Observations (0)").waitFor();
 await offline.context().close();
 const cold=await ctx.newPage();
 await ctx.setOffline(true);
 await assert.rejects(cold.goto(root),/ERR_INTERNET_DISCONNECTED/);
 await ctx.setOffline(false);
 await ctx.close();
 assert.deepEqual(errors,[]);
 pass("S03-recovery");
}
(async()=>{
 const browser=await chromium.launch();
 try {await run(browser);}finally{await browser.close();}
})().catch(err=>{console.error(err);process.exitCode=1;});
