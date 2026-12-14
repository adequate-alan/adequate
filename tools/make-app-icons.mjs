// Home Screen icons (Add to Home Screen, Dec 14, 2026): renders the favicon's mark (dark tile, white Archivo "A",
// red square) as the PNGs iOS and Android need, with Archivo loaded so the "A" matches the wordmark.
//   node tools/make-app-icons.mjs        writes icons/apple-touch-icon.png (180), icon-192.png, icon-512.png and
//                                        icon-maskable-512.png (mark inside the 80% safe zone)
// Square and opaque on purpose: iOS and Android round the corners themselves.
import { createRequire } from "node:module";
import { writeFile } from "node:fs/promises";
const { chromium } = createRequire(import.meta.url)(process.env.PLAYWRIGHT_MODULE ?? "playwright");
const mark = (scale) => `<!doctype html><html><head>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Archivo:wght@900&display=block">
<style>html,body{margin:0;background:#101216}svg{display:block}</style></head><body>
<svg xmlns="http://www.w3.org/2000/svg" width="512" height="512" viewBox="0 0 64 64">
<rect width="64" height="64" fill="#101216"/>
<g transform="translate(32 32) scale(${scale}) translate(-32 -32)">
<text x="29" y="46" text-anchor="middle" font-family="Archivo" font-weight="900" font-size="38" fill="#FFFFFF">A</text>
<rect x="45" y="40" width="6" height="6" fill="#C83B4B"/></g></svg></body></html>`;
const out = [["apple-touch-icon.png", 180, 1.08], ["icon-192.png", 192, 1.08], ["icon-512.png", 512, 1.08], ["icon-maskable-512.png", 512, 0.86]];
const browser = await chromium.launch();
for (const [name, size, scale] of out) {
  const page = await browser.newPage({ viewport: { width: 512, height: 512 }, deviceScaleFactor: size / 512 });
  await page.setContent(mark(scale), { waitUntil: "networkidle" });
  await page.evaluate(() => document.fonts.ready);
  if (!(await page.evaluate(() => document.fonts.check('900 38px "Archivo"')))) throw new Error("Archivo didn't load");
  await writeFile(`icons/${name}`, await page.screenshot({ clip: { x: 0, y: 0, width: 512, height: 512 } }));
  await page.close();
  console.log(`icons/${name} ${size}x${size}`);
}
await browser.close();
