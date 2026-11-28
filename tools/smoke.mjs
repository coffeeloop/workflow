// Load pages of a running site in headless Chromium; report every browser error and save a screenshot.
// Uses the project's own Playwright install (no plugin dependency). Called by tools/smoke.py.
//   node smoke.mjs <project root> <json: {base, paths, ready, settle_ms, shots_dir, prefix}>
// Prints one JSON object: {pages: [{path, shot, errors: [...]}]}
import { createRequire } from 'node:module';
import path from 'node:path';

const [root, raw] = process.argv.slice(2);
const cfg = JSON.parse(raw);
const req = createRequire(path.join(root, 'package.json'));
let pw;
for (const name of ['playwright', '@playwright/test', 'playwright-core']) {
  try { pw = req(name); break; } catch { /* try the next one */ }
}
if (!pw) {
  console.log(JSON.stringify({ fatal: 'Playwright is not installed in this project (npm i -D @playwright/test)' }));
  process.exit(2);
}
const browser = await pw.chromium.launch();
const pages = [];
try {
  for (const p of cfg.paths) {
    const page = await browser.newPage({ viewport: { width: 1280, height: 800 } });
    const errors = [];
    page.on('console', (m) => { if (m.type() === 'error') errors.push(`console.error: ${m.text()} (${m.location().url || 'inline'})`); });
    page.on('pageerror', (e) => errors.push(`pageerror: ${e.message}`));
    page.on('requestfailed', (r) => errors.push(`requestfailed: ${r.url()} ${r.failure()?.errorText ?? ''}`));
    page.on('response', (r) => {
      const ct = r.headers()['content-type'] ?? '';
      if (r.status() >= 400) errors.push(`http ${r.status()}: ${r.url()}`);
      else if (/\.(m?js|wasm)(\?|$)/.test(r.url()) && ct.includes('text/html')) errors.push(`script served as HTML: ${r.url()}`);
    });
    try {
      await page.goto(cfg.base + p, { waitUntil: 'load', timeout: 30000 });
      if (cfg.ready) await page.waitForSelector(cfg.ready, { timeout: 15000 });
    } catch (e) {
      errors.push(`load: ${String(e.message).split('\n')[0]}`);
    }
    await page.waitForTimeout(cfg.settle_ms ?? 3000); // workers and tiles fail after load
    const shot = path.join(cfg.shots_dir, `${cfg.prefix}${p.replace(/[^\w]+/g, '_') || '_'}.png`);
    await page.screenshot({ path: shot, fullPage: false }).catch(() => {});
    pages.push({ path: p, shot, errors });
    await page.close();
  }
} finally {
  await browser.close();
}
console.log(JSON.stringify({ pages }));
