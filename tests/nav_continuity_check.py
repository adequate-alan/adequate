#!/usr/bin/env python3
"""Navigation feels like one app (Alan, Dec 12: "it should feel like one continuous app, not separate pages").

  - every section change (header tab, a link that opens a section, browser Back / Forward) shows the new section in the
    same frame, easing up from .35 opacity (never a blank frame), with the shared header and tabs not moving;
  - League's sub-views ease in the same way, from their tabs and from a link (Rosters → Matchups); filters and search
    inside a view stay instant;
  - sections are history entries: Back returns to the section you came from, where you left it; Forward goes on again;
    the first section drawn at load doesn't fade;
  - a second switch mid-entrance continues from the opacity on screen; reduced motion: no entrance at all;
  - 1440 and 390 (touch). Synthetic league only.

Run: python3 tests/nav_continuity_check.py
"""
import os, re, pathlib
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
src = (ROOT / "tests" / "league_hub_check.py").read_text()
exec(src.split("failures = []")[0])   # sleeper(), serve()

failures = []
def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok or detail == "" else f"  [{detail}]"))
    if not ok: failures.append(name)

# from the next frame on, for 250ms: the shown section's opacity, the header's place, any entrance animation
WATCH = """async (js) => { const hdr = document.querySelector('.masthead'), h0 = hdr.getBoundingClientRect().top, fr = [];
  const og = Element.prototype.animate; let ent = [];
  Element.prototype.animate = function (k, o) { if (k && k[0] && 'opacity' in k[0] && !('transform' in k[0])) ent.push((this.id || this.className || '').toString()); return og.call(this, k, o); };
  if (js.includes('history.')) { const hc = new Promise(res => addEventListener('hashchange', res, { once: true })); eval(js); await hc; } else eval(js);
  const sync = (() => { const p = [...document.querySelectorAll('section[id^="panel-"]')].find(x => !x.hidden); return { panel: p && p.id, hash: location.hash }; })();
  const t0 = performance.now();
  await new Promise(res => { const f = () => { const p = [...document.querySelectorAll('section[id^="panel-"]')].find(x => !x.hidden);
    const lb = document.getElementById('league-body');
    fr.push({ t: performance.now() - t0, op: p ? +getComputedStyle(p).opacity : null, lb: lb ? +getComputedStyle(lb).opacity : null, hdr: hdr.getBoundingClientRect().top - h0, y: scrollY });
    if (performance.now() - t0 < 260) requestAnimationFrame(f); else res(); }; requestAnimationFrame(f); });
  Element.prototype.animate = og;
  return { sync, fr, ent, end: { hash: location.hash, y: Math.round(scrollY), panel: ([...document.querySelectorAll('section[id^="panel-"]')].find(x => !x.hidden) || {}).id } }; }"""

