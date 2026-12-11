#!/usr/bin/env python3
"""Directional week transitions on the ordered week flows (Alan, Dec 11, motion audit #9: "directional transitions only
for ordered flows"): League -> Rosters and League -> Matchups.

  - every way of changing the week (Rosters ‹ ›, the Week menu, Current week; Matchups Week menu, Current week) brings
    the new week's content in from the side it moved toward: later week from the right (+14px), earlier from the left;
  - it slides once, on the draw that has the new week (not on the empty loading draw, not again on later redraws);
  - the same week again, a team pick, a subtab switch and a refresh never slide;
  - the week label and content change at once (no delay on the data); reduced motion: no slide at all;
  - 1440 and 390 (touch), dark and light. Synthetic league only.

Run: python3 tests/week_direction_check.py
"""
import os, re, pathlib
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
src = (ROOT / "tests" / "league_hub_check.py").read_text()
exec(src.split("failures = []")[0])   # sleeper(), serve(), freeze(), FRIDAY

failures = []
def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok or detail == "" else f"  [{detail}]"))
    if not ok: failures.append(name)

# every Web Animation with a horizontal slide is logged: which element, which direction
LOG = """(() => { const orig = Element.prototype.animate; window.__wk = [];
  Element.prototype.animate = function (k, o) { try { const t = JSON.stringify(k), m = t.match(/translateX\\((-?\\d+(?:\\.\\d+)?)px\\)/);
    if (m && /opacity/.test(t)) window.__wk.push({ el: this.matches('.ro-table') ? 'rosters' : this.matches('.mx-list') ? 'matchups' : this.className, x: +m[1] }); } catch (e) {}
    return orig.call(this, k, o); }; })();"""

def take(pg):
    return pg.evaluate("() => { const l = window.__wk.slice(); window.__wk.length = 0; return l; }")

def step(pg, tag, name, act, want, wait=700):
    take(pg); act(); pg.wait_for_timeout(wait)
    got = take(pg)
    if want is None:
        check(f"[{tag}] {name}: no slide", not got, str(got))
    else:
        sub, d = want
        ok = len(got) == 1 and got[0]["el"] == sub and (got[0]["x"] > 0) == (d > 0)
        check(f"[{tag}] {name}: slides once {'from the right' if d > 0 else 'from the left'}", ok, str(got))

def week_of(pg, sel):
    return pg.evaluate("(c) => { const s = document.querySelector(c); return s ? Number(s.value) : null; }", sel)

def click(pg, css):
    return lambda: pg.evaluate("(c) => document.querySelector(c).click()", css)

