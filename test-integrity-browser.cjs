// Regression cases from the PR #33 integration review. No external requests.
const { test, before, after } = require('node:test');
const assert = require('node:assert/strict');
const { chromium } = require('playwright');
const fs = require('node:fs');
const origin = 'http://127.0.0.1:8080';
const photo = { name: 'field.jpg', mimeType: 'image/jpeg', buffer: fs.readFileSync('test-fixtures/gps-sf.jpg') };
let browser;
before(async () => { browser = await chromium.launch(); });
after(async () => { await browser?.close(); });

async function setup(t) {
  const context = await browser.newContext();
  t.after(() => context.close());
  const tiles = [];
  await context.route('**/*', r => {
    const url = new URL(r.request().url());
    if (url.origin === origin) return r.continue();
    tiles.push(url.href);
    return r.fulfill({ contentType: 'image/jpeg', body: photo.buffer });
  });
  async function tab() {
    const page = await context.newPage();
    await page.goto(origin + '/#record');
    return page;
  }
  const a = await tab();
  async function capture() {
    await a.selectOption('#field-privacy', 'exact');
    await a.click('#field-start');
    await a.waitForSelector('#field-active');
    await a.setInputFiles('#field-photos', photo);
    await a.waitForSelector('.draft-card.ready');
  }
  return { a, tab, tiles, capture, context };
}

const drafts = page => page.evaluate(async () => {
  const db = await new Promise(resolve => {
    const open = indexedDB.open('terra-field');
    open.onsuccess = () => resolve(open.result);
  });
  const req = db.transaction('drafts').objectStore('drafts').getAll();
  return new Promise(resolve => {
    req.onsuccess = () => { db.close(); resolve(req.result.map(d => [d.privacy, d.notes, d.typedName])); };
  });
});
const journal = page => page.evaluate(() => JSON.parse(localStorage.getItem('terra.observations.v1') || '[]'));
async function settle(page) {
  await page.evaluate(async () => { if (TerraField.flushEdits) await TerraField.flushEdits(); });
  return drafts(page);
}

for (const action of ['hide', 'discard']) test('stale edit after ' + action, async t => {
  const { a, tab, capture } = await setup(t);
  await capture();
  const b = await tab();
  await b.waitForSelector('.draft-card.ready');
  if (action === 'hide') {
    await a.selectOption('.draft-privacy', 'hidden');
    await a.waitForFunction(() => document.querySelector('.draft-meta').textContent.includes('Location hidden'));
  } else {
    await a.click('.draft-delete');
    await a.waitForSelector('.draft-card', { state: 'detached' });
  }
  const prior = await drafts(a);
  await b.fill('.draft-notes', 'stale note');
  assert.deepEqual(await settle(b), prior);
  assert.match(await b.textContent('.draft-status'), /changed|discarded/i);
  assert.equal(await b.inputValue('.draft-notes'), 'stale note');
});

test('simultaneous editing detects a conflict', async t => {
  const { a, tab, capture } = await setup(t);
  await capture();
  const b = await tab();
  await b.waitForSelector('.draft-card.ready');
  await Promise.all([a.fill('.draft-notes','one'), b.fill('.draft-notes','two')]);
  await Promise.all([settle(a),settle(b)]);
  const warnings = await Promise.all([a.textContent('.draft-status'), b.textContent('.draft-status')]);
  assert.equal(warnings.filter(s => /changed/i.test(s)).length, 1);
  assert.ok(['one','two'].includes((await drafts(a))[0][1]));
});

test('recover from repeated quota failures without losing unsaved edits', async t => {
  const { a, capture } = await setup(t);
  await capture();
  await a.evaluate(() => {
    const put = IDBObjectStore.prototype.put;
    window.restorePut = () => { IDBObjectStore.prototype.put = put; };
    IDBObjectStore.prototype.put = function(...args) {
      if (this.name === 'drafts') throw new DOMException('full','QuotaExceededError');
      return put.apply(this,args);
    };
  });
  await a.fill('.draft-notes','local text');
  await settle(a);
  assert.match(await a.textContent('.draft-status'), /unsaved/i);
  await a.fill('.draft-name','Oak');
  await a.selectOption('.draft-privacy','hidden');
  await settle(a);
  await a.evaluate(() => TerraField.reload());
  assert.equal(await a.inputValue('.draft-notes'),'local text');
  assert.equal(await a.inputValue('.draft-privacy'),'hidden');
  await a.click('.draft-retry'); await settle(a);
  assert.match(await a.textContent('.draft-status'), /unsaved/i);
  await a.evaluate(() => window.restorePut());
  await a.click('.draft-retry');
  assert.deepEqual(await settle(a), [['hidden','local text','Oak']]);
  await a.reload();
  await a.waitForSelector('.draft-card.ready');
  assert.equal(await a.inputValue('.draft-notes'),'local text');
});

