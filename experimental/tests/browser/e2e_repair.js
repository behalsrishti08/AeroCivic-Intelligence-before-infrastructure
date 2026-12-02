const { chromium } = require('/opt/npm-tools/node_modules/playwright');
const BASE = 'http://localhost:8191/', P = process.argv[2] || 'after', fs = require('fs');
const log = (...a) => console.log(...a);
(async () => {
  const browser = await chromium.launch({ args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
  const vp = process.argv[3] === 'mobile' ? { width: 390, height: 844 } : { width: 1440, height: 900 };
  const ctx = await browser.newContext({ viewport: vp, acceptDownloads: true }); const page = await ctx.newPage(); const errs = [], R = {};
  page.on('pageerror', e => errs.push('pageerror: ' + e.message.slice(0, 200)));
  page.on('console', m => { if (m.type() === 'error' && !/cesium|widgets\.css|favicon/i.test(m.text())) errs.push('console: ' + m.text().slice(0, 200)); });
  page.on('response', r => { if (r.status() >= 400 && !/vendor\/cesium|favicon/.test(r.url())) errs.push('HTTP ' + r.status() + ' ' + r.url()); });
  const shot = async (n, full) => page.screenshot({ path: `/tmp/shots/${P}_${n}.png`, fullPage: !!full });
  const cur = () => page.evaluate(() => { const b = document.querySelector('#st-side button[aria-current="step"]'); return b && b.dataset.stage; });
  await page.goto(BASE, { waitUntil: 'load' }); await page.waitForTimeout(2500); await shot('00_welcome');
  // 1 Explore
  await page.locator('.wl-card').first().click(); await page.waitForTimeout(6000); R.explore_cur = await cur(); await shot('01_explore');
  R.airspace = await page.evaluate(() => { const t = document.body.innerText; const i = t.search(/Charted airspace|Controlled airspace/); return i < 0 ? null : t.slice(i, i + 420); });
  R.classA_as_site = await page.evaluate(() => /Controlled airspace\s*Class A\b/.test(document.body.innerText));
  // 2 Design
  await page.locator('#st-side button[data-stage="design"]').click(); await page.waitForTimeout(2000); R.design_cur = await cur(); R.assume = await page.evaluate(() => Object.assign({}, S.assume)); await shot('02_design');
  // 3 Investigate: insufficient configuration (1 pad, grid 1 MW, 250 kWh)
  await page.evaluate(() => window.AeroShell.setScenario({ assumptions: { pads: 1, charging_units: 2 } })); await page.waitForTimeout(800);
  await page.locator('#qi-card input[aria-label="Grid capacity you assume (MW)"]').fill('1'); await page.locator('#qi-card input[aria-label="Energy per aircraft charge (kWh)"]').fill('250');
  await page.locator('#qi-card .qi-go').click(); await page.waitForSelector('#qi-card .qi-answer', { timeout: 60000 }); await page.waitForTimeout(800);
  R.inv_cur = await cur(); const qt = await page.locator('#qi-card').innerText(); fs.writeFileSync(`/tmp/shots/${P}_inv_text.txt`, qt);
  R.inv_has_capacity = /Why it breaks: capacity against demand/i.test(qt); R.inv_has_whyNoDecision = /are not shown: /.test(qt); R.reversed_range = (qt.match(/at most ([\d,.]+) to ([\d,.]+) kWh/g) || []).filter(s => { const m = s.match(/at most ([\d,.]+) to ([\d,.]+)/); return +m[1].replace(/,/g, '') > +m[2].replace(/,/g, ''); });
  await page.locator('#qi-card .qi-cap').first().scrollIntoViewIfNeeded().catch(() => {}); await shot('03_investigate_insufficient');
  const tab = async t => { await page.locator(`#qi-card [role=tab]:has-text("${t}"), #qi-card button:has-text("${t}")`).first().click(); await page.waitForTimeout(1500); };
  await tab('Where it breaks'); const bt = await page.locator('#qi-card').innerText(); R.breaking_groups = await page.locator('#qi-card .qi-conds > details.qi-cond').count(); R.breaking_has_cap = /capacity against demand/i.test(bt); await shot('04_where_it_breaks');
  await tab('Improve'); R.improve_cur = await cur(); await shot('05_improve');
  await tab('Replay'); await page.waitForSelector('.pb .pb-sum', { timeout: 30000 }).catch(e => errs.push('replay: ' + e.message)); await page.waitForTimeout(800);
  R.replay = await page.evaluate(() => { const pb = document.querySelector('.pb'); if (!pb) return null; const t = pb.innerText; return { sum: (pb.querySelector('.pb-sum') || {}).innerText, axisLabels: [...pb.querySelectorAll('svg text')].map(x => x.textContent).filter(s => /\(|minutes/.test(s)).slice(0, 8), ganttInDetails: !!pb.querySelector('details.pb-tech svg'), logInDetails: !!pb.querySelector('details.pb-tech .pb-log') }; });
  await page.locator('.pb').first().scrollIntoViewIfNeeded(); await shot('06_replay');
  const sv = page.locator('.pb svg').nth(1); const bb = await sv.boundingBox(); if (bb) { await page.mouse.move(bb.x + bb.width * 0.5, bb.y + bb.height * 0.4); await page.waitForTimeout(300); R.power_readout = await page.locator('.pb .pb-read').nth(1).innerText().catch(() => null); await sv.scrollIntoViewIfNeeded(); await shot('07_replay_power_hover'); }
  // 4 Ask: 8-charger counterfactual
  await page.locator('button:has-text("Ask about this site"), button:has-text("Ask AeroCivic")').first().click(); await page.waitForTimeout(400); await page.fill('#ask-panel textarea', 'What changes if we install 8 chargers?');
  await page.locator('#ask-panel button:has-text("Ask")').first().click(); await page.waitForSelector('#ask-panel .ask-ans', { timeout: 60000 }); await page.waitForTimeout(500);
  const at = await page.locator('#ask-panel').innerText(); fs.writeFileSync(`/tmp/shots/${P}_ask8_text.txt`, at);
  R.ask8 = { kind: await page.locator('#ask-panel .ask-ans').getAttribute('data-kind'), has_table: await page.locator('#ask-panel .ask-cmp').count(), rejected: /rejected_args/.test(at), abstain_heading: /Result: evidence gap \(abstaining\)/.test(at), mentions_pads: /Pads, not chargers/.test(at), missing_kwh: /kWh per charge/.test(at.split('Local regulatory')[0]) };
  await shot('08_ask_8_chargers');
  await page.click('#ask-panel .ask-x').catch(() => {});
  // 5 Understand and Coordinate
  await page.locator('#st-side button[data-stage="understand"]').click(); await page.waitForTimeout(3500); R.understand_cur = await cur(); await shot('09_understand');
  await page.locator('#st-side button[data-stage="coordinate"]').click(); await page.waitForTimeout(6000); R.coordinate_cur = await cur();
  R.coordinate_target = await page.evaluate(() => { const el = [...document.querySelectorAll('#body h2,#body h3,#body h4,#body h5,#body summary')].find(e => /coordinate with|coordination/i.test(e.textContent)); if (!el) return null; const r = el.getBoundingClientRect(); return { text: el.textContent.slice(0, 90), top: Math.round(r.top), visible: r.top >= 0 && r.top < innerHeight }; });
  await shot('10_coordinate');
  R.side_current = await page.evaluate(() => { const b = document.querySelector('[aria-current="step"][data-stage], .ss-side [aria-current="step"]'); return b && (b.dataset.stage || b.textContent.trim().slice(0, 30)); });
  // 6 validated configuration: 4 pads, 4 chargers, 2.5 MW, one aircraft every 20 min
  await page.locator('#st-side button[data-stage="investigate"]').click(); await page.waitForTimeout(1500);
  await page.evaluate(() => window.AeroShell.setScenario({ assumptions: { pads: 4, charging_units: 4 } })); await page.waitForTimeout(800);
  await page.locator('#qi-card input[aria-label="Grid capacity you assume (MW)"]').fill('2.5'); await page.locator('#qi-card summary:has-text("Advanced simulation settings")').click().catch(() => {}); const ai = page.locator('#qi-card input[aria-label*="arrive every"]'); R.arrival_inputs = await ai.count(); if (R.arrival_inputs) await ai.first().fill('20');
  await page.locator('#qi-card .qi-go').click(); await page.waitForFunction(() => !(window.AeroInvest || {}).busy, null, { timeout: 90000 }); await page.waitForTimeout(1500);
  const vt = await page.locator('#qi-card').innerText(); fs.writeFileSync(`/tmp/shots/${P}_valid_text.txt`, vt); R.valid_head = vt.slice(0, 260); await shot('11_investigate_validated');
  // export passport
  const dl = page.waitForEvent('download', { timeout: 15000 }).catch(() => null); await page.locator('#qi-card button:has-text("Export Decision Passport")').first().click().catch(e => errs.push('export: ' + e.message)); const d = await dl; R.export = d ? d.suggestedFilename() : null;
  if (d) { const pth = `/tmp/shots/${P}_passport.md`; await d.saveAs(pth); R.export_bytes = fs.statSync(pth).size; }
  R.errors = errs; log(JSON.stringify(R, null, 1)); await browser.close();
})().catch(e => { console.error(e.stack); process.exit(1); });
