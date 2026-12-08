"""Upcoming week check (Alan, Dec 8, UI/UX audit M12: "once 1am hits on Tuesdays we should move over to the next week").

Run from the repo root:  CHROMIUM=/path/to/chromium python3 tests/upcoming_week_check.py

On Tuesday Dec 8 the site still said Week 13: the League tab followed Sleeper's display week (13 until midweek, though
its week was already 14), and the board, My Team and the Waiver Wire waited for Monday night's score to reach the
stats file. Now the forward-looking views open on the upcoming week from 1:00 AM ET on the Tuesday after a week's last
game, from the NFL schedule alone; the scoring week (points, records, playoff odds) is unchanged.
A synthetic league and a stats file cut to a fixed moment (Week 13 played, Monday night's score missing or present,
Week 14 on unplayed), frozen clocks. Checks: the rule around the 1:00 AM ET boundary, with and without Monday's score;
never behind the scoring week; later weeks and the season's last week; the board's Week column, the Week menu's "now",
the Waiver Wire, My Team, Matchups and Rosters open on Week 14 while Sleeper still shows 13; the finished week stays a
choice and reads Final; the scoring week (SPM.weekNow().current) and the playoff-odds weeks don't move; before 1 AM
everything is still Week 13; no page errors.
"""
import os, re, sys, json, datetime
HERE = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(HERE, "league_hub_check.py"), encoding="utf-8").read()
exec(src.split("failures = []")[0])   # make_league, sleeper(), serve()

