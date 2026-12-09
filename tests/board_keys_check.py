#!/usr/bin/env python3
"""Keyboard path through the Rankings board (audit L4, Alan Dec 8).

One tab stop per player row (his name); the arrow keys move between his name and value and up and down the rows, Home
and End jump, and the focused cell never hides under the sticky header. A "Skip to rankings summary" link, shown only
while focused, jumps past the rows to the rail. The panel has a heading for screen readers. No league needed.

Run: python3 tests/board_keys_check.py
"""
import os, re, sys, pathlib
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
src = (ROOT / "tests" / "league_hub_check.py").read_text()
exec(src.split("failures = []")[0])   # serve()

failures = []
def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok or detail == "" else f"  [{detail}]"))
    if not ok: failures.append(name)

AT = """() => { const a = document.activeElement, tr = a && a.closest && a.closest('#rank-body tr.player'); if (!tr) return { row: -1, tag: a ? (a.id || a.className || a.tagName) : '' };
  const rows = [...document.querySelectorAll('#rank-body tr.player')].filter(r => r.offsetParent), r = a.getBoundingClientRect();
  const head = document.querySelector('#rk-head-row').getBoundingClientRect().bottom;
  return { row: rows.indexOf(tr), n: rows.length, col: a.matches('.pl-link') ? 'name' : a.matches('.valbar .num') ? 'val' : '?', seen: r.top >= head - 1 && r.bottom <= innerHeight + 1, top: Math.round(r.top), head: Math.round(head) }; }"""

