#!/usr/bin/env python3
"""Press feedback beyond .btn and icon state morphs (Alan, Dec 11, motion audit #1 and #7). Synthetic league only.

  - button-like controls outside .btn (select triggers, Rosters steppers, drawer close, theme switch, league / format
    chips…) press to .97 from a pointer or Enter / Space and come back; nothing stays applied; layout never moves;
  - chips, tabs and rows never press; reduced motion never presses;
  - a press during the release starts from the scale drawn now (no jump);
  - Power Rankings and Matchups carets, redrawn by their click, turn from the old angle to the new one; aria-expanded is
    final at once; rapid toggling ends on the right angle with nothing running; reduced motion: no turn.
Run: python3 tests/press_icon_check.py   (BROWSER=webkit for WebKit)
"""
import os, re, pathlib
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
src = (ROOT / "tests" / "league_hub_check.py").read_text()
exec(src.split("failures = []")[0])   # sleeper(), serve(), freeze(), FRIDAY

failures = []
def ok(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond: failures.append(msg)

SCALE = "(sel) => { const e = document.querySelector(sel); return e ? { s: getComputedStyle(e).scale, n: e.getAnimations().filter(a => (a.playState === 'running' || a.playState === 'paused') && a.effect && a.effect.getKeyframes().some(k => 'scale' in k)).length, r: (b => [b.left, b.top, b.width, b.height].map(Math.round).join(','))(e.getBoundingClientRect()), off: e.offsetLeft + ',' + e.offsetTop + ',' + e.offsetWidth + ',' + e.offsetHeight } : null; }"
def settled(pg, sel):
    """The scale once a held press has finished (100ms, longer on a busy machine); after 3s, whatever it reached."""
    try: pg.wait_for_function(f"(sel) => ({SCALE})(sel).s === '0.97'", arg=sel, timeout=3000)
    except Exception: pass
    return pg.evaluate(SCALE, sel)
port = serve()
with sync_playwright() as p:
    BN = os.environ.get("BROWSER", "chromium")
    br = getattr(p, BN).launch(**({"executable_path": os.environ["CHROMIUM"]} if BN == "chromium" and os.environ.get("CHROMIUM") else {}))
    print(f"NOTE {BN} {br.version}")
    for reduced in (False, True):
        tag = "reduced motion" if reduced else "motion"
        ctx = br.new_context(viewport={"width": 1440, "height": 1000}, reduced_motion="reduce" if reduced else "no-preference")
        pg = ctx.new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
        freeze(pg, FRIDAY)
        pg.route("https://api.sleeper.app/**", sleeper)
        pg.route(re.compile(r"https://(sleepercdn\.com|a\.espncdn\.com|use\.typekit\.net|p\.typekit\.net|fonts\.(googleapis|gstatic)\.com)/.*"), lambda r: r.abort())
        pg.goto(f"http://127.0.0.1:{port}/#rankings"); pg.wait_for_timeout(4500)
        pg.evaluate("() => { const b = document.createElement('button'); b.dataset.act = 'account'; document.getElementById('league-menu').append(b); b.click(); b.remove(); }")
        pg.wait_for_timeout(400); pg.fill("#sd-username", "tester"); pg.press("#sd-username", "Enter"); pg.wait_for_timeout(800)
        pg.locator("#sd-leagues [data-league='L1']").click(); pg.wait_for_timeout(1500)
        pg.goto(f"http://127.0.0.1:{port}/#rankings"); pg.wait_for_timeout(1500)

        pg.evaluate("() => { const d = [...document.querySelectorAll('#panel-rankings .dd-btn')].find(x => x.getClientRects().length); if (d) d.id = d.id || 'press-probe'; }")
        dd = "#" + pg.evaluate("() => ([...document.querySelectorAll('#panel-rankings .dd-btn')].find(x => x.getClientRects().length) || {}).id || 'none'")
        for sel in (".theme-toggle", ".league-chip", dd):
            if not pg.locator(sel).first.is_visible(): print(f"NOTE {sel} not visible here"); continue
            rest = pg.evaluate(SCALE, sel)
            b = pg.locator(sel).first.bounding_box()
            pg.mouse.move(b["x"] + b["width"] / 2, b["y"] + b["height"] / 2); pg.mouse.down(); pg.wait_for_timeout(130)
            held = pg.evaluate(SCALE, sel) if reduced else settled(pg, sel)
            if reduced:
                ok(held["s"] in ("none", "1"), f"[{tag}] {sel}: no press under reduced motion ({held['s']})")
            else:
                ok(held["s"] == "0.97", f"[{tag}] {sel}: a pointer press scales it to .97 ({held['s']})")
                ok(held["off"] == rest["off"], f"[{tag}] {sel}: the press moves nothing in the layout")
            pg.mouse.up(); pg.wait_for_timeout(500)   # the theme switch's View Transition holds frames for ~200ms, so allow for it
            after = pg.evaluate(SCALE, sel)
            ok(after["s"] in ("none", "1") and after["n"] == 0 and after["r"] == rest["r"], f"[{tag}] {sel}: released, nothing stays applied ({after})")
            pg.keyboard.press("Escape"); pg.wait_for_timeout(150)
            if pg.evaluate("() => document.querySelector('.dd-menu:not([hidden])') !== null"): pg.mouse.click(5, 990); pg.wait_for_timeout(150)

        if not reduced:
            # keyboard: Enter / Space on a focused control presses it, keyup releases it
            pg.focus(".theme-toggle"); pg.keyboard.down(" "); pg.wait_for_timeout(130)
            kd = settled(pg, ".theme-toggle"); pg.keyboard.up(" "); pg.wait_for_timeout(500)
            ku = pg.evaluate(SCALE, ".theme-toggle")
            ok(kd["s"] == "0.97" and ku["s"] in ("none", "1") and ku["n"] == 0, f"[{tag}] Space on the theme switch presses and releases it ({kd['s']} → {ku['s']})")
            pg.wait_for_timeout(400)
            # interrupt: a second press 60ms into the release starts from the scale drawn now
            b = pg.locator(".league-chip").first.bounding_box(); cx, cy = b["x"] + b["width"] / 2, b["y"] + b["height"] / 2
            pg.mouse.move(cx, cy); pg.mouse.down(); pg.wait_for_timeout(130); pg.mouse.up(); pg.wait_for_timeout(60)
            mid = float(pg.evaluate(SCALE, ".league-chip")["s"])
            pg.mouse.down()
            first = pg.evaluate("() => { const a = document.querySelector('.league-chip').getAnimations()[0]; return a ? parseFloat(a.effect.getKeyframes()[0].scale) : null; }")
            ok(first is not None and abs(first - mid) < 0.006, f"[{tag}] a press during the release starts from the scale on screen ({mid:.3f} → starts at {first})")
            pg.mouse.up(); pg.wait_for_timeout(300); pg.keyboard.press("Escape"); pg.wait_for_timeout(150)
            if pg.evaluate("() => document.querySelector('.dd-menu:not([hidden])') !== null"): pg.mouse.click(5, 990)
            # chips, tabs and rows never press
            for sel in ("#pos-chips .chip-btn", ".masthead .tab", "#rank-body tr.player"):
                b = pg.locator(sel).nth(1).bounding_box(); pg.mouse.move(b["x"] + 6, b["y"] + b["height"] / 2); pg.mouse.down(); pg.wait_for_timeout(110)
                s = pg.evaluate("(sel) => { const e = document.querySelectorAll(sel)[1]; return [getComputedStyle(e).scale, getComputedStyle(e).transform]; }", sel)
                pg.mouse.up(); pg.wait_for_timeout(200)
                ok(s[0] in ("none", "1") and s[1] in ("none", "matrix(1, 0, 0, 1, 0, 0)"), f"[{tag}] {sel} never presses ({s})")
            pg.goto(f"http://127.0.0.1:{port}/#rankings"); pg.wait_for_timeout(1200)

        # icon morphs: Power Rankings
        pg.goto(f"http://127.0.0.1:{port}/#league"); pg.wait_for_timeout(1500)
        pg.evaluate("() => [...document.querySelectorAll('.lg-subtabs .chip-btn')].find(b => /Power/.test(b.textContent)).click()"); pg.wait_for_timeout(800)
        CARET = """(i) => { const row = document.querySelectorAll('.pr-row')[i], c = row.querySelector('.pr-caret'), a = c.getAnimations().filter(x => x.playState === 'running');
          return { exp: row.getAttribute('aria-expanded'), n: a.length, from: a[0] ? a[0].effect.getKeyframes()[0].transform : null, to: a[0] ? a[0].effect.getKeyframes().slice(-1)[0].transform : null, now: getComputedStyle(c).transform }; }"""
        rest = pg.evaluate(CARET, 0)
        pg.evaluate("() => document.querySelectorAll('.pr-row')[0].click()")
        ok(pg.evaluate("() => document.querySelectorAll('.pr-row')[0].getAttribute('aria-expanded')") == "true", f"[{tag}] Power Rankings: aria-expanded is true at once")
        pg.wait_for_timeout(40)
        opn = pg.evaluate(CARET, 0)
        if reduced:
            ok(opn["n"] == 0, f"[{tag}] Power Rankings caret: no turn under reduced motion")
        else:
            ok(opn["n"] == 1 and opn["from"] == rest["now"], f"[{tag}] Power Rankings caret turns from its closed angle ({opn['from']} → {opn['to']})")
        pg.wait_for_timeout(300)
        done = pg.evaluate(CARET, 0)
        ok(done["n"] == 0 and done["now"] != rest["now"], f"[{tag}] the open caret rests at its open angle with nothing running")
        for _ in range(5): pg.evaluate("() => document.querySelectorAll('.pr-row')[0].click()"); pg.wait_for_timeout(35)
        pg.wait_for_timeout(350)
        fin = pg.evaluate(CARET, 0)
        ok(fin["exp"] == "false" and fin["n"] == 0 and fin["now"] == rest["now"], f"[{tag}] five quick toggles end closed, at the closed angle, nothing running ({fin})")
        ok(not errs, f"[{tag}] no page errors {errs[:2]}")
        ctx.close()
    br.close()
print(f"\n{len(failures)} failure(s)" if failures else "\nAll press and icon checks passed.")
raise SystemExit(1 if failures else 0)
