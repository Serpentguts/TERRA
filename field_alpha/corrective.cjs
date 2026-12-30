// Corrective cases run after the original seven groups, with fresh profiles.
const assert = require("node:assert/strict");

async function URLs(context, base, allowed) {
  for (const url of allowed) {
    const clean = await context.request.get(url);
    assert.equal(clean.status(), 200);
    for (const suffix of ["?review=1", "?v=1&v=2&utm_source=founder"]) {
      const response = await context.request.get(url + suffix);
      assert.equal(response.status(), 200);
      assert.deepEqual(await response.body(), await clean.body());
      for (const key of ["content-security-policy", "permissions-policy", "cache-control",
                         "referrer-policy", "cross-origin-resource-policy", "x-content-type-options"]) {
        assert.ok(clean.headers()[key]);
        assert.equal(response.headers()[key], clean.headers()[key]);
      }
    }
  }
  for (const path of ["unknown","index.html","server.py","api/identify","api/health",
                      "api/weather","api/nearby","api/inat/observations","api/species"]) {
    for (const suffix of ["", "?review=1"]) {
      assert.equal((await context.request.get(base + path + suffix)).status(), 404);
    }
  }
  const hostCheck = await context.request.get(base + "?v=1", {
    headers: {Host:"invalid.example:8236"}
  });
  assert.equal(hostCheck.status(), 404);
  const p = await context.newPage();
  for (const [query, heading] of [["?review=1","Explore"],["?utm_source=founder#capture","Capture"],
                                  ["?v=1#journal","Field Journal"]]) {
    assert.equal((await p.goto(base + query)).status(), 200);
    await p.getByRole("heading", {name:heading, exact:true}).waitFor();
  }
  await p.getByText("Observations (0)").waitFor();
  assert.equal(await p.locator(".draft").count(), 0);
  await p.close();
  console.log("PASS inert queries, exact responses, headers and route denials");
}

const saved = p => p.getByText("Draft saved on this device", {exact:true}).waitFor();
const go = async (p, id) => {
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
  await p.locator('nav a[href="#' + id + '"]').click();
  await p.locator('nav a[href="#' + id + '"][aria-current]').waitFor();
};
const profile = p => p.evaluate(async () => {
  const db = await new Promise((resolve, reject) => {
    const open = indexedDB.open("terra-field-alpha-p0a");
    open.onsuccess = () => resolve(open.result);
    open.onerror = () => reject(open.error);
  });
  try {
    return await new Promise((resolve, reject) => {
      const read = db.transaction("profile").objectStore("profile").get("practice");
      read.onsuccess = () => resolve(read.result);
      read.onerror = () => reject(read.error);
    });
  } finally { db.close(); }
});
const abortNext = p => p.evaluate(() => {
  const put = IDBObjectStore.prototype.put;
  IDBObjectStore.prototype.put = function(...args) {
    IDBObjectStore.prototype.put = put;
    const request = put.apply(this, args);
    this.transaction.abort();
    return request;
  };
});

async function lesson(context, base, route) {
  const p = await context.newPage();
  await p.goto(base + "#capture");
  await p.locator("#note").fill("Practice observation");
  await saved(p);
  await p.locator("#save").click();
  await p.locator(".paper").waitFor();
  const before = await profile(p);
  await go(p, "community");
  await abortNext(p);
  await p.locator("#flower").click();
  await p.locator("#notice").waitFor();
  assert.deepEqual(await profile(p), before);
  if (route !== "stay") {
    await go(p, "journal");
    await p.getByText("Observations (1)").waitFor();
    if (route === "back") {
      await p.goBack();
      await p.locator("#frond").waitFor();
    }
  }
  await p.getByRole("button", {name:"Retry"}).click();
  await p.locator("#notice").waitFor({state:"hidden"});
  if (route === "leave") {
    await p.locator("main:focus").waitFor();
    assert.equal(await p.locator("#answer").count(), 0);
    await go(p, "community");
  } else {
    await p.locator("#flower:focus").waitFor();
    await p.getByText(/Look again/).waitFor();
  }
  await p.locator("#frond").click();
  await p.reload();
  await p.getByText(/Teaching card complete/).waitFor();
  assert.deepEqual(await profile(p), {...before, rev:before.rev + 1, lesson:true});
  await go(p, "terrarium");
  await p.getByText(/2 of 3/).waitFor();
  console.log("PASS lesson interrupted, retry once and retain observation:", route);
}

