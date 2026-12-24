// Regression for Sprint 01.6 review findings. No real user data or outbound requests.
const { chromium } = require('playwright');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const photo = fs.readFileSync(__dirname + '/test-fixtures/gps-sf.jpg');
(async () => {
  const browser = await chromium.launch();
  try {
    const origin = 'http://127.0.0.1:8080', errors = [], outbound = [];
    const context = await browser.newContext();
    await context.addInitScript(() => localStorage.setItem('terra.map.v1', JSON.stringify({base:'outline'})));
    await context.route('**/*', route => {
      const u = new URL(route.request().url());
      if (u.origin !== origin) { outbound.push(u.href); return route.abort(); }
      if (['/api/identify','/api/species','/api/nearby'].includes(u.pathname)) { outbound.push(u.href); return route.abort(); }
      return route.continue();
    });
    const page = await context.newPage();
    page.on('pageerror', e => errors.push(e.message));
    const journal = () => page.evaluate(() => JSON.parse(localStorage.getItem('terra.observations.v1') || '[]'));
    const drafts = () => page.evaluate(async () => {
      const req = indexedDB.open('terra-field', 1);
      const db = await new Promise((resolve, reject) => { req.onsuccess = () => resolve(req.result); req.onerror = reject; });
      const get = db.transaction('drafts').objectStore('drafts').getAll();
      const rows = await new Promise((resolve, reject) => { get.onsuccess = () => resolve(get.result); get.onerror = reject; });
      db.close(); return rows.map(d => ({ ...d, photo: d.photo?.size, thumb: d.thumb?.size }));
    });
    const photos = id => page.evaluate(id => TerraPhotos.forObservation(id).then(rows => rows.map(r => ({ id: r.id, fieldAttempt: r.fieldAttempt, bytes: r.full.size, savedAt: r.savedAt }))), id);
    const card = id => page.locator(`.draft-card[data-draft="${id}"]`);
    const count = n => page.waitForFunction(n => document.querySelectorAll('.draft-card.ready').length === n && document.querySelectorAll('.draft-card').length === n, n);
    async function capture(n) {
      const before = new Set((await drafts()).map(d => d.id));
      await page.setInputFiles('#field-photos', {name:'fixture.jpg',mimeType:'image/jpeg',buffer:photo});
      await count(n);
      return (await drafts()).find(d => !before.has(d.id)).id;
    }
    async function failJournal() {
      await page.evaluate(() => {
        window.originalSetItem = Storage.prototype.setItem;
        Storage.prototype.setItem = function(key, ...args) {
          if (key === 'terra.observations.v1') throw new DOMException('simulated quota', 'QuotaExceededError');
          return window.originalSetItem.call(this, key, ...args);
        };
      });
    }
    const restoreJournal = () => page.evaluate(() => { Storage.prototype.setItem = window.originalSetItem; });
    await page.goto(origin + '/#record');
    await page.selectOption('#field-privacy', 'hidden');
    await page.click('#field-start'); await page.locator('#field-active').waitFor();
    // 1. Pause the first photo encode; edit the live form while it is suspended.
    // Hold the first EXIF read until the active group changes.
    await page.evaluate(() => {
      const read = Blob.prototype.arrayBuffer;
      Blob.prototype.arrayBuffer = function() {
        Blob.prototype.arrayBuffer = read;
        return new Promise(resolve => { window.resumeExif = () => resolve(read.call(this)); });
      };
    });
    const ingestion = capture(1);
    await page.waitForFunction(() => !!window.resumeExif);
    await page.selectOption('#field-group-active', 'fungus');
    await page.evaluate(() => window.resumeExif());
    const first = await ingestion;
    assert.equal((await drafts()).find(d => d.id === first).group, 'plant', 'group at file selection');
    assert.equal(await page.inputValue('#field-group-active'), 'fungus');
    await page.selectOption('#field-group-active', 'plant');
    await card(first).locator('.draft-edit').click();
    await page.waitForFunction(id => TerraField.editingId() === id, first);
    await page.fill('#notes', 'earlier notes');
    await page.evaluate(() => {
      const original = HTMLCanvasElement.prototype.toBlob;
      HTMLCanvasElement.prototype.toBlob = function(cb, ...args) {
        HTMLCanvasElement.prototype.toBlob = original;
        original.call(this, blob => { window.releasePhoto = () => cb(blob); }, ...args);
      };
    });
    await page.click('#save-button');
    await page.waitForFunction(() => typeof window.releasePhoto === 'function');
    await page.fill('#notes', 'newer notes typed during photo storage');
    await page.fill('#name', 'Updated observation');
    // A second cooperating tab cannot discard a draft during the first tab's save.
    const second = await context.newPage();
    await second.goto(origin + '/#record');
    await second.locator(`[data-draft="${first}"] .draft-delete`).click();
    await second.locator(`[data-draft="${first}"] .draft-status`).filter({hasText:'busy'}).waitFor();
    await second.close();
    await page.evaluate(() => window.releasePhoto());
    await page.locator('#form-error').filter({hasText:'latest form edits'}).waitFor();
    assert.equal(await page.inputValue('#notes'), 'newer notes typed during photo storage');
    assert.equal(await page.inputValue('#name'), 'Updated observation');
    assert.equal((await journal()).length, 0);
    assert.equal((await drafts()).length, 1);
    assert.equal((await photos(first)).length, 1);
    await page.click('#save-button'); await count(0);
    assert.equal((await journal()).find(r=>r.id===first).notes, 'newer notes typed during photo storage');
    assert.equal((await journal()).find(r=>r.id===first).name, 'Updated observation');
    assert.equal((await photos(first)).length, 1);
    const firstEvidence = await photos(first);

    // 2. A journal write failure leaves a staged photo. Discard must delete that
    // row before removing the draft, preserve other journal evidence, and retry safely.
    const discarded = await capture(1);
    await failJournal();
    await card(discarded).locator('.draft-approve').click();
    await card(discarded).locator('.draft-status').filter({hasText:"Couldn't save to your journal"}).waitFor();
    assert.equal((await journal()).some(r=>r.id===discarded),false);
    assert.equal((await photos(discarded)).length,1);
    await restoreJournal();
    await page.evaluate(() => {
      const old = IDBObjectStore.prototype.delete;
      window.restoreDelete = () => { IDBObjectStore.prototype.delete = old; };
      IDBObjectStore.prototype.delete = function(...args) {
        if (this.name === 'photos') throw new DOMException('simulated cleanup failure','UnknownError');
        return old.apply(this,args);
      };
    });
    await card(discarded).locator('.draft-delete').click();
    await card(discarded).locator('.draft-status').filter({hasText:"Couldn't safely discard"}).waitFor();
    assert.equal((await drafts()).length,1); assert.equal((await photos(discarded)).length,1);
    await page.evaluate(() => window.restoreDelete());
    // Unreadable storage must not be interpreted as no references.
    const raw = await page.evaluate(() => { const raw = localStorage.getItem('terra.observations.v1'); localStorage.setItem('terra.observations.v1','corrupt'); return raw; });
    await card(discarded).locator('.draft-delete').click();
    await card(discarded).locator('.draft-status').filter({hasText:"Couldn't safely discard"}).waitFor();
    assert.equal((await photos(discarded)).length,1); assert.equal((await drafts()).length,1);
    await page.evaluate(raw => localStorage.setItem('terra.observations.v1',raw),raw);
    await card(discarded).locator('.draft-delete').click(); await count(0);
    assert.equal((await photos(discarded)).length,0);
    assert.deepEqual(await photos(first),firstEvidence);

    // Historical staging: older builds have no attempt marker. Discard only when
    // the stored photo exactly matches the original draft's re-encoded evidence.
    const legacy = await capture(1);
    await page.evaluate(async id => {
      const req = indexedDB.open('terra-field',1);
      const db = await new Promise((resolve,reject)=>{req.onsuccess=()=>resolve(req.result);req.onerror=reject;});
      const get = db.transaction('drafts').objectStore('drafts').get(id);
      const draft = await new Promise((resolve,reject)=>{get.onsuccess=()=>resolve(get.result);get.onerror=reject;});
      db.close(); await TerraPhotos.save(id,[draft.photo]);
    },legacy);
    assert.equal((await photos(legacy))[0].fieldAttempt,undefined);
    await card(legacy).locator('.draft-delete').click(); await count(0);
    assert.equal((await photos(legacy)).length,0);

    // An explicit discard of a legacy draft with a journal record (including Trash)
    // must never remove referenced evidence. Seed only a synthetic interrupted copy.
    const trashId = await capture(1);
    await page.evaluate(async id => {
      const req = indexedDB.open('terra-field',1);
      const db = await new Promise((resolve,reject)=>{req.onsuccess=()=>resolve(req.result);req.onerror=reject;});
      const get = db.transaction('drafts').objectStore('drafts').get(id);
      const draft = await new Promise((resolve,reject)=>{get.onsuccess=()=>resolve(get.result);get.onerror=reject;});
      db.close(); await TerraPhotos.save(id,[draft.photo]);
      const record=TerraField.toRecord(draft,{id,name:'Historical record',group:draft.group,notes:'Keep evidence',privacy:'hidden',today:TerraData.today(),GEO:TerraData.GEO,GEO_CELL:TerraData.GEO_CELL});
      if(!TerraJournal.add({...record,deletedAt:new Date().toISOString()})) throw Error('fixture journal add failed');
    },trashId);
    const trashEvidence = await photos(trashId);
    await card(trashId).locator('.draft-delete').click(); await count(0);
    assert.deepEqual(await photos(trashId),trashEvidence);
    assert.ok((await journal()).find(r=>r.id===trashId).deletedAt);

    // 3. Full-form save commits edits not reflected in inbox, then draft deletion fails.
    // Retry after reload must be cleanup-only, not recreate or overwrite the evidence.
    const recovered = await capture(1);
    await card(recovered).locator('.draft-edit').click();
    await page.waitForFunction(id => TerraField.editingId() === id, recovered);
    await page.fill('#notes','Full form edits survive interrupted cleanup');
    await page.fill('#name','Detailed field record');
    await page.evaluate(() => {
      const old = IDBObjectStore.prototype.delete;
      IDBObjectStore.prototype.delete = function(...args) {
        if (this.name === 'drafts') throw new DOMException('simulated cleanup failure','UnknownError');
        return old.apply(this,args);
      };
    });
    await page.click('#save-button');
    await page.locator('#field-status').filter({hasText:'draft cleanup failed'}).waitFor();
    assert.equal((await journal()).find(r=>r.id===recovered).notes,'Full form edits survive interrupted cleanup');
    assert.equal((await drafts()).length,1);
    const saved = (await journal()).find(r=>r.id===recovered), evidence = await photos(recovered);
    assert.ok(evidence[0].fieldAttempt);
    await page.reload(); await count(1);
    assert.match(await card(recovered).locator('.draft-approve').textContent(), /Finish saved draft cleanup/);
    // A missing/mismatched marker cannot authorize cleanup, even with the same
    // journal ID; retain the draft until the original row is restored.
    await page.evaluate(async id => {
      const req = indexedDB.open('terra-photos',1);
      const db = await new Promise((resolve,reject)=>{req.onsuccess=()=>resolve(req.result);req.onerror=reject;});
      await new Promise((resolve,reject)=>{
        const tx=db.transaction('photos','readwrite'), store=tx.objectStore('photos'), get=store.get(id+':0');
        get.onsuccess=()=>{ const row=get.result; window.originalEvidence=row; store.put({...row,fieldAttempt:'different-attempt'}); };
        tx.oncomplete=resolve; tx.onerror=reject;
      }); db.close();
    },recovered);
    await card(recovered).locator('.draft-approve').click();
    await card(recovered).locator('.draft-status').filter({hasText:'evidence cannot be verified'}).waitFor();
    assert.ok((await drafts()).find(d=>d.id===recovered));
    await page.evaluate(async () => {
      const req=indexedDB.open('terra-photos',1);
      const db=await new Promise((resolve,reject)=>{req.onsuccess=()=>resolve(req.result);req.onerror=reject;});
      await new Promise((resolve,reject)=>{ const tx=db.transaction('photos','readwrite'); tx.objectStore('photos').put(window.originalEvidence); tx.oncomplete=resolve; tx.onerror=reject; });
      db.close();
    });
    // A photo write or journal rewrite during cleanup would now fail.
    await failJournal();
    await page.evaluate(() => {
      const old = IDBObjectStore.prototype.put;
      IDBObjectStore.prototype.put = function(...args) {
        if (this.name === 'photos') throw new Error('cleanup must not write photos');
        return old.apply(this,args);
      };
    });
    await card(recovered).locator('.draft-approve').click(); await count(0);
    assert.deepEqual((await journal()).find(r=>r.id===recovered),saved);
    assert.deepEqual(await photos(recovered),evidence);
    assert.deepEqual(await photos(first),firstEvidence);
    assert.equal((await journal()).length,3);
    assert.deepEqual(await photos(trashId),trashEvidence);
    assert.deepEqual(outbound,[]);
    assert.deepEqual(errors,[]);
    console.log('PASS: interrupted field saves preserve new form edits; cross-tab draft lock; safe discard and retry of staged photos; corrupt-journal guard; full-form cleanup-only recovery with unchanged evidence.');
  } finally { await browser.close(); }
})().catch(e=>{console.error(e);process.exitCode=1;});
