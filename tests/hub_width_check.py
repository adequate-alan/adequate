#!/usr/bin/env python3
"""The League hub's sub-tabs share one content width (audit M4, Alan Dec 8).

Power Rankings, Standings, Rosters, Transactions and the Waiver Wire all start at the hub's left edge and end at its
right edge, so the content doesn't jump sideways from tab to tab. Matchups keeps its centered card column (Alan,
Oct 4) inside the same width. The Waiver table fits its wrap, so the Fit column is never clipped. Synthetic league only.

Run: python3 tests/hub_width_check.py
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

EDGES = """() => { const hub = document.querySelector('.lg-subtabs').getBoundingClientRect(); let L = 1e9, R = -1e9;
  for (const root of [document.getElementById('league-body'), document.getElementById('fa-wrap')]) { if (!root || root.hidden) continue;
    root.querySelectorAll('*').forEach(e => { if (e.closest('.lg-head, .lg-subtabs')) return; const r = e.getBoundingClientRect();
      if (!r.width || !r.height || r.right > hub.right + 1 || getComputedStyle(e).position === 'fixed') return; L = Math.min(L, r.left); R = Math.max(R, r.right); }); }
  const t = document.querySelector('#fa-wrap:not([hidden]) table'), w = t && t.closest('.table-scroll, .table-wrap, #fa-wrap');
  return { hub: [Math.round(hub.left), Math.round(hub.right)], c: [Math.round(L), Math.round(R)], fa: t ? [w.scrollWidth, w.clientWidth] : null, page: document.documentElement.scrollWidth - innerWidth }; }"""

CLOCK = "2026-12-16T17:00:00Z"   # see the note where it is set
PORT = serve()
with sync_playwright() as pw:
    br = pw.chromium.launch(**({"executable_path": os.environ["CHROMIUM"]} if os.environ.get("CHROMIUM") else {}))
    for W in (1440, 1920, 1280):
        pg = br.new_page(viewport={"width": W, "height": 900}); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
        # A frozen clock (Wed, Week 15, before any kickoff): the Waiver table shows game state ("Live", "Final · pts
        # pending"), so on the real clock its width changed with the NFL schedule (Dec 18: red from Thursday night's final).
        pg.clock.set_system_time(CLOCK)
        pg.route("https://api.sleeper.app/**", sleeper)
        pg.route(re.compile(r"https://(sleepercdn\.com|a\.espncdn\.com|fonts\.(googleapis|gstatic)\.com)/.*"), lambda r: r.abort())
        pg.add_init_script("if (!sessionStorage.getItem('t')) { sessionStorage.setItem('t', '1'); localStorage.clear(); }")
        pg.goto(f"http://127.0.0.1:{PORT}/#rankings"); pg.wait_for_selector("#rank-body tr.player", state="attached"); pg.wait_for_timeout(1200)
        pg.evaluate("() => { const b = document.createElement('button'); b.dataset.act = 'account'; document.getElementById('league-menu').append(b); b.click(); b.remove(); }")
        pg.wait_for_timeout(400); pg.fill("#sd-username", "tester"); pg.press("#sd-username", "Enter")
        pg.wait_for_selector("#sd-leagues [data-league='L1']"); pg.wait_for_timeout(200)
        pg.click("#sd-leagues [data-league='L1']"); pg.wait_for_function("() => !document.querySelector('dialog[open]')"); pg.wait_for_timeout(1200)
        pg.goto(f"http://127.0.0.1:{PORT}/#league"); pg.wait_for_selector("[data-lsub='power']"); pg.wait_for_timeout(1500)
        seen = {}
        for tab in ("power", "standings", "matchups", "rosters", "tx", "waivers"):
            pg.click(f"[data-lsub='{tab}']"); pg.wait_for_timeout(1800)
            # widths are measured in the site's own fonts: a face still loading (or a fallback) changes every column width
            fonts = pg.evaluate("() => document.fonts.ready.then(() => [...document.fonts].filter(f => f.status !== 'unloaded').map(f => f.family.replace(/\"/g, '') + ' ' + f.weight + ' ' + f.status))")
            seen[tab] = pg.evaluate(EDGES); seen[tab]["fonts"] = fonts
        hub = seen["power"]["hub"]
        full = {t: s["c"] for t, s in seen.items() if t != "matchups"}
        check(f"{W}px: Power, Standings, Rosters, Transactions and Waivers share the hub's left and right edges",
              all(abs(c[0] - hub[0]) <= 2 and abs(c[1] - hub[1]) <= 2 for c in full.values()), f"hub {hub} · {full}")
        m = seen["matchups"]["c"]
        check(f"{W}px: Matchups stays a centered column inside the hub", m[0] >= hub[0] - 1 and m[1] <= hub[1] + 1 and abs((m[0] - hub[0]) - (hub[1] - m[1])) <= 3, f"hub {hub} · {m}")
        fa = seen["waivers"]["fa"]
        check(f"{W}px: the Waiver table fits its wrap (no clipped Fit column)", bool(fa) and fa[0] <= fa[1] + 1, f"{fa} fonts {seen['waivers']['fonts']}")
        check(f"{W}px: no sub-tab makes the page scroll sideways", all(s["page"] <= 0 for s in seen.values()), str({t: s["page"] for t, s in seen.items()}))
        check(f"{W}px: no page errors", not errs, str(errs[:2]))
        pg.close()
    br.close()

print(f"\n{len(failures)} failure(s)")
sys.exit(1 if failures else 0)
