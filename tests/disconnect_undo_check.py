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

        # an active trade survives Disconnect and Undo: players, the teams picked for each side and a third team (Alan, Dec 8)
        TR = """() => ({ A: document.querySelectorAll('#roster-A li').length, B: document.querySelectorAll('#roster-B li').length, C: document.querySelectorAll('#roster-C li').length,
              t: ['A', 'B', 'C'].map(k => document.getElementById('team-' + k).value), three: !document.getElementById('tc-teamC').hidden,
              names: [...document.querySelectorAll('#roster-A li, #roster-B li, #roster-C li')].map(l => l.innerText.split('\\n').slice(0, 2).join(' ')), v: document.getElementById('verdict-title').textContent.trim() })"""
        def add(side, name):
            pg.fill(f"#search-{side}", name); pg.wait_for_timeout(350); pg.locator(f"#results-{side} button").first.click(); pg.wait_for_timeout(250)
        pg.click("#tab-trade"); pg.wait_for_timeout(700)
        pg.evaluate("() => { const s = document.getElementById('team-B'); s.value = [...s.options].filter(o => o.value && !o.disabled).slice(-1)[0].value; s.dispatchEvent(new Event('change', { bubbles: true })); }"); pg.wait_for_timeout(500)
        add("A", "Jaxon Smith-Njigba"); add("B", "Jahmyr Gibbs"); add("B", "Dak Prescott")
        t0 = pg.evaluate(TR)
        pg.evaluate(ACT, "disconnect"); pg.wait_for_timeout(400)
        t1 = pg.evaluate(TR)
        check(f"[{tag}] Disconnect keeps the trade's players", (t1["A"], t1["B"], t1["names"]) == (t0["A"], t0["B"], t0["names"]) and t0["A"] == 1 and t0["B"] == 2, f"{t0} {t1}")
        add("A", "Brock Bowers")   # the trade can be changed while disconnected
        pg.click("#toast .toast-act") if pg.locator("#toast .toast-act").count() else pg.evaluate("() => window.__nope = 1"); pg.wait_for_timeout(1200)
        t2 = pg.evaluate(TR)
        check(f"[{tag}] Undo keeps the trade, changes made meanwhile included", t2["A"] == 2 and t2["B"] == 2 and t2["names"][-2:] == t0["names"][-2:], str(t2))
        check(f"[{tag}] and gives each side its team back", t2["t"][:2] == t0["t"][:2] and pg.evaluate(TAB) == "tab-trade" and "reconnected" in pg.evaluate(TOAST) and "again" not in pg.evaluate(TOAST), f"{t0['t']} -> {t2['t']} · {pg.evaluate(TOAST)}")
        if width >= 600:
            pg.click("#add-third"); pg.wait_for_timeout(500)
            pg.evaluate("() => { const s = document.getElementById('team-C'); const used = ['A', 'B'].map(k => document.getElementById('team-' + k).value); s.value = [...s.options].filter(o => o.value && !o.disabled && !used.includes(o.value))[3].value; s.dispatchEvent(new Event('change', { bubbles: true })); }"); pg.wait_for_timeout(500)
            t3 = pg.evaluate(TR)
            pg.evaluate(ACT, "disconnect"); pg.wait_for_timeout(400); pg.click("#toast .toast-act"); pg.wait_for_timeout(1200)
            t4 = pg.evaluate(TR)
            check(f"[{tag}] a three-team trade comes back with all three teams and its players", t3["three"] and t4["three"] and t4["t"] == t3["t"] and t4["names"] == t3["names"], f"{t3} -> {t4}")
        pg.evaluate("() => document.getElementById('clear-btn') && document.getElementById('clear-btn').click()"); pg.wait_for_timeout(300)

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
