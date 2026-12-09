#!/usr/bin/env python3
"""Hover cards open only after the pointer really moves (audit T1, Alan Dec 8).

A row re-rendered under a still pointer (a position filter, a search, a refresh) used to open a hover card by
itself. Now a card waits for a real pointer movement over its trigger; an ordinary hover opens it after the same
delay as before, keyboard focus still opens it at once, and a card whose row was re-rendered away closes.

Run: python3 tests/hover_arm_check.py
"""
import os, re, sys, pathlib, functools, http.server, socketserver, threading
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
failures = []
def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok or detail == "" else f"  [{detail}]"))
    if not ok: failures.append(name)

h = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(ROOT)); h.log_message = lambda *a: None
srv = socketserver.TCPServer(("127.0.0.1", 0), h); threading.Thread(target=srv.serve_forever, daemon=True).start()
PORT = srv.server_address[1]

OPEN = "() => { const c = document.getElementById('hc'); return !!c && !c.hidden && c.getBoundingClientRect().height > 0 ? c.textContent.replace(/\\s+/g, ' ').trim().slice(0, 60) : ''; }"
CELL = """i => { const td = document.querySelectorAll('#rank-body tr.player td.val[data-hc]')[i]; td.scrollIntoView({ block: 'center' }); const r = td.getBoundingClientRect();
  return { x: Math.round(r.left + r.width / 2), y: Math.round(r.top + r.height / 2), name: td.closest('tr').querySelector('.name, .pl-name, .player-name, .nm')?.textContent.trim() || td.closest('tr').textContent.trim().slice(0, 40) }; }"""
UNDER = "([x, y]) => { const e = document.elementFromPoint(x, y), t = e && e.closest('[data-hc]'); return t ? t.dataset.hc : ''; }"

