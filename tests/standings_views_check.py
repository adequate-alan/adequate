#!/usr/bin/env python3
"""League → Standings: five direct views in one row (audit M7, Alan Dec 8).

By division, League, Bracket, Scenarios and What-if are one row of views; the second switch under the Scenarios
heading and the "Explore playoff scenarios" button are gone. What-if opens the simulator directly and carries the
number of picks from any view; picks, custom playoff rules and Refresh survive switching views. All five fit one row
at 1440, 390 and 320. Synthetic league only.

Run: python3 tests/standings_views_check.py
"""
import os, re, sys, pathlib
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
src = (ROOT / "tests" / "league_hub_check.py").read_text()
exec(src.split("failures = []")[0])   # sleeper(), serve(), L1

failures = []
def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok or detail == "" else f"  [{detail}]"))
    if not ok: failures.append(name)

V = """() => { const bs = [...document.querySelectorAll('#league-body .st-view .vt-btn')], row = document.querySelector('#league-body .st-view').getBoundingClientRect();
  return { labels: bs.map(e => e.textContent.trim()), on: bs.filter(e => e.getAttribute('aria-pressed') === 'true').map(e => e.textContent.trim()), tops: [...new Set(bs.map(e => Math.round(e.getBoundingClientRect().top)))],
    clipped: bs.filter(e => e.scrollWidth > e.clientWidth + 1 || e.getBoundingClientRect().right > innerWidth + 0.5 || e.getBoundingClientRect().left < -0.5).length, minW: Math.min(...bs.map(e => Math.round(e.getBoundingClientRect().width))), minH: Math.min(...bs.map(e => Math.round(e.getBoundingClientRect().height))),
    title: (document.querySelector('#league-body .br-title') || {}).textContent || '', mode: document.querySelectorAll('.ps-mode').length, go: document.querySelectorAll('.ps-go').length, strip: !!document.querySelector('.ps-strip'),
    picks: document.querySelectorAll('.ps-pick').length, picked: document.querySelectorAll('[data-ps-pick][aria-pressed="true"]').length, cards: document.querySelectorAll('.ps-card').length, table: !!document.querySelector('#league-body .st-table'), bracket: !!document.querySelector('#league-body .br-wrap, #league-body .bracket, #league-body [class*="br-round"]'),
    rules: !!document.querySelector('[data-ps-rules]'), refresh: !!document.querySelector('[data-ps-refresh]'), over: document.documentElement.scrollWidth - innerWidth }; }"""

# Loading weeks redraw the table at any time, and an element taken from it before a redraw has no styles or size after it.
# So a reading that needs them finds its elements and reads them in one step (pg.evaluate), never through a locator's
# evaluate_all, which finds first and reads later (Dec 26 nightly and #296: every mark's style came back "").
MARKS = "els => els.map(e => [e.textContent, getComputedStyle(e).backgroundColor, getComputedStyle(e).boxShadow])"
MARK_SEL = ".st-row[data-standing-team='1'] .st-form-mark"
read_marks = lambda pg: pg.evaluate(f'() => ({MARKS})([...document.querySelectorAll("{MARK_SEL}")])')
hollow = lambda marks: (len(marks) == 5 and all(m[0] == "L" and m[1] == "rgba(0, 0, 0, 0)" and m[2] != "none" for m in marks[:4])
                        and marks[4][0] == "W" and marks[4][1] != "rgba(0, 0, 0, 0)")

