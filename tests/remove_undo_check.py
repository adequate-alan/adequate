#!/usr/bin/env python3
"""Trade calculator: removing a player offers Undo (Alan, Dec 11, motion audit #13 "animated Undo").

  - × removes him at once (totals, verdict update as before) and a toast says "Removed <name>" with Undo;
  - Undo puts him back in the same place on the same side (and, in a three-team trade, with who sends him), he settles
    back into his row (tc-new) and the totals return to what they were;
  - after any other change (a player added or removed, a team picked) Undo changes nothing and says so;
  - keyboard: Enter on × moves focus to Undo, Enter on Undo puts focus on his × again;
  - 1440 and 390 (touch), dark and light, reduced motion. Synthetic league only, real controls.

Run: python3 tests/remove_undo_check.py
"""
import os, re, pathlib
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
src = (ROOT / "tests" / "league_hub_check.py").read_text()
exec(src.split("failures = []")[0])   # sleeper(), serve(), L1, name_of

failures = []
def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok or detail == "" else f"  [{detail}]"))
    if not ok: failures.append(name)

STATE = """() => { const side = x => [...document.querySelectorAll('#roster-' + x + ' button.remove')].map(b => b.dataset.id);
  const from = x => [...document.querySelectorAll('#roster-' + x + ' [data-from]')].map(s => s.dataset.from + ':' + s.value);
  return JSON.stringify({ A: side('A'), B: side('B'), C: document.getElementById('side-C').hidden ? [] : side('C'), from: ['A', 'B', 'C'].map(from),
    teams: ['A', 'B', 'C'].map(x => document.getElementById('team-' + x).value) }); }"""
TOTALS = "() => [document.getElementById('total-A').textContent, document.getElementById('total-B').textContent].join('|')"
TOAST = "() => { const t = document.getElementById('toast'); return t.hidden ? '' : t.textContent; }"
P = lambda r, i: name_of[L1["rosters"][r]["players"][i]]

def setsel(page, id_, v):
    page.evaluate("([id, v]) => { const s = document.getElementById(id); s.value = v; s.dispatchEvent(new Event('change', { bubbles: true })); }", [id_, v])
def add(page, side, name):
    page.fill(f"#search-{side}", name); page.wait_for_timeout(300); page.locator(f"#results-{side} button").first.click(); page.wait_for_timeout(300)
def rm(page, side, i):
    page.locator(f"#roster-{side} button.remove").nth(i).click(); page.wait_for_timeout(120)
def undo(page):
    page.locator("#toast .toast-act").click(); page.wait_for_timeout(120)