failures = []
def ok(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond: failures.append(msg)

ROOT = os.path.dirname(HERE)
RAW = json.load(open(os.path.join(ROOT, "data", "stats", "2026.json"), encoding="utf-8"))
MNF = max(r[3] for rows in RAW["schedule"].values() for r in rows if r[0] == 13)   # Week 13's last game date
assert MNF == "2026-12-07", MNF
def stats(monday_in):
    """The season's stats as they stood after Week 13: Week 14 on unplayed; Monday night's score in or still missing."""
    d = json.loads(json.dumps(RAW)); wi = d["cols"].index("w")
    for rows in d["schedule"].values():
        for r in rows:
            if r[0] >= 14 or (r[0] == 13 and r[3] == MNF and not monday_in): r[4] = r[5] = None
            elif r[4] is None: r[4], r[5] = 20, 17
    for pl in d["players"].values(): pl["g"] = [g for g in pl["g"] if g[wi] <= 13]
    d["through_week"] = 13; d["updated"] = "2026-12-08T09:30Z" if monday_in else "2026-12-08T03:55Z"
    return json.dumps(d)
ET = lambda s: datetime.datetime.fromisoformat(s + "-05:00")   # December: EST

def sl(route):
    path = route.request.url.split("/v1", 1)[1].split("?")[0]
    if path == "/state/nfl":   # Sleeper on a Tuesday: the week has moved on, the display week has not
        return route.fulfill(status=200, content_type="application/json", body=json.dumps({"season": "2026", "league_season": "2026", "week": 14, "leg": 14, "display_week": 13, "season_type": "regular"}))
    return sleeper(route)

port = serve()
with sync_playwright() as p:
    br = p.chromium.launch(**({"executable_path": os.environ["CHROMIUM"]} if os.environ.get("CHROMIUM") else {}))
    errs = []
    def page(now, monday_in=False, league=True, w=1440):
        ctx = br.new_context(viewport={"width": w, "height": 1000}, device_scale_factor=1)
        pg = ctx.new_page(); pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.clock.install(time=ET(now))
        body = stats(monday_in)
        pg.route("**/data/stats/2026.json*", lambda r: r.fulfill(status=200, content_type="application/json", body=body))
        pg.route("https://api.sleeper.app/**", sl)
        pg.route(re.compile(r"https://(sleepercdn\.com|a\.espncdn\.com|fonts\.(googleapis|gstatic)\.com)/.*"), lambda r: r.abort())
        pg.add_init_script("if (!sessionStorage.getItem('t')) { sessionStorage.setItem('t', '1'); localStorage.clear(); }")
        pg.goto(f"http://127.0.0.1:{port}/#rankings"); pg.wait_for_selector("#rank-body tr.player"); pg.clock.run_for(2500); pg.wait_for_timeout(600)
        if league:
            pg.evaluate("() => { const b = document.createElement('button'); b.dataset.act = 'account'; document.getElementById('league-menu').append(b); b.click(); b.remove(); }")
            pg.clock.run_for(400); pg.fill("#sd-username", "tester"); pg.press("#sd-username", "Enter"); pg.clock.run_for(800); pg.wait_for_timeout(300)
            pg.locator("#sd-leagues [data-league='L1']").click(); pg.clock.run_for(2500); pg.wait_for_timeout(500)
            pg.evaluate("() => document.getElementById('tab-rankings').click()"); pg.clock.run_for(800); pg.wait_for_timeout(300)
        return pg
    WK = "() => SPM.weekNow()"
    at = lambda pg, s: pg.evaluate("ms => SPM.weekNow(ms)", int(ET(s).timestamp() * 1000))
    head = lambda pg: pg.evaluate("() => document.getElementById('rk-gm-head').textContent")
    def go(pg, tab, sub=None):
        pg.evaluate("t => document.getElementById('tab-' + t).click()", tab); pg.clock.run_for(900); pg.wait_for_timeout(300)
        if sub:
            pg.evaluate("s => [...document.querySelectorAll('#panel-league button, #panel-league [role=tab]')].find(b => b.textContent.trim().startsWith(s)).click()", sub); pg.clock.run_for(2500); pg.wait_for_timeout(500)

    # ---- the rule, with Monday night's score still missing from the stats file (the Dec 8 case) ----
    pg = page("2026-12-08T09:00:00")
    w = pg.evaluate(WK)
    ok(w == {"current": 13, "upcoming": 14}, f"Tuesday 9 AM ET, Monday's score not in yet: the scoring week is still 13, the upcoming week is 14 ({w})")
    ok(at(pg, "2026-12-08T00:59:59")["upcoming"] == 13 and at(pg, "2026-12-08T01:00:00")["upcoming"] == 14, "it moves at 1:00 AM ET on Tuesday, not a second before")
    ok(at(pg, "2026-12-07T23:30:00")["upcoming"] == 13 and at(pg, "2026-12-06T12:00:00")["upcoming"] == 13, "Monday night and Sunday are still Week 13")
    ok(at(pg, "2026-12-14T23:00:00")["upcoming"] == 14 and at(pg, "2026-12-15T01:00:00")["upcoming"] == 15 and at(pg, "2026-12-22T01:00:00")["upcoming"] == 16, "every later Tuesday at 1 AM ET moves one week on (14 → 15 → 16)")
    ok(at(pg, "2027-03-01T12:00:00")["upcoming"] == 13, "after the season the rule adds nothing: it falls back to the scoring week")
    ok(head(pg) == "Week 14", f"the board's game column is Week 14 ({head(pg)!r})")
    cells = pg.evaluate("() => [...document.querySelectorAll('#rank-body td.rk-gm')].slice(0, 60).map(td => td.textContent.replace(/\\s+/g, ' ').trim())")
    ok(sum(1 for c in cells if re.search(r"(Thu|Sun|Mon|Sat) · ", c)) > 40 and not any("Final" in c for c in cells), f"its cells are Week 14's kickoffs, not Week 13's finals ({cells[:3]})")
    menu = pg.evaluate("() => [...document.querySelectorAll('#rk-week option')].map(o => o.textContent)")
    ok("Week 14 · now" in menu and "Week 13" in menu and "Week 15 · proj" in menu, f"the Week menu calls Week 14 now and keeps Week 13 as a choice ({[m for m in menu if '13' in m or '14' in m or '15' in m]})")

    go(pg, "league", "Matchups")
    mx = pg.evaluate("() => ({ sel: document.getElementById('mx-week') && document.getElementById('mx-week').value, opts: [...document.querySelectorAll('#mx-week option')].map(o => o.textContent).filter(t => /1[34]/.test(t)), cur: !!document.querySelector('[data-mx-week]') })")
    ok(mx["sel"] == "14" and "Week 14 · current" in mx["opts"] and "Week 13" in mx["opts"] and not mx["cur"], f"Matchups opens on Week 14 though Sleeper's display week is 13; Week 13 is in the menu ({mx})")
    pg.select_option("#mx-week", "13") if pg.evaluate("() => getComputedStyle(document.getElementById('mx-week')).display !== 'none'") else pg.evaluate("() => { const s = document.getElementById('mx-week'); s.value = '13'; s.dispatchEvent(new Event('change', { bubbles: true })); }")
    pg.clock.run_for(2500); pg.wait_for_timeout(500)
    mx = pg.evaluate("() => ({ sel: document.getElementById('mx-week').value, cur: (document.querySelector('[data-mx-week]') || {}).dataset?.mxWeek, text: document.getElementById('panel-league').innerText })")
    ok(mx["sel"] == "13" and mx["cur"] == "14" and "final" in mx["text"].lower(), f"the finished week is one choice back, reads Final, and Current week returns to 14 ({mx['sel']}, {mx['cur']})")
    go(pg, "league", "Rosters")
    ro = pg.evaluate("() => ({ sel: document.getElementById('ro-week') && document.getElementById('ro-week').value, opts: [...document.querySelectorAll('#ro-week option')].map(o => o.textContent).filter(t => /1[34]/.test(t)) })")
    ok(ro["sel"] == "14" and "Week 14 · current" in ro["opts"], f"Rosters opens on Week 14 ({ro})")
    go(pg, "league", "Waiver")
    fa = pg.evaluate("() => ({ head: document.getElementById('fa-head').innerText.replace(/\\s+/g, ' '), cells: [...document.querySelectorAll('#fa-body td.fa-proj')].slice(0, 30).map(td => td.textContent.trim()) })")
    ok(re.search(r"W(ee)?k 14", fa["head"], re.I) and not re.search(r"W(ee)?k 13", fa["head"], re.I) and not any("Final" in c for c in fa["cells"]), f"the Waiver Wire projects Week 14 ({fa['head'][:80]!r}, {fa['cells'][:3]})")
    go(pg, "myteam")
    mt = pg.evaluate("() => ({ title: (document.querySelector('th.mt-wk') || {}).title || '', cells: [...document.querySelectorAll('td.mt-wk')].slice(0, 12).map(td => td.textContent.trim()) })")
    ok(mt["title"].startswith("Week 14") and not any("Final" in c for c in mt["cells"]), f"My Team's This week is Week 14 ({mt['title'][:20]!r}, {mt['cells'][:4]})")
    ok(pg.evaluate(WK)["current"] == 13, "through all of it the scoring week stays 13 until the last score arrives")
    pg.context.close()

    # ---- before 1 AM nothing has moved ----
    pg = page("2026-12-08T00:30:00")
    ok(pg.evaluate(WK) == {"current": 13, "upcoming": 13} and head(pg) == "Week 13", f"Tuesday 12:30 AM ET: still Week 13 everywhere ({pg.evaluate(WK)}, {head(pg)!r})")
    go(pg, "league", "Matchups")
    ok(pg.evaluate("() => document.getElementById('mx-week').value") == "13", "before the rule applies Matchups follows Sleeper's display week, as it did")
    pg.context.close()

    # ---- Monday's score already in: the scoring week moved by itself, and the rule never pulls it back ----
    pg = page("2026-12-08T00:30:00", monday_in=True, league=False)
    ok(pg.evaluate(WK) == {"current": 14, "upcoming": 14} and head(pg) == "Week 14", f"scores all in before 1 AM: both are 14 already ({pg.evaluate(WK)})")
    ok(at(pg, "2026-12-01T12:00:00")["upcoming"] == 14, "never behind the scoring week")
    pg.context.close()

    ok(not errs, f"no page errors {errs[:3]}")
    br.close()

print(f"\n{len(failures)} check(s) failed." if failures else "\nAll upcoming week checks passed.")
sys.exit(1 if failures else 0)
