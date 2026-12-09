#!/usr/bin/env python3
"""The league menu answers the arrow keys (audit L8, Alan Dec 8).

The chip opens a role="menu": ArrowDown / ArrowUp from the chip open it on the first / last item, the arrows move
inside with wrap-around, Home and End jump, Escape closes and returns focus to the chip, Tab closes it, and Enter
on an item acts. Synthetic league only.

Run: python3 tests/league_menu_keys_check.py
"""
import os, re, sys, pathlib
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
src = (ROOT / "tests" / "league_hub_check.py").read_text()
exec(src.split("failures = []")[0])   # sleeper(), serve()

failures = []
def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok or detail == "" else f"  [{detail}]"))
    if not ok: failures.append(name)

ST = """() => { const m = document.getElementById('league-menu'), it = [...m.querySelectorAll('[role="menuitem"]')].filter(b => !b.disabled && b.offsetParent), a = document.activeElement;
  return { open: !m.hidden, n: it.length, i: it.indexOf(a), chip: a === document.getElementById('league-chip'), exp: document.getElementById('league-chip').getAttribute('aria-expanded'), txt: a ? a.textContent.trim().slice(0, 30) : '' }; }"""

PORT = serve()
with sync_playwright() as pw:
    br = pw.chromium.launch(**({"executable_path": os.environ["CHROMIUM"]} if os.environ.get("CHROMIUM") else {}))
    pg = br.new_page(viewport={"width": 1440, "height": 900}); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.route("https://api.sleeper.app/**", sleeper)
    pg.route(re.compile(r"https://(sleepercdn\.com|a\.espncdn\.com|fonts\.(googleapis|gstatic)\.com)/.*"), lambda r: r.abort())
    pg.add_init_script("if (!sessionStorage.getItem('t')) { sessionStorage.setItem('t', '1'); localStorage.clear(); }")
    pg.goto(f"http://127.0.0.1:{PORT}/#rankings"); pg.wait_for_selector("#rank-body tr.player", state="attached"); pg.wait_for_timeout(1500)
    pg.evaluate("() => { const b = document.createElement('button'); b.dataset.act = 'account'; document.getElementById('league-menu').append(b); b.click(); b.remove(); }")
    pg.wait_for_timeout(400); pg.fill("#sd-username", "tester"); pg.press("#sd-username", "Enter")
    pg.wait_for_selector("#sd-leagues [data-league='L1']"); pg.wait_for_timeout(200)
    pg.click("#sd-leagues [data-league='L1']"); pg.wait_for_function("() => !document.querySelector('dialog[open]')"); pg.wait_for_timeout(1500)
    st = lambda: pg.evaluate(ST)

    pg.focus("#league-chip"); pg.keyboard.press("ArrowDown"); pg.wait_for_timeout(150); s = st(); n = s["n"]
    check("ArrowDown on the chip opens the menu on its first item", s["open"] and s["i"] == 0 and s["exp"] == "true" and n >= 4, str(s))
    pg.keyboard.press("ArrowDown"); pg.keyboard.press("ArrowDown"); s = st()
    check("ArrowDown moves down the items", s["i"] == 2, str(s))
    pg.keyboard.press("ArrowUp"); s = st()
    check("ArrowUp moves back up", s["i"] == 1, str(s))
    pg.keyboard.press("End"); s = st()
    check("End jumps to the last item", s["i"] == n - 1, str(s))
    pg.keyboard.press("ArrowDown"); s = st()
    check("ArrowDown on the last item wraps to the first", s["i"] == 0, str(s))
    pg.keyboard.press("ArrowUp"); s = st()
    check("ArrowUp on the first item wraps to the last", s["i"] == n - 1, str(s))
    pg.keyboard.press("Home"); s = st()
    check("Home jumps to the first item", s["i"] == 0, str(s))
    y0 = pg.evaluate("() => scrollY"); pg.keyboard.press("ArrowDown")
    check("The arrows don't scroll the page", pg.evaluate("() => scrollY") == y0)
    pg.keyboard.press("Escape"); pg.wait_for_timeout(150); s = st()
    check("Escape closes the menu and returns focus to the chip", not s["open"] and s["chip"] and s["exp"] == "false", str(s))

    pg.keyboard.press("ArrowUp"); pg.wait_for_timeout(150); s = st()
    check("ArrowUp on the chip opens the menu on its last item", s["open"] and s["i"] == s["n"] - 1, str(s))
    pg.keyboard.press("Tab"); pg.wait_for_timeout(150); s = st()
    check("Tab leaves the menu and closes it", not s["open"], str(s))

    # Enter on an item acts: switch to the other league
    pg.focus("#league-chip"); pg.keyboard.press("ArrowDown"); pg.wait_for_timeout(150)
    for _ in range(n):
        if pg.evaluate("() => document.activeElement.dataset.league === 'L2'"): break
        pg.keyboard.press("ArrowDown")
    on_l2 = pg.evaluate("() => document.activeElement.dataset.league === 'L2'")
    pg.keyboard.press("Enter"); pg.wait_for_timeout(1800)
    check("Enter on a league item switches to it", on_l2 and '"activeId":"L2"' in pg.evaluate("() => localStorage.getItem('spm_sleeper')"), str(on_l2))

    # mouse use is unchanged: click opens without moving focus into the menu
    pg.click("#league-chip"); pg.wait_for_timeout(150); s = st()
    check("A click still opens the menu with focus left on the chip", s["open"] and s["chip"], str(s))
    pg.keyboard.press("ArrowDown"); s = st()
    check("and ArrowDown then enters it", s["i"] == 0, str(s))
    pg.keyboard.press("Escape")
    check("no page errors", not errs, "; ".join(errs[:2]))
    br.close()
if failures:
    print(f"\n{len(failures)} failure(s):"); [print("  " + f) for f in failures]; sys.exit(1)
print("\nAll league menu key checks passed.")