test('stale discard cannot remove another tab’s newer notes', async t => {
  const { a, tab, capture } = await setup(t);
  await capture();
  const b = await tab();
  await b.waitForSelector('.draft-card.ready');
  await a.fill('.draft-notes', 'keep this');
  await settle(a);
  await b.click('.draft-delete');
  await b.locator('.draft-status').filter({hasText:'changed'}).waitFor();
  assert.equal((await drafts(a))[0][1],'keep this');
});

test('aborted transaction retains text and retries in order', async t => {
  const { a, capture } = await setup(t);
  await capture();
  await a.evaluate(() => {
    const put = IDBObjectStore.prototype.put;
    IDBObjectStore.prototype.put = function(...args) {
      const req = put.apply(this,args);
      if (this.name === 'drafts') {
        IDBObjectStore.prototype.put = put;
        this.transaction.abort();
      }
      return req;
    };
  });
  await a.fill('.draft-notes','interrupted');
  assert.notEqual((await settle(a))[0][1],'interrupted');
  assert.match(await a.textContent('.draft-status'),/unsaved/i);
  await a.click('.draft-retry');
  await settle(a);
  await a.evaluate(() => {
    const input = document.querySelector('.draft-notes');
    for (const text of ['first','second','last']) {
      input.value = text;
      input.dispatchEvent(new Event('input'));
    }
  });
  assert.equal((await settle(a))[0][1],'last');
});

test('private picker never inherits public map tile consent', async t => {
  const { a, capture, tiles } = await setup(t);
  await capture();
  await a.waitForLoadState('networkidle');
  tiles.length = 0;
  await a.click('.draft-edit');
  await a.waitForFunction(() => Boolean(TerraField.editingId()));
  await a.waitForLoadState('networkidle');
  assert.deepEqual(tiles, []);
  await a.click('#observation-map [data-base="streets"]');
  await a.waitForLoadState('networkidle');
  assert.ok(tiles.some(url => url.startsWith('https://tile.openstreetmap.org/')));
});

async function prepare(a) {
  await a.fill('#name','Fern');
  await a.setInputFiles('#photo',photo);
  await a.evaluate(() => TerraMaps.observation.select(20,20,80,80));
}
test('project quota interruption leaves durable photos even after reload', async t => {
  const { a } = await setup(t);
  await a.evaluate(() => TerraScreens.reveal(document.querySelector('#project-title')));
  await a.fill('#project-title','Example');
  await a.click('#project-save');
  const id = await a.evaluate(() => {
    TerraScreens.reveal(document.querySelector('#name'));
    const set = Storage.prototype.setItem;
    Storage.prototype.setItem = function(key,value) {
      if (key === 'terra.projects.v1') throw Error('quota');
      return set.call(this,key,value);
    };
    return JSON.parse(localStorage.getItem('terra.projects.v1')).projects[0].id;
  });
  await a.selectOption('#discovery-project',id);
  await prepare(a);
  await a.click('#add-project-button');
  await a.locator('#form-error').filter({hasText:'project add failed'}).waitFor();
  await a.reload();
  const records = await journal(a);
  assert.equal(records.length,1);
  assert.equal(await a.evaluate(id => TerraPhotos.forObservation(id).then(r => r.length), records[0].id),1);
});

