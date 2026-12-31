"use strict";
// Run against the isolated loopback shell, never a participant profile.
const {chromium} = require("playwright");
const assert = require("node:assert/strict");
const path = require("node:path");
const base = "http://127.0.0.1:8236/";
const allowed = new Set(["","alpha.js","guide.js","fixtures.js","portfolio.js","alpha.css","woodland.png","life.js"].map(n=>base+n));

async function run(browser) {
  const context = await browser.newContext({viewport:{width:390,height:844},hasTouch:true});
  const p = await context.newPage();
  const errors = [], requests = [], forbidden = [];
  p.on("pageerror",e=>errors.push(e.message));
  await context.route("**/*", route => {
    const url = route.request().url();
    if (!allowed.has(url)) {
      forbidden.push(url);
      return route.abort();
    }
    requests.push(url);
    return route.continue();
  });
  await context.addInitScript(()=>{
    localStorage.setItem("terra.observations.v1","legacy-sentinel");
    localStorage.setItem("terra.inat.v1","synthetic-disabled");
    window.TERRA_INAT_LIVE = true;
  });
  const go = async id => {
    if (id==="journal") {
    await p.locator("#journalLink").click();
    await p.locator('#journalLink[aria-current="page"]').waitFor();
    await p.locator("main h1").filter({hasText:"Field Journal"}).waitFor();
    return;
  }
  if (id==="community") {
    await p.locator('nav a[href="#groups"]').click();
    await p.locator('main a[href="#community"]').click();
    await p.locator('nav a[href="#groups"][aria-current="page"]').waitFor();
    await p.locator("#frond").waitFor();
    return;
  }
  await p.locator('nav a[href="#'+id+'"]').click();
    await p.locator('nav a[href="#'+id+'"][aria-current=page]').waitFor();
  };
  const text = async (sel, value) => p.locator(sel).filter({hasText:value}).first().waitFor();
  const shot = async name => {
    if (process.env.P0A_SHOTS) await p.screenshot({path:path.join(process.env.P0A_SHOTS,name+".png")});
  };
  const response = await p.goto(base);
  assert.match(response.headers()["permissions-policy"],/geolocation=\(\)/);
  assert.match(response.headers()["content-security-policy"],/connect-src 'none'/);
  await text("h1","Explore");
  assert.equal(await p.locator("nav a").count(),5);
  assert.deepEqual(new Set(requests),allowed);
  assert.equal(await p.locator('input[type=file]').count(),0);
  assert.equal(await p.locator("body").evaluate(el=>getComputedStyle(el).color),"rgb(21, 62, 49)");
  await p.locator("#sheet").evaluate(el=>el.decode());
  await shot("Explore");
  await p.keyboard.press("Tab");
  await p.keyboard.press("Enter");
  // Hash navigation renders asynchronously. Check the destination before focus.
  await text("h1","Capture");
  assert.equal(await p.evaluate(()=>document.activeElement.id),"main");
  await p.getByRole("button",{name:"Privacy and help"}).click();
  await p.keyboard.press("Escape");
  assert.equal(await p.evaluate(()=>document.activeElement.id),"privacy");
  console.log("PASS shell, generated assets, keyboard and dialog");
  const initial = requests.length;
  await context.setOffline(true);
  await go("capture");
  await p.getByRole("radio",{name:"Fern"}).check();
  const note = "A tight green spiral with fine hairs along the stem.";
  await p.getByLabel("Distinguishing features").fill(note);
  await text("#status","Draft saved");
  await shot("Capture");
  await go("journal");
  await text("main","Resume draft");
  await go("capture");
  assert.equal(await p.locator("#note").inputValue(),note);
  await p.locator("#save").click();
  await text(".paper",note);
  await text("main","Unknown");
  await p.getByLabel("Tentative identification").fill("Possible sword fern");
  await p.locator("#identify").click();
  await text(".row","Possible sword fern");
  await go("capture");
  await p.locator("#note").fill("Golden ridges beneath the cap.");
  await p.getByRole("radio",{name:"Chanterelles"}).check();
  await text("#status","Draft saved");
  await p.locator("#save").click();
  await text(".paper","Golden ridges");
  await go("capture");
  await p.locator("#note").fill("Soft moss in the shade.");
  await text("#status","Draft saved");
  await p.locator("#save").click();
  await text(".paper","Soft moss");
  await go("journal");
  await text("h2","Observations (3)");
  await shot("Field-Journal");
  await go("community");
  assert.doesNotMatch(await p.locator("main").innerText(),/Soft moss|sword fern/);
  await shot("Community");
  await p.locator("#flower").click();
  await text("#answer","young frond");
  await p.locator("#frond").click();
  await go("terrarium");
  await text("main","3 of 3");
  await shot("Terrarium");
  assert.equal(requests.length,initial);
  console.log("PASS offline draft, observation, note only, identification, teaching and cosmetic milestones");

  await go("capture");
  const input = '<img src="https://example.invalid/blocked"> mock';
  await p.locator("#note").fill(input);
  await text("#status","Draft saved");
  await context.setOffline(false);
  await p.reload();
  await p.locator("#note").waitFor();
  assert.equal(await p.locator("#note").inputValue(),input);
  await p.locator("#save").click();
  await text(".paper",input);
  assert.equal(await p.locator("main img").count(),0);
  await go("journal");
  await text("h2","Observations (4)");
  await p.getByText("Possible sword fern").click();
  await text(".paper",note);
  await text("main","Previous labels");
  assert.equal(await p.locator("#name").inputValue(),"Possible sword fern");
  await p.locator("#name").fill("");
  await p.locator("#identify").click();
  await text(".row","Curled green fern frond");
  assert.equal(await p.evaluate(()=>localStorage.getItem("terra.observations.v1")),"legacy-sentinel");
  assert.equal(await p.evaluate(()=>localStorage.getItem("terra.inat.v1")),"synthetic-disabled");
  assert.deepEqual(await p.evaluate(async()=> (await indexedDB.databases()).map(x=>x.name)),["terra-field-alpha-p0a"]);
  const clean = await browser.newPage();
  await clean.goto(base+"#journal");
  await clean.getByText("Observations (0)").waitFor();
  await clean.close();
  console.log("PASS reload recovery, literal notes, history and profile separation");

  for (const width of [320,390,430,768]) {
    await p.setViewportSize({width,height:760});
    for (const id of ["explore","capture","groups","community","terrarium","profile","journal"]) {
      await go(id);
      assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),id+width);
      assert(await p.locator("nav a").evaluateAll(nodes=>nodes.every(n=>n.offsetWidth>=44 && n.offsetHeight>=44)));
    }
  }
  console.log("PASS five destinations at four widths, navigation touch targets");
  for (const id of ["map","photo","feed","profile-public","weather","inat"]) {
    await p.evaluate(id=>location.hash=id,id);
    await text("h1","Explore");
  }
  const refused = await p.evaluate(async()=>{
    const attempts = await Promise.allSettled(["/api/identify","/api/weather","/api/nearby","/api/inat/observations","https://example.invalid/mock"].map(u=>fetch(u)));
    return attempts.every(a=>a.status==="rejected");
  });
  assert(refused);
  for (const endpoint of ["api/health","api/identify","api/species","api/weather","api/nearby","api/inat/observations","server.py","field.js","app.js"]) {
    assert.equal((await context.request.get(base+endpoint)).status(),404);
  }
  assert.deepEqual(forbidden,[]);
  console.log("PASS request allowlist, CSP denial, unsupported routes and legacy deep links");

  await go("capture");
  const abortNextWrite = () => p.evaluate(()=>{
    const original=IDBObjectStore.prototype.put;
    IDBObjectStore.prototype.put=function(...args){
      IDBObjectStore.prototype.put=original;
      const result=original.apply(this,args);
      this.transaction.abort();
      return result;
    };
  });  await abortNextWrite();
  await p.locator("#note").fill("Mock retry");
  await text("#notice","Not saved");
  await p.getByRole("button",{name:"Retry"}).click();
  await text("#status","Draft saved");
  await abortNextWrite();
  await p.locator("#save").click();
  await text("#notice","Not saved");
  assert.equal(await p.locator("#note").inputValue(),"Mock retry");
  await p.reload();
  await text("#status","Draft saved");
  assert.equal(await p.locator("#note").inputValue(),"Mock retry");
  await abortNextWrite();
  await p.locator("#save").click();
  await text("#notice","Not saved");
  await p.getByRole("button",{name:"Retry"}).click();
  await text(".paper","Mock retry");
  await go("journal");
  await text("h2","Observations (5)");
  assert.equal(await p.getByText("Resume draft").count(),0);
  console.log("PASS interrupted journal approval, preserved draft after reload, one commit after retry");
  await go("capture");
  const other = await context.newPage();
  await other.goto(base+"#capture");
  await other.locator("#note").fill("Newer mock");
  await other.getByText("Draft saved on this device").waitFor();
  await p.locator("#note").fill("Older tab");
  await text("#notice","Another tab");
  assert.equal(await p.locator("#note").inputValue(),"Older tab");
  await p.reload();
  await p.locator("#note").waitFor();
  assert.equal(await p.locator("#note").inputValue(),"Newer mock");
  assert.deepEqual(forbidden,[]);
  assert.deepEqual(errors,[]);
  console.log("PASS aborted write retry and stale-tab rejection");
  await context.close();
}
(async()=>{
  const browser = await chromium.launch();
  try {
    await run(browser);
    await require("./corrective.cjs")(browser, base, allowed);
  } finally { await browser.close(); }
})().catch(e=>{console.error(e);process.exitCode=1;});