PORT = serve()
with sync_playwright() as pw:
    br = pw.chromium.launch(**({"executable_path": os.environ["CHROMIUM"]} if os.environ.get("CHROMIUM") else {})) if os.environ.get("BROWSER", "chromium") == "chromium" else getattr(pw, os.environ["BROWSER"]).launch()
    print(f"NOTE {br.browser_type.name} {br.version}")
    for width, theme, reduced in ((1440, "dark", False), (1440, "light", False), (390, "dark", False), (390, "light", False), (1440, "dark", True)):
        tag = f"{width} {theme}{' reduced motion' if reduced else ''}"
        ctx = br.new_context(viewport={"width": width, "height": 900}, reduced_motion="reduce" if reduced else "no-preference",
                             **({"has_touch": True, "is_mobile": True} if width < 600 and br.browser_type.name != "firefox" else {}))
        pg = ctx.new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
        freeze(pg, FRIDAY)
        pg.route("https://api.sleeper.app/**", sleeper)
        pg.route(re.compile(r"https://(sleepercdn\.com|a\.espncdn\.com|fonts\.(googleapis|gstatic)\.com|use\.typekit\.net|p\.typekit\.net)/.*"), lambda r: r.abort())
        pg.add_init_script("if (!sessionStorage.getItem('t')) { sessionStorage.setItem('t', '1'); localStorage.clear(); localStorage.setItem('spm_theme', '%s'); }" % theme)
        pg.add_init_script(LOG)
        pg.goto(f"http://127.0.0.1:{PORT}/#rankings"); pg.wait_for_selector("#rank-body tr.player", state="attached"); pg.wait_for_timeout(2000)
        pg.evaluate("() => { const b = document.createElement('button'); b.dataset.act = 'account'; document.getElementById('league-menu').append(b); b.click(); b.remove(); }")
        pg.wait_for_timeout(400)
        pg.fill("#sd-username", "tester"); pg.press("#sd-username", "Enter"); pg.wait_for_timeout(800)
        pg.locator("#sd-leagues [data-league='L1']").click(); pg.wait_for_timeout(1500)
        pg.evaluate("() => { location.hash = '#league'; }"); pg.wait_for_timeout(800)

        # Rosters
        take(pg)
        pg.evaluate("() => [...document.querySelectorAll('.lg-subtabs button')].find(b => /roster/i.test(b.textContent)).click()"); pg.wait_for_timeout(1500)
        check(f"[{tag}] opening Rosters: no slide", not take(pg))
        pg.wait_for_selector(".ro-main .ro-table")
        w0 = week_of(pg, "#ro-week")
        want = lambda d, sub="rosters": None if reduced else (sub, d)
        step(pg, tag, "Rosters ‹ previous week", click(pg, ".ro-wk-btn[aria-label='Previous week']"), want(-1))
        check(f"[{tag}] Rosters ‹ changes the week at once", week_of(pg, "#ro-week") == w0 - 1, str((w0, week_of(pg, "#ro-week"))))
        step(pg, tag, "Rosters › next week", click(pg, ".ro-wk-btn[aria-label='Next week']"), want(1))
        step(pg, tag, "Rosters Week menu to an earlier week", lambda: pg.select_option("#ro-week", "1"), want(-1))
        step(pg, tag, "Rosters Current week (later)", click(pg, "button.link[data-ro-week]"), want(1))
        check(f"[{tag}] Rosters back on the current week", week_of(pg, "#ro-week") == w0, str(week_of(pg, "#ro-week")))
        step(pg, tag, "Rosters Week menu to the same week", lambda: pg.select_option("#ro-week", str(w0)), None)
        step(pg, tag, "Rosters team pick", lambda: pg.evaluate("() => document.querySelectorAll('.ro-picker .ro-pick')[2].click()"), None)
        # a later week that hasn't loaded yet: one slide, when it arrives, none on the redraws after
        step(pg, tag, "Rosters › to a week still loading", click(pg, ".ro-wk-btn[aria-label='Next week']"), want(1), wait=1500)
        step(pg, tag, "Rosters redraw after the slide (team pick)", lambda: pg.evaluate("() => document.querySelectorAll('.ro-picker .ro-pick')[1].click()"), None)

        # Matchups
        step(pg, tag, "switching to Matchups", lambda: pg.evaluate("() => [...document.querySelectorAll('.lg-subtabs button')].find(b => /matchup/i.test(b.textContent)).click()"), None, wait=1500)
        pg.wait_for_selector(".mx-list")
        m0 = week_of(pg, "#mx-week")
        step(pg, tag, "Matchups Week menu to an earlier week", lambda: pg.select_option("#mx-week", str(m0 - 2)), want(-1, "matchups"))
        check(f"[{tag}] Matchups week changes at once", week_of(pg, "#mx-week") == m0 - 2, str(week_of(pg, "#mx-week")))
        step(pg, tag, "Matchups Current week (later)", click(pg, "[data-mx-week]"), want(1, "matchups"))
        step(pg, tag, "Matchups Week menu to a later week", lambda: pg.select_option("#mx-week", str(m0 + 1)), want(1, "matchups"), wait=1500)
        if pg.evaluate("() => !!document.querySelector('[data-mx-refresh]')"):
            step(pg, tag, "Matchups refresh", click(pg, "[data-mx-refresh]"), None, wait=1200)
        sw = pg.evaluate("() => document.documentElement.scrollWidth - innerWidth")
        check(f"[{tag}] no sideways page scroll", sw <= 0, str(sw))
        check(f"[{tag}] no page errors", not errs, str(errs[:2]))
        ctx.close()
    br.close()

print(f"\n{'All week direction checks passed.' if not failures else str(len(failures)) + ' week direction check(s) failed.'}")
raise SystemExit(1 if failures else 0)