PORT = serve()
with sync_playwright() as pw:
    br = pw.chromium.launch(**({"executable_path": os.environ["CHROMIUM"]} if os.environ.get("CHROMIUM") else {}))
    for W, H in ((1440, 900), (1024, 768)):
        pg = br.new_page(viewport={"width": W, "height": H}); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.route(re.compile(r"https://(api\.sleeper\.app|sleepercdn\.com|a\.espncdn\.com|fonts\.(googleapis|gstatic)\.com)/.*"), lambda r: r.abort())
        pg.add_init_script("if (!sessionStorage.getItem('t')) { sessionStorage.setItem('t', '1'); localStorage.clear(); }")
        pg.goto(f"http://127.0.0.1:{PORT}/#rankings"); pg.wait_for_selector("#rank-body tr.player", state="attached"); pg.wait_for_timeout(2000)
        tag = f"{W}px"
        check(f"{tag}: the Rankings panel has a heading for screen readers", pg.evaluate("() => { const h = document.querySelector('#panel-rankings > h2.sr-only'); return !!h && h.textContent.trim() === 'Rankings' && h.getBoundingClientRect().width <= 1; }"))
        stops = pg.evaluate("() => { const rows = [...document.querySelectorAll('#rank-body tr.player')].filter(r => r.offsetParent); const f = [...document.querySelectorAll('#rank-body *')].filter(e => e.tabIndex >= 0 && e.offsetParent && !e.disabled); return [rows.length, f.length, f.every(e => e.matches('.pl-link'))]; }")
        check(f"{tag}: one tab stop per player row, on his name", stops[0] > 100 and stops[0] == stops[1] and stops[2], str(stops))
        pg.locator("#rank-body tr.player .pl-link").first.focus(); s = pg.evaluate(AT)
        check(f"{tag}: focus starts on the first player's name", s["row"] == 0 and s["col"] == "name", str(s))
        pg.keyboard.press("ArrowDown"); s = pg.evaluate(AT)
        check(f"{tag}: ArrowDown moves to the next player's name", s["row"] == 1 and s["col"] == "name", str(s))
        pg.keyboard.press("ArrowRight"); pg.wait_for_timeout(700); s = pg.evaluate(AT)
        card = pg.evaluate("() => { const c = document.querySelector('.hc'); return !!c && !c.hidden && c.getBoundingClientRect().height > 10; }")
        check(f"{tag}: ArrowRight moves to his value and its card opens", s["row"] == 1 and s["col"] == "val" and card, f"{s} card {card}")
        pg.keyboard.press("ArrowDown"); s = pg.evaluate(AT)
        check(f"{tag}: ArrowDown from a value stays in the value column", s["row"] == 2 and s["col"] == "val", str(s))
        pg.keyboard.press("ArrowLeft"); s = pg.evaluate(AT)
        check(f"{tag}: ArrowLeft returns to the name", s["row"] == 2 and s["col"] == "name", str(s))
        hidden = 0
        for _ in range(40):
            pg.keyboard.press("ArrowDown"); hidden += 0 if pg.evaluate(AT)["seen"] else 1
        s = pg.evaluate(AT); check(f"{tag}: 40 rows down, the focused name is always on screen", s["row"] == 42 and hidden == 0, f"{s} hidden {hidden}")
        hidden = 0
        for _ in range(40):
            pg.keyboard.press("ArrowUp"); hidden += 0 if pg.evaluate(AT)["seen"] else 1
        s = pg.evaluate(AT); check(f"{tag}: 40 rows back up, it never hides under the sticky header", s["row"] == 2 and hidden == 0, f"{s} hidden {hidden}")
        pg.keyboard.press("End"); s = pg.evaluate(AT); check(f"{tag}: End jumps to the last player", s["row"] == s["n"] - 1, str(s))
        pg.keyboard.press("ArrowDown"); s2 = pg.evaluate(AT); check(f"{tag}: ArrowDown on the last player stays there", s2["row"] == s["row"], str(s2))
        pg.keyboard.press("Home"); s = pg.evaluate(AT); check(f"{tag}: Home jumps to the first player", s["row"] == 0, str(s))
        pg.keyboard.press("Enter"); pg.wait_for_timeout(600)
        check(f"{tag}: Enter on a name still opens his page", pg.evaluate("() => { const m = document.getElementById('player-modal'); return !!m && (m.open || m.classList.contains('open') || m.offsetParent !== null); }"))
        pg.keyboard.press("Escape"); pg.wait_for_timeout(400)
        # skip link: only where the summary rail shows (from 1280px)
        if W < 1280:
            check(f"{tag}: no skip link where the rail isn't shown", pg.evaluate("() => getComputedStyle(document.getElementById('rk-skip')).display === 'none' && getComputedStyle(document.getElementById('rk-rail')).display === 'none'"))
        else:
            sk = pg.locator("#rk-skip"); y0 = pg.evaluate("() => [scrollY, document.querySelector('#rank-body').getBoundingClientRect().top]")
            check(f"{tag}: the summary skip link takes no room until focused", pg.evaluate("() => document.getElementById('rk-skip').getBoundingClientRect().width <= 1"))
            pg.evaluate("() => scrollTo(0, 0)"); pg.wait_for_timeout(100); y0 = pg.evaluate("() => document.querySelector('#rank-body').getBoundingClientRect().top")
            sk.focus(); pg.wait_for_timeout(100)
            vis = pg.evaluate("() => { const r = document.getElementById('rk-skip').getBoundingClientRect(); return [r.width > 100, r.top >= 0 && r.bottom <= innerHeight, document.getElementById('rk-skip').textContent.trim()]; }")
            check(f"{tag}: focused, it is visible and moves nothing", vis[0] and vis[1] and vis[2] == "Skip to rankings summary" and abs(pg.evaluate("() => document.querySelector('#rank-body').getBoundingClientRect().top") - y0) <= 1, str(vis))
            order = pg.evaluate("() => { const f = [...document.querySelectorAll('a[href], button, input, select, [tabindex]')].filter(e => e.tabIndex >= 0 && e.offsetParent && !e.disabled); return [f.indexOf(document.getElementById('rk-skip')), f.findIndex(e => e.closest('#rank-body'))]; }")
            check(f"{tag}: it comes before the board's rows in the tab order", 0 <= order[0] < order[1], str(order))
            pg.keyboard.press("Enter"); pg.wait_for_timeout(200)
            check(f"{tag}: Enter moves focus into the summary rail", pg.evaluate("() => !!document.activeElement.closest('#rk-rail')"))
        # the arrow keys are announced (Alan, Dec 8): once, on keyboard focus only, as a status message, and as the table's description
        pg.reload(); pg.wait_for_selector("#rank-body tr.player .pl-link"); pg.wait_for_timeout(800)
        TT = "() => { const t = document.getElementById('toast'); return t.hidden ? '' : t.textContent; }"
        pg.locator("#rank-body tr.player .pl-link").nth(2).click(); pg.wait_for_timeout(500)
        pg.click("#player-modal [data-pm-close]"); pg.wait_for_timeout(500)
        check(f"{tag}: a mouse click on a player never shows the key hint", "Arrow keys" not in pg.evaluate(TT), pg.evaluate(TT))
        pg.reload(); pg.wait_for_selector("#rank-body tr.player .pl-link"); pg.wait_for_timeout(800)
        pg.evaluate("() => { const all = [...document.querySelectorAll('a[href], button, input, select, [tabindex]')].filter(e => e.tabIndex >= 0 && e.offsetParent && !e.disabled); const first = document.querySelector('#rank-body tr.player .pl-link'); all[all.indexOf(first) - 1].focus(); }")
        pg.keyboard.press("Tab"); pg.wait_for_timeout(300)
        hint = pg.evaluate(TT)
        check(f"{tag}: Tab onto the first player announces the arrow keys", pg.evaluate("() => document.activeElement.matches('#rank-body .pl-link')") and "Arrow keys" in hint and "Home and End" in hint, hint)
        check(f"{tag}: as a status message a screen reader speaks", pg.evaluate("() => document.getElementById('toast').getAttribute('role')") == "status")
        pg.evaluate("() => { document.getElementById('toast').hidden = true; }"); pg.keyboard.press("ArrowDown"); pg.keyboard.press("ArrowDown"); pg.wait_for_timeout(300)
        check(f"{tag}: only once per page load", pg.evaluate(TT) == "")
        check(f"{tag}: the table is described by the same words", pg.evaluate("() => { const t = document.querySelector('#rank-body').closest('table'), d = document.getElementById(t.getAttribute('aria-describedby') || ''); return !!d && d.textContent.includes('Arrow keys'); }"))
        check(f"{tag}: no page errors", not errs, str(errs[:2]))
        pg.close()
    br.close()

print(f"\n{len(failures)} failure(s)")
sys.exit(1 if failures else 0)
