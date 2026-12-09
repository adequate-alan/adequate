#!/usr/bin/env python3
"""Disconnect league offers Undo (audit A6, Alan Dec 8).

Disconnect removes the league at once and the toast names it with an Undo action. Undo puts the connection back
exactly (account, leagues, rosters, the tab) without another Sleeper lookup, and never over a connection made
since. The toast waits while the pointer is on it or its action has focus. Synthetic league only.

Run: python3 tests/disconnect_undo_check.py   (SHOTS=dir saves screenshots)
"""
import os, re, sys, json, pathlib
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
src = (ROOT / "tests" / "league_hub_check.py").read_text()
exec(src.split("failures = []")[0])   # sleeper(), serve(), L1

SHOTS = os.environ.get("SHOTS")
failures = []
def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok or detail == "" else f"  [{detail}]"))
    if not ok: failures.append(name)

TOAST = "() => { const t = document.getElementById('toast'); return t.hidden ? '' : t.textContent; }"
SL = "() => localStorage.getItem('spm_sleeper')"
TAB = "() => (document.querySelector('.tabs [aria-selected=\"true\"]') || {}).id"
ACT = "a => { const b = document.createElement('button'); b.dataset.act = a; document.getElementById('league-menu').append(b); b.click(); b.remove(); }"

