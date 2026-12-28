"""This week's work (Alan, Dec 25: Sean Tucker, TB's lead back in Week 16, was projected 4.7).

  A. current_week.py on synthetic rooms: the next man up, a committee, a questionable / returning / healthy lead back, work
     teammates already took over (never counted twice), one player never past a lead role, missing and conflicting charts,
     a player on no chart, tight ends left alone, a projection made for another week.
  B. roles.py near kickoff: Sleeper's Out / Doubtful decides inside its windows, practice and last week's status respected.
  C. Game lock: roles and moved work keep what they had at kickoff; the record only gains versions made before it, and
     nothing here writes the stored forecasts.
  D. pregame_watch.py: refresh times before every kickoff, late starts, daylight saving.
  E. The page (frozen test board and Week 4 calendar): the extra work is in that game's projection, in each league's
     scoring, × his chance to play, with its reason; ROS, Next 4, later weeks and board values don't move; an outdated,
     mismatched or broken file changes nothing.

    python3 tests/current_week_check.py [--no-page]     (CHROMIUM=/path for a non-Playwright Chromium)
"""
import copy, functools, http.server, json, os, re, socketserver, sys, tempfile, threading
from datetime import datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "pipeline")); sys.path.insert(0, os.path.join(ROOT, "tests"))
import build_roles, current_week as cw, pregame_watch as pw, roles

