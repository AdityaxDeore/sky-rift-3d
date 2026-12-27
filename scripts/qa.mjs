// Headless QA: loads the built game, screenshots menu + race, reports FPS/tris/console errors.
import { chromium } from 'playwright-core';
const exe = process.env.CHROME_EXE || `${process.env.HOME}/.cache/ms-playwright/chromium_headless_shell-1260/chrome-headless-shell-linux64/chrome-headless-shell`;
const base = process.env.QA_URL || 'http://127.0.0.1:8932/';
const browser = await chromium.launch({ executablePath: exe, args: ['--no-sandbox', '--use-angle=swiftshader', '--disable-gpu-sandbox'] });
const page = await browser.newPage({ viewport: { width: 960, height: 540 } });
const errors = [];
page.on('console', m => { if (m.type() === 'error') errors.push(m.text()); console.log('[console]', m.type(), m.text()); });
page.on('pageerror', e => errors.push(String(e)));
if (!process.env.RACE_ONLY) { await page.goto(base + '?pr=0.5', { waitUntil: 'domcontentloaded', timeout: 120000 }); await page.waitForTimeout(4000); await page.screenshot({ path: 'docs/shot-menu.png', timeout: 150000 }); }
await page.goto(base + '?shot=1&pr=0.5', { waitUntil: 'domcontentloaded', timeout: 120000 });
await page.waitForTimeout(5000);
await page.screenshot({ path: 'docs/shot-flight.png', timeout: 150000 });
const info = await page.evaluate(() => {
  const sr = window.__sr;
  return {
    fpsHud: document.getElementById('fps')?.textContent,
    speed: document.getElementById('speed')?.textContent,
    score: document.getElementById('score')?.textContent,
    heroTris: sr?.player?.tris, trafficTris: sr?.rivals?.[0]?.rig?.tris,
    drawCalls: sr?.renderer?.info?.render?.calls, trisRendered: sr?.renderer?.info?.render?.triangles,
  };
});
console.log(JSON.stringify({ info, errors }, null, 2));
await browser.close();
process.exit(errors.length ? 1 : 0);