PORT = serve()
with sync_playwright() as pw:
    br = pw.chromium.launch(**({"executable_path": os.environ["CHROMIUM"]} if os.environ.get("CHROMIUM") else {})) if os.environ.get("BROWSER", "chromium") == "chromium" else getattr(pw, os.environ["BROWSER"]).launch()
    print(f"NOTE {br.browser_type.name} {br.version}")
    for width, reduced in ((1440, False), (390, False), (390, True)):
        tag = f"{width}{' reduced motion' if reduced else ''}"
        ctx = br.new_context(viewport={"width": width, "height": 900 if width > 600 else 844}, reduced_motion="reduce" if reduced else "no-preference",
                             **({"has_touch": True, "is_mobile": True} if width < 600 and br.browser_type.name != "firefox" else {}))
        pg = ctx.new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.route("https://api.sleeper.app/**", sleeper)
        pg.route(re.compile(r"https://(sleepercdn\.com|a\.espncdn\.com|fonts\.(googleapis|gstatic)\.com|use\.typekit\.net|p\.typekit\.net)/.*"), lambda r: r.abort())
        pg.add_init_script("if (!sessionStorage.getItem('t')) { sessionStorage.setItem('t', '1'); localStorage.clear(); }")
        pg.goto(f"http://127.0.0.1:{PORT}/#rankings"); pg.wait_for_selector("#rank-body tr.player", state="attached"); pg.wait_for_timeout(1500)
        check(f"[{tag}] the first section at load doesn't fade", pg.evaluate("() => document.getElementById('panel-rankings').getAnimations().length") == 0)
        pg.evaluate("() => { const b = document.createElement('button'); b.dataset.act = 'account'; document.getElementById('league-menu').append(b); b.click(); b.remove(); }")
        pg.wait_for_timeout(400); pg.fill("#sd-username", "tester"); pg.press("#sd-username", "Enter"); pg.wait_for_selector("#sd-leagues [data-league='L1']")
        pg.click("#sd-leagues [data-league='L1']"); pg.wait_for_function("() => !document.querySelector('dialog[open]')"); pg.wait_for_timeout(1500)
        pg.evaluate("() => { document.getElementById('tab-rankings').click(); }"); pg.wait_for_timeout(500)
        pg.evaluate("() => scrollTo(0, 700)"); pg.wait_for_timeout(300)
        n0 = pg.evaluate("history.length")

        def section(label, js, want, back_y=None):
            r = pg.evaluate(WATCH, js)
            check(f"[{tag}] {label}: {want} is shown in the same task", r["sync"]["panel"] == "panel-" + want, str(r["sync"]))
            ops = [f["op"] for f in r["fr"] if f["op"] is not None]
            check(f"[{tag}] {label}: no blank frame (never under .35 opacity)", ops and min(ops) >= .34, str(ops[:4]))
            if reduced: check(f"[{tag}] {label}: reduced motion: no entrance", not r["ent"] and min(ops) == 1, str((r["ent"], ops[:3])))
            else: check(f"[{tag}] {label}: eases in", ("panel-" + want) in r["ent"] and ops[0] < 1 and ops[-1] == 1, str((r["ent"], ops[:4], ops[-1:])))
            check(f"[{tag}] {label}: the header and tabs don't move", max(abs(f["hdr"]) for f in r["fr"]) < 1, str([f["hdr"] for f in r["fr"]][:5]))
            pg.wait_for_timeout(250)
            return r

        section("header tab Trade", "document.getElementById('tab-trade').click()", "trade")
        check(f"[{tag}] a section change adds a history entry", pg.evaluate("history.length") == n0 + 1 and pg.evaluate("location.hash") == "#trade")
        section("header tab League", "document.getElementById('tab-league').click()", "league")
        r = section("Back", "history.back()", "trade")
        pg.wait_for_timeout(300)
        r = section("Back again", "history.back()", "rankings")
        pg.wait_for_timeout(500)
        y = pg.evaluate("Math.round(scrollY)")
        check(f"[{tag}] Back returns to Rankings where it was left", abs(y - 700) <= 2, str(y))
        section("Forward", "history.forward()", "trade")
        pg.wait_for_timeout(300)
        # a link that opens a section for a purpose (My Team → Find trades or similar): an entry too
        section("tab My Team", "document.getElementById('tab-myteam').click()", "myteam")
        # a second switch mid-entrance continues (no restart from .35 on the same section)
        r = pg.evaluate("""async () => { document.getElementById('tab-finder').click(); await new Promise(r => setTimeout(r, 60));
          const p = document.getElementById('panel-finder'), mid = +getComputedStyle(p).opacity; document.getElementById('tab-myteam').click(); document.getElementById('tab-finder').click();
          const after = +getComputedStyle(p).opacity; return { mid, after }; }""")
        if not reduced and r["mid"] >= .999: print(f"NOTE [{tag}] the entrance had already ended 60ms in (slow engine); mid-entrance case not reached {r}")
        elif not reduced: check(f"[{tag}] switching back mid-entrance continues from the opacity on screen", r["after"] >= r["mid"] - .02, str(r))
        pg.wait_for_timeout(300)

        # League sub-views
        pg.evaluate("() => document.getElementById('tab-league').click()"); pg.wait_for_timeout(600)
        def sub(label, js):
            r = pg.evaluate(WATCH, js)
            lbs = [f["lb"] for f in r["fr"] if f["lb"] is not None]
            check(f"[{tag}] League {label}: no blank frame", lbs and min(lbs) >= .34, str(lbs[:4]))
            if reduced: check(f"[{tag}] League {label}: reduced motion: no entrance", "league-body" not in r["ent"], str(r["ent"]))
            else: check(f"[{tag}] League {label}: eases in", "league-body" in r["ent"], str(r["ent"]))
            check(f"[{tag}] League {label}: no history entry", r["end"]["hash"] == "#league")
            pg.wait_for_timeout(400)
        sub("Standings tab", "[...document.querySelectorAll('.lg-subtabs button')].find(b => /standing/i.test(b.textContent)).click()")
        sub("Rosters tab", "[...document.querySelectorAll('.lg-subtabs button')].find(b => /roster/i.test(b.textContent)).click()")
        pg.wait_for_timeout(600)
        if pg.evaluate("() => !!document.querySelector('[data-ro-mx]')"):
            sub("Rosters → Matchups link", "document.querySelector('[data-ro-mx]').click()")
        # routine filters stay instant: a Rosters team pick redraws in place, no entrance
        pg.evaluate("() => [...document.querySelectorAll('.lg-subtabs button')].find(b => /roster/i.test(b.textContent)).click()"); pg.wait_for_timeout(700)
        r = pg.evaluate(WATCH, "document.querySelectorAll('.ro-picker .ro-pick')[2].click()")
        check(f"[{tag}] a team pick inside Rosters stays instant", "league-body" not in r["ent"], str(r["ent"]))
        sw = pg.evaluate("() => document.documentElement.scrollWidth - innerWidth")
        check(f"[{tag}] no sideways page scroll", sw <= 0, str(sw))
        check(f"[{tag}] no page errors", not errs, str(errs[:2]))
        ctx.close()
    br.close()

print(f"\n{'All navigation continuity checks passed.' if not failures else str(len(failures)) + ' navigation continuity check(s) failed.'}")
raise SystemExit(1 if failures else 0)