failures = []
def ok(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond: failures.append(msg)
U = lambda s: datetime.fromisoformat(s).replace(tzinfo=timezone.utc)

# ---------------------------------------------------------------- synthetic team
LEAD, NEXT, THIRD, TE1 = "11584", "9506", "7567", "8111"
COLS = ["w", "tm", "rush_att", "rec_tgt", "snap"]
SCH = ["w", "opp", "home", "date", "pf", "pa", "time"]
def line(car, tgt):
    return dict(rush_att=car, rush_yd=4.4 * car, rush_td=0.04 * car, rec_tgt=tgt, rec=0.75 * tgt, rec_yd=5.6 * tgt, rec_td=0.03 * tgt, fum_lost=0.005 * (car + tgt))
def stats(games, date="2026-10-04", report=None, rweek=4, pf=None):
    """games: {sid: [(week, carries, targets)]}; TB plays Week 4 on `date` at 13:00 ET (17:00 UTC in October)."""
    return {"season": 2026, "updated": "x", "cols": COLS, "schedule_cols": SCH,
            "players": {s: {"n": s, "p": "TE" if s == TE1 else "RB", "g": [[w, "TB", c, t, 0.5] for w, c, t in g]} for s, g in games.items()},
            "schedule": {"TB": [[3, "GB", 0, "2026-09-27", 7, 3, "13:00"], [4, "ATL", 1, date, pf, pf, "13:00"], [5, "NO", 1, "2026-10-11", None, None, "13:00"]]},
            "injuries": {"week": rweek, "cols": ["name", "pos", "sid", "status", "practice", "injury", "wed", "thu", "fri"], "teams": {"TB": report or []}}}
USUAL = {LEAD: [(1, 18, 3), (2, 19, 3), (3, 17, 3)], NEXT: [(1, 4, 0), (2, 5, 1), (3, 4, 1)], THIRD: [(1, 3, 1), (2, 2, 2), (3, 3, 1)]}
LINES = {LEAD: line(18, 3), NEXT: line(4.8, 0.5), THIRD: line(3, 1.4)}
def role(a, depth, status=None, fresh=1, team="TB", week=4): return [a, 1, None, None, depth, status, team, week, fresh]
def go(rl, games=USUAL, lines=LINES, second=None, now="2026-10-02T16:00", old=None, week_of=4, **k):
    proj = {"updated": "P1", "line": lines, "f": {s: [0] * 13 + [week_of] for s in lines}}
    return cw.build(2026, stats(games, **k), proj, {"players": rl, "updated": "R"}, {"updated": "D"}, old, U(now), second, None)
def car(out, sid):
    p = out["teams"].get("TB", {}).get("players", {}).get(sid)
    return p["car"][1] - p["car"][0] if p and "car" in p else 0.0
ALL = {LEAD: role(1, 1), NEXT: role(1, 2), THIRD: role(1, 3)}

# ---------------------------------------------------------------- A. the rule
o = go({**ALL, LEAD: role(0, 3, "Out")}); t = o["teams"]["TB"]
ok(6 < car(o, NEXT) < 12 and 0.3 < car(o, THIRD) < car(o, NEXT) and car(o, LEAD) == 0, f"A. Lead back Out: the next man up gets most of the work ({car(o, NEXT):.1f} more carries), the third back some ({car(o, THIRD):.1f})")
ok(t["moved"]["RB rush_att"] <= 0.65 * 18 + 0.05, f"A. No more than 65% of the vacated carries move ({t['moved']['RB rush_att']} of 18)")
ok(t["conf"] == "high" and t["out"][LEAD][2] == "Out" and t["week"] == 4, "A. A confirmed absence is high confidence and named with its status")
c1, c2 = {**USUAL, NEXT: [(1, 9, 1), (2, 10, 1), (3, 9, 1)], THIRD: [(1, 9, 1), (2, 8, 1), (3, 10, 1)]}, {LEAD: line(12, 2), NEXT: line(9.3, 1), THIRD: line(9, 1)}
c1[LEAD] = [(1, 12, 2), (2, 11, 2), (3, 13, 2)]
o = go({**ALL, LEAD: role(0, 3, "Out")}, c1, c2)
ok(car(o, THIRD) > 0.5 * car(o, NEXT) > 0.5, f"A. Committee: the work is shared ({car(o, NEXT):.1f} and {car(o, THIRD):.1f} carries), not handed to one back")
q = go({**ALL, LEAD: role(0.68, 1, "Questionable")})
ok(0 < car(q, NEXT) < 2.5, f"A. Questionable lead back (68%): only a small, weighted part moves ({car(q, NEXT):.1f} carries)")
ok(not go(ALL)["teams"], "A. Everyone healthy, or the lead back is back: nothing moves")
took = {LEAD: [(1, 18, 3)], NEXT: [(1, 4, 0), (2, 19, 3), (3, 20, 3)], THIRD: [(1, 3, 1), (2, 5, 2), (3, 4, 1)]}
o = go({**ALL, LEAD: role(0, 3, "Out")}, took, {LEAD: line(18, 3), NEXT: line(18.5, 2.6), THIRD: line(4.6, 1.5)})
ok(car(o, NEXT) < 1.5, f"A. The next man up already has the job in his own numbers: not counted twice ({car(o, NEXT):.1f} more carries)")
big = {LEAD: [(w, 34, 3) for w in (1, 2, 3)], NEXT: USUAL[NEXT]}
o = go({LEAD: role(0, 2, "Out"), NEXT: role(1, 1)}, big, {LEAD: line(34, 3), NEXT: line(10, 1)})
ok(abs(car(o, NEXT) - 12) < 0.01, "A. One back left: capped at a lead role's 22 carries")
base = {**ALL, LEAD: role(0, 3, "Out"), NEXT: role(1, 1), THIRD: role(1, 2)}
agree, split = go(base, second={LEAD: 1, NEXT: 2, THIRD: 3}), go(base, second={LEAD: 1, NEXT: 3, THIRD: 2})
ok(agree["teams"]["TB"]["conf"] == "high" and split["teams"]["TB"]["conf"] == "low" and 0 < car(split, NEXT) < car(agree, NEXT),
   f"A. Charts that disagree on who is next: low confidence, and less goes to Sleeper's pick ({car(agree, NEXT):.1f} → {car(split, NEXT):.1f})")
ok(go({**base, LEAD: role(0.04, 3, "Doubtful", 0)})["teams"]["TB"]["conf"] == "medium", "A. Before the final report the change is medium confidence")
gone = {k: v for k, v in base.items() if k != LEAD}
ok(not go(gone)["teams"] and car(go(gone, {**USUAL, LEAD: USUAL[LEAD][:2]}), NEXT) > 4,
   "A. On no depth chart: still assumed to play if he played the latest game, otherwise his work is vacated")
ok(not go(base, week_of=3)["teams"], "A. Projections made for an earlier game are never adjusted")
te = go({**ALL, TE1: role(0, 1, "Out"), "8112": role(1, 2)}, {**USUAL, TE1: [(1, 0, 8), (2, 0, 8), (3, 0, 8)], "8112": []}, {**LINES, TE1: line(0, 8), "8112": line(0, 1)})
ok(not te["teams"], "A. Tight ends are left alone (the rule failed its check there)")
s0 = {**LINES, THIRD: line(0.1, 0.0)}
x = go(base, lines=s0)["teams"]["TB"]["players"][THIRD]["add"]
ok(0 < x["rush_yd"] / x["rush_att"] < 6, "A. A back with almost no projected carries gets league rates, not a division by nothing")

# ---------------------------------------------------------------- B. availability near kickoff
def av(status, now, practice=None, final=None, rweek=4):
    rep = [["x", "RB", LEAD, final, practice, "Ankle", None, None, None]] if practice or final else []
    d = {"teams": {"TB": {"RB": [[NEXT, "n", "RB", ""], [LEAD, "l", "RB", status]]}}}
    r = roles.team_roles(stats(USUAL, report=rep, rweek=rweek), d, None, U(now) if now else None)[LEAD]
    return round(r["avail"], 2), r["fresh"]
ok(av("Out", "2026-09-29T14:00", rweek=3) == (0.3, False) and av("Doubtful", "2026-09-29T14:00", rweek=3) == (0.5, False), "B. Tuesday: last week's Out / Doubtful still only lowers his chance")
ok(av("Doubtful", "2026-10-01T20:00", "DNP") == (0.04, True) and av("Out", "2026-10-01T20:00") == (0.04, True), "B. Three days out, not practicing: Out / Doubtful is this game's (4%)")
ok(av("Out", "2026-10-01T20:00", "LP") == (0.3, False), "B. Three days out but practicing: still uncertain")
ok(av("Out", "2026-10-04T15:45", "LP", "Questionable") == (0.0, True), "B. Listed Questionable, ruled Out 75 minutes before kickoff: out")
ok(av("Questionable", "2026-10-04T15:45", "LP", "Questionable") == (0.68, True), "B. Still Questionable at kickoff time: the report's 68%")
ok(av("", "2026-10-04T15:45", "FP") == (1.0, False) and av("Out", None, "DNP") == (0.3, False), "B. Healthy stays 100%; without a time nothing changes from before")
dst = {"schedule_cols": SCH, "schedule": {"TB": [[8, "X", 0, "2026-10-25", None, None, "13:00"]], "NO": [[9, "Y", 0, "2026-11-01", None, None, "13:00"]]}}
k = roles.kickoffs(dst)
ok(k["TB"][1] == U("2026-10-25T17:00") and k["NO"][1] == U("2026-11-01T18:00"), "B. Kickoffs follow Eastern time through the clock change")

# ---------------------------------------------------------------- C. game lock and the record
before = go({**ALL, LEAD: role(0, 3, "Out")})
during = go(ALL, old=before, now="2026-10-04T18:00")
ok(during["teams"] == before["teams"], "C. After kickoff the moved work stays exactly as it was")
ok(not go({**ALL, LEAD: role(0, 3, "Out")}, now="2026-10-04T17:00")["teams"], "C. Nothing stored before kickoff: nothing is added once the game is on")
new = {LEAD: role(1, 1), NEXT: role(0, 2, "Out"), "1": role(1, 1, team="NO")}
kicks = {"TB": (4, U("2026-10-04T17:00")), "NO": (4, U("2026-10-04T20:05"))}
lk = build_roles.locked(new, {LEAD: role(0, 3, "Out"), NEXT: role(1, 1)}, kicks, U("2026-10-04T18:00"))
ok(lk[LEAD][0] == 0 and lk[NEXT][0] == 1 and lk["1"][0] == 1, "C. An in-game injury never changes the roles of a game being played; other teams still update")
ok(build_roles.locked(new, {NEXT: role(1, 1, week=3)}, kicks, U("2026-10-04T18:00")) == dict(sorted(new.items())), "C. Entries for an earlier week are not kept as the lock")
with tempfile.TemporaryDirectory() as d:
    f = os.path.join(d, "wk04.json")
    cw.record(before, None, U("2026-10-02T16:00"), d); one = json.load(open(f))
    cw.record(before, before, U("2026-10-02T20:00"), d); same = json.load(open(f))
    back = go(ALL, old=before, now="2026-10-03T16:00"); cw.record(back, before, U("2026-10-03T16:00"), d); two = json.load(open(f))
    cw.record(before, back, U("2026-10-04T18:00"), d); late = json.load(open(f))
    ok(len(one["versions"]) == 1 and same == one and two["versions"][0] == one["versions"][0] and two["versions"][1]["teams"] == {"TB": None} and late == two,
       "C. The record gains a version only for a change before kickoff, keeps earlier ones word for word, and notes a withdrawn change")
ok(before["checked"] == {} and go(ALL, now="2026-10-04T15:45", old=before)["checked"] == {"2026-10-04T17:00Z": "2026-10-04T15:45Z"}
   and go(ALL, now="2026-10-04T19:00", old=go(ALL, now="2026-10-04T15:45"))["checked"] == {"2026-10-04T17:00Z": "2026-10-04T15:45Z"},
   "C. The last run before each kickoff is noted for the freshness check and not moved by later runs")
src = open(os.path.join(ROOT, "pipeline", "current_week.py"), encoding="utf-8").read()
ok(not re.search(r'"(index\.html|rank_)|shadow"', src) and all(n not in src.split('"""')[2] for n in ("Tucker", "Irving", LEAD, NEXT)), "C. It writes no board, forecast or shadow file, and its code names no player")

# ---------------------------------------------------------------- D. refresh times
S = stats(USUAL)
hm = lambda ts_: [t.strftime("%H:%M") for t in ts_]
ok(hm(pw.times(S, U("2026-10-04T12:11"))) == ["15:40", "16:30"], "D. 1 PM ET kickoff: refreshed at 11:40 AM and 12:30 PM ET")
ok(hm(pw.times(S, U("2026-10-04T16:00"))) == ["15:40", "16:30"] and hm(pw.times(S, U("2026-10-04T16:50"))) == ["16:30"], "D. A late start refreshes right away, once")
ok(pw.times(S, U("2026-10-04T17:01")) == [] and pw.times(S, U("2026-10-02T12:00")) == [], "D. Nothing after kickoff or with no kickoff in reach")
ok(pw.handover(S, U("2026-10-04T05:00")) == U("2026-10-04T10:30") and pw.handover(S, U("2026-10-04T10:30")) == U("2026-10-04T16:00")
   and pw.handover(S, U("2026-10-04T16:00")) is None and hm(pw.times(S, U("2026-10-04T16:00"))) == ["15:40", "16:30"],
   "D. Overnight, each run starts the next until one covers the kickoff, so a dropped cron start can't skip it; then the chain ends")

class Hub:
    """GitHub as the watcher sees it: starts take effect at once, a refresh's commit lands 25 seconds later."""
    def __init__(s, at, fail=()): s.at, s.starts, s.next, s.fail, s.state = at, [], [], list(fail), None
    def sleep(s, n): s.at += timedelta(seconds=n)
    def gh(s, *a):
        path = a[2]
        if a[1] == "POST":
            if s.fail and s.at >= s.fail[0]: s.fail.pop(0); raise pw.subprocess.CalledProcessError(1, "gh", stderr="502")
            (s.starts if "site.yml" in path else s.next).append(s.at); return ""
        z = lambda t: t.strftime("%Y-%m-%dT%H:%M:%SZ")
        if "runs" in path: return json.dumps({"workflow_runs": [{"created_at": z(t), "actor": {"login": "github-actions[bot]"}, "conclusion": s.state} for t in s.starts]})
        since = next(x[6:] for x in a if x.startswith("since="))
        return json.dumps([{"commit": {"message": "Pregame roles refresh"}} for t in s.starts if since <= z(t + timedelta(seconds=25)) <= z(s.at) and s.state != "failure"])
def chain(st, at, limit=60, **k):
    """Runs until no successor is started. -> (hub, start time of every run)"""
    h, runs, real = Hub(at, **k), [], pw.gh; pw.gh = h.gh
    try:
        import contextlib, io
        while len(runs) < limit:
            runs.append(h.at); n = len(h.next)
            with contextlib.redirect_stdout(io.StringIO()): pw.watch("o/r", st, lambda: h.at, h.sleep)
            if len(h.next) == n: break
            h.at += timedelta(seconds=9)
    finally: pw.gh = real
    return h, runs
def double(st, at, state=None):
    """A second watcher nine seconds after the first ends, as on Dec 27. -> refreshes it adds"""
    h, _ = chain(st, at); n = len(h.starts); h.state, real = state, pw.gh; h.at = h.starts[-1] + timedelta(seconds=9); pw.gh = h.gh
    try: pw.watch("o/r", st, lambda: h.at, h.sleep)
    finally: pw.gh = real
    return len(h.starts) - n
ok(double(S, U("2026-10-04T15:00")) == 0 and double(S, U("2026-10-04T15:00"), "failure") == 1,
   "D. A second watcher seconds later never repeats a refresh still under way, but does replace one that failed")
def week(wk):
    d = json.loads(json.dumps(REAL)); 
    for rows in d["schedule"].values():
        for r in rows: r[4] = r[5] = (20 if r[0] < wk else None)
    return d
REAL = json.load(open(os.path.join(ROOT, "data/stats/2026.json"))); bad, longest, total = [], 0, 0
for wk in range(5, 19):   # every remaining kickoff of a real season calendar, a watcher started a day before the week's first game
    d = week(wk); kicks = sorted({k for w, k in roles.kickoffs(d).values() if w == wk and k})
    d["schedule"] = {t: [r for r in rows if r[0] <= wk] for t, rows in d["schedule"].items()}
    h = Hub(kicks[0] - timedelta(hours=20)); starts, runs, at = [], 0, h.at
    while at < kicks[-1]:   # the schedule's next start after a chain has ended; chains themselves must stop
        g, r = chain(d, at); starts += [t for t in g.starts if not starts or t > starts[-1]]; runs += len(r)
        if len(r) >= 60 or any(b - a < timedelta(hours=5) for a, b in zip(r, r[1:])) or max(g.at, r[-1]) > kicks[-1]: bad.append((wk, "chain", len(r)))
        at = max(g.at, at) + timedelta(hours=8)
        longest = max(longest, len(r))
    for k in kicks:
        if k - timedelta(hours=1, minutes=20) >= h.at and len([t for t in starts if timedelta(0) < k - t < timedelta(hours=2)]) < 2: bad.append((wk, str(k)))
    if any(b - a < pw.MERGE for a, b in zip(starts, starts[1:])): bad.append((wk, "overlap"))
    total += len(kicks)
ok(not bad, f"D. Weeks 5-18 of the real calendar ({total} kickoff times): two refreshes in the last two hours before each, 20+ minutes apart; every chain ends by the last kickoff (longest {longest} runs, 5+ hours apart) {bad[:4]}")
h, _ = chain(S, U("2026-10-04T05:00"), fail=[U("2026-10-04T15:40")])
ok(hm(h.starts) == ["16:00", "16:30"], f"D. A refresh that can't be started is made up by the next run and doesn't stop the later ones {hm(h.starts)}")
import yaml
wf = yaml.safe_load(open(os.path.join(ROOT, ".github/workflows/pregame.yml"))); site = yaml.safe_load(open(os.path.join(ROOT, ".github/workflows/site.yml")))
steps = {s.get("name"): s for s in site["jobs"]["refresh"]["steps"]}
pre = steps["Pregame refresh (depth charts, injuries, this week's roles)"]
ok(wf["permissions"] == {"contents": "read", "actions": "write"} and "pregame" in site[True]["workflow_dispatch"]["inputs"]
   and [l.split()[1] for l in pre["run"].splitlines() if l.startswith("python")] == ["build_depth_charts.py", "build_roles.py", "current_week.py"] and "||" not in pre["run"],
   "D. The watcher can only start the site's workflow; the pregame refresh runs depth charts, roles, this week's work and fails loudly")
for n in ("Refresh player stats only (after game days / editor refresh)", "Refresh projections and stats (weekly / manual runs only)"):
    r_ = steps[n]["run"]
    ok(r_.index("build_roles.py") < r_.index("current_week.py") and "::warning title=This week's roles" in r_ and "data/current_week.json" in steps["Commit refreshed site"]["run"], f"D. {n.split(' (')[0]}: this week's work follows the roles and is committed")

if "--no-page" in sys.argv:
    print(f"\n{len(failures)} failure(s)"); sys.exit(1 if failures else 0)

# ---------------------------------------------------------------- E. the page
from playwright.sync_api import sync_playwright
import fixture_board as FB
WK = 4
def stats_fixture():
    d = json.load(open(os.path.join(ROOT, "data/stats/2026.json")))
    for rows in d["schedule"].values():
        for r in rows:
            if r[0] >= WK: r[4] = r[5] = None
    for p_ in d["players"].values(): p_["g"] = [g for g in p_["g"] if g[0] < WK]
    d["short"], d["through_week"], d["injuries"] = {}, WK - 1, {"week": WK, "cols": ["name", "pos", "sid", "status", "practice", "injury", "wed", "thu", "fri"], "teams": {}}
    return d
ST = stats_fixture()
FULL = lambda c, t: {**dict.fromkeys(["pass_att", "pass_cmp", "pass_sack", "pass_yd", "pass_td", "pass_int"], 0.0), **line(c, t)}
lines = {LEAD: FULL(18, 3), NEXT: FULL(4.8, 0.5), THIRD: FULL(3, 1.4)}
fac = lambda: [3, 5, 1, 1, 1, 1, 5, 16, 0.7, 0.5, 0, 1.03, 1.02, WK]
PROJ = {"updated": "2026-09-29T14:40Z", "ppg": {s: 5.0 for s in lines}, "f": {s: fac() for s in lines}, "line": lines, "line4": {}}
ROLES = {"updated": "2026-10-02T15:00Z", "players": {LEAD: role(0, 3, "Out"), NEXT: role(0.98, 1, "Questionable"), THIRD: role(1, 2)}}
CUR = cw.build(2026, ST, PROJ, ROLES, {"updated": "2026-10-02T15:00Z"}, None, U("2026-10-02T15:00"), None, None)
ok(NEXT in CUR["teams"]["TB"]["players"], "E. The synthetic file moves work in Tampa Bay's room")
bad = copy.deepcopy(CUR); bad["teams"]["TB"]["players"][NEXT]["add"]["rush_yd"] = "x"
FILES = {"none": None, "used": CUR, "other projections": {**CUR, "proj": "2026-09-22T14:40Z"}, "old": {**CUR, "updated": "2026-09-27T15:00Z"}, "broken entry": bad, "not an object": [1]}

class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
srv = socketserver.ThreadingTCPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=ROOT)); srv.daemon_threads = True
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = f"http://127.0.0.1:{srv.server_address[1]}"
with sync_playwright() as p:
    br = p.chromium.launch(**({"executable_path": os.environ["CHROMIUM"]} if os.environ.get("CHROMIUM") else {}))
    got, errs = {}, []
    for name, body in FILES.items():
        pg = br.new_page(viewport={"width": 1440, "height": 1000}); pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.add_init_script("window.__SPM_TEST_HOOKS = true;"); pg.clock.install(time="2026-10-02T16:00:00Z")
        FB.route(pg, BASE)
        js = lambda o: (lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps(o)))
        for f, o in (("stats/2026.json", ST), ("projections.json", PROJ), ("roles.json", ROLES)): pg.route(f"**/data/{f}*", js(o))
        pg.route("**/data/current_week.json*", js(body) if body is not None else (lambda r: r.fulfill(status=404, body="")))
        pg.route(re.compile(r"https://(sleepercdn\.com|a\.espncdn\.com|api\.sleeper\.(app|com)|use\.typekit\.net)/.*"), lambda r: r.abort())
        pg.goto(BASE + "/#rankings"); pg.wait_for_function("() => window.SPM && SPM.weekOutlookOf")
        got[name] = pg.evaluate("""async ([a, b, w]) => { const o = {}; for (const s of [a, b]) o[s] = [await SPM.weekOutlookOf(s, w), await SPM.weekOutlookOf(s, w + 1)];
          const pc = await SPM.projectionCheck(); o.bad = pc.filter(x => !x.pass).map(x => x.check); o.board = [...document.querySelectorAll('#rank-body tr.player')].map(t => t.textContent.replace(/\\s+/g, ' ')).join('|'); return o; }""", [NEXT, LEAD, WK])
        pg.close()
    br.close()