test('unchanged project retry reuses the saved record after receipt consumption', async t => {
  const { a } = await setup(t);
  await a.evaluate(() => TerraScreens.reveal(document.querySelector('#project-title')));
  await a.fill('#project-title','Example');
  await a.click('#project-save');
  const id = await a.evaluate(() => {
    TerraScreens.reveal(document.querySelector('#name'));
    const set = Storage.prototype.setItem;
    window.restoreProjectStorage = () => { Storage.prototype.setItem = set; };
    Storage.prototype.setItem = function(key,value) {
      if (key === 'terra.projects.v1') throw Error('quota');
      return set.call(this,key,value);
    };
    return JSON.parse(localStorage.getItem('terra.projects.v1')).projects[0].id;
  });
  await a.selectOption('#discovery-project',id);
  await prepare(a);
  await a.click('#add-project-button');
  await a.locator('#form-error').filter({hasText:'project add failed'}).waitFor();
  const [record] = await journal(a);
  assert.equal(await a.evaluate(id => TerraPhotos.forObservation(id).then(rows => rows.length === 1 && !rows[0].pending), record.id), true);
  await a.evaluate(() => window.restoreProjectStorage());
  await a.click('#add-project-button');
  await a.waitForFunction(() => document.querySelector('#status').textContent.includes('Added to the selected TERRA project'));
  assert.deepEqual(await journal(a), [record]);
  assert.equal(await a.evaluate(id => TerraPhotos.forObservation(id).then(rows => rows.length), record.id), 1);
});

test('ordinary save fails closed on photo storage failure, retries once', async t => {
  const { a } = await setup(t);
  await prepare(a);
  await a.evaluate(() => {
    const transaction = IDBDatabase.prototype.transaction;
    window.restorePhotos = () => { IDBDatabase.prototype.transaction = transaction; };
    IDBDatabase.prototype.transaction = function(...args) {
      if (this.name === 'terra-photos' && args[1] === 'readwrite') throw new DOMException('full','QuotaExceededError');
      return transaction.apply(this,args);
    };
  });
  await a.click('#save-button');
  await a.waitForFunction(() => document.querySelector('#form-error').textContent || localStorage.getItem('terra.observations.v1'));
  assert.deepEqual(await journal(a),[]);
  await a.evaluate(() => window.restorePhotos());
  await a.click('#save-button');
  await a.waitForFunction(() => localStorage.getItem('terra.observations.v1'));
  assert.equal((await journal(a)).length,1);
});

test('all six transferred photos persist together', async t => {
  const { a } = await setup(t);
  const count = await a.evaluate(async bytes => {
    const file = new File([new Uint8Array(bytes)],'p.jpg',{type:'image/jpeg'});
    return TerraPhotos.save('six',Array(6).fill(file));
  }, [...photo.buffer]);
  assert.equal(count,6);
});

test('a journal interruption can recover staged evidence after reopening', async t => {
  const { a } = await setup(t);
  await prepare(a);
  await a.evaluate(() => {
    const set = Storage.prototype.setItem;
    Storage.prototype.setItem = function(key,value) {
      if (key === 'terra.observations.v1') throw Error('quota');
      return set.call(this,key,value);
    };
  });
  await a.click('#save-button');
  await a.locator('#form-error').filter({hasText:'saved'}).waitFor();
  assert.deepEqual(await journal(a), []);
  await a.reload();
  await a.evaluate(() => TerraScreens.reveal(document.querySelector('#observation-list')));
  await a.click('.recover-observation');
  await a.waitForFunction(() => localStorage.getItem('terra.observations.v1'));
  const records = await journal(a);
  assert.equal(records.length,1);
  assert.equal(await a.evaluate(id => TerraPhotos.forObservation(id).then(p => p.length),records[0].id),1);
  await a.reload();
  assert.equal((await journal(a)).length,1);
});

