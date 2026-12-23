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

test('private picker never inherits public map tile consent', async t => {
  const { a, capture, tiles } = await setup(t);
  await capture();
  await a.waitForLoadState('networkidle');
  tiles.length = 0;
  await a.click('.draft-edit');
  await a.waitForLoadState('networkidle');
  assert.deepEqual(tiles, []);
  await a.click('#observation-map [data-base="streets"]');
  await a.waitForLoadState('networkidle');
  assert.ok(tiles.some(url => url.startsWith('https://tile.openstreetmap.org/')));
});