with sync_playwright() as pw:
    br = pw.chromium.launch(**({"executable_path": os.environ["CHROMIUM"]} if os.environ.get("CHROMIUM") else {}))
    for theme in ("dark", "light"):
        tag = theme
        pg = br.new_page(viewport={"width": 1440, "height": 900}); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.route(re.compile(r"https://(api\.sleeper\.app|sleepercdn\.com|a\.espncdn\.com|fonts\.(googleapis|gstatic)\.com|use\.typekit\.net)/.*"), lambda r: r.abort())
        pg.add_init_script(f"if (!sessionStorage.getItem('t')) {{ sessionStorage.setItem('t', '1'); localStorage.clear(); localStorage.setItem('spm_theme', '{theme}'); }}")
        pg.goto(f"http://127.0.0.1:{PORT}/#rankings"); pg.wait_for_selector("#rank-body tr.player", state="attached"); pg.wait_for_timeout(1500)
        c = pg.evaluate(CELL, 2)

        # 1. an ordinary hover still opens the card, after the usual delay
        pg.mouse.move(c["x"] - 300, c["y"] - 200); pg.wait_for_timeout(100)
        pg.mouse.move(c["x"], c["y"], steps=6); pg.wait_for_timeout(120)
        early = pg.evaluate(OPEN)
        pg.wait_for_timeout(500); a = pg.evaluate(OPEN)
        check(f"[{tag}] a real hover opens the card, not before its delay", bool(a) and not early, f"early={early!r} open={a!r}")
        first = pg.evaluate(UNDER, [c["x"], c["y"]])

        # 2. the open card's row is re-rendered away under a still pointer: it closes, and no other opens by itself
        pg.evaluate("() => document.querySelector('#pos-chips [data-pos=\"QB\"]').click()"); pg.wait_for_timeout(900)
        now = pg.evaluate(UNDER, [c["x"], c["y"]])
        check(f"[{tag}] (the filter put another player's cell under the still pointer)", bool(now) and now != first, f"{first} -> {now}")
        check(f"[{tag}] no card is open after the re-render with the pointer at rest", pg.evaluate(OPEN) == "", pg.evaluate(OPEN))
        pg.wait_for_timeout(900)
        check(f"[{tag}] and none opens later by itself", pg.evaluate(OPEN) == "", pg.evaluate(OPEN))

        # 3. the smallest real movement over that cell opens its card
        pg.mouse.move(c["x"] + 2, c["y"] + 1); pg.wait_for_timeout(700)
        b = pg.evaluate(OPEN)
        check(f"[{tag}] moving the pointer over the new cell opens its card", bool(b) and b != a, f"{a!r} / {b!r}")
        pg.mouse.move(40, 500, steps=4); pg.wait_for_timeout(900)
        check(f"[{tag}] leaving closes it", pg.evaluate(OPEN) == "")

        # 4. no card open, rows appear under a resting pointer (search cleared): nothing opens until the pointer moves
        pg.evaluate("() => document.querySelector('#pos-chips [data-pos=\"ALL\"]').click()"); pg.wait_for_timeout(500)
        c = pg.evaluate(CELL, 1)
        pg.evaluate("() => { const s = document.getElementById('rank-search'); s.value = 'zzzzqq'; s.dispatchEvent(new Event('input', { bubbles: true })); }"); pg.wait_for_timeout(500)
        pg.mouse.move(c["x"] - 60, c["y"] - 40); pg.mouse.move(c["x"], c["y"], steps=3); pg.wait_for_timeout(1300)   # past the warm window of the last card
        check(f"[{tag}] (nothing under the pointer while the search is empty-handed)", pg.evaluate(UNDER, [c["x"], c["y"]]) == "" and pg.evaluate(OPEN) == "")
        pg.evaluate("() => { const s = document.getElementById('rank-search'); s.value = ''; s.dispatchEvent(new Event('input', { bubbles: true })); }"); pg.wait_for_timeout(1200)
        under = pg.evaluate(UNDER, [c["x"], c["y"]])
        check(f"[{tag}] (rows came back under the still pointer)", bool(under), under)
        check(f"[{tag}] rows appearing under a resting pointer open no card", pg.evaluate(OPEN) == "", pg.evaluate(OPEN))
        pg.mouse.move(c["x"] + 1, c["y"] + 1); pg.wait_for_timeout(700)
        check(f"[{tag}] the first real movement opens it", bool(pg.evaluate(OPEN)))
        pg.mouse.move(40, 500, steps=4); pg.wait_for_timeout(900)

        # 5. keyboard focus still opens a tooltip at once, with no pointer movement
        ok = pg.evaluate("""() => { const b = [...document.querySelectorAll('button[title], [data-info]')].find(x => x.offsetParent && x.getBoundingClientRect().top > 0 && x.getBoundingClientRect().top < innerHeight); if (!b) return 'none'; window.__b = b; return 'ok'; }""")
        pg.keyboard.press("Tab")
        for _ in range(60):
            if pg.evaluate("() => { const a = document.activeElement; return !!a && a.matches(':focus-visible') && (a.hasAttribute('title') || a.hasAttribute('data-info') || !!a.closest('[data-hc]')) && !a.matches('input, textarea, select'); }"): break
            # board values left the Tab order (L4, #225): from a player's name, Right arrow moves focus to his value
            if pg.evaluate("() => { const a = document.activeElement; return !!a && !!a.closest('#rank-body') && a.matches('.pl-link'); }"):
                pg.wait_for_timeout(250); pg.keyboard.press("ArrowRight"); pg.wait_for_timeout(100); continue
            pg.keyboard.press("Tab")
        pg.wait_for_timeout(150)
        check(f"[{tag}] keyboard focus opens a tooltip at once", bool(pg.evaluate(OPEN)), ok)
        check(f"[{tag}] no page errors", not errs, "; ".join(errs[:2]))
        pg.close()
    br.close()
srv.shutdown()
if failures:
    print(f"\n{len(failures)} failure(s):"); [print("  " + f) for f in failures]; sys.exit(1)
print("\nAll hover arming checks passed.")