test('consumed recovery receipt cannot resurrect an expired record from another tab', async t => {
  const { a, tab } = await setup(t);
  const record = {id:'stale-recovery',name:'Fern',type:'plant',date:'2025-01-01',notes:'',privacy:'hidden'};
  await a.evaluate(async ({bytes, record}) => {
    const file = new File([new Uint8Array(bytes)], 'p.jpg', {type:'image/jpeg'});
    await TerraPhotos.save(record.id, [file], null, record);
  }, {bytes:[...photo.buffer], record});
  await a.reload();
  const b = await tab();
  for (const p of [a,b]) {
    await p.evaluate(() => TerraScreens.reveal(document.querySelector('#observation-list')));
    await p.locator('.recover-observation[data-id="stale-recovery"]').waitFor();
  }
  await a.click('.recover-observation[data-id="stale-recovery"]');
  await a.waitForFunction(async id => (await TerraPhotos.forObservation(id)).length === 1 &&
    !(await TerraPhotos.forObservation(id))[0].pending, record.id);
  assert.equal((await journal(a)).filter(r => r.id === record.id).length, 1);
  // Simulate expired Trash and an unavailable evidence-cleanup transaction.
  // Only synthetic test data is changed in this isolated browser context.
  await a.evaluate(id => {
    const key = 'terra.observations.v1';
    const existing = JSON.parse(localStorage.getItem(key));
    localStorage.setItem(key, JSON.stringify(existing.map(r => r.id === id ?
      {...r, deletedAt: '2020-01-01T00:00:00.000Z'} : r)));
    const remove = IDBObjectStore.prototype.delete;
    IDBObjectStore.prototype.delete = function(...args) {
      if (this.name === 'photos') { this.transaction.abort(); return; }
      return remove.apply(this, args);
    };
    TerraJournal.add({id:'unrelated',name:'Oak',type:'plant',date:'2025-01-01',notes:'',privacy:'hidden'});
  }, record.id);
  await a.waitForFunction(() => document.querySelector('#status').textContent.includes('expired photos could not'));
  await a.waitForFunction(id => !TerraJournal.fieldRecord(id), record.id);
  await a.waitForFunction(id => TerraPhotos.forObservation(id).then(rows => rows.length === 1), record.id);
  // The stale second tab has neither authorization nor a live receipt.
  await b.click('.recover-observation[data-id="stale-recovery"]');
  await b.waitForFunction(() => /recovered|could not recover/i.test(document.querySelector('#status').textContent));
  assert.equal((await journal(b)).some(r => r.id === record.id), false, 'consumed receipt must not resurrect the observation');
  assert.equal((await journal(b)).length, 1);
});

test('two recovery tabs can consume a receipt only once', async t => {
  const { a, tab } = await setup(t);
  const record = {id:'concurrent-recovery',name:'Fern',type:'plant',date:'2025-01-01',notes:'',privacy:'hidden'};
  await a.evaluate(async ({bytes, record}) => {
    const file = new File([new Uint8Array(bytes)], 'p.jpg', {type:'image/jpeg'});
    await TerraPhotos.save(record.id, [file], null, record);
  }, {bytes:[...photo.buffer], record});
  await a.reload();
  const b = await tab();
  for (const p of [a,b]) {
    await p.evaluate(() => TerraScreens.reveal(document.querySelector('#observation-list')));
    await p.locator('.recover-observation').waitFor();
  }
  await Promise.all([a,b].map(p => p.click('.recover-observation')));
  await Promise.all([a,b].map(p => p.waitForFunction(() => /recovered|could not recover/i.test(document.querySelector('#status').textContent))));
  const results = await Promise.all([a,b].map(p => p.textContent('#status')));
  assert.equal(results.filter(r => r.includes('photos recovered')).length, 1);
  assert.equal(results.filter(r => r.includes('Could not recover')).length, 1);
  assert.equal((await journal(a)).length, 1);
  assert.equal(await a.evaluate(id => TerraPhotos.forObservation(id).then(rows => rows[0].pending === undefined), record.id), true);
});

test('recovery rejects a receipt whose photo count changed after display', async t => {
  const { a } = await setup(t);
  const record = {id:'changed-receipt',name:'Fern',type:'plant',date:'2025-01-01',notes:'',privacy:'hidden'};
  await a.evaluate(async ({bytes, record}) => {
    const file = new File([new Uint8Array(bytes)], 'p.jpg', {type:'image/jpeg'});
    await TerraPhotos.save(record.id, [file], null, record);
  }, {bytes:[...photo.buffer], record});
  await a.reload();
  await a.evaluate(() => TerraScreens.reveal(document.querySelector('#observation-list')));
  await a.locator('.recover-observation').waitFor();
  await a.evaluate(id => new Promise((resolve,reject) => {
    const req = indexedDB.open('terra-photos');
    req.onsuccess = () => {
      const db = req.result, tx = db.transaction('photos','readwrite'), store = tx.objectStore('photos');
      const read = store.get(id + ':0');
      read.onsuccess = () => { const row = read.result; row.pending.count = 2; store.put(row); };
      tx.oncomplete = () => { db.close(); resolve(); };
      tx.onabort = tx.onerror = () => { db.close(); reject(tx.error); };
    };
    req.onerror = () => reject(req.error);
  }), record.id);
  await a.click('.recover-observation');
  await a.waitForFunction(() => /recovered|could not recover/i.test(document.querySelector('#status').textContent));
  assert.deepEqual(await journal(a), []);
  assert.match(await a.textContent('#status'), /could not recover/i);
  assert.equal(await a.evaluate(id => TerraPhotos.forObservation(id).then(rows => rows[0].pending.count), record.id), 2);
});

