#!/usr/bin/env python3
"""The League hub's sub-tabs share one content width (audit M4, Alan Dec 8).

Power Rankings, Standings, Rosters, Transactions and the Waiver Wire all start at the hub's left edge and end at its
right edge, so the content doesn't jump sideways from tab to tab. Matchups keeps its centered card column (Alan,
Oct 4) inside the same width. The Waiver table fits its wrap, so the Fit column is never clipped, also
while finished games wait for their points ("Final · pts pending", Dec 27). Synthetic league only.

Run: python3 tests/hub_width_check.py
"""
import json, os, re, sys, pathlib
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

def pending_stats():
    """The current stats file, with every game but the last of the clock's week final and no stat line in yet: the widest
    state of the Waiver table's week column. The scores are made up."""
    d = json.loads(pathlib.Path(ROOT, "data", "stats", "2026.json").read_text())
    c = {k: i for i, k in enumerate(d["schedule_cols"])}
    week = min(r[c["w"]] for rows in d["schedule"].values() for r in rows if r[c["date"]] >= CLOCK[:10])
    games = [r for rows in d["schedule"].values() for r in rows if r[c["w"]] == week]
    last = max((r[c["date"]], r[c["time"]] or "") for r in games)
    for r in games:
        done = (r[c["date"]], r[c["time"]] or "") != last
        r[c["pf"]], r[c["pa"]] = ((24, 17) if r[c["home"]] else (17, 24)) if done else (None, None)
    w = d["cols"].index("w")
    for p in d["players"].values(): p["g"] = [g for g in p["g"] if g[w] != week]
    d["through_week"] = week - 1
    return json.dumps(d)
PENDING = pending_stats()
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
        if W == 1280:   # finished games without points yet, at the widths where the table is tightest, in both themes
            pg.route("**/data/stats/2026.json*", lambda r: r.fulfill(status=200, content_type="application/json", body=PENDING))
            pg.reload(); pg.wait_for_selector("[data-lsub='waivers']"); pg.wait_for_timeout(1500); pg.click("[data-lsub='waivers']"); pg.wait_for_timeout(1800)
            pg.evaluate("() => document.fonts.ready.then(() => 1)")
            n = pg.evaluate("() => [...document.querySelectorAll('#fa-body .fa-proj small')].filter(e => e.textContent === 'Final · pts pending').length")
            check("Points pending: the finished games' rows say so", n > 20, n)
            for theme in ("dark", "light"):
                if pg.evaluate("document.documentElement.dataset.theme") != theme: pg.click("#theme-toggle"); pg.wait_for_timeout(700)
                over = {}
                for w in (1024, 1100, 1181, 1241, 1280):
                    pg.set_viewport_size({"width": w, "height": 900}); pg.wait_for_timeout(200)
                    s = pg.evaluate(EDGES); over[w] = s["fa"] + [s["page"]]
                check(f"Points pending, {theme}: the Waiver table still fits its wrap from 1024 to 1280px", all(a <= b + 1 and p <= 0 for a, b, p in over.values()), over)
        pg.close()
    br.close()

print(f"\n{len(failures)} failure(s)")
sys.exit(1 if failures else 0)
