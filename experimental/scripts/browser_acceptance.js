const { chromium } = require('/opt/npm-tools/node_modules/playwright');
const fs = require('fs'); const BASE = 'http://localhost:8191/';
const VP = { desktop: { width: 1440, height: 900 }, tablet: { width: 820, height: 1180 }, mobile: { width: 375, height: 812 } };
const Q = 'What setback and FAA or FDOT requirements apply to a heliport, and who should we consult about going from 2 pads and 4 chargers to 4 pads and 8 chargers?';
(async () => {
  const browser = await chromium.launch({ args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist', '--enable-webgl'] });
  const all = {};
  for (const [name, vp] of Object.entries(VP)) { if (process.env.ONLY && process.env.ONLY !== name) continue;
    const R = all[name] = { errors: [] };
    const ctx = await browser.newContext({ viewport: vp, acceptDownloads: true, deviceScaleFactor: 1, hasTouch: name !== 'desktop', isMobile: name === 'mobile' });
    const page = await ctx.newPage(); page.on('pageerror', e => R.errors.push('pageerror: ' + e.message.slice(0, 200))); page.on('console', m => { if (m.type() === 'error') R.errors.push('console: ' + m.text().slice(0, 200)); });
    const shot = async n => page.screenshot({ path: `/tmp/shots/${name}_${n}.png` });
    await page.goto(BASE, { waitUntil: 'load' }); await page.waitForTimeout(4000); await shot('01_load');
    R.map = await page.evaluate(() => ({ canvases: document.querySelectorAll('canvas').length, cesium: !!document.querySelector('.cesium-widget'), foot: (document.getElementById('foot') || {}).textContent?.slice(0, 160), overflowX: document.documentElement.scrollWidth > innerWidth + 1, title: document.title }));
    R.fabVisible = await page.locator('#ask-open').isVisible(); R.fabBox = await page.locator('#ask-open').boundingBox();
    await page.locator('#ask-open').click({timeout:8000}).catch(async e=>{R.clickFail=await page.evaluate(()=>{const f=document.getElementById('ask-open');const r=f.getBoundingClientRect();const e=document.elementFromPoint(r.x+r.width/2,r.y+r.height/2);return {r:[r.x,r.y,r.width,r.height],hit:e.outerHTML.slice(0,200),vw:innerWidth,vh:innerHeight}});console.log(name,JSON.stringify(R.clickFail));await shot('00_clickfail');throw e}); await page.waitForTimeout(500); await shot('02_panel_open');
    R.panelBox = await page.locator('#ask-panel').boundingBox(); R.panelInViewport = R.panelBox && R.panelBox.x >= 0 && R.panelBox.y >= 0 && R.panelBox.x + R.panelBox.width <= vp.width + 1 && R.panelBox.y + R.panelBox.height <= vp.height + 1;
    await page.evaluate(() => { S.sel.lat = null; S.sel.lon = null; S.sel.jurisdiction = 'Palm Beach'; S.assume.pads = 4; S.assume.charging_units = 8; S.base = { a: { pads: 2, charging_units: 4, terminal: true } }; });
    await page.waitForTimeout(700); R.scenarioLine = await page.locator('.ask-sc').innerText();
    await page.locator('#ask-panel textarea').fill(Q); await page.locator('#ask-panel .ask-btn').first().click();
    await page.waitForSelector('#ask-panel .ask-sec', { timeout: 60000 }); await page.waitForTimeout(500); await shot('03_answer');
    const body = () => page.locator('#ask-panel .ask-body').innerText();
    R.answerText = (await body()).slice(0, 2500); R.chips = await page.locator('#ask-panel .ask-chip').allInnerTexts();
    R.hasP135 = await page.locator('#ask-panel button.ask-link', { hasText: 'pbc_article4 p.135' }).count();
    await page.locator('#ask-panel button.ask-link', { hasText: 'pbc_article4 p.135' }).first().click(); await page.waitForSelector('#ask-panel .ask-pg mark, #ask-panel .ask-pg', { timeout: 10000 }); await page.waitForTimeout(300);
    R.pageView = await page.locator('#ask-panel .ask-pg').first().innerText(); await page.locator('#ask-panel .ask-pg').first().scrollIntoViewIfNeeded(); await shot('04_source_page');
    // stale
    await page.evaluate(() => { S.assume.charging_units = 2; }); await page.waitForTimeout(900); await shot('05_stale');
    R.staleBanner = await page.locator('#ask-panel [role=alert]').first().innerText().catch(() => null);
    R.passportDisabled = await page.locator('#ask-panel button:has-text("Passport")').evaluateAll(bs => bs.map(b => b.disabled));
    // re-ask
    await page.locator('#ask-panel .ask-btn', { hasText: 'Re-ask' }).click(); await page.waitForFunction(() => !document.querySelector('#ask-panel [role=alert]') && document.querySelector('#ask-panel .ask-sec'), null, { timeout: 60000 }); await shot('06_reasked');
    R.freshText = (await body()).slice(0,800); R.freshNoStale = !(await page.locator('#ask-panel [role=alert]').count());
    // passport download
    const [dl] = await Promise.all([page.waitForEvent('download', { timeout: 10000 }), page.locator('#ask-panel button:has-text("Passport (Markdown)")').click()]);
    const pth = `/tmp/shots/${name}_passport.md`; await dl.saveAs(pth); R.passport = { filename: dl.suggestedFilename(), bytes: fs.statSync(pth).size, head: fs.readFileSync(pth, 'utf8').slice(0, 400) };
    // SunTrax abstention
    await page.evaluate(() => { S.sel = { lat: 28.10376, lon: -81.88522, jurisdiction: 'Palm Beach' }; }); await page.locator('#ask-panel textarea').fill('What could delay a vertiport near SunTrax?'); await page.locator('#ask-panel .ask-btn').first().click();
    await page.waitForFunction(() => /abstaining/i.test(document.querySelector('#ask-panel .ask-body').innerText), null, { timeout: 60000 }); await shot('07_suntrax_gap'); R.sunGap = (await body()).slice(0, 600);
    // unsupported jurisdiction
    await page.evaluate(() => { S.sel = { lat: null, lon: null, jurisdiction: 'Atlantis' }; }); await page.locator('#ask-panel textarea').fill('Can a vertiport go here?'); await page.locator('#ask-panel .ask-btn').first().click(); await page.waitForTimeout(1500); await shot('08_unsupported'); R.unsupported = (await body()).slice(0, 400);
    // provider states via intercepted responses (mocked network, real UI)
    await page.evaluate(() => { S.sel = { lat: null, lon: null, jurisdiction: 'Palm Beach' }; });
    for (const [tag, fulfil] of [['429', { status: 429, contentType: 'application/json', body: JSON.stringify({ error: 'too many requests' }) }], ['500', { status: 500, contentType: 'application/json', body: JSON.stringify({ error: 'internal error' }) }]]) {
      await page.route('**/api/lab/answer', r => r.fulfill(fulfil)); await page.locator('#ask-panel textarea').fill(Q); await page.locator('#ask-panel .ask-btn').first().click(); await page.waitForTimeout(1200); R['state_' + tag] = (await page.locator('#ask-panel .ask-bad').allInnerTexts()).join(' | '); await shot('09_state_' + tag); await page.unroute('**/api/lab/answer');
    }
    // quota/provider unavailable: take the real answer and alter only the synthesis block
    await page.route('**/api/lab/answer', async r => { const resp = await r.fetch(); const j = await resp.json(); j.synthesis = { status: 'unavailable', reason: 'visitor_hourly_limit', notice: 'Per-visitor hourly limit reached. The deterministic results above are unaffected.' }; r.fulfill({ response: resp, json: j }); });
    await page.locator('#ask-panel .ask-btn').first().click(); await page.waitForFunction(() => /limit/i.test(document.querySelector('#ask-panel .ask-body').innerText), null, { timeout: 60000 }); R.state_quota = (await page.locator('#ask-panel .ask-warn').allInnerTexts()).join(' | '); await shot('10_state_quota'); await page.unroute('**/api/lab/answer');
    // offline
    await ctx.setOffline(true); await page.locator('#ask-panel .ask-btn').first().click(); await page.waitForTimeout(1500); R.state_offline = (await page.locator('#ask-panel .ask-bad').allInnerTexts()).join(' | '); await shot('11_state_offline'); await ctx.setOffline(false);
    R.finalOverflowX = await page.evaluate(() => document.documentElement.scrollWidth > innerWidth + 1);
    await page.locator('#ask-panel .ask-x').click(); await page.waitForTimeout(300); R.panelClosed = await page.locator('#ask-panel').isHidden(); await shot('12_closed');
    await ctx.close();
  }
  await browser.close(); fs.writeFileSync('/tmp/shots/results.json', JSON.stringify(all, null, 1)); console.log('done');
})().catch(e => { console.error(e.stack); process.exit(1); });
