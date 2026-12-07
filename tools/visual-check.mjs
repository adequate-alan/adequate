// Before/after visual check (design workflow step 6, Dec 7, 2026; see DESIGN.md).
// Screenshots the same pages from two builds at five widths in both themes, flags which shots changed, checks for
// sideways scroll and console errors, and writes report.html with before/after pairs. No dependencies beyond Playwright.
//
//   node tools/visual-check.mjs --before <dir|url> --after <dir|url> --pages /,/other.html [--base /lol-drafting]
//        [--theme-key theme] [--out visual-check] [--widths 1440,1024,768,390,375] [--themes dark,light]
//
// A <dir> is served locally (a static build or the repo itself); a <url> is used as is. Typical "before":
//   git worktree add /tmp/before origin/main      (then --before /tmp/before; remove it after with git worktree remove)
// Exit code 1 when a page has sideways scroll at a phone width or logs a console error in the "after" build.
import { createServer } from "node:http";
import { readFile, mkdir, writeFile, stat } from "node:fs/promises";
import { join, extname, resolve } from "node:path";
import { createRequire } from "node:module";

// require() rather than import so a globally installed Playwright (NODE_PATH) is found too.
const { chromium } = createRequire(import.meta.url)(process.env.PLAYWRIGHT_MODULE ?? "playwright");
const arg = (k, d) => { const i = process.argv.indexOf(`--${k}`); return i > 0 ? process.argv[i + 1] : d; };
const pages = arg("pages", "/").split(",");
const widths = arg("widths", "1440,1024,768,390,375").split(",").map(Number);
const themes = arg("themes", "dark,light").split(",");
const base = arg("base", "").replace(/\/$/, "");
const themeKey = arg("theme-key", "theme");
const out = resolve(arg("out", "visual-check"));
const TYPES = { ".html": "text/html", ".css": "text/css", ".js": "text/javascript", ".mjs": "text/javascript", ".json": "application/json",
  ".svg": "image/svg+xml", ".png": "image/png", ".webp": "image/webp", ".jpg": "image/jpeg", ".woff2": "font/woff2", ".pdf": "application/pdf",
  ".webmanifest": "application/manifest+json", ".csv": "text/csv", ".txt": "text/plain" };

async function serve(dir) {
  const server = createServer(async (req, res) => {
    let p = decodeURIComponent(new URL(req.url, "http://x").pathname);
    if (base && p.startsWith(base)) p = p.slice(base.length) || "/";
    let f = join(dir, p);
    try { if ((await stat(f)).isDirectory()) f = join(f, "index.html"); } catch { if (!extname(f)) f += ".html"; }
    try { res.writeHead(200, { "content-type": TYPES[extname(f)] ?? "application/octet-stream" }); res.end(await readFile(f)); }
    catch { res.writeHead(404); res.end("not found"); }
  });
  await new Promise((r) => server.listen(0, "127.0.0.1", r));
  return { url: `http://127.0.0.1:${server.address().port}${base}`, close: () => server.close() };
}
const origin = async (src) => /^https?:/.test(src) ? { url: src.replace(/\/$/, ""), close() {} } : serve(resolve(src));

await mkdir(out, { recursive: true });
const browser = await chromium.launch();
const shots = []; const problems = [];
const sides = { before: await origin(arg("before")), after: await origin(arg("after")) };
for (const theme of themes) for (const width of widths) for (const path of pages) {
  const row = { path, width, theme };
  for (const side of ["before", "after"]) {
    const ctx = await browser.newContext({ viewport: { width, height: 900 }, colorScheme: theme, deviceScaleFactor: 1, reducedMotion: "reduce" });
    await ctx.addInitScript(([k, t]) => { try { localStorage.setItem(k, t); } catch {} }, [themeKey, theme]);
    const page = await ctx.newPage(); const errors = [];
    page.on("console", (m) => m.type() === "error" && !/Failed to load resource/.test(m.text()) && errors.push(m.text()));
    page.on("pageerror", (e) => errors.push(e.message));
    await page.goto(sides[side].url + (path === "/" ? "/" : path), { waitUntil: "networkidle" }).catch((e) => errors.push(String(e)));
    await page.evaluate((t) => document.documentElement.setAttribute("data-theme", t), theme);
    await page.evaluate(() => document.fonts.ready.then(() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)))));
    await page.waitForTimeout(400);
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
    const file = `${side}-${theme}-${width}-${path.replace(/[^a-z0-9]+/gi, "_") || "home"}.png`;
    const buf = await page.screenshot({ path: join(out, file), fullPage: true });
    row[side] = { file, buf, overflow, errors };
    if (side === "after") {
      if (width <= 430 && overflow > 1) problems.push(`${path} ${theme} ${width}px: sideways scroll of ${overflow}px`);
      for (const e of errors) problems.push(`${path} ${theme} ${width}px: ${e}`);
    }
    await ctx.close();
  }
  row.changed = !row.before.buf.equals(row.after.buf);
  shots.push(row);
}
await browser.close(); sides.before.close(); sides.after.close();
const rows = shots.map((s) => `<tr><td>${s.path}<br>${s.theme} · ${s.width}px<br><b>${s.changed ? "changed" : "same"}</b></td><td><img src="${s.before.file}"></td><td><img src="${s.after.file}"></td></tr>`).join("");
await writeFile(join(out, "report.html"), `<!doctype html><meta charset="utf-8"><title>Visual check</title><style>body{font:14px system-ui;margin:16px}img{width:100%;border:1px solid #888}td{vertical-align:top;width:45%}td:first-child{width:10%}</style><h1>Visual check</h1><p>${problems.length ? problems.join("<br>") : "No sideways scroll at phone widths and no console errors."}</p><table><tr><th></th><th>Before</th><th>After</th></tr>${rows}</table>`);
const changed = shots.filter((s) => s.changed);
console.log(`${shots.length} views, ${changed.length} changed${changed.length ? ": " + changed.map((s) => `${s.path} ${s.theme} ${s.width}`).join(", ") : ""}`);
console.log(problems.length ? `PROBLEMS\n${problems.join("\n")}` : "No sideways scroll at phone widths, no console errors.");
console.log(`Report: ${join(out, "report.html")}`);
process.exit(problems.length ? 1 : 0);
