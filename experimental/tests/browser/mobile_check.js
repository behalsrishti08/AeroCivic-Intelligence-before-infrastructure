const { chromium } = require('/opt/npm-tools/node_modules/playwright');
(async () => { const b = await chromium.launch({ args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader'] }); const p = await (await b.newContext({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true })).newPage();
  await p.goto('http://localhost:8191/'); await p.waitForTimeout(2500); await p.screenshot({ path: '/tmp/shots/after_m0_welcome.png' });
  const r = await p.evaluate(() => ({ overflowX: document.documentElement.scrollWidth > innerWidth + 1, side: JSON.stringify(document.getElementById('st-side').getBoundingClientRect()), pad: getComputedStyle(document.body).paddingLeft, wl: JSON.stringify(document.getElementById('ux-welcome').getBoundingClientRect()) }));
  console.log(JSON.stringify(r)); await b.close(); })();
