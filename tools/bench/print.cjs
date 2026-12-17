#!/usr/bin/env node
// Print the same local HTML people read online, including the text and links.
const { chromium } = require('playwright-core');
const { pathToFileURL } = require('node:url');
const path = require('node:path');
const fs = require('node:fs');
const [input='docs/report.html', out='_local/report.pdf'] = process.argv.slice(2);

(async () => {
  const browser = await chromium.launch(process.env.KB_CHROME ? {executablePath:process.env.KB_CHROME} : {channel:'chrome'});
  try {
    const page = await browser.newPage({offline:true, colorScheme:'light', viewport:{width:794, height:1123}});
    await page.emulateMedia({media:'print'});
    await page.goto(pathToFileURL(path.resolve(input)).href);
    await page.evaluate(()=>document.fonts.ready);
    // A browser serializes local navigation as machine-specific file:// URLs in PDFs.
    // Keep the in-document outline and external references, omit local-only links.
    await page.locator('a[href]').evaluateAll(links=>{
      for(const link of links) {
        if(link.protocol==='file:' && !link.getAttribute('href').startsWith('#')) {
          link.replaceWith(document.createTextNode(link.textContent));
        }
      }
    });
    const sheets = await page.locator('.sheet').evaluateAll(pages=>pages.map(el=>({
      id:el.id,
      height:Math.ceil(el.getBoundingClientRect().height),
      room:Math.round(parseFloat(getComputedStyle(el.querySelector('.tail')).marginTop))
    })));
    for (const item of sheets) console.log(item.id, item.height, item.room);
    fs.mkdirSync(path.dirname(out),{recursive:true});
    await page.pdf({path:out, format:'A4', printBackground:true, preferCSSPageSize:true, tagged:true, outline:true});
    if(sheets.some(item=>item.height>1122)){
      console.error('Some sections exceed one A4 page. Check page breaks before distribution.');
      process.exitCode=1;
    }
  } finally {
    await browser.close();
  }
})().catch(error=>{console.error(error);process.exitCode=1;});
