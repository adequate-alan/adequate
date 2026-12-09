#!/usr/bin/env python3
"""Trade calculator: Clear offers Undo (audit A3, Alan Dec 8).

Clear empties the trade at once and "Trade cleared · Undo" sits beside it. Undo restores the whole trade (every
side, the picked teams, the third team and who sends whom, Balance's own undo). The offer does not expire on a
timer; it ends as soon as a new trade starts (a player added, a team or the third team changed, another league),
so Undo never overwrites one. Driven through the real controls, synthetic league only.

Run: python3 tests/clear_undo_check.py   (SHOTS=dir saves screenshots)
"""
import os, re, sys, pathlib
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
src = (ROOT / "tests" / "league_hub_check.py").read_text()
exec(src.split("failures = []")[0])   # sleeper(), serve(), L1, name_of

SHOTS = os.environ.get("SHOTS")
failures = []
def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok or detail == "" else f"  [{detail}]"))
    if not ok: failures.append(name)

# what the calculator shows: every side's players in order, who sends each (3-team), the teams, the third team
STATE = """() => { const side = x => [...document.querySelectorAll('#roster-' + x + ' button.remove')].map(b => b.dataset.id);
  const from = x => [...document.querySelectorAll('#roster-' + x + ' [data-from]')].map(s => s.dataset.from + ':' + s.value);
  return JSON.stringify({ A: side('A'), B: side('B'), C: document.getElementById('side-C').hidden ? [] : side('C'), from: ['A', 'B', 'C'].map(from),
    teams: ['A', 'B', 'C'].map(x => document.getElementById('team-' + x).value), three: !document.getElementById('side-C').hidden }); }"""
N = "() => document.querySelectorAll('#roster-A button.remove, #roster-B button.remove, #roster-C button.remove').length"
OFFER = "() => !document.getElementById('tc-cleared').hidden"
P = lambda r, i: name_of[L1["rosters"][r]["players"][i]]

def setsel(page, id_, v):
    page.evaluate("([id, v]) => { const s = document.getElementById(id); s.value = v; s.dispatchEvent(new Event('change', { bubbles: true })); }", [id_, v])
def add(page, side, name):
    page.fill(f"#search-{side}", name); page.wait_for_timeout(300); page.locator(f"#results-{side} button").first.click(); page.wait_for_timeout(300)