PORT = serve()
with sync_playwright() as pw:
    br = pw.chromium.launch(**({"executable_path": os.environ["CHROMIUM"]} if os.environ.get("CHROMIUM") else {})) if os.environ.get("BROWSER", "chromium") == "chromium" else getattr(pw, os.environ["BROWSER"]).launch()
    print(f"NOTE {br.browser_type.name} {br.version}")
    for width, theme, reduced in ((1440, "dark", False), (390, "light", False), (390, "dark", False), (1440, "light", False), (390, "dark", True)):
        tag = f"{width} {theme}{' reduced motion' if reduced else ''}"
        ctx = br.new_context(viewport={"width": width, "height": 900}, reduced_motion="reduce" if reduced else "no-preference",
                             **({"has_touch": True, "is_mobile": True} if width < 600 and br.browser_type.name != "firefox" else {}))
        page = ctx.new_page(); errs = []; page.on("pageerror", lambda e: errs.append(str(e)))
        page.route("https://api.sleeper.app/**", sleeper)
        page.route(re.compile(r"https://(sleepercdn\.com|a\.espncdn\.com|fonts\.(googleapis|gstatic)\.com|use\.typekit\.net|p\.typekit\.net)/.*"), lambda r: r.abort())
        page.add_init_script(f"if (!sessionStorage.getItem('t')) {{ sessionStorage.setItem('t', '1'); localStorage.clear(); localStorage.setItem('spm_theme', '{theme}'); }}")
        page.goto(f"http://127.0.0.1:{PORT}/#rankings"); page.wait_for_selector("#rank-body tr.player", state="attached"); page.wait_for_timeout(1500)
        page.evaluate("() => { const b = document.createElement('button'); b.dataset.act = 'account'; document.getElementById('league-menu').append(b); b.click(); b.remove(); }")
        page.wait_for_timeout(400); page.fill("#sd-username", "tester"); page.press("#sd-username", "Enter")
        page.wait_for_selector("#sd-leagues [data-league='L1']"); page.wait_for_timeout(200)
        page.click("#sd-leagues [data-league='L1']"); page.wait_for_function("() => !document.querySelector('dialog[open]')"); page.wait_for_timeout(1500)
        page.click("#tab-trade"); page.wait_for_timeout(600)
        state = lambda: page.evaluate(STATE)

        add(page, "A", P(2, 0)); add(page, "A", P(2, 1)); add(page, "A", P(2, 2)); add(page, "B", P(0, 1)); page.wait_for_timeout(800)
        before, tot = state(), page.evaluate(TOTALS)
        name = page.locator("#roster-A .tc-pl-name").nth(1).inner_text()
        rm(page, "A", 1)
        check(f"[{tag}] × removes him at once", '"A":[' in state() and len(page.locator("#roster-A button.remove").all()) == 2)
        t = page.evaluate(TOAST)
        check(f"[{tag}] the toast names him and offers Undo", f"Removed {name}" in t and page.locator("#toast .toast-act").count() == 1, t)
        page.wait_for_timeout(600)
        check(f"[{tag}] the totals change", page.evaluate(TOTALS) != tot)
        undo(page)
        check(f"[{tag}] Undo puts him back in the same place", state() == before, state())
        cls = page.evaluate("() => document.querySelectorAll('#roster-A li.tc-pl')[1].className")
        check(f"[{tag}] he settles back into his row", "tc-new" in cls, cls)
        anims = page.evaluate("() => document.querySelectorAll('#roster-A li.tc-pl')[1].getAnimations().length")
        if reduced: check(f"[{tag}] reduced motion: nothing moves", anims == 0, str(anims))
        page.wait_for_timeout(800)
        check(f"[{tag}] the totals return to what they were", page.evaluate(TOTALS) == tot, page.evaluate(TOTALS) + " vs " + tot)
        check(f"[{tag}] the offer is gone after Undo", page.locator("#toast .toast-act").count() == 0 or page.evaluate(TOAST) == "")

        # a change after the removal: Undo changes nothing and says so
        rm(page, "A", 0); after = None
        add(page, "B", P(0, 2)); after = state()
        undo(page)
        check(f"[{tag}] after adding a player, Undo changes nothing", state() == after, state())
        check(f"[{tag}] ... and says so", "changed" in page.evaluate(TOAST), page.evaluate(TOAST))
        rm(page, "B", 0); after = state()
        setsel(page, "team-B", page.evaluate("() => [...document.getElementById('team-B').options].map(o => o.value).filter(v => v && v !== document.getElementById('team-B').value && v !== document.getElementById('team-A').value)[0]"))
        page.wait_for_timeout(300); after = state()
        if page.locator("#toast .toast-act").count():
            undo(page)
            check(f"[{tag}] after a team pick, Undo changes nothing", state() == after, state())

        # keyboard
        page.click("#clear-btn"); page.wait_for_timeout(150)
        add(page, "A", P(2, 0)); add(page, "A", P(2, 1)); add(page, "B", P(0, 1)); page.wait_for_timeout(500)
        b2 = state()
        page.locator("#roster-A button.remove").nth(0).focus(); page.keyboard.press("Enter"); page.wait_for_timeout(150)
        check(f"[{tag}] keyboard: focus moves to Undo", page.evaluate("() => document.activeElement.classList.contains('toast-act')"))
        page.keyboard.press("Enter"); page.wait_for_timeout(200)
        check(f"[{tag}] keyboard: Undo restores him", state() == b2, state())
        fid = page.evaluate("() => document.activeElement.matches('#roster-A button.remove') && document.activeElement.dataset.id")
        check(f"[{tag}] keyboard: focus lands on his × again", fid == b2.split('"A":["')[1].split('"')[0], str(fid))

        # three-team: who sends him comes back
        page.click("#clear-btn"); page.wait_for_timeout(100)
        page.click("#add-third"); page.wait_for_timeout(300)
        setsel(page, "team-A", "1"); setsel(page, "team-B", "3"); setsel(page, "team-C", "5"); page.wait_for_timeout(300)
        add(page, "A", P(2, 0)); add(page, "A", P(4, 1)); add(page, "B", P(4, 0)); add(page, "C", P(0, 1))
        sel = page.locator("#roster-A [data-from]").first
        if sel.count():
            flip = sel.evaluate("s => [...s.options].map(o => o.value).find(v => v !== s.value)")
            sel.evaluate("(s, v) => { s.value = v; s.dispatchEvent(new Event('change', { bubbles: true })); }", flip); page.wait_for_timeout(250)
        b3 = state()
        rm(page, "A", 0); undo(page); page.wait_for_timeout(200)
        check(f"[{tag}] three-team: Undo restores him with who sends him", state() == b3 and sel.count() > 0, state() + " vs " + b3)
        page.click("#remove-third"); page.wait_for_timeout(200)

        # the offer leaves on its own
        add(page, "A", P(2, 3)); rm(page, "A", 0)
        page.mouse.move(0, 0); page.wait_for_timeout(9000)
        check(f"[{tag}] the offer leaves after a few seconds", page.locator("#toast .toast-act").count() == 0 or page.evaluate(TOAST) == "")
        sw = page.evaluate("() => document.documentElement.scrollWidth - innerWidth")
        check(f"[{tag}] no sideways page scroll", sw <= 0, str(sw))
        check(f"[{tag}] no page errors", not errs, str(errs[:2]))
        ctx.close()
    br.close()

print(f"\n{'All remove-undo checks passed.' if not failures else str(len(failures)) + ' remove-undo check(s) failed.'}")
raise SystemExit(1 if failures else 0)
