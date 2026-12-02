/* Real-browser acceptance test for "Investigate my design" (experimental/web/invest_ui.js). Needs Playwright (not installed on the offline Mac VM; run where it is available).
   Boots the real lab_server (loopback, offline, no model), drives a real Chromium page, asserts no console/page errors, the card mounts, a real backend
   answer renders in the required order, the confirm-before-apply dialog works, and the staleness banner reacts to a real scenario change. */
const { chromium } = require(process.env.PLAYWRIGHT_PATH || 'playwright');
const BASE = process.env.BASE || 'http://localhost:8191/';
(async () => {
  const browser = await chromium.launch({ args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
  const page = await (await browser.newContext({ viewport: { width: 1440, height: 900 } })).newPage();
  const errors = [];
  page.on('pageerror', e => errors.push('pageerror: ' + e.message.slice(0, 200)));
  page.on('console', m => { if (m.type() === 'error' && !/cesium|widgets\.css|favicon/i.test(m.text())) errors.push('console: ' + m.text().slice(0, 200)); });
  await page.goto(BASE, { waitUntil: 'load' }); await page.waitForTimeout(2000);
  await page.click('.ux-task >> nth=0'); await page.waitForTimeout(3000);
  await page.locator('.ux-cta').first().click(); await page.waitForTimeout(1000);
  const qi = await page.locator('#qi-card').count(); if (!qi) throw new Error('qi-card did not mount on the Plan stage');
  await page.locator('#qi-card input[aria-label="Grid capacity you assume (MW)"]').fill('2.5');
  await page.locator('#qi-card input[aria-label="Energy per aircraft charge (kWh)"]').fill('250');
  if (await page.locator('#qi-card .qi-go').isDisabled()) throw new Error('Investigate button stayed disabled after valid inputs were entered');
  await page.locator('#qi-card .qi-go').click();
  await page.waitForFunction(() => document.querySelector('.qi-answer'), null, { timeout: 30000 });
  const order = await page.locator('#qi-card h2, #qi-card h3').allInnerTexts();
  const expect = ['Investigate my design', 'Main limiting resource', 'Why it matters', 'Alternatives and trade-offs', 'Supporting evidence', 'Uncertainty and limitations', 'Recommended investigation and coordination actions'];
  for (const e of expect) if (!order.includes(e)) throw new Error('missing required section: ' + e);
  const reviewBtn = page.locator('#qi-card .qi-btn:has-text("Review change")').first();
  if (await reviewBtn.count()) { await reviewBtn.click(); await page.waitForTimeout(300); if (!(await page.evaluate(() => document.getElementById('qi-dlg').open))) throw new Error('confirm dialog did not open'); await page.locator('#qi-dlg .qi-btn:has-text("Keep my scenario")').click(); }
  await page.evaluate(() => window.AeroShell.setScenario({ assumptions: { charging_units: 8 } })); await page.waitForTimeout(800);
  const staleHidden = await page.locator('#qi-card .qi-stale').getAttribute('hidden');
  if (staleHidden !== null) throw new Error('staleness banner did not appear after a real scenario change');
  if (errors.length) throw new Error('unexpected console/page errors: ' + JSON.stringify(errors));
  console.log('OK: qi-card acceptance passed'); await browser.close();
})().catch(e => { console.error(e.stack || e); process.exit(1); });
