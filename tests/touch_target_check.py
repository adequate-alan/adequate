#!/usr/bin/env python3
"""Touch targets reach 44px on coarse pointers without changing the layout (audit L7, Alan Dec 8).

The theme toggle, the league chip, Sort & filter, the AM Board / League-adjusted switch and the Customize format link
render under 44px tall. On a touch device each gets an invisible hit margin: its tappable height is 44px and takes
nothing from a neighbouring control, its drawn size is the same as with a mouse, and nothing scrolls sideways. Synthetic league only.

Run: python3 tests/touch_target_check.py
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

TARGETS = {"theme toggle": "#theme-toggle", "league chip": "#league-chip", "Sort & filter": "#rk-more", "AM Board": "#league-controls .vt-btn[data-view='base']",
           "League-adjusted": "#view-adj", "Customize format": "#fmt-note .btn.link"}
READ = """qs => Object.fromEntries(Object.entries(qs).map(([k, q]) => { const e = document.querySelector(q); if (!e || !e.offsetParent) return [k, null];
  e.scrollIntoView({ block: 'center' }); const r = e.getBoundingClientRect(), cx = r.left + r.width / 2, hit = y => { const t = document.elementFromPoint(cx, y); return !!t && (t === e || e.contains(t)); };
  let span = 0; for (let y = Math.max(0, r.top - 30); y <= r.bottom + 30; y++) if (hit(y)) span++;
  const steals = [...document.querySelectorAll('button, a[href], select, input')].filter(o => o.offsetParent && o !== e && !e.contains(o) && !o.contains(e)).filter(o => { const q = o.getBoundingClientRect(); if (q.left > cx || q.right < cx || q.bottom < r.top - 30 || q.top > r.bottom + 30) return false;
    for (let y = Math.ceil(q.top) + 1; y < q.bottom - 1; y++) if (hit(y)) return true; return false; }).map(o => (o.id || o.className || o.tagName).toString().slice(0, 20));
  return [k, { w: Math.round(r.width * 10) / 10, h: Math.round(r.height * 10) / 10, span, steals, mid: hit(r.top + r.height / 2), before: getComputedStyle(e, '::before').content }]; }))"""

def open_page(br, touch, width=390):
    cx = br.new_context(viewport={"width": width, "height": 844}, is_mobile=touch, has_touch=touch); pg = cx.new_page()
    pg.route("https://api.sleeper.app/**", sleeper)
    pg.route(re.compile(r"https://(sleepercdn\.com|a\.espncdn\.com|fonts\.(googleapis|gstatic)\.com)/.*"), lambda r: r.abort())
    pg.add_init_script("if (!sessionStorage.getItem('t')) { sessionStorage.setItem('t', '1'); localStorage.clear(); }")
    pg.goto(f"http://127.0.0.1:{PORT}/#rankings"); pg.wait_for_selector("#rank-body tr.player", state="attached"); pg.wait_for_timeout(1200)
    pg.evaluate("() => { const b = document.createElement('button'); b.dataset.act = 'account'; document.getElementById('league-menu').append(b); b.click(); b.remove(); }")
    pg.wait_for_timeout(400); pg.fill("#sd-username", "tester"); pg.press("#sd-username", "Enter")
    pg.wait_for_selector("#sd-leagues [data-league='L1']"); pg.wait_for_timeout(200)
    pg.click("#sd-leagues [data-league='L1']"); pg.wait_for_function("() => !document.querySelector('dialog[open]')"); pg.wait_for_timeout(1200)
    pg.goto(f"http://127.0.0.1:{PORT}/#rankings"); pg.wait_for_timeout(2000)
    return pg

PORT = serve()
with sync_playwright() as pw:
    br = pw.chromium.launch(**({"executable_path": os.environ["CHROMIUM"]} if os.environ.get("CHROMIUM") else {}))
    mouse = open_page(br, False); M = mouse.evaluate(READ, TARGETS)
    touch = open_page(br, True); T = touch.evaluate(READ, TARGETS)
    check("the phone emulation reports a coarse pointer, the mouse page a fine one", touch.evaluate("matchMedia('(pointer: coarse)').matches") and not mouse.evaluate("matchMedia('(pointer: coarse)').matches"))
    for k in TARGETS:
        m, t = M[k], T[k]
        if not (m and t): check(f"{k}: on screen at 390px", False, f"mouse {m} touch {t}"); continue
        check(f"{k}: its tappable height is 44px ({t['h']}px drawn)", t["mid"] and t["span"] >= 43, str(t))
        check(f"{k}: its hit margin takes nothing from a neighbouring control", not t["steals"], str(t["steals"]))
        check(f"{k}: with a mouse its tappable height is its drawn height", m["span"] <= m["h"] + 2, str(m))
        check(f"{k}: drawn the same size as with a mouse", abs(m["w"] - t["w"]) <= 0.6 and abs(m["h"] - t["h"]) <= 0.6, f"mouse {m['w']}x{m['h']} touch {t['w']}x{t['h']}")
        check(f"{k}: no hit margin with a mouse (desktop density unchanged)", m["before"] in ("none", "normal"), m["before"])
    check("nothing scrolls sideways on touch", touch.evaluate("document.documentElement.scrollWidth <= innerWidth"))
    for width, pg in ((390, touch), (320, open_page(br, True, 320))):
        fonts = pg.evaluate("""() => Object.fromEntries(['#rank-search', '#fa-search', '#search-A', '#sd-username', '#im-espn-json', '#mv-input'].map(q =>
            [q, parseFloat(getComputedStyle(document.querySelector(q)).fontSize)]))""")
        check(f"{width}px: search, number and paste fields use at least 16px without disabling zoom", all(n >= 16 for n in fonts.values()) and "user-scalable=no" not in pg.locator("meta[name=viewport]").get_attribute("content"), str(fonts))
        pg.locator("#rank-body .pl-link[data-player]").first.click()
        close_btn = pg.locator("dialog.pm[open] .pm-close")
        close_btn.wait_for()
        close_hit = close_btn.bounding_box()
        check(f"{width}px: player details close has its own 44px target", close_hit["width"] >= 43.9 and close_hit["height"] >= 43.9)
        close_btn.tap()
        pg.wait_for_function("!document.querySelector('dialog.pm[open]')")
        pg.click("#tab-trade")
        pg.fill("#search-A", "allen")
        pg.locator("#results-A button").first.click()
        remove_btn = pg.locator("#roster-A .tc-pl .remove").first
        remove_btn.wait_for()
        remove_hit = remove_btn.bounding_box()
        check(f"{width}px: Trade Calculator remove is 44px", remove_hit["width"] >= 43.9 and remove_hit["height"] >= 43.9)
        remove_btn.tap()
        remove_btn.wait_for(state="detached")
        check(f"{width}px: trade and player controls fit without sideways scrolling", pg.evaluate("document.documentElement.scrollWidth <= innerWidth"))
    check("desktop input font sizes are unchanged by the touch rule", mouse.evaluate("parseFloat(getComputedStyle(document.querySelector('#rank-search')).fontSize) < 16"))
    br.close()

print(f"\n{len(failures)} failure(s)")
sys.exit(1 if failures else 0)
