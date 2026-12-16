// Render paper.html to methodology.pdf with Chromium:  node docs/methodology/render.js
const { chromium } = require('playwright');
const path = require('path');
(async () => {
  const dir = __dirname;
  const browser = await chromium.launch();
  const page = await browser.newPage();
  await page.goto('file://' + path.join(dir, 'paper.html'), { waitUntil: 'networkidle' });
  await page.evaluate(() => document.fonts.ready);
  const footer = `<div style="width:100%;font-family:Inter,sans-serif;font-size:7.5pt;color:#6b6862;padding:0 20mm;
    display:flex;justify-content:space-between"><span>Climate Stress Tester · Methodology</span>
    <span><span class="pageNumber"></span> / <span class="totalPages"></span></span></div>`;
  await page.pdf({
    path: path.join(dir, '..', 'methodology.pdf'), format: 'A4', printBackground: true,
    preferCSSPageSize: true, displayHeaderFooter: true, headerTemplate: '<span></span>', footerTemplate: footer,
    tagged: true, outline: true,
  });
  await browser.close();
  console.log('wrote docs/methodology.pdf');
})();
