// Run against Flask on :8080. All external APIs are mocked; use synthetic photos and journal only.
const { chromium } = require('playwright');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const SF = fs.readFileSync(__dirname + '/test-fixtures/gps-sf.jpg');
const NOGPS = fs.readFileSync(__dirname + '/test-fixtures/nogps.jpg');
(async () => {
  const browser = await chromium.launch();
  try {
    const origin = 'http://127.0.0.1:8080', calls = [], errors = [];
    const context = await browser.newContext({ geolocation: { latitude: 37.8044, longitude: -122.2712 }, permissions: ['geolocation'] });
    await context.addInitScript(() => {
      const geo = navigator.geolocation.getCurrentPosition.bind(navigator.geolocation);
      window.geoRequests = 0;
      navigator.geolocation.getCurrentPosition = (...args) => { window.geoRequests++; return geo(...args); };
    });
    await context.route('**/*', route => {
      const url = new URL(route.request().url());
      if (url.origin !== origin) return route.abort();
      if (url.pathname === '/api/identify') { calls.push(url); return route.fulfill({ json: { results: [{ scientificName: 'Polystichum munitum', commonNames: ['Fern'], score: 0.8 }] } }); }
      if (url.pathname === '/api/species') { calls.push(url); return route.fulfill({ json: { gbif: { canonicalName: 'Polystichum munitum' } } }); }
      if (url.pathname === '/api/nearby') { calls.push(url); return route.fulfill({ json: { radiusKm: 10, common: [] } }); }
      return route.continue();
    });
    const page = await context.newPage();
    page.on('pageerror', e => errors.push(e.message));
    const drafts = () => page.evaluate(async () => {
      const req = indexedDB.open('terra-field', 1);
      const db = await new Promise((resolve, reject) => { req.onsuccess = () => resolve(req.result); req.onerror = reject; });
      const out = db.transaction('drafts').objectStore('drafts').getAll();
      const rows = await new Promise((resolve, reject) => { out.onsuccess = () => resolve(out.result); out.onerror = reject; });
      db.close();
      return rows.map(d => ({ ...d, photo: d.photo?.size, thumb: d.thumb?.size }));
    });
    const journal = () => page.evaluate(() => JSON.parse(localStorage.getItem('terra.observations.v1') || '[]'));
    const count = n => page.waitForFunction(n => document.querySelectorAll('.draft-card.ready').length === n && document.querySelectorAll('.draft-card').length === n, n, { timeout: 20000 });
    async function start(privacy, analysis = false, nearby = false, device = false) {
      await page.locator('#field-idle').waitFor();
      await page.selectOption('#field-privacy', privacy);
      for (const [id, enabled] of [['#field-analysis-consent', analysis], ['#field-nearby-consent', nearby], ['#field-device', device]]) await page.locator(id).setChecked(enabled);
      await page.click('#field-start'); await page.locator('#field-active').waitFor();
    }
    async function end() { await page.click('#field-end'); await page.locator('#field-idle').waitFor(); }
    async function capture(buffer, n) {
      await page.setInputFiles('#field-photos', { name: 'fixture.jpg', mimeType: 'image/jpeg', buffer });
      await count(n);
    }
    const card = id => page.locator(`.draft-card[data-draft="${id}"]`);
    await page.goto(origin + '/#record');
    await start('hidden', false, true, true); // even express nearby/device permission cannot override Hidden.
    await capture(SF, 1); await capture(NOGPS, 2);
    let rows = await drafts();
    assert.equal(rows.length, 2);
    assert.ok(rows.every(d => d.privacy === 'hidden' && d.location === null && d.photo > 0));
    assert.equal(await page.evaluate(() => window.geoRequests), 0);
    assert.equal(calls.length, 0);
    const hiddenId = rows[0].id;
    await end(); await start('exact');
    await page.reload(); await count(2);
    assert.equal(await card(hiddenId).locator('.draft-privacy').inputValue(), 'hidden');
    assert.match(await card(hiddenId).locator('.draft-meta').textContent(), /Location hidden/);
    assert.doesNotMatch(await card(hiddenId).textContent(), /37\.775|-122\.419|Common near here/);
    assert.equal(calls.length, 0);

    // Local-only capture with GPS, even Exact, must not send it anywhere.
    await capture(SF, 3);
    rows = await drafts();
    const exact = rows.find(d => d.privacy === 'exact');
    assert.ok(exact.location && exact.photo > 0); assert.equal(calls.length, 0);
    await card(exact.id).locator('.draft-privacy').selectOption('hidden');
    await page.waitForFunction(id => document.querySelector(`[data-draft="${id}"] .draft-meta`)?.textContent.includes('Location hidden'), exact.id);
    await end(); await page.reload(); await count(3);
    assert.equal(await card(exact.id).locator('.draft-privacy').inputValue(), 'hidden');
    assert.equal(calls.length, 0);

    // Failed storage leaves the draft and original evidence; reload and retry saves exactly once.
    await page.evaluate(() => {
      const put = IDBObjectStore.prototype.put;
      IDBObjectStore.prototype.put = function(...args) {
        if (this.name === 'photos') throw new DOMException('simulated full storage', 'QuotaExceededError');
        return put.apply(this, args);
      };
    });
    await card(hiddenId).locator('.draft-approve').click();
    await card(hiddenId).locator('.draft-status').filter({ hasText: "Photo couldn't be stored" }).waitFor();
    assert.equal((await journal()).length, 0); assert.ok((await drafts()).find(d => d.id === hiddenId).photo > 0);
    await page.reload(); await count(3);
    // A journal write failure occurs after staging the photo; retry reuses its stable ID.
    await page.evaluate(() => {
      const setItem = Storage.prototype.setItem;
      Storage.prototype.setItem = function(key, ...args) {
        if (key === 'terra.observations.v1') throw new DOMException('simulated journal quota', 'QuotaExceededError');
        return setItem.call(this, key, ...args);
      };
    });
    await card(hiddenId).locator('.draft-approve').click();
    await card(hiddenId).locator('.draft-status').filter({ hasText: "Couldn't save to your journal" }).waitFor();
    assert.equal((await journal()).length, 0);
    assert.ok((await drafts()).find(d => d.id === hiddenId).photo > 0);
    assert.equal(await page.evaluate(id => TerraPhotos.forObservation(id).then(p => p.length), hiddenId), 1);
    await page.reload(); await count(3);
    // A cleanup error after both stores commit must also retain the draft, without duplicates.
    await page.evaluate(() => {
      const remove = IDBObjectStore.prototype.delete;
      IDBObjectStore.prototype.delete = function(...args) {
        if (this.name === 'drafts') throw new DOMException('simulated cleanup failure', 'UnknownError');
        return remove.apply(this, args);
      };
    });
    await card(hiddenId).locator('.draft-approve').click();
    await card(hiddenId).locator('.draft-status').filter({ hasText: "draft cleanup failed" }).waitFor();
    assert.equal((await journal()).filter(r => r.id === hiddenId).length, 1);
    assert.ok((await drafts()).find(d => d.id === hiddenId).photo > 0);
    await page.reload(); await count(3);
    await card(hiddenId).locator('.draft-approve').click(); await count(2);
    assert.equal((await journal()).filter(r => r.id === hiddenId).length, 1);
    assert.equal(await page.evaluate(id => TerraPhotos.forObservation(id).then(p => p.length), hiddenId), 1);

    // Full-form handoff: a pre-existing global preference must not override field consent.
    await page.evaluate(() => localStorage.setItem('terra.agent.v1', JSON.stringify({ version: 1, auto: true })));
    await page.reload(); await count(2);
    assert.equal(await page.locator('#agent-auto').isChecked(), true);
    await card(exact.id).locator('.draft-edit').click();
    await page.waitForFunction(id => TerraField.editingId() === id, exact.id);
    await page.uncheck('#save-photos'); await page.click('#save-button');
    await page.locator('#form-error').filter({ hasText: 'Keep the field photo' }).waitFor();
    assert.equal((await drafts()).length, 2); assert.equal((await journal()).length, 1);
    await page.check('#save-photos');
    await page.evaluate(() => {
      const put = IDBObjectStore.prototype.put;
      IDBObjectStore.prototype.put = function(...args) {
        if (this.name === 'photos') throw new DOMException('simulated full storage', 'QuotaExceededError');
        return put.apply(this, args);
      };
    });
    await page.click('#save-button');
    await page.locator('#form-error').filter({ hasText: "Photo couldn't be stored" }).waitFor();
    assert.equal((await journal()).length, 1); assert.ok((await drafts()).find(d => d.id === exact.id).photo > 0);
    await page.reload(); await count(2);
    await card(exact.id).locator('.draft-edit').click();
    await page.waitForFunction(id => TerraField.editingId() === id, exact.id);
    await page.click('#save-button'); await count(1);
    assert.equal((await journal()).filter(r => r.id === exact.id).length, 1);
    assert.equal(await page.evaluate(id => TerraPhotos.forObservation(id).then(p => p.length), exact.id), 1);
    assert.equal(calls.length, 0);

    // Independent consent: analysis-only, then nearby-only; coordinates rounded to tenths.
    await start('hidden', true); await capture(SF, 2);
    assert.deepEqual(calls.map(u => u.pathname), ['/api/identify', '/api/species']);
    await end(); calls.length = 0;
    await start('approximate', false, true); await capture(SF, 3);
    assert.deepEqual(calls.map(u => u.pathname), ['/api/nearby']);
    assert.equal(calls[0].searchParams.get('lat'), '37.8');
    assert.equal(calls[0].searchParams.get('lon'), '-122.4');
    await end();
    // Simulate an inherited queued GPS draft without consent or a per-draft privacy field.
    // Its raw historical GPS stays in storage but is neither rendered nor used externally.
    const inherited = (await drafts()).find(d => d.privacy === 'approximate');
    assert.ok(inherited?.location);
    await page.evaluate(async id => {
      const req = indexedDB.open('terra-field', 1);
      const db = await new Promise((resolve, reject) => { req.onsuccess = () => resolve(req.result); req.onerror = reject; });
      await new Promise((resolve, reject) => {
        const tx = db.transaction('drafts', 'readwrite'), store = tx.objectStore('drafts'), get = store.get(id);
        get.onsuccess = () => {
          const d = get.result;
          delete d.privacy; delete d.analysisConsent; delete d.nearbyConsent;
          d.status = 'queued'; store.put(d);
        };
        tx.oncomplete = resolve; tx.onerror = reject;
      });
      db.close();
    }, inherited.id);
    calls.length = 0;
    await page.reload(); await count(3);
    assert.equal(calls.length, 0);
    assert.equal(await card(inherited.id).locator('.draft-privacy').inputValue(), 'hidden');
    assert.match(await card(inherited.id).locator('.draft-meta').textContent(), /Location hidden/);
    assert.deepEqual((await drafts()).find(d => d.id === inherited.id).location, inherited.location);
    assert.deepEqual(errors, []);
    console.log('PASS: field privacy and consent isolation; hidden GPS/device suppression, persisted privacy, independent consent, photo storage failure and retry in both approval paths.');
  } finally { await browser.close(); }
})().catch(e => { console.error(e); process.exitCode = 1; });