def run(pw, width, theme):
    tag = f"{width} {theme}"
    br = pw.chromium.launch(**({"executable_path": os.environ["CHROMIUM"]} if os.environ.get("CHROMIUM") else {}))
    ctx = br.new_context(viewport={"width": width, "height": 900}, **({"has_touch": True, "is_mobile": True} if width < 600 else {}))
    page = ctx.new_page(); errs = []; page.on("pageerror", lambda e: errs.append(str(e)))
    page.route("https://api.sleeper.app/**", sleeper)
    page.route(re.compile(r"https://(sleepercdn\.com|a\.espncdn\.com|fonts\.(googleapis|gstatic)\.com)/.*"), lambda r: r.abort())
    page.add_init_script(f"if (!sessionStorage.getItem('t')) {{ sessionStorage.setItem('t', '1'); localStorage.clear(); localStorage.setItem('spm_theme', '{theme}'); }}")
    page.goto(f"http://127.0.0.1:{PORT}/#rankings"); page.wait_for_selector("#rank-body tr.player", state="attached"); page.wait_for_timeout(1500)
    page.evaluate("() => { const b = document.createElement('button'); b.dataset.act = 'account'; document.getElementById('league-menu').append(b); b.click(); b.remove(); }")
    page.wait_for_timeout(400); page.fill("#sd-username", "tester"); page.press("#sd-username", "Enter")
    page.wait_for_selector("#sd-leagues [data-league='L1']"); page.wait_for_timeout(200)
    page.click("#sd-leagues [data-league='L1']"); page.wait_for_function("() => !document.querySelector('dialog[open]')"); page.wait_for_timeout(1500)
    page.click("#tab-trade"); page.wait_for_timeout(600)
    state = lambda: page.evaluate(STATE)
    offer = lambda: page.evaluate(OFFER)
    def build():
        add(page, "A", P(2, 0)); add(page, "A", P(2, 1)); add(page, "B", P(0, 1))

    page.click("#clear-btn"); page.wait_for_timeout(100)
    check(f"[{tag}] empty calculator: Clear offers nothing to undo", not offer())

    build(); before = state()
    check(f"[{tag}] a 2-for-1 is built with both teams picked", page.evaluate(N) == 3 and '""' not in before.split('"teams"')[1].split("]")[0].rsplit(",", 1)[0], before)
    if SHOTS: page.screenshot(path=f"{SHOTS}/before_{width}_{theme}.png")
    page.click("#clear-btn"); page.wait_for_timeout(200)
    check(f"[{tag}] Clear empties the trade at once", page.evaluate(N) == 0)
    txt = page.inner_text("#tc-cleared") if offer() else ""
    check(f"[{tag}] 'Trade cleared · Undo' shows", "Trade cleared" in txt and "Undo" in txt, txt)
    geo = page.evaluate("""() => { const c = document.getElementById('clear-btn').getBoundingClientRect(), u = document.getElementById('clear-undo').getBoundingClientRect(), w = document.getElementById('tc-cleared').getBoundingClientRect();
      return { dy: Math.round(w.top - c.top), dx: Math.round(w.left - c.right), h: u.height, inView: w.right <= innerWidth + 1 && w.left >= 0, over: document.documentElement.scrollWidth > innerWidth + 1 }; }""")
    check(f"[{tag}] the offer sits by Clear, on screen, no sideways scroll", abs(geo["dy"]) < 50 and abs(geo["dx"]) < 420 and geo["inView"] and not geo["over"], str(geo))
    check(f"[{tag}] Undo is a comfortable target", geo["h"] >= 30, str(geo))
    check(f"[{tag}] the offer is announced (role=status)", page.get_attribute("#tc-cleared", "role") == "status")
    if SHOTS: page.screenshot(path=f"{SHOTS}/cleared_{width}_{theme}.png")
    page.wait_for_timeout(7000)
    check(f"[{tag}] the offer does not expire on a timer", offer())
    page.click("#clear-undo"); page.wait_for_timeout(300)
    check(f"[{tag}] Undo restores the whole trade (players in order, teams)", state() == before, state())
    check(f"[{tag}] the offer is gone after Undo and focus returns to Clear", not offer() and page.evaluate("() => document.activeElement.id") == "clear-btn")
    check(f"[{tag}] the verdict is back", page.evaluate("() => !!document.getElementById('verdict-title').textContent.trim()"))

    # a new trade ends the offer
    page.click("#clear-btn"); page.wait_for_timeout(100)
    add(page, "A", P(3, 0)); fresh = state()
    check(f"[{tag}] adding a player after Clear ends the offer", not offer())
    page.evaluate("() => document.getElementById('clear-undo').click()"); page.wait_for_timeout(150)
    check(f"[{tag}] a stray Undo click never overwrites the new trade", state() == fresh, state())
    page.click("#clear-btn"); page.wait_for_timeout(100); page.click("#clear-undo"); page.wait_for_timeout(200)
    check(f"[{tag}] Undo brings back the most recent trade only", state() == fresh, state())

    # picking another team after Clear ends the offer
    page.click("#clear-btn"); page.wait_for_timeout(100)
    check(f"[{tag}] (offer showing before the team pick)", offer())
    other = page.evaluate("() => { const a = document.getElementById('team-A').value, b = document.getElementById('team-B'); return [...b.options].map(o => o.value).find(v => v && v !== a && v !== b.value); }")
    setsel(page, "team-B", other); page.wait_for_timeout(250)
    check(f"[{tag}] picking another team after Clear ends the offer", not offer())

    # Balance's own Undo survives Clear then Undo
    page.reload(); page.wait_for_selector("#rank-body tr.player", state="attached"); page.wait_for_timeout(1500); page.click("#tab-trade"); page.wait_for_timeout(600)
    add(page, "A", P(2, 0)); add(page, "B", P(0, 8)); page.wait_for_timeout(300)
    bal = False
    if page.locator("#balance-btn").is_visible():
        page.click("#balance-btn"); page.wait_for_timeout(300)
        if page.locator("#balance-list button[data-ids]").count():
            page.locator("#balance-list button[data-ids]").first.click(); page.wait_for_timeout(300)
            bal = page.evaluate("() => !document.getElementById('bal-undo').hidden")
    check(f"[{tag}] (Balance added a player and offers its Undo)", bal)
    if bal:
        b4 = state(); page.click("#clear-btn"); page.wait_for_timeout(150)
        hid = page.evaluate("() => document.getElementById('bal-undo').hidden")
        page.click("#clear-undo"); page.wait_for_timeout(250)
        check(f"[{tag}] Balance's Undo is back after Clear then Undo", hid and state() == b4 and page.evaluate("() => !document.getElementById('bal-undo').hidden"))

    # three-team trade
    page.click("#clear-btn"); page.wait_for_timeout(100)
    page.click("#add-third"); page.wait_for_timeout(300)
    setsel(page, "team-A", "1"); setsel(page, "team-B", "3"); setsel(page, "team-C", "5"); page.wait_for_timeout(300)
    add(page, "A", P(2, 0)); add(page, "B", P(4, 0)); add(page, "C", P(0, 1))
    sel = page.locator("#roster-A [data-from]").first
    if sel.count():
        flip = sel.evaluate("s => [...s.options].map(o => o.value).find(v => v !== s.value)")
        sel.evaluate("(s, v) => { s.value = v; s.dispatchEvent(new Event('change', { bubbles: true })); }", flip); page.wait_for_timeout(250)
    b3 = state()
    check(f"[{tag}] a three-team trade is built with a chosen sender", '"three":true' in b3 and page.evaluate(N) == 3 and sel.count() > 0, b3)
    page.click("#clear-btn"); page.wait_for_timeout(150)
    check(f"[{tag}] three-team: Clear empties every side, the third team stays", page.evaluate(N) == 0 and '"three":true' in state() and offer())
    if SHOTS: page.screenshot(path=f"{SHOTS}/cleared3_{width}_{theme}.png")
    page.click("#clear-undo"); page.wait_for_timeout(300)
    check(f"[{tag}] three-team: Undo restores all three sides and who sends whom", state() == b3, state())
    page.click("#clear-btn"); page.wait_for_timeout(100)
    page.click("#remove-third"); page.wait_for_timeout(200)
    check(f"[{tag}] removing the third team after Clear ends the offer", not offer())

    # keyboard
    build(); page.click("#clear-btn"); page.wait_for_timeout(100)
    page.focus("#clear-btn"); page.keyboard.press("Tab")
    check(f"[{tag}] Undo is the next Tab stop after Clear", page.evaluate("() => document.activeElement.id") == "clear-undo")
    page.keyboard.press("Enter"); page.wait_for_timeout(250)
    check(f"[{tag}] Enter on Undo restores the trade", page.evaluate(N) == 3)

    # another league ends the offer
    page.click("#clear-btn"); page.wait_for_timeout(100)
    page.evaluate("() => { const b = document.createElement('button'); b.dataset.act = 'account'; document.getElementById('league-menu').append(b); b.click(); b.remove(); }")
    page.wait_for_timeout(500)
    if page.locator("#sd-leagues [data-league='L2']").count() == 0 and page.locator("#sd-username").is_visible():
        page.fill("#sd-username", "tester"); page.press("#sd-username", "Enter")
    page.wait_for_selector("#sd-leagues [data-league='L2']"); page.wait_for_timeout(200)
    page.click("#sd-leagues [data-league='L2']"); page.wait_for_function("() => !document.querySelector('dialog[open]')"); page.wait_for_timeout(1500)
    page.click("#tab-trade"); page.wait_for_timeout(400)
    check(f"[{tag}] switching league ends the offer", not offer())
    check(f"[{tag}] no page errors", not errs, "; ".join(errs[:2]))
    br.close()

PORT = serve()
with sync_playwright() as pw:
    for width, theme in ((1440, "dark"), (390, "light"), (390, "dark"), (1440, "light")):
        if os.environ.get("ONE") and (width, theme) != (1440, "dark"): continue
        run(pw, width, theme)
if failures:
    print(f"\n{len(failures)} failure(s):"); [print("  " + f) for f in failures]; sys.exit(1)
print("\nAll clear / undo checks passed.")