n, u = got["none"], got["used"]
add = CUR["teams"]["TB"]["players"][NEXT]["add"]
want = (0.1 * add["rush_yd"] + 6 * add["rush_td"] + add["rec"] + 0.1 * add["rec_yd"] + 6 * add["rec_td"] - 2 * add["fum_lost"]) * 1.03 * 1.02
d = u[NEXT][0]["cond"] - n[NEXT][0]["cond"]
ok(abs(d - want) < 0.1 * want and d > 1.5, f"E. His projection gains the extra work in the page's scoring × this game's market and matchup ({n[NEXT][0]['cond']:.1f} → {u[NEXT][0]['cond']:.1f}, expected +{want:.1f})")
ok(abs(u[NEXT][0]["est"] - 0.98 * u[NEXT][0]["cond"]) < 0.02, "E. … and is still weighed by his own chance to play (98%)")
note = next((s for s in u[NEXT][0]["inputs"] if s.startswith("Bigger role this week")), "")
ok("carries" in note and " Out" in note and "confidence" in note and "as of Oct 2" in note, f"E. The projection inputs say why, how sure and how recent ({note})")
ok(u[LEAD][0]["est"] == 0 and u[LEAD][0]["kind"] == "out", "E. The player who is out stays Out")
ok(all(u[s][0][k] == n[s][0][k] for s in (NEXT, LEAD) for k in ("ros", "rosRank")) and u[NEXT][1]["cond"] == n[NEXT][1]["cond"], "E. ROS PPG, its rank and next week's projection don't move")
ok(u["board"] == n["board"] and len(n["board"]) > 5000, "E. The Rankings board (ranks, tiers, values) is identical")
for k in ("other projections", "old", "broken entry", "not an object"):
    ok(got[k][NEXT][0]["cond"] == n[NEXT][0]["cond"], f"E. File from {k}: his projection is left as it was" if k == "other projections" else f"E. {k[0].upper() + k[1:]} file: his projection is left as it was")
ok(u["bad"] == n["bad"], f"E. The page's own projection check reads the same with the file {u['bad'][:2]}")
ok(not errs, "E. No page errors" + (": " + "; ".join(errs[:3]) if errs else ""))
print(f"\n{len(failures)} failure(s)")
sys.exit(1 if failures else 0)