async function drafts(context, base) {
  const p = await context.newPage();
  await p.goto(base + "#capture");
  const note = p.locator("#note");
  const discard = async (page, yes) => {
    page.once("dialog", dialog => yes ? dialog.accept() : dialog.dismiss());
    await page.locator("#discard").click();
  };
  await note.fill("Saved entry");
  await saved(p);
  await p.locator("#save").click();
  await p.locator(".paper").waitFor();
  const original = (await profile(p)).entries;
  await go(p, "capture");
  for (const empty of ["", "   "]) {
    await note.fill("Temporary note");
    await saved(p);
    await note.fill(empty);
    await p.getByText("Empty draft cleared.").waitFor();
    assert.equal((await profile(p)).draft, null);
    await p.reload();
    await note.waitFor();
    assert.equal(await note.inputValue(), "");
    assert(await p.locator("#save").isDisabled());
    assert(await p.locator("#discard").isHidden());
    await go(p, "journal");
    assert.equal(await p.locator(".draft").count(), 0);
    await go(p, "capture");
  }
  await p.getByRole("radio", {name:"Fern"}).check();
  await saved(p);
  await note.fill("Temporary feature");
  await saved(p);
  await note.fill("");
  await saved(p);
  await p.reload();
  await saved(p);
  assert(await p.getByRole("radio", {name:"Fern"}).isChecked());
  const before = await profile(p);
  await discard(p, false);
  assert.deepEqual(await profile(p), before);
  await abortNext(p);
  await discard(p, true);
  await p.locator("#notice").waitFor();
  assert.deepEqual(await profile(p), before);
  await p.getByRole("button", {name:"Retry"}).click();
  await p.getByText("Observations (1)").waitFor();
  await p.reload();
  await p.getByText("Observations (1)").waitFor();
  assert.equal((await profile(p)).draft, null);
  await go(p, "capture");
  await note.fill("Prior note");
  await saved(p);
  const newer = await context.newPage();
  await newer.goto(base + "#capture");
  await saved(newer);
  await newer.locator("#note").fill("Newer note");
  await saved(newer);
  await discard(p, true);
  await p.getByText(/Another tab/).waitFor();
  assert.equal(await note.inputValue(), "Prior note");
  const final = await profile(newer);
  assert.equal(final.draft.note, "Newer note");
  assert.deepEqual(final.entries, original);
  console.log("PASS empty, whitespace, image-only, cancel, retry, reload and stale discard");
}

async function legacy(context, base) {
  const p = await context.newPage();
  await p.goto(base + "#capture");
  await p.locator("#note").fill("Seed");
  await saved(p);
  const prior = await profile(p);
  const old = {...prior, draft:{note:"  ", photo:-1}};
  await p.evaluate(async record => {
    const db = await new Promise((resolve, reject) => {
      const request = indexedDB.open("terra-field-alpha-p0a");
      request.onsuccess = () => resolve(request.result);
      request.onerror = () => reject(request.error);
    });
    const tx = db.transaction("profile","readwrite");
    tx.objectStore("profile").put(record,"practice");
    await new Promise((resolve,reject) => {
      tx.oncomplete = resolve;
      tx.onabort = () => reject(tx.error);
    });
    db.close();
  }, old);
  await p.reload();
  await p.locator("#note").waitFor();
  assert(await p.locator("#save").isDisabled());
  await go(p,"journal");
  assert.equal(await p.locator(".draft").count(), 0);
  assert.deepEqual(await profile(p), old);
  console.log("PASS legacy whitespace placeholder ignored without startup mutation");
}

module.exports = async (browser, base, allowed) => {
  for (const scenario of [URLs, drafts, legacy, ...["stay","leave","back"].map(route =>
    (context, base) => lesson(context, base, route))]) {
    const context = await browser.newContext();
    const errors = [];
    context.on("page", p => p.on("pageerror", e => errors.push(e.message)));
    await context.route("**/*", request => {
      const url = new URL(request.request().url());
      if (allowed.has(url.origin + url.pathname) && (!url.search || request.request().isNavigationRequest())) {
        return request.continue();
      }
      errors.push("unexpected request");
      return request.abort();
    });
    try {
      await scenario(context, base, allowed);
      assert.deepEqual(errors, []);
    } finally { await context.close(); }
  }
};
