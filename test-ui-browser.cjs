// Start python server.py, then run node test-ui-browser.cjs (Playwright test-only).
const assert = require('node:assert/strict');
require('./test-screens.cjs');
const { chromium } = require('playwright');

(async () => {
  const browser = await chromium.launch({ headless: true });
  try {
    const context = await browser.newContext({ acceptDownloads: true });
    const errors = [], network = [];
    const origin = 'http://127.0.0.1:8080';
    await context.route('**/*', route => {
      const url = route.request().url();
      if (url.startsWith(origin + '/') || url.startsWith('blob:')) return route.continue();
      network.push(url); return route.abort();
    });
    await context.addInitScript(() => {
      window.outbound = [];
      for (const api of ['fetch', 'XMLHttpRequest', 'WebSocket', 'EventSource']) {
        window[api] = function () { window.outbound.push(api); throw Error('No network API expected'); };
      }
      navigator.sendBeacon = () => { window.outbound.push('sendBeacon'); return false; };
      navigator.geolocation.getCurrentPosition = () => { window.outbound.push('GPS'); };
      navigator.geolocation.watchPosition = () => { window.outbound.push('GPS watch'); };
    });
    const page = await context.newPage();
    page.on('pageerror', error => errors.push(error.message));
    await page.goto(origin);
    const storage = () => page.evaluate(() => ({ local: { ...localStorage }, session: { ...sessionStorage } }));
    const initial = await storage();
    // Checks what is on screen right now, without opening another screen first.
    const onScreen = selector => page.locator(selector).first().evaluate(el => el.checkVisibility());
    assert.equal(await page.locator('#home').isVisible(), true);
    assert.equal(await onScreen('.map-legend'), false);
    assert.equal(await onScreen('.map-filters'), false);
    assert.equal(await page.locator('#demo-feed, #feed-tab, #profile-tab, #profile-link, .discovery-tabs').count(), 0);
    assert.equal(await page.locator('#discover #profile, #discover a, #discover [role=tab]').count(), 0);
    assert.equal(await page.locator('#discover').count(), 0, 'Redundant Discover section removed');
    assert.equal(await page.locator('#profile').evaluate(el => !el.closest('#discover')), true);
    assert.equal(await page.locator('.site-header a[href="#profile"]').count(), 1);
    const bottom = page.getByRole('navigation', { name: 'Primary', exact: true });
    const destinations = ['home', 'journal', 'record', 'map', 'profile'];
    assert.deepEqual(await bottom.locator('a span').allTextContents(), ['Home', 'Journal', 'Record', 'Map', 'Profile']);
    assert.deepEqual(await bottom.locator('a').evaluateAll(links => links.map(link => link.hash.slice(1))), destinations);
    assert.equal(await bottom.locator('svg[aria-hidden="true"][focusable="false"]').count(), 5, "Every destination has a matching line icon");
    assert.equal(await bottom.evaluate(el => !el.closest('main, header, #discover')), true);
    assert.match(await page.locator('meta[name="viewport"]').getAttribute('content'), /viewport-fit=cover/);
    const bottomRule = await page.evaluate(() => [...[...document.styleSheets].find(sheet => sheet.href?.endsWith('/styles.css')).cssRules].find(rule => rule.selectorText === '#bottom-navigation').cssText);
    for (const inset of ['bottom', 'left', 'right']) assert.ok(bottomRule.includes(`env(safe-area-inset-${inset})`));
    for (const label of ['Home', 'Journal', 'Record', 'Map', 'Profile']) {
      assert.equal(await bottom.getByRole('link', { name: label, exact: true }).isVisible(), true);
    }

    // Disclosure navigation uses native buttons/links, not an incomplete ARIA menu.
    const toggle = page.getByRole('button', { name: 'Navigation', exact: true });
    await toggle.focus(); await page.keyboard.press('Enter');
    assert.equal(await toggle.getAttribute('aria-expanded'), 'true');
    assert.deepEqual(await page.locator('#site-navigation a').evaluateAll(links => links.map(link => link.hash.slice(1))),
      ['home', 'journal', 'projects', 'record', 'photo', 'map', 'profile', 'terrarium', 'feed', 'genetics']);
    await page.keyboard.press('Tab');
    assert.equal(await page.locator('#site-navigation a').first().evaluate(el => el === document.activeElement), true);
    await page.keyboard.press('Escape');
    assert.equal(await toggle.getAttribute('aria-expanded'), 'false');
    assert.equal(await toggle.evaluate(el => el === document.activeElement), true);
    await page.keyboard.press('Space');
    await page.locator('#site-navigation').getByRole('link', { name: 'Map', exact: true }).click();
    // One screen at a time: Map replaces Home, and focus moves to the new screen's heading.
    assert.equal(await onScreen('#map'), true);
    assert.equal(await onScreen('#home'), false);
    assert.equal(await page.locator('#map-title').evaluate(el => el === document.activeElement), true);
    assert.equal(await toggle.getAttribute('aria-expanded'), 'false');
    assert.equal(await page.title(), 'Map · TERRA');
    assert.equal(await onScreen('#screen-back'), true);
    assert.equal(await page.locator('#screen-back').textContent(), '← Home');
    await toggle.click(); await page.locator('#map-title').click();
    assert.equal(await toggle.getAttribute('aria-expanded'), 'false');
    await toggle.click(); await page.locator('#site-navigation').getByRole('link', { name: 'Record a discovery', exact: true }).click();
    assert.equal(await page.locator('#form-title').evaluate(el => el === document.activeElement), true);
    assert.equal(await onScreen('#map'), false);
    await toggle.click(); await page.locator('#site-navigation a').last().focus();
    await page.keyboard.press('Tab');
    assert.equal(await toggle.getAttribute('aria-expanded'), 'false');

    // Native bottom links have visible labels, keyboard activation and one current destination.
    await bottom.locator('a[href="#map"]').focus();
    await page.keyboard.press('Tab');
    assert.equal(await bottom.locator('a[href="#profile"]').evaluate(el => el === document.activeElement), true);
    await page.keyboard.press('Enter');
    assert.equal(await onScreen('#profile'), true);
    assert.equal(await onScreen('.map-legend'), false);
    const headings = { home: '#page-title', journal: '#saved-title', record: '#form-title', map: '#map-title', profile: '#profile-title' };
    for (const id of destinations) {
      await bottom.locator(`a[href="#${id}"]`).click();
      assert.equal(await page.locator(headings[id]).evaluate(el => el === document.activeElement), true, id);
      assert.equal(await bottom.locator('[aria-current="page"]').count(), 1);
      assert.equal(await bottom.locator(`a[href="#${id}"]`).getAttribute('aria-current'), 'page');
      assert.equal(await page.evaluate(() => scrollY), 0, `${id} opens at the top`);
      if (id !== 'map') assert.equal(await onScreen('.map-legend'), false);
    }
    // Sub-screens highlight their parent tab and link back to it.
    await bottom.locator('a[href="#journal"]').click();
    await page.locator('.segmented a[href="#projects"]').first().click();
    assert.equal(await bottom.locator('a[href="#journal"]').getAttribute('aria-current'), 'page');
    assert.equal(await page.locator('#screen-back').textContent(), '← Journal');
    assert.equal(await onScreen('#projects-title'), true);
    assert.equal(await onScreen('#saved-title'), false);
    // Older deep links still land on the right screen.
    await page.goto(origin + '/#form-title');
    assert.equal(await onScreen('#form-title'), true);
    assert.equal(await bottom.locator('a[href="#record"]').getAttribute('aria-current'), 'page');
    await page.goto(origin + '/#genetic-title');
    assert.equal(await onScreen('#genetic-data'), true);
    assert.equal(await bottom.locator('[aria-current]').count(), 0, 'Menu-only screens have no tab');
    // Back/forward and direct links retain the right screen and current indicator.
    await page.goBack();
    assert.equal(await bottom.locator('a[href="#record"]').getAttribute('aria-current'), 'page');
    assert.equal(await onScreen('#form-title'), true);
    await page.goForward();
    assert.equal(await onScreen('#genetic-data'), true);
    // The back link mirrors the browser's back button after in-app navigation.
    await bottom.locator('a[href="#journal"]').click();
    await page.locator('.segmented a[href="#projects"]').first().click();
    await page.click('#screen-back');
    await page.waitForFunction(() => location.hash === '#journal');
    assert.equal(await onScreen('#saved-title'), true);
    await bottom.locator('a[href="#map"]').click();
    // A real, zoomable map with one pin per example. Streets is the default style; tiles are answered
    // with blank images by the test helper, so the street layer counts as loaded.
    await page.waitForFunction(() => document.querySelectorAll('#map-view .leaflet-marker-icon').length === 7);
    await page.waitForFunction(() => document.querySelectorAll('#map-view .leaflet-tile-loaded').length > 0);
    assert.ok(global.terraTileRequests.some(url => url.startsWith('https://tile.openstreetmap.org/')));
    assert.deepEqual(await page.locator('#map-view .basemap-switch button').allTextContents(), ['Streets', 'Terrain', 'Outline']);
    assert.equal(await page.locator('#map-view .basemap-switch [aria-pressed="true"]').textContent(), 'Streets');
    assert.match(await page.locator('#map-street-note').textContent(), /Streets map from OpenStreetMap/);
    const pins = page.locator('#map-view .leaflet-marker-icon');
    assert.equal(await pins.first().getAttribute('role'), 'button');
    assert.match(await pins.first().getAttribute('aria-label'), /near/);
    await pins.first().focus(); await page.keyboard.press('Enter');
    assert.match(await page.locator('.map-popup').textContent(), /Near .+\./);
    await page.locator('#map .more > summary').click();
    assert.match(await page.locator('.map-legend').textContent(), /Green:.*natural setting.*Yellow:.*cultivated setting.*Red:.*for-sale listing, never an observation/s);
    assert.equal(await page.locator('.map-legend').isVisible(), true);
    assert.equal(await page.locator('#demo-map .demo-card').count(), 6);
    assert.equal(await page.locator('#demo-map .sale').count(), 0);
    const icons = await page.locator('#demo-map .organism-icon').allTextContents();
    assert.deepEqual(icons, ['🍄', '🌿', '🐦', '🐍', '🐁', '🐞']);
    for (const marker of await page.locator('#demo-map .demo-card').all()) {
      assert.match(await marker.textContent(), /DEMO OBSERVATION/);
      assert.equal(await marker.locator('.organism-icon').getAttribute('aria-hidden'), 'true');
    }
    assert.equal(await page.locator('#demo-listings .sale').count(), 1);
    assert.match(await page.locator('#demo-listings').textContent(), /FOR-SALE LISTING · NOT AN OBSERVATION/);
    assert.equal(await page.locator('#demo-listings a, #demo-listings button').count(), 0);
    assert.equal(new Set(await page.locator('#demo-map .natural, #demo-map .cultivated, #demo-listings .sale').evaluateAll(els => els.map(el => getComputedStyle(el).borderLeftColor))).size, 3);
    assert.deepEqual(await page.evaluate(() => window.outbound), []);
    // Search bar with a Filters popover, like iNaturalist. Organism and setting chips combine with AND.
    const visibleCards = list => page.locator(`#${list} .demo-card:visible`).count();
    const chip = (name, value) => page.locator(`#map-filter-panel input[name="map-${name}"][value="${value}"]`);
    const filters = page.locator('#map-filters-toggle');
    assert.equal(await page.locator('#map-filter-panel').isVisible(), false);
    await filters.click();
    assert.equal(await filters.getAttribute('aria-expanded'), 'true');
    assert.equal(await chip('organism', 'fungus').evaluate(el => el === document.activeElement), true);
    for (const [purpose, observations, listings] of [['natural', 4, 0], ['cultivated', 2, 0], ['sale', 0, 1]]) {
      await chip('purpose', purpose).check();
      assert.equal(await visibleCards('demo-map'), observations);
      assert.equal(await visibleCards('demo-listings'), listings);
      assert.equal(await pins.count(), observations + listings, 'Pins follow the filters');
      await chip('purpose', purpose).uncheck();
    }
    for (const category of ['fungus', 'plant', 'bird', 'reptile', 'mammal', 'insect']) {
      await chip('organism', category).check();
      assert.equal(await visibleCards('demo-map'), 1);
      assert.equal(await visibleCards('demo-listings'), category === 'plant' ? 1 : 0);
      await chip('organism', category).uncheck();
    }
    await chip('organism', 'fungus').check(); await chip('organism', 'plant').check();
    await chip('purpose', 'natural').check(); await chip('purpose', 'cultivated').check();
    assert.equal(await visibleCards('demo-map'), 2);
    assert.equal(await page.locator('#map-filter-count').textContent(), '4');
    assert.match(await page.locator('#map-selected').textContent(), /natural, cultivated.*fungus, plant/);
    await page.keyboard.press('Escape');
    assert.equal(await page.locator('#map-filter-panel').isVisible(), false);
    assert.equal(await filters.evaluate(el => el === document.activeElement), true);
    // Active filters show as removable chips under the search bar.
    assert.deepEqual(await page.locator('#map-active .active-chip').evaluateAll(els => els.map(el => el.getAttribute('aria-label'))),
      ['Remove filter: 🍄 Mushroom', 'Remove filter: 🌿 Plant', 'Remove filter: Natural setting', 'Remove filter: Cultivated / garden']);
    await page.getByRole('button', { name: 'Remove filter: Cultivated / garden' }).click();
    assert.equal(await visibleCards('demo-map'), 1);
    // Search matches names, groups and places, and combines with the filters.
    await page.fill('#map-query', 'woodland');
    assert.equal(await visibleCards('demo-map'), 1);
    await page.fill('#map-query', 'garden');
    assert.equal(await page.locator('#map-empty').isVisible(), true);
    assert.match(await page.locator('#map-results').textContent(), /0 example observations and 0 for-sale listings/);
    await page.locator('#map-empty button').click();
    assert.equal(await page.locator('#map-query').inputValue(), '');
    await page.fill('#map-query', 'GARDEN');
    assert.equal(await visibleCards('demo-map'), 2, 'Search ignores case');
    assert.equal(await page.locator('#map-active .active-chip').count(), 1);
    await page.fill('#map-query', 'Muir');
    assert.equal(await visibleCards('demo-map'), 1, 'Search matches places');
    await filters.click(); await page.locator('#map-reset').click();
    assert.equal(await visibleCards('demo-map'), 6);
    assert.equal(await page.locator('#map-query').inputValue(), '');
    assert.equal(await page.locator('#map-active .active-chip').count(), 0);
    assert.equal(await page.locator('#map-filter-count').isVisible(), false);
    await page.click('#map-filters-done');
    // Map styles: Terrain loads topographic tiles, Outline uses only the bundled data, and the choice is remembered.
    global.terraTileRequests.length = 0;
    await page.locator('#map-view .basemap-switch button', { hasText: 'Terrain' }).click();
    await page.waitForFunction(() => /Terrain map from OpenTopoMap/.test(document.getElementById('map-street-note').textContent));
    assert.ok(global.terraTileRequests.some(url => /^https:\/\/[abc]\.tile\.opentopomap\.org\//.test(url)));
    assert.equal(JSON.parse(await page.evaluate(() => localStorage.getItem('terra.map.v1'))).base, 'terrain');
    await page.locator('#map-view .basemap-switch button', { hasText: 'Outline' }).click();
    await page.waitForFunction(() => document.querySelector('#map-view .leaflet-overlay-pane path'));
    assert.equal(await page.locator('#map-view .leaflet-tile').count(), 0, 'Outline uses no map images');
    global.terraTileRequests.length = 0;
    await page.reload(); await page.waitForFunction(() => document.querySelectorAll('#map-view .leaflet-marker-icon').length === 7);
    assert.equal(await page.locator('#map-view .basemap-switch [aria-pressed="true"]').textContent(), 'Outline');
    assert.deepEqual(global.terraTileRequests, [], 'Outline choice is remembered and loads no map images');
    await page.evaluate(() => localStorage.removeItem('terra.map.v1'));
    network.length = 0;
    await page.evaluate(() => { location.hash = 'home'; });
    await page.waitForFunction(() => !document.getElementById('home').hidden);
    assert.equal(await onScreen('.map-legend'), false);
    assert.equal(await onScreen('.map-filters'), false);
    await page.goto(origin + '/#feed');
    assert.equal(await page.locator('#feed').isVisible(), true);
    assert.equal(await onScreen('#map'), false);
    assert.match(await page.locator('#feed').textContent(), /Demo.*Not published.*fictional.*nobody is notified/is);
    assert.equal(await page.locator('#feed-samples > li').count(), 5);
    assert.equal(await bottom.locator('[aria-current]').count(), 0, 'Feed is a menu-only preview');

    // Profile now reads the journal; metadata persistence is covered in the next-UI suite.
    await toggle.click();
    await page.locator('#site-navigation a[href="#profile"]').click();
    assert.equal(await page.locator('#profile').isVisible(), true);
    assert.equal(await page.locator('#profile-title').evaluate(el => el === document.activeElement), true);
    assert.match(await page.locator('#profile-help').textContent(), /no upload, account sync or real follows/);
    assert.equal(await onScreen('.map-legend'), false);
    assert.equal(await onScreen('.map-filters'), false);
    assert.deepEqual(await storage(), initial);
    await page.goto(origin + '/#home');

    // Both forms start with a single native dropdown. All other location fields
    // are hidden, disabled, unnamed (absent from FormData), and empty.
    for (const prefix of ['identify', 'discovery']) {
      const fieldset = page.locator(`#${prefix}-location`);
      await page.evaluate(prefix => TerraScreens.show(prefix === 'identify' ? 'photo' : 'record'), prefix);
      assert.equal(await fieldset.locator('select:visible, input:visible').count(), 1);
      const select = (key, value) => page.selectOption(`#${prefix}-${key}`, value);
      const value = key => page.locator(`#${prefix}-${key}`).inputValue();
      const literal = '<img src=x onerror="window.injected=true">';
      await page.locator(`#${prefix}-context`).focus();
      await page.keyboard.press('n'); await page.keyboard.press('Enter');
      await select('context', 'natural');
      assert.equal(await page.locator(`#${prefix}-setting`).isVisible(), false, 'Natural habitat field removed');
      await select('region', 'North America'); await select('precision', 'city');
      await page.fill(`#${prefix}-country`, 'Canada'); await page.fill(`#${prefix}-state`, 'Ontario');
      await page.fill(`#${prefix}-city`, 'Private locality');
      await select('precision', 'state');
      assert.equal(await value('city'), '');
      assert.equal(await page.locator(`#${prefix}-city`).isDisabled(), true);
      await select('region', 'Europe');
      for (const key of ['precision', 'country', 'state', 'city']) assert.equal(await value(key), '');
      await select('context', 'cultivated');
      for (const key of ['setting', 'region', 'precision', 'country', 'state', 'city']) assert.equal(await value(key), '');
      assert.match(await page.locator(`#${prefix}-setting-label`).textContent(), /Garden/);
      await page.fill(`#${prefix}-setting`, 'Raised bed');
      await select('context', 'broad');
      assert.equal(await value('setting'), '');
      assert.equal(await page.locator(`#${prefix}-setting`).isVisible(), false);
      await select('region', 'Asia'); await select('precision', 'city');
      await page.fill(`#${prefix}-city`, 'Temporary city');
      await select('context', '');
      assert.equal(await fieldset.locator('select:visible, input:visible').count(), 1);
      for (const key of ['setting', 'region', 'precision', 'country', 'state', 'city']) {
        assert.equal(await value(key), '');
        assert.equal(await page.locator(`#${prefix}-${key}`).isDisabled(), true);
      }
      assert.equal(await fieldset.locator('img').count(), 0);
      assert.equal(await page.evaluate(() => window.injected), undefined);
      assert.equal(await page.evaluate(prefix => {
        const form = document.getElementById(prefix === 'identify' ? 'identification-form' : 'observation-form');
        return [...new FormData(form).keys()].some(key => /context|setting|region|precision|country|state|city/.test(key));
      }, prefix), false);
    }
    assert.deepEqual(await storage(), initial);

    // Confirmed photo handoff carries only active context; changing context
    // invalidates mock results and reset retains an independent discovery draft.
    await page.selectOption('#identify-group', 'plant');
    await page.setInputFiles('#identify-files', { name: 'sample.png', mimeType: 'image/png', buffer: Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aT1cAAAAASUVORK5CYII=', 'base64') });
    await page.waitForFunction(() => [...document.querySelectorAll('#identify-previews img')].every(img => img.complete && img.naturalWidth));
    await page.locator('#identify-previews select').selectOption('Leaf');
    await page.fill('#identify-date', '2024-02-29');
    await page.selectOption('#identify-context', 'natural');
    assert.equal(await page.locator('#identify-setting').isVisible(), false);
    await page.getByRole('button', { name: /Analyze — show MOCK/ }).click();
    await page.selectOption('#identify-context', 'cultivated');
    assert.equal(await page.locator('#identify-output').isVisible(), false);
    assert.equal(await page.locator('#identify-setting').inputValue(), '');
    await page.fill('#identify-setting', 'Temporary greenhouse');
    await page.selectOption('#identify-region', 'Europe');
    await page.selectOption('#identify-precision', 'city');
    await page.fill('#identify-city', 'Temporary locality');
    await page.getByRole('button', { name: /Analyze — show MOCK/ }).click();
    await page.locator('#identify-candidates button').first().click();
    await page.selectOption('#privacy', 'exact'); await page.fill('#notes', 'Keep my notes');
    page.once('dialog', dialog => dialog.accept());
    await page.click('#identify-record');
    assert.equal(await page.locator('#discovery-context').inputValue(), 'cultivated');
    assert.equal(await page.locator('#discovery-setting').inputValue(), 'Temporary greenhouse');
    assert.equal(await page.locator('#discovery-city').inputValue(), 'Temporary locality');
    assert.equal(await page.locator('#privacy').inputValue(), 'exact');
    await page.click('#identify-reset');
    assert.equal(await page.locator('#discovery-city').inputValue(), 'Temporary locality');
    assert.equal(await page.locator('#identify-context-fields').isVisible(), false);
    await page.evaluate(() => TerraMaps.observation.select(20, 20));
    await page.click('#save-button');
    await page.waitForFunction(() => !document.querySelector('#observation-form').hasAttribute('aria-busy'));
    const records = await page.evaluate(() => JSON.parse(localStorage.getItem('terra.observations.v1')));
    assert.equal(records.length, 1);
    assert.deepEqual(Object.keys(records[0]).sort(), ['date', 'id', 'location', 'name', 'notes', 'privacy', 'type']);
    assert.equal(records[0].notes, 'Keep my notes'); assert.equal(records[0].privacy, 'exact');
    assert.equal(await page.locator('#discovery-context-fields').isVisible(), false);
    const downloadPromise = page.waitForEvent('download'); await page.click('#export-button');
    const download = await downloadPromise;
    const fs = require('node:fs/promises');
    const exported = await fs.readFile(await download.path(), 'utf8');
    assert.doesNotMatch(exported, /Temporary greenhouse|Temporary locality|cultivated|"context"|"city"/);
    assert.equal(await page.locator('#demo-map .demo-card').count(), 6);
    assert.doesNotMatch((await page.locator('#demo-map, #profile').allTextContents()).join(' '), /Keep my notes/);

    // Profile displays the authoritative journal name/date, not private notes/location.
    const savedStorage = await storage();
    await bottom.locator('a[href="#profile"]').click();
    assert.match(await page.locator('#profile-observations').textContent(), /Common dandelion/);
    assert.deepEqual(await storage(), savedStorage);
    assert.doesNotMatch(await page.locator('#profile-observations').textContent(), /Keep my notes/);

    // Populated conditional fields, all panels and the open menu fit narrow screens.
    for (const width of [320, 390, 768, 1280]) {
      await page.setViewportSize({ width, height: 900 });
      await page.selectOption('#discovery-context', 'natural');
      await page.selectOption('#discovery-region', 'North America');
      await page.selectOption('#discovery-precision', 'city');
      await page.fill('#discovery-city', 'A long temporary locality label');
      for (const id of destinations) {
        await bottom.locator(`a[href="#${id}"]`).click(); await toggle.click();
        assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true, `${width}px ${id}`);
        await page.keyboard.press('Escape');
        const layout = await bottom.evaluate(el => {
          const rect = el.getBoundingClientRect();
          return { bottom: rect.bottom, height: rect.height, position: getComputedStyle(el).position,
            padding: parseFloat(getComputedStyle(document.body).paddingBottom),
            scrollPadding: parseFloat(getComputedStyle(document.documentElement).scrollPaddingBottom),
            links: [...el.querySelectorAll('a')].map(a => { const r = a.getBoundingClientRect(); return { width: r.width, height: r.height, left: r.left, right: r.right, top: r.top, bottom: r.bottom }; }) };
        });
        assert.equal(layout.position, 'fixed');
        assert.equal(layout.bottom, 900);
        assert.ok(layout.padding >= layout.height + 16);
        assert.ok(layout.scrollPadding >= layout.height + 16);
        for (const link of layout.links) {
          assert.ok(link.width >= 44 && link.height >= 44);
          assert.ok(link.left >= 0 && link.right <= width && link.top >= 0 && link.bottom <= 900);
        }
      }
      // The last control can scroll completely above the persistent bar.
      const lastControl = page.locator('#genetic-data button').last();
      await lastControl.focus();
      await page.evaluate(() => window.scrollTo(0, document.documentElement.scrollHeight));
      assert.ok((await lastControl.boundingBox()).y + (await lastControl.boundingBox()).height <= (await bottom.boundingBox()).y);
      // Also exercise enlarged text; ResizeObserver must reserve wrapped bar height.
      await bottom.evaluate(el => el.querySelectorAll('a').forEach(a => { a.style.fontSize = '24px'; }));
      await page.waitForFunction(() => Math.abs(parseFloat(getComputedStyle(document.body).paddingBottom) - document.getElementById('bottom-navigation').getBoundingClientRect().height - 16) < 1);
      assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true);
      await bottom.evaluate(el => el.querySelectorAll('a').forEach(a => { a.style.fontSize = ''; }));
      await page.waitForFunction(() => Math.abs(parseFloat(getComputedStyle(document.body).paddingBottom) - document.getElementById('bottom-navigation').getBoundingClientRect().height - 16) < 1);
    }
    // Short phone and landscape viewports keep every destination onscreen too.
    for (const [width, height] of [[390, 568], [844, 390]]) {
      await page.setViewportSize({ width, height });
      const bar = await bottom.boundingBox();
      assert.ok(bar.y >= 0 && bar.y + bar.height === height);
      for (const link of await bottom.locator('a').all()) {
        const rect = await link.boundingBox();
        assert.ok(rect.y >= 0 && rect.y + rect.height <= height);
      }
      assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true);
    }
    // Dynamic controls keep unique IDs and explicit accessible labels.
    assert.equal(await page.evaluate(() => {
      const ids = [...document.querySelectorAll('[id]')].map(el => el.id);
      return ids.length === new Set(ids).size && [...document.querySelectorAll('label[for]')].every(el => document.getElementById(el.htmlFor));
    }), true);
    assert.deepEqual(await page.evaluate(() => window.outbound), []);
    await page.evaluate(() => window.dispatchEvent(new Event('pagehide')));
    assert.equal(await page.locator('#discovery-context').inputValue(), '');
    assert.equal(await page.locator('#discovery-city').inputValue(), '');
    assert.equal(await page.locator('#profile-observations li').count(), 1);
    assert.deepEqual(await storage(), savedStorage);
    await page.reload();
    assert.equal(await page.locator('#discovery-context-fields').isVisible(), false);
    assert.deepEqual(await page.evaluate(() => window.outbound), []);
    assert.deepEqual(errors, []); assert.deepEqual(network, []);
    await context.close();
    console.log('PASS: native context disclosure/clearing, setting handoff/nonpersistence/export/reset, five-tab one-screen navigation/hash/history/focus/spacing, Map-only legend/combined filters/empty/reset, journal-backed local Profile, icons/sale separation, labels/mobile, no GPS or network.');
  } finally { await browser.close(); }
})().catch(error => { console.error(error); process.exitCode = 1; });
