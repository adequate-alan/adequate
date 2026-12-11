#!/usr/bin/env python3
"""Sliding selection on the single-choice groups that used to snap (Alan, Dec 11, motion audit #2: "true sliding tab
indicators"): League settings format switches (.seg), the Rosters team picker (.ro-picker), the editor's Move to rank
switch (.mv-seg) and Review tool tabs (.rv-tabs).

  - the new choice is selected at once (aria-checked / aria-selected), the highlight copy (.sw-ind) slides to it;
  - while it slides, the held option shows no highlight of its own (no early red border, no early underline);
  - the copy is gone afterwards and nothing is left inline;
  - a second choice mid-slide lands on the latest option; reduced motion: no copy at all;
  - 1440 and 390 (touch), dark and light. Synthetic league only.

Run: python3 tests/slide_more_check.py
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

# click an option and read, in the same task and one frame later, the slide state of its group
PICK = """async ([strip, item]) => {
  const s0 = document.querySelector(strip), it = s0.querySelectorAll(item)[1] === s0.querySelector('[aria-checked="true"], [aria-selected="true"]') ? s0.querySelectorAll(item)[0] : s0.querySelectorAll(item)[1];
  const label = it.textContent.trim(); it.click();
  await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));
  const s = [...document.querySelectorAll(strip)].find(x => x.getBoundingClientRect().width) || s0;
  const on = s.querySelector('[aria-checked="true"], [aria-selected="true"]'), ind = s.querySelector('.sw-ind');
  const cs = on && getComputedStyle(on), other = [...s.querySelectorAll(item)].find(x => x !== on);
  return { label, on: on && on.textContent.trim(), ind: !!ind, running: !!(ind && ind.getAnimations().some(a => a.playState === 'running')),
           hold: on && on.classList.contains('sw-hold'), border: cs && cs.borderTopColor, otherBorder: other && getComputedStyle(other).borderTopColor,
           bottom: cs && cs.borderBottomColor, bg: cs && cs.backgroundColor };
}"""
CLEAN = """(strip) => { const s = [...document.querySelectorAll(strip)].find(x => x.getBoundingClientRect().width) || document.querySelector(strip);
  return { ind: !!s.querySelector('.sw-ind'), run: s.classList.contains('sw-run'), hold: !!s.querySelector('.sw-hold'),
           inline: [...s.children].some(c => c.style && (c.style.borderColor || c.style.borderBottomColor)) }; }"""

def group(pg, tag, name, strip, item, reduced, kind):
    r = pg.evaluate(PICK, [strip, item])
    check(f"[{tag}] {name}: the choice is selected at once", r["on"] == r["label"], str(r))
    if reduced:
        check(f"[{tag}] {name}: reduced motion: no sliding copy", not r["ind"], str(r))
    else:
        check(f"[{tag}] {name}: the highlight slides to the new option", r["ind"] and r["running"] and r["hold"], str(r))
        if kind == "pill-border":
            check(f"[{tag}] {name}: the new option shows no red border before the copy lands", r["border"] == r["otherBorder"], str(r))
        if kind == "edge":
            check(f"[{tag}] {name}: the new tab shows no underline before the copy lands", r["bottom"] in ("rgba(0, 0, 0, 0)", "transparent"), str(r))
    pg.wait_for_timeout(450)
    c = pg.evaluate(CLEAN, strip)
    check(f"[{tag}] {name}: nothing left behind", not any(c.values()), str(c))
    if not reduced:   # two quick picks: the latest wins, one copy
        pg.evaluate(f"() => {{ const s = document.querySelector('{strip}'), o = [...s.querySelectorAll('{item}')]; o[o.length > 2 ? 2 : 0].click(); }}")
        pg.wait_for_timeout(40)
        r2 = pg.evaluate(PICK, [strip, item])
        n = pg.evaluate(f"() => document.querySelectorAll('{strip} .sw-ind').length")
        check(f"[{tag}] {name}: a pick mid-slide continues with one copy to the latest option", n <= 1 and r2["on"] == r2["label"], str((n, r2)))
        pg.wait_for_timeout(450)
        c = pg.evaluate(CLEAN, strip)
        check(f"[{tag}] {name}: nothing left after quick picks", not any(c.values()), str(c))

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
        pg.add_init_script("window.__SPM_EDITOR_WIDE = true")
        pg.goto(f"http://127.0.0.1:{PORT}/?debug#rankings"); pg.wait_for_selector("#rank-body tr.player", state="attached"); pg.wait_for_timeout(2500)

        # League settings format switches
        pg.evaluate("() => document.getElementById('fmt-chip').click()"); pg.wait_for_selector("#fmt-dialog[open] .seg button")
        group(pg, tag, "format switch", "#fmt-dialog .seg", "button", reduced, "pill-border")
        pg.keyboard.press("Escape"); pg.wait_for_timeout(200)

        # editor: Move to rank switch and Review tabs (Alan's own tools)
        if width > 600:
            pg.evaluate("() => document.querySelector('#rank-body tr.player .rk-btn').click()"); pg.wait_for_timeout(200)
            if pg.evaluate("() => !document.getElementById('mv-pop').hidden && !!document.querySelector('#mv-pop .mv-mode:not([disabled])')"):
                group(pg, tag, "Move to rank switch", "#mv-pop .mv-seg", ".mv-mode", reduced, "pill")
            else: print(f"NOTE [{tag}] Move to rank switch not offered here")
            pg.keyboard.press("Escape"); pg.wait_for_timeout(150)
            pg.evaluate("() => document.getElementById('eb-vcheck').click()"); pg.wait_for_timeout(300)
            if pg.evaluate("() => !document.getElementById('rv-panel').hidden"):
                group(pg, tag, "Review tabs", "#rv-panel .rv-tabs", ".rv-tab", reduced, "edge")
            else: print(f"NOTE [{tag}] Review panel not available")
            pg.evaluate("() => { const p = document.getElementById('rv-panel'); if (!p.hidden) document.getElementById('eb-vcheck').click(); }")

        # League → Rosters team picker
        pg.evaluate("() => { const b = document.createElement('button'); b.dataset.act = 'account'; document.getElementById('league-menu').append(b); b.click(); b.remove(); }")
        pg.wait_for_timeout(400)
        pg.fill("#sd-username", "tester"); pg.press("#sd-username", "Enter"); pg.wait_for_timeout(800)
        pg.locator("#sd-leagues [data-league='L1']").click(); pg.wait_for_timeout(1500)
        pg.evaluate("() => { location.hash = '#league'; }"); pg.wait_for_timeout(800)
        pg.evaluate("() => [...document.querySelectorAll('.lg-subtabs button')].find(b => /roster/i.test(b.textContent)).click()"); pg.wait_for_timeout(1200)
        pg.wait_for_selector(".ro-picker .ro-pick")
        group(pg, tag, "Rosters team picker", ".ro-picker", ".ro-pick", reduced, "pill")
        sw = pg.evaluate("() => document.documentElement.scrollWidth - innerWidth")
        check(f"[{tag}] no sideways page scroll", sw <= 0, str(sw))
        check(f"[{tag}] no page errors", not errs, str(errs[:2]))
        ctx.close()
    br.close()

print(f"\n{'All slide checks passed.' if not failures else str(len(failures)) + ' slide check(s) failed.'}")
raise SystemExit(1 if failures else 0)
