// Run with the local Flask server on :8080. All observations are synthetic and every API call is blocked/mocked.
const { chromium } = require('playwright');
const assert = require('node:assert/strict');

const origin = 'http://127.0.0.1:8080';
const journalKey = 'terra.observations.v1';
const base = { type: 'plant', notes: 'Synthetic field note', date: '2024-03-13' };
const grid = 'terra-local-grid-v1', geo = 'terra-geo-v1';
const records = [
  { ...base, id: 'legacy-point', name: 'Legacy point', privacy: 'exact', location: { version: 1, space: grid, kind: 'point', x: 40, y: 50 } },
  { ...base, id: 'legacy-region', name: 'Legacy region', privacy: 'approximate', location: { version: 1, space: grid, kind: 'region', x1: 20, y1: 30, x2: 40, y2: 50 } },
  { ...base, id: 'real-point', name: 'Geographic point', privacy: 'exact', location: { version: 1, space: geo, kind: 'point', x: -122.41942, y: 37.77491 } },
  { ...base, id: 'real-region', name: 'Geographic region', privacy: 'approximate', location: { version: 1, space: geo, kind: 'region', x1: -122.6, y1: 37.6, x2: -122.3, y2: 37.9 } },
  { ...base, id: 'hidden', name: 'Hidden record', privacy: 'hidden', location: { version: 1, space: geo, kind: 'withheld' } },
  { ...base, id: 'no-spot', name: 'Missing location', privacy: 'exact' },
];

(async () => {
  const browser = await chromium.launch({ headless: true });
  try {
    const context = await browser.newContext({ serviceWorkers: 'block' });
    const outbound = [], posts = [], errors = [];
    await context.route('**/*', route => {
      const url = new URL(route.request().url());
      if (url.origin !== origin) { outbound.push(url.origin); return route.abort(); }
      if (url.pathname === '/api/inat/observations') { posts.push(url.pathname); return route.abort(); }
      if (url.pathname === '/api/agent/status') return route.fulfill({ json: { plantnet: false, inat_vision: false, species: false } });
      if (url.pathname.startsWith('/api/')) return route.abort();
      return route.continue();
    });
    await context.addInitScript(({ key, records }) => { localStorage.setItem(key, JSON.stringify(records)); }, { key: journalKey, records });
    const page = await context.newPage();
    page.on('pageerror', error => errors.push(error.message));
    await page.goto(origin + '/#journal');
    const cards = page.locator('#observation-list .observation-card');
    await page.waitForFunction(n => document.querySelectorAll('#observation-list .observation-card').length === n, records.length);
    const dialog = page.locator('#inat-preview');
    for (const [name, expected] of [
      ['Legacy point', /^Schematic map \(not geographic\) · no coordinates$/],
      ['Legacy region', /^Schematic map \(not geographic\) · no coordinates$/],
      ['Geographic point', /^Exact \(public\) · 37\.775, -122\.419 ±10 m$/],
      ['Geographic region', /^Obscured .* · 37\.750, -122\.450 ±[\d,]+ m$/],
      ['Hidden record', /^Private · no coordinates$/],
      ['Missing location', /^Exact \(public\) · no coordinates$/],
    ]) {
      const card = cards.filter({ has: page.getByRole('heading', { name, exact: true }) });
      await card.getByRole('button', { name: 'Post to iNaturalist', exact: true }).click();
      await dialog.waitFor({ state: 'visible' });
      const location = await dialog.locator('dt').filter({ hasText: /^Location$/ }).locator('xpath=following-sibling::dd[1]').textContent();
      assert.match(location, expected, name);
      await dialog.getByRole('button', { name: 'Got it' }).click();
      await dialog.waitFor({ state: 'hidden' });
    }
    assert.deepEqual(await page.evaluate(key => JSON.parse(localStorage.getItem(key)), journalKey), records, 'preview never changes stored records');
    assert.deepEqual(posts, [], 'preview never posts');
    assert.deepEqual(outbound, [], 'no outbound traffic allowed');
    assert.deepEqual(errors, []);
    await context.close();
    console.log('PASS: iNaturalist preview distinguishes schematic, real, hidden and missing locations; no posting or journal changes.');
  } finally { await browser.close(); }
})().catch(error => { console.error(error); process.exitCode = 1; });