test('partial publication resumes attachments across reload and repeated retries', async t => {
  const { a, context } = await setup(t);
  await a.addInitScript(() => {
    window.TERRA_INAT_LIVE = true;
    localStorage.setItem('terra.inat.v1', JSON.stringify({token:'synthetic.test.only', saved:Date.now()}));
  });
  await a.reload();
  const calls = [];
  await context.route('**/api/inat/observations', r => {
    const body = r.request().postDataBuffer().toString('latin1');
    const fields = JSON.parse(body.match(/name="observation"\r\n\r\n(\{.*?\})\r\n/s)[1]);
    calls.push([fields.resumeId, (body.match(/name="photos"/g) || []).length]);
    return r.fulfill({ json: { id:93, url:'https://www.inaturalist.org/observations/93',
      photos: calls.length === 2 ? 0 : 1, partial: calls.length < 3 } });
  });
  await a.evaluate(async bytes => {
    const file = new File([new Uint8Array(bytes)],'p.jpg',{type:'image/jpeg'});
    await TerraPhotos.save('sample',[file,file]);
    TerraJournal.add({id:'sample',name:'Fern',type:'plant',date:'2025-01-01',notes:'',privacy:'hidden'});
  }, [...photo.buffer]);
  a.on('dialog', d => d.accept());
  const post = () => a.evaluate(() => TerraField.postToInat(TerraJournal.fieldRecord('sample')));
  await post();
  assert.equal((await journal(a))[0].inat.id,93);
  await a.reload();
  assert.match(await a.textContent('.card-inat-post'), /retry photos/i);
  await post(); await post(); await post();
  assert.deepEqual(calls, [[undefined,2],[93,1],[93,1]]);
  assert.equal(await a.locator('.card-inat-post').count(),0);
});

for (const fault of ['lost response','journal quota']) test('no duplicate creation after ' + fault, async t => {
  const { a, context } = await setup(t);
  let calls = 0;
  await context.route('**/api/inat/observations', r => {
    calls++;
    if (fault === 'lost response') return r.abort();
    return r.fulfill({json:{id:44,photos:0}});
  });
  await a.addInitScript(() => {
    window.TERRA_INAT_LIVE = true;
    localStorage.setItem('terra.inat.v1', JSON.stringify({token:'synthetic.test.only',saved:Date.now()}));
  });
  await a.reload();
  await a.evaluate(fault => {
    TerraJournal.add({id:'sample',name:'Fern',type:'plant',date:'2025-01-01',notes:'',privacy:'hidden'});
    if (fault === 'journal quota') {
      const set = Storage.prototype.setItem;
      Storage.prototype.setItem = function(key,value) {
        if (key === 'terra.observations.v1') throw Error('quota');
        return set.call(this,key,value);
      };
    }
  }, fault);
  const post = () => a.evaluate(() => TerraField.postToInat(TerraJournal.fieldRecord('sample')));
  await post();
  assert.equal((await journal(a))[0].inat,undefined);
  await a.reload();
  await post();
  assert.equal(calls,1);
  assert.equal((await journal(a))[0].inat?.id, fault === 'journal quota' ? 44 : undefined);
});

async function approveOnce(page) {
  await page.click('.draft-approve');
  await page.waitForSelector('.draft-card', { state: 'detached', timeout: 6000 });
  const rows = await journal(page);
  assert.equal(rows.length, 1);
  assert.equal(await page.evaluate(async id => (await TerraPhotos.forObservation(id)).length, rows[0].id), 1);
  return rows[0];
}