PORT = serve()
with sync_playwright() as pw:
    br = pw.chromium.launch(**({"executable_path": os.environ["CHROMIUM"]} if os.environ.get("CHROMIUM") else {}))
    for theme, width in (("dark", 1440), ("light", 390)):
        tag = f"{theme} {width}"
        ctx = br.new_context(viewport={"width": width, "height": 900}, **({"has_touch": True, "is_mobile": True} if width < 600 else {}))
        pg = ctx.new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
        calls = []
        def route(r):
            calls.append(r.request.url.split("/v1", 1)[-1]); return sleeper(r)
        pg.route("https://api.sleeper.app/**", route)
        pg.route(re.compile(r"https://(sleepercdn\.com|a\.espncdn\.com|fonts\.(googleapis|gstatic)\.com)/.*"), lambda r: r.abort())
        pg.add_init_script(f"if (!sessionStorage.getItem('t')) {{ sessionStorage.setItem('t', '1'); localStorage.clear(); localStorage.setItem('spm_theme', '{theme}'); }}")
        pg.goto(f"http://127.0.0.1:{PORT}/#rankings"); pg.wait_for_selector("#rank-body tr.player", state="attached"); pg.wait_for_timeout(1500)
        def connect(lid="L1"):
            pg.evaluate(ACT, "account"); pg.wait_for_timeout(400)
            if not (pg.locator(f"#sd-leagues [data-league='{lid}']").count() and pg.locator(f"#sd-leagues [data-league='{lid}']").is_visible() and pg.locator(f"#sd-leagues [data-league='{lid}']").is_enabled()): pg.fill("#sd-username", "tester"); pg.press("#sd-username", "Enter")
            pg.wait_for_selector(f"#sd-leagues [data-league='{lid}']"); pg.wait_for_timeout(200)
            pg.click(f"#sd-leagues [data-league='{lid}']"); pg.wait_for_function("() => !document.querySelector('dialog[open]')"); pg.wait_for_timeout(1500)
        connect()
        pg.click("#tab-league"); pg.wait_for_timeout(700)
        before = pg.evaluate(SL); body = pg.evaluate("() => document.getElementById('view-league') ? document.getElementById('view-league').innerText.length : document.querySelector('main').innerText.length")
        check(f"[{tag}] connected, on League", bool(before) and pg.evaluate(TAB) == "tab-league")

        calls.clear()
        pg.evaluate(ACT, "disconnect"); pg.wait_for_timeout(300)
        t = pg.evaluate(TOAST)
        check(f"[{tag}] Disconnect removes the league at once", pg.evaluate(SL) is None)
        check(f"[{tag}] the toast names the league and offers Undo", "Alpha League disconnected" in t and pg.locator("#toast .toast-act").count() == 1 and pg.inner_text("#toast .toast-act") == "Undo", t)
        geo = pg.evaluate("() => { const t = document.getElementById('toast').getBoundingClientRect(), b = document.querySelector('#toast .toast-act').getBoundingClientRect(); return { in: t.left >= 0 && t.right <= innerWidth && t.bottom <= innerHeight, h: b.height, w: b.width }; }")
        check(f"[{tag}] the toast fits the screen and Undo is a fair target", geo["in"] and geo["h"] >= 28 and geo["w"] >= 32, str(geo))
        if SHOTS: pg.screenshot(path=f"{SHOTS}/toast_{width}_{theme}.png")
        pg.wait_for_timeout(5000)
        check(f"[{tag}] still offered after 5 seconds", "Undo" in pg.evaluate(TOAST))
        pg.click("#toast .toast-act"); pg.wait_for_timeout(900)
        check(f"[{tag}] Undo puts the saved connection back exactly", pg.evaluate(SL) == before)
        check(f"[{tag}] without another Sleeper lookup", not calls, str(calls[:3]))
        check(f"[{tag}] back on the same tab with the league showing", pg.evaluate(TAB) == "tab-league" and "Alpha League" in pg.inner_text("#league-chip"), pg.inner_text("#league-chip"))
        check(f"[{tag}] a short confirmation replaces the offer", "reconnected" in pg.evaluate(TOAST) and pg.locator("#toast .toast-act").count() == 0, pg.evaluate(TOAST))

        # the toast waits while the pointer is on it or Undo has focus; otherwise it leaves after 8 seconds
        if width >= 600:
            pg.click("#league-chip"); pg.wait_for_timeout(200); pg.click("#league-menu [data-act='disconnect']"); pg.wait_for_timeout(200)   # a real mouse click: focus stays off the toast
            pg.hover("#toast"); pg.wait_for_timeout(9000)
            check(f"[{tag}] the toast stays while the pointer is on it", "Undo" in pg.evaluate(TOAST))
            pg.mouse.move(20, 300); pg.wait_for_timeout(8600)
            check(f"[{tag}] and leaves 8 seconds after the pointer does", pg.evaluate(TOAST) == "")
            check(f"[{tag}] the league stays disconnected once the offer is gone", pg.evaluate(SL) is None)
            connect()
            # keyboard: Disconnect pressed with Enter moves focus to Undo
            pg.click("#league-chip"); pg.wait_for_timeout(200)
            pg.focus("#league-menu [data-act='disconnect']"); pg.keyboard.press("Enter"); pg.wait_for_timeout(300)
            check(f"[{tag}] from the keyboard, focus lands on Undo", pg.evaluate("() => document.activeElement.className") == "toast-act")
            pg.keyboard.press("Enter"); pg.wait_for_timeout(800)
            check(f"[{tag}] Enter on Undo reconnects", pg.evaluate(SL) is not None)
            # by mouse, focus is left alone
            pg.click("#league-chip"); pg.wait_for_timeout(200); pg.click("#league-menu [data-act='disconnect']"); pg.wait_for_timeout(300)
            check(f"[{tag}] by mouse, focus is not moved to the toast", pg.evaluate("() => document.activeElement.className") != "toast-act")
            pg.click("#toast .toast-act"); pg.wait_for_timeout(800)

        # never over a connection made since
        pg.evaluate(ACT, "disconnect"); pg.wait_for_timeout(200)
        pg.evaluate("() => { window.__undo = document.querySelector('#toast .toast-act'); }")
        connect("L2")
        after = pg.evaluate(SL)
        pg.evaluate("() => window.__undo.click()"); pg.wait_for_timeout(500)
        check(f"[{tag}] a stale Undo never replaces a newer connection", pg.evaluate(SL) == after and json.loads(after)["activeId"] == "L2")
        check(f"[{tag}] no page errors", not errs, "; ".join(errs[:2]))
        ctx.close()
    br.close()
if failures:
    print(f"\n{len(failures)} failure(s):"); [print("  " + f) for f in failures]; sys.exit(1)
print("\nAll disconnect / undo checks passed.")
