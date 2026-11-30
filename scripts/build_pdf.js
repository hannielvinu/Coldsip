// Renders report/coldsip_report.html to report/Coldsip_Round1_Proposal.pdf (A4).
// Figures (SVG) are inlined so their text uses the embedded fonts and stays selectable.
const {chromium} = require('playwright');
const fs = require('fs');
const path = require('path');
(async () => {
  const dir = path.resolve(__dirname, '..', 'report');
  let html = fs.readFileSync(path.join(dir, 'coldsip_report.html'), 'utf8');
  html = html.replace(/<img src="(fig\/[^"]+\.svg)" alt="([^"]*)">/g, (m, src, alt) => {
    let svg = fs.readFileSync(path.join(dir, src), 'utf8').replace(/<\?xml[^>]*>/, '').replace(/<!DOCTYPE[^>]*>/, '');
    svg = svg.replace(/<svg /, `<svg role="img" aria-label="${alt}" style="width:100%;height:auto;display:block" `)
             .replace(/ width="[\d.]+pt" height="[\d.]+pt"/, '');
    const id = path.basename(src, '.svg');
    return svg.replace(/id="([^"]+)"/g, `id="${id}-$1"`).replace(/url\(#([^)]+)\)/g, `url(#${id}-$1)`).replace(/xlink:href="#([^"]+)"/g, `xlink:href="#${id}-$1"`);
  });
  const tmp = path.join(dir, '_build.html');
  fs.writeFileSync(tmp, html);
  const b = await chromium.launch();
  const p = await b.newPage();
  await p.goto('file://' + tmp, {waitUntil: 'networkidle'});
  await p.evaluate(() => document.fonts.ready);
  const out = path.join(dir, 'Coldsip_Round1_Proposal.pdf');
  await p.pdf({path: out, format: 'A4', printBackground: true, preferCSSPageSize: true});
  await b.close();
  fs.unlinkSync(tmp);
  console.log('wrote', out);
})();