for (const selector of ['.draft-notes', '.draft-name']) test('focused conflict requires resolution ' + selector, async t => {
  const { a, tab, capture } = await setup(t);
  await capture();
  await a.fill(selector, 'original');
  await settle(a);
  const b = await tab();
  await b.focus(selector);
  await a.fill(selector, 'newer');
  await settle(a);
  await a.selectOption('.draft-privacy', 'hidden');
  await settle(a);
  await b.bringToFront();
  await b.focus(selector);
  await b.evaluate(() => TerraField.reload());
  assert.equal(await b.inputValue(selector), 'original');
  assert.equal(await b.isDisabled('.draft-approve'), true);
  assert.equal(await b.isDisabled('.draft-edit'), true);
  await b.evaluate(() => document.querySelector('#inbox-approve-all').click());
  assert.deepEqual(await journal(b), []);
  assert.equal((await drafts(b))[0][0], 'hidden');
  b.once('dialog', d => d.accept());
  await b.click('.draft-retry');
  await b.waitForSelector('.draft-retry', { state: 'detached' });
  assert.equal(await b.inputValue(selector), 'newer');
  assert.equal(await b.inputValue('.draft-privacy'), 'hidden');
  const row = await approveOnce(b);
  assert.equal(row[selector === '.draft-name' ? 'name' : 'notes'], 'newer');
  assert.equal(row.privacy, 'hidden');
});

async function pauseEvidence(page) {
  await page.evaluate(() => {
    const encode = HTMLCanvasElement.prototype.toBlob;
    HTMLCanvasElement.prototype.toBlob = function(cb, ...args) {
      HTMLCanvasElement.prototype.toBlob = encode;
      encode.call(this, blob => { window.releasePhoto = () => cb(blob); }, ...args);
    };
  });
  await page.click('.draft-approve');
  await page.waitForFunction(() => !!window.releasePhoto);
}

test('overlapping approvals commit one unchanged record and photo', async t => {
  const { a, tab, capture } = await setup(t);
  await capture();
  const b = await tab();
  await b.waitForSelector('.draft-card.ready');
  await pauseEvidence(a);
  await b.click('.draft-approve');
  await b.locator('.draft-status').filter({ hasText: 'busy' }).waitFor();
  assert.deepEqual(await journal(a), []);
  await a.evaluate(() => window.releasePhoto());
  await a.waitForSelector('.draft-card', { state: 'detached' });
  await b.click('.draft-approve');
  await b.waitForSelector('.draft-card', { state: 'detached' });
  const rows = await journal(b);
  assert.equal(rows.length, 1);
  assert.equal(await b.evaluate(async id => (await TerraPhotos.forObservation(id)).length, rows[0].id), 1);
});

test('revision change during evidence encoding blocks approval even for identical text', async t => {
  const { a, capture } = await setup(t);
  await capture();
  await pauseEvidence(a);
  // Simulate a writer outside Web Locks that changes and restores the same content.
  await advanceRevision(a);
  await a.evaluate(() => window.releasePhoto());
  await a.locator('.draft-status').filter({ hasText: 'kept' }).waitFor();
  assert.deepEqual(await journal(a), []);
  assert.equal((await drafts(a)).length, 1);
  await a.evaluate(() => TerraField.reload());
  await approveOnce(a);
});

test('approval waits for successful note persistence after quota recovery', async t => {
  const { a, capture } = await setup(t);
  await capture();
  await a.evaluate(() => {
    const put = IDBObjectStore.prototype.put;
    IDBObjectStore.prototype.put = function(...args) {
      if (this.name === 'drafts') {
        IDBObjectStore.prototype.put = put;
        throw new DOMException('full', 'QuotaExceededError');
      }
      return put.apply(this, args);
    };
  });
  await a.fill('.draft-notes', 'recover me');
  await settle(a);
  assert.equal(await a.isDisabled('.draft-approve'), true);
  assert.deepEqual(await journal(a), []);
  await a.click('.draft-retry');
  await a.waitForSelector('.draft-retry', { state: 'detached' });
  assert.equal((await settle(a))[0][1], 'recover me');
  assert.equal((await approveOnce(a)).notes, 'recover me');
});

test('a newer privacy revision blocks stale approval without a refresh', async t => {
  const { a, tab, capture } = await setup(t);
  await capture();
  const b = await tab();
  await b.waitForSelector('.draft-card.ready');
  await a.selectOption('.draft-privacy', 'hidden');
  await settle(a);
  await b.click('.draft-approve');
  await b.waitForSelector('.draft-retry');
  assert.equal(await b.isEnabled('.draft-retry'), true);
  assert.equal(await b.isDisabled('.draft-approve'), true);
  assert.deepEqual(await journal(b), []);
  assert.equal((await drafts(b))[0][0], 'hidden');
  b.once('dialog', d => d.accept());
  await b.click('.draft-retry');
  await b.waitForSelector('.draft-retry', { state: 'detached' });
  assert.equal((await approveOnce(b)).privacy, 'hidden');
});

