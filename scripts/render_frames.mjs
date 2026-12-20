// Render the SVG frames written by record_demo.py to PNG (2x) with Playwright's Chromium.
//   node scripts/render_frames.mjs demo-frames/
// Set PLAYWRIGHT to the module path if Playwright isn't installed in this folder.
import { readdirSync, readFileSync } from 'node:fs';
import { join } from 'node:path';

const { chromium } = await import(process.env.PLAYWRIGHT ?? 'playwright');
const dir = process.argv[2] ?? 'demo-frames';
const browser = await chromium.launch();
const page = await browser.newPage({ deviceScaleFactor: 2, viewport: { width: 1500, height: 1000 } });
for (const file of readdirSync(dir).filter((f) => f.endsWith('.svg')).sort()) {
  const svg = readFileSync(join(dir, file), 'utf8');
  await page.setContent(`<!doctype html><body style="margin:0;background:#12141b">${svg}</body>`);
  await (await page.$('svg')).screenshot({ path: join(dir, file.replace(/\.svg$/, '.png')) });
}
await browser.close();