PORT = serve()
with sync_playwright() as pw:
    br = pw.chromium.launch(**({"executable_path": os.environ["CHROMIUM"]} if os.environ.get("CHROMIUM") else {}))
    for width in (1440, 390, 320):
        tag = str(width)
        ctx = br.new_context(viewport={"width": width, "height": 900}, **({"has_touch": True, "is_mobile": True} if width < 600 else {}))
        pg = ctx.new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.route("https://api.sleeper.app/**", sleeper)
        pg.route(re.compile(r"https://(sleepercdn\.com|a\.espncdn\.com|fonts\.(googleapis|gstatic)\.com)/.*"), lambda r: r.abort())
        pg.add_init_script("if (!sessionStorage.getItem('t')) { sessionStorage.setItem('t', '1'); localStorage.clear(); }")
        pg.goto(f"http://127.0.0.1:{PORT}/#rankings"); pg.wait_for_selector("#rank-body tr.player", state="attached"); pg.wait_for_timeout(1500)
        pg.evaluate("() => { const b = document.createElement('button'); b.dataset.act = 'account'; document.getElementById('league-menu').append(b); b.click(); b.remove(); }")
        pg.wait_for_timeout(400); pg.fill("#sd-username", "tester"); pg.press("#sd-username", "Enter")
        pg.wait_for_selector("#sd-leagues [data-league='L1']"); pg.wait_for_timeout(200)
        pg.click("#sd-leagues [data-league='L1']"); pg.wait_for_function("() => !document.querySelector('dialog[open]')"); pg.wait_for_timeout(1500)
        pg.goto(f"http://127.0.0.1:{PORT}/#league"); pg.wait_for_timeout(1200); pg.click("[data-lsub='standings']"); pg.wait_for_timeout(1500)

        s = pg.evaluate(V)
        want = ["By division", "League", "Bracket", "Scenarios", "What-if"] if len(s["labels"]) == 5 else ["Table", "Bracket", "Scenarios", "What-if"]
        check(f"[{tag}] the views are {', '.join(want)}", s["labels"] == want, str(s["labels"]))
        check(f"[{tag}] all of them on one row, none cut off, page not wider than the screen", len(s["tops"]) == 1 and s["clipped"] == 0 and s["over"] <= 0, str((s["tops"], s["clipped"], s["over"])))
        check(f"[{tag}] each is at least 44px wide, at the toggle's usual height", s["minW"] >= 44 and s["minH"] >= 28, str((s["minW"], s["minH"])))   # the touch margin above and below comes from L7 (touch_target_check)
        check(f"[{tag}] standings still open on the table", s["table"] and len(s["on"]) == 1 and s["on"][0] in ("By division", "Table", "League"))
        check(f"[{tag}] no Explore playoff scenarios button", s["go"] == 0)

        pg.click(".st-view [data-st-view='bracket']"); pg.wait_for_timeout(900); s = pg.evaluate(V)
        check(f"[{tag}] Bracket opens with the playoff picture strip and no extra button", s["on"] == ["Bracket"] and s["strip"] and s["go"] == 0, str((s["on"], s["strip"])))

        # What-if is one tap from anywhere
        pg.click(".st-view [data-ps-mode='sim']"); pg.wait_for_selector(".ps-pick", timeout=20000); pg.wait_for_function("() => !document.querySelector('.ps-busy')"); s = pg.evaluate(V)
        check(f"[{tag}] What-if opens the simulator directly", s["on"] == ["What-if"] and s["title"] == "What-if simulator" and s["picks"] > 0, str((s["on"], s["title"], s["picks"])))
        check(f"[{tag}] no second switch under the heading", s["mode"] == 0)
        check(f"[{tag}] Playoff rules and Refresh are still there", s["rules"] and s["refresh"])
        check(f"[{tag}] still one row with What-if selected", len(s["tops"]) == 1 and s["clipped"] == 0 and s["over"] <= 0)

        # a pick shows on the button and survives every view
        pg.locator("[data-ps-pick]").first.click(); pg.wait_for_timeout(400); pg.wait_for_function("() => !document.querySelector('.ps-busy')"); s = pg.evaluate(V)
        check(f"[{tag}] a pick is counted on the What-if view", "What-if · 1" in s["labels"] and s["picked"] == 1, str((s["labels"], s["picked"])))
        check(f"[{tag}] and the row still fits", len(s["tops"]) == 1 and s["clipped"] == 0 and s["over"] <= 0, str((s["tops"], s["clipped"], s["over"])))
        pg.click(".st-view [data-st-view='league']"); pg.wait_for_timeout(700); s = pg.evaluate(V)
        check(f"[{tag}] from the table the pick count is still in sight", "What-if · 1" in s["labels"] and s["table"], str(s["labels"]))
        pg.click(".st-view [data-ps-mode='scen']"); pg.wait_for_selector(".ps-card", timeout=20000); s = pg.evaluate(V)
        check(f"[{tag}] Scenarios opens the clinch scenarios", s["on"] == ["Scenarios"] and s["title"] == "Playoff scenarios" and s["cards"] > 0 and s["mode"] == 0, str((s["on"], s["title"], s["cards"])))
        pg.click(".st-view [data-ps-mode='sim']"); pg.wait_for_selector(".ps-pick"); pg.wait_for_timeout(300); s = pg.evaluate(V)
        check(f"[{tag}] back in What-if the pick is still made", s["picked"] == 1 and "What-if · 1" in s["labels"], str((s["picked"], s["labels"])))

        # custom playoff rules survive switching views
        pg.click("[data-ps-rules]"); pg.wait_for_timeout(300); pg.click("[data-ps-tb='custom']"); pg.wait_for_timeout(500); pg.wait_for_function("() => !document.querySelector('.ps-busy')")
        pg.click(".st-view [data-st-view='bracket']"); pg.wait_for_timeout(600); pg.click(".st-view [data-ps-mode='scen']"); pg.wait_for_selector(".ps-card, .ps-none, .empty-note", timeout=20000); pg.wait_for_timeout(300)
        check(f"[{tag}] the custom tiebreaker setting is kept across views", pg.evaluate("() => { const b = document.querySelector('[data-ps-tb=\"custom\"]'); return b ? b.getAttribute('aria-pressed') === 'true' : /league's own tiebreaker/.test(document.querySelector('.br-rule').textContent); }"))

        # keyboard: the chosen view keeps the focus
        pg.focus(".st-view [data-st-view='league']"); pg.keyboard.press("Enter"); pg.wait_for_timeout(600)
        check(f"[{tag}] choosing a view from the keyboard keeps focus on it", pg.evaluate("() => { const a = document.activeElement; return !!a && a.dataset.stView === 'league' && a.getAttribute('aria-pressed') === 'true'; }"))
        check(f"[{tag}] no page errors", not errs, "; ".join(errs[:2]))
        ctx.close()
    # A 12-team, 13-week example like the requested screenshot. The fixture has its own records
    # and a different all-play order, a zero score, a commissioner override, a tie, and a fantasy bye.
    from json import dumps
    ids = list(range(1, 13))
    rosters = [{"roster_id": rid, "owner_id": f"owner{rid}", "players": [], "starters": [],
                "settings": {"wins": 12 if rid == 1 else 6, "losses": 1 if rid == 1 else 7, "ties": 0, "fpts": 1500}}
               for rid in ids]
    league = {"league_id": "L1", "name": "Test league", "season": "2026", "status": "in_season",
              "total_rosters": 12, "roster_positions": ["QB", "RB", "WR", "TE"], "scoring_settings": {"rec": 1},
              "settings": {"num_teams": 12, "playoff_week_start": 15, "playoff_teams": 6, "league_average_match": 1}}
    user_rows = [{"user_id": r["owner_id"], "display_name": f"Team {r['roster_id']}"} for r in rosters]
    def all_play_fixture(width, mode):
        test_league, test_rosters = league, rosters
        if mode == "trend":
            test_league = {**league, "settings": {**league["settings"], "league_average_match": 0}}
            test_rosters = []
            for r in rosters:
                rid = r["roster_id"]
                wins = 1 if rid == 1 else 12 if rid == 2 else 13 if rid % 2 == 0 else 0
                pts = 62 if rid == 1 else 25 if rid == 2 else 13 * rid
                test_rosters.append({**r, "settings": {"wins": wins, "losses": 13 - wins, "ties": 0, "fpts": pts}})
        def api(route):
            path = route.request.url.split("/v1", 1)[-1].split("?")[0]
            data = []
            if path == "/state/nfl":
                data = {"season": "2026", "league_season": "2026", "season_type": "regular",
                        "week": 1 if mode == "pre" else 14, "display_week": 1 if mode == "pre" else 14}
            if path.startswith("/user/") and "/leagues/" in path:
                data = [test_league]
            elif path.startswith("/user/"):
                data = {"user_id": "owner1", "username": "tester", "display_name": "tester"}
            elif path == "/league/" + league["league_id"]:
                data = test_league
            elif path == "/league/" + league["league_id"] + "/rosters":
                data = test_rosters
            elif path == "/league/" + league["league_id"] + "/users":
                data = user_rows
            m = re.search(r"/matchups/(\d+)$", path)
            if m:
                week = int(m[1])
                data = [{"roster_id": rid, "matchup_id": (rid+1)//2,
                         "points": rid if week <= 13 else 1000-rid} for rid in ids]
                if mode == "edge" and week == 13:
                    data[0]["points"] = 0
                    data[1]["custom_points"] = 3
                    for r in data[-2:]:
                        r["matchup_id"] = None
                if mode == "missing" and week == 13:
                    data.pop()
                if mode == "trend" and week == 13:
                    data[0]["custom_points"] = 50
                    data[1]["points"] = 1
            route.fulfill(status=200, content_type="application/json", body=dumps(data))
        ctx = br.new_context(viewport={"width": width, "height": 900}, **({"has_touch": True, "is_mobile": True} if width < 600 else {}))
        pg = ctx.new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.route("https://api.sleeper.app/**", api)
        pg.route(re.compile(r"https://(sleepercdn\.com|a\.espncdn\.com|fonts\.(googleapis|gstatic)\.com)/.*"), lambda r: r.abort())
        pg.goto(f"http://127.0.0.1:{PORT}/#rankings")
        pg.wait_for_selector("#rank-body tr.player", state="attached")
        pg.wait_for_timeout(1500)
        pg.evaluate("() => { const b = document.createElement('button'); b.dataset.act = 'account'; document.getElementById('league-menu').append(b); b.click(); b.remove(); }")
        pg.fill("#sd-username", "tester")
        pg.press("#sd-username", "Enter")
        pg.click("#sd-leagues [data-league='L1']")
        pg.wait_for_function("() => !document.querySelector('dialog[open]')")
        pg.goto(f"http://127.0.0.1:{PORT}/#league")
        pg.click("[data-lsub='standings']")
        pg.wait_for_selector(".st-table .st-row")
        if mode in ("normal", "edge", "trend"):
            pg.wait_for_selector(".st-all-play")
        if mode in ("normal", "edge", "trend"):
            pg.wait_for_selector(".st-form")
        if mode == "trend":
            pg.wait_for_selector(".st-move")
        else:
            pg.wait_for_timeout(800)
        rows = pg.evaluate("""() => [...document.querySelectorAll('.st-table .st-row')].map(row => ({
            rid: +row.dataset.standingTeam, official: row.cells[3].firstChild.textContent,
            all: row.querySelector('.st-all-play')?.textContent || '',
            form: row.querySelector('.st-form')?.textContent || '',
            formLabel: row.querySelector('.st-form')?.getAttribute('aria-label') || '',
            move: row.querySelector('.st-move')?.textContent || '',
            moveLabel: row.querySelector('.st-move')?.getAttribute('aria-label') || '',
            fits: !row.querySelector('.st-all-play') || row.querySelector('.st-all-play').getBoundingClientRect().right <= innerWidth
        }))""")
        if mode != "trend":
            check(f"All-play ({mode}, {width}px): official record and order stay put", rows[0]["rid"] == 1 and rows[0]["official"] == "12-1")
        ap = {r["rid"]: r["all"] for r in rows}
        rr = {r["rid"]: r for r in rows}
        if mode == "trend":
            marks = read_marks(pg)
            check("Standings trends: loss markers are hollow and retain their letters while the win has a filled background",
                  hollow(marks), str(marks))
            # Negative controls: a redraw between finding and reading is what emptied the styles, and a real style bug still fails
            early = pg.evaluate_handle(f'() => [...document.querySelectorAll("{MARK_SEL}")]')
            pg.evaluate("() => { const t = document.querySelector('.st-table'); t.replaceWith(t.cloneNode(true)); }")
            stale = early.evaluate(MARKS)
            check("Standings trends: (control) marks found before a redraw read as empty styles, marks read in one step don't",
                  [m[0] for m in stale] == list("LLLLW") and all(m[1:] == ["", ""] for m in stale) and not hollow(stale) and read_marks(pg) == marks, str(stale))
            for bug in (".st-form-mark.loss { background: red !important }", ".st-form-mark.loss { box-shadow: none !important }", ".st-form-mark.win { background: transparent !important }"):
                tag = pg.add_style_tag(content=bug)
                check(f"Standings trends: (control) the check fails on {bug}", not hollow(read_marks(pg)))
                tag.evaluate("e => e.remove()")
            check("Standings trends: rank changes compare weeks 12 and 13, not live week 14",
                  rr[1]["move"] == "▲5" and rr[3]["move"] == "▼1" and rr[12]["move"] == "–" and "Week 12 to Week 13" in rr[1]["moveLabel"], str(rr))
            check("Standings trends: latest five actual head-to-head results include score overrides",
                  rr[1]["form"] == "LLLLW" and "Week 13 Win" in rr[1]["formLabel"] and rr[1]["official"] == "1-12", str(rr[1]))
            check("Standings trends: 320px page still fits", pg.evaluate("document.documentElement.scrollWidth <= innerWidth"))
        elif mode == "normal":
            check(f"All-play ({width}px): 13 completed weeks × 11 opponents, no Week 14", ap[1] == "0-143 All-play" and ap[12] == "143-0 All-play", str(ap))
            check(f"All-play ({width}px): fits in the standings", all(r["fits"] for r in rows) and pg.evaluate("document.documentElement.scrollWidth <= innerWidth"))
        elif mode == "edge":
            check("All-play: override ties, a legitimate zero counts, and fantasy byes do not", ap[2] == "13-127-1 All-play" and ap[1] == "0-141 All-play" and ap[12] == "132-0 All-play", str(ap))
            check("Standings trends: known bye skipped, and stale or incompatible official records suppress arrows",
                  rr[12]["form"] == "WWWWW" and "Week 13" not in rr[12]["formLabel"] and not any(r["move"] for r in rows))
        else:
            check(f"All-play ({mode}): no invented record", not any(ap.values()), str(ap))
            check(f"Standings trends ({mode}): no unverified form or movement", not any(r["form"] or r["move"] for r in rows))
        check(f"All-play ({mode}, {width}px): no page errors", not errs, str(errs))
        ctx.close()
    for mode, width in (("normal", 1440), ("normal", 320), ("edge", 390), ("missing", 390), ("pre", 390), ("trend", 320)):
        all_play_fixture(width, mode)
    br.close()

print(f"\n{len(failures)} failure(s)")
sys.exit(1 if failures else 0)