test('cleanup cannot consume a newer revision with identical content', async t => {
  const { a, capture } = await setup(t);
  await capture();
  await a.evaluate(() => {
    const remove = IDBObjectStore.prototype.delete;
    IDBObjectStore.prototype.delete = function(...args) {
      if (this.name === 'drafts') {
        IDBObjectStore.prototype.delete = remove;
        throw Error('interrupted cleanup');
      }
      return remove.apply(this, args);
    };
  });
  await a.click('.draft-approve');
  await a.locator('.draft-status').filter({ hasText: 'cleanup failed' }).waitFor();
  const [saved] = await journal(a);
  assert.ok(saved.id);
  await advanceRevision(a);
  assert.equal(await a.evaluate(id => TerraField.finishSavedDraft(id).then(() => true, () => false), saved.id), false);
  assert.equal((await drafts(a)).length, 1);
  assert.deepEqual(await journal(a), [saved]);
});

async function advanceRevision(a) {
  await a.evaluate(() => new Promise((resolve, reject) => {
    const req = indexedDB.open('terra-field');
    req.onsuccess = () => {
      const db = req.result, tx = db.transaction('drafts', 'readwrite');
      const store = tx.objectStore('drafts'), read = store.getAll();
      read.onsuccess = () => {
        const d = read.result[0];
        store.put({ ...d, revision: (d.revision ?? 0) + 2 });
      };
      tx.oncomplete = () => { db.close(); resolve(); };
      tx.onabort = () => reject(tx.error);
    };
  }));
}

test('unchanged inbox refresh during encoding permits approval', async t => {
  const { a, capture } = await setup(t);
  await capture();
  await a.fill('.draft-notes', 'unchanged');
  await settle(a);
  await pauseEvidence(a);
  await a.evaluate(async () => {
    const card = document.querySelector('.draft-card');
    await TerraField.reload();
    if (card.isConnected) throw Error('Expected a replacement card');
    window.releasePhoto();
  });
  await a.waitForFunction(() => !document.querySelector('.draft-card') ||
    document.querySelector('.draft-approve')?.disabled === false);
  const rows = await journal(a);
  assert.equal(rows.length, 1);
  assert.equal(rows[0].notes, 'unchanged');
  assert.deepEqual(await drafts(a), []);
  assert.equal(await a.evaluate(async id => (await TerraPhotos.forObservation(id)).length, rows[0].id), 1);
});

test('stale approval cannot clean a newer receipt but its current owner can', async t => {
  const { a, tab, capture } = await setup(t);
  await capture();
  const b = await tab();
  await b.waitForSelector('.draft-card.ready');
  await a.fill('.draft-notes', 'newest');
  await settle(a);
  await a.evaluate(() => {
    const remove = IDBObjectStore.prototype.delete;
    IDBObjectStore.prototype.delete = function(...args) {
      if (this.name === 'drafts') {
        IDBObjectStore.prototype.delete = remove;
        throw Error('interrupted cleanup');
      }
      return remove.apply(this, args);
    };
  });
  await a.click('.draft-approve');
  await a.locator('.draft-status').filter({ hasText: 'cleanup failed' }).waitFor();
  const saved = await journal(a);
  assert.equal(saved[0].notes, 'newest');
  assert.equal(await b.inputValue('.draft-notes'), '');
  await b.click('.draft-approve');
  await b.waitForFunction(() => !document.querySelector('.draft-card') ||
    !!document.querySelector('.draft-status')?.textContent);
  assert.equal((await drafts(b)).length, 1);
  assert.match(await b.textContent('.draft-status'), /changed/i);
  assert.deepEqual(await journal(b), saved);
  assert.deepEqual(await approveOnce(a), saved[0]);
  assert.deepEqual(await drafts(a), []);
});

test('changed replacement card cannot commit the old approval snapshot', async t => {
  const { a, capture } = await setup(t);
  await capture();
  await pauseEvidence(a);
  await a.evaluate(async () => {
    await TerraField.reload();
    document.querySelector('.draft-notes').value = 'different';
    window.releasePhoto();
  });
  await a.locator('.draft-status').filter({ hasText: 'changed during photo storage' }).waitFor();
  assert.deepEqual(await journal(a), []);
  assert.equal((await drafts(a)).length, 1);
  assert.equal(await a.inputValue('.draft-notes'), 'different');
});
