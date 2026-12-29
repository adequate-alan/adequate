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
     mismatched or broken file changes nothing. On a bye he's projected 0.
  F. The whole chain on a synthetic league's files (roles.py -> build_roles.py -> current_week.py): in every room and stat,
     no more work moves than was vacated or than the team is short of (conserved, with a negative control); nothing
     crosses teams or positions; inactive players take none; a team on its bye waits for its next game; one week's
     availability never reaches later weeks, the projections or the ROS model.

    python3 tests/current_week_check.py [--no-page]     (CHROMIUM=/path for a non-Playwright Chromium)
"""
import contextlib, copy, functools, hashlib, http.server, json, os, random, re, socketserver, sys, tempfile, threading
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

# ---------------------------------------------------------------- F. the whole chain on a synthetic league
# Week 4: TB hosts ATL, NO is on its bye (next game Week 5). Every room's volume is the same each week, so its usual
# volume needs no weighting here. {sid: (team, position, carries and targets a game, projected carries and targets)}
CHART = {"RB": "RB", "WR": "LWR", "TE": "TE"}
LEAGUE = {"tb1": ("TB", "RB", (18, 4), (15, 3)), "tb2": ("TB", "RB", (6, 2), (5, 1.5)), "tb3": ("TB", "RB", (4, 1), (3, 1)), "tb4": ("TB", "RB", (2, 1), (2, 1)),
          "tw1": ("TB", "WR", (0, 10), (0, 9)), "tw2": ("TB", "WR", (0, 7), (0, 6)), "tw3": ("TB", "WR", (0, 4), (0, 3)), "tt1": ("TB", "TE", (0, 6), (0, 6)),
          "at1": ("ATL", "RB", (17, 3), (15, 3)), "at2": ("ATL", "RB", (8, 2), (7, 2)), "aw1": ("ATL", "WR", (0, 9), (0, 8)), "aw2": ("ATL", "WR", (0, 6), (0, 6)),
          "no1": ("NO", "RB", (18, 4), (16, 3)), "no2": ("NO", "RB", (6, 2), (5, 1.5))}
NEXT_WEEK = {"TB": 4, "ATL": 4, "NO": 5}
FILLER = [f"X{i:02d}" for i in range(29)]   # build_roles.py needs 30 teams on the depth charts

def chain(status=(), report=(), now="2026-10-02T20:00", only=None, off_chart=(), played=False, old=None, made=None):
    """Runs the real jobs on files in a temporary data folder. status: {sid: Sleeper designation}; report: {sid: final
    designation}, filed for Week 4. -> dict(roles, work, wrote: files created, same: the inputs are byte for byte as they were)"""
    status, report = dict(status), dict(report)
    who = {s: v for s, v in LEAGUE.items() if only is None or v[0] in only}
    weeks = (1, 2, 3, 4) if played else (1, 2, 3)
    g = lambda w, opp, day, done: [w, opp, 1, day, 20 if done else None, 17 if done else None, "13:00"]
    past = [g(1, "Y", "2026-09-13", 1), g(2, "Y", "2026-09-20", 1), g(3, "Y", "2026-09-27", 1)]
    st = {"season": 2026, "updated": "S", "cols": COLS, "schedule_cols": SCH, "through_week": max(weeks),
          "players": {s: {"n": s, "p": pos, "g": [[w, tm, *use, 0.5] for w in weeks if w < 4 or tm != "NO"]} for s, (tm, pos, use, _) in who.items()},
          "schedule": {"TB": past + [g(4, "ATL", "2026-10-04", played), g(5, "NO", "2026-10-11", 0)], "ATL": past + [g(4, "TB", "2026-10-04", played), g(5, "Y", "2026-10-11", 0)],
                       "NO": past + [g(5, "TB", "2026-10-11", 0)]},
          "injuries": {"week": 4, "cols": ["name", "pos", "sid", "status", "practice", "injury", "wed", "thu", "fri"], "teams": {}}}
    for s, d_ in report.items(): st["injuries"]["teams"].setdefault(LEAGUE[s][0], []).append([s, LEAGUE[s][1], s, d_, "DNP", "Knee", None, None, None])
    teams = {t: {"QB": []} for t in FILLER}
    for s, (tm, pos, *_) in who.items():
        if s not in off_chart: teams.setdefault(tm, {}).setdefault(CHART[pos], []).append([s, s, pos, status.get(s, "")])
    made = made or {s: NEXT_WEEK[v[0]] + (played and v[0] != "NO") for s, v in who.items()}
    files = {"stats/2026.json": st, "depth_charts.json": {"updated": now + "Z", "teams": teams},
             "projections.json": {"updated": "P", "ppg": {s: 9.0 for s in who}, "line": {s: line(*v[3]) for s, v in who.items()}, "line4": {}, "f": {s: [0] * 13 + [made[s]] for s in who}}}
    if old: files["current_week.json"] = old
    saved = cw.DATA, build_roles.DATA
    with tempfile.TemporaryDirectory() as d:
        os.makedirs(os.path.join(d, "stats"))
        for f, o in files.items(): json.dump(o, open(os.path.join(d, f), "w"))
        chart = os.path.join(d, "second.csv"); open(chart, "w").write("dt,pos_abb,pos_rank,gsis_id\n")   # no second opinion, no download
        digest = lambda: {os.path.relpath(os.path.join(r, f), d): hashlib.sha256(open(os.path.join(r, f), "rb").read()).hexdigest() for r, _, fs in os.walk(d) for f in fs}
        before_ = digest()
        try:
            cw.DATA = build_roles.DATA = d
            R = build_roles.build(2026, U(now))
            json.dump(R, open(os.path.join(d, "roles.json"), "w"))
            with contextlib.redirect_stdout(None): cw.main(2026, chart, U(now))
        finally: cw.DATA, build_roles.DATA = saved
        after = digest(); out = json.load(open(os.path.join(d, "current_week.json")))
    return dict(roles=R["players"], work=out, wrote=sorted(set(after) - set(before_)), same=all(after[f] == h for f, h in before_.items() if f != "current_week.json"))

def extras(run, tm, stat): return {s: p["add"][stat] for s, p in run["work"]["teams"].get(tm, {}).get("players", {}).items() if p["add"].get(stat)}
def leaks(run, tm):
    """Every way a team's moved work breaks conservation, worked out from the league above and roles.json alone."""
    bad, R = [], run["roles"]
    for pos in ("RB", "WR", "TE"):
        room = [s for s, v in LEAGUE.items() if v[:2] == (tm, pos)]
        for i, stat in enumerate(("rush_att", "rec_tgt")):
            got = {s: x for s, x in extras(run, tm, stat).items() if LEAGUE[s][1] == pos}
            vacated = sum((1 - R[s][0]) * LEAGUE[s][3][i] for s in room)
            short = sum(LEAGUE[s][2][i] - R[s][0] * LEAGUE[s][3][i] for s in room)
            if sum(got.values()) > min(vacated, max(short, 0)) + 0.01: bad.append(f"{pos} {stat}: {sum(got.values()):.1f} moved, {vacated:.1f} vacated, {short:.1f} short")
            bad += [f"{pos} {stat}: {s} is unlikely to play ({R[s][0]}) and gets {x:.1f}" for s, x in got.items() if R[s][0] < 0.5]
    return bad + [f"{s} isn't on {tm}" for s in run["work"]["teams"].get(tm, {}).get("players", {}) if LEAGUE[s][0] != tm]
total = lambda run, stat, pos: sum(x for s, x in extras(run, "TB", stat).items() if LEAGUE[s][1] == pos)
tb = lambda run: {k: v for k, v in run["work"]["teams"].get("TB", {}).items() if k != "conf"}
rb_part = lambda run: {s: v for s, v in tb(run).get("players", {}).items() if LEAGUE[s][1] == "RB"}

OUTS = {"tb1": "Out", "tw1": "Out", "tb4": "Doubtful", "tt1": "Out"}
hit = chain(OUTS, OUTS)
ok(total(hit, "rush_att", "RB") > 4 and total(hit, "rec_tgt", "RB") > 1 and total(hit, "rec_tgt", "WR") > 1 and not leaks(hit, "TB"),
   f"F. Lead back and lead receiver Out: carries ({total(hit, 'rush_att', 'RB'):.1f}) and targets ({total(hit, 'rec_tgt', 'RB'):.1f} RB, {total(hit, 'rec_tgt', 'WR'):.1f} WR) move, never more than was vacated or than the team is short of {leaks(hit, 'TB')}")
ok(set(tb(hit)["players"]) == {"tb2", "tb3", "tw2", "tw3"}, f"F. Only teammates expected to play take it on: not the players Out, the Doubtful back or a tight end ({', '.join(sorted(tb(hit)['players']))})")
fake = copy.deepcopy(hit); fake["work"]["teams"]["TB"]["players"]["tb2"]["add"]["rush_att"] += 15
fake["work"]["teams"]["TB"]["players"].update({"tb4": {"add": {"rec_tgt": 0.2}}, "at1": {"add": {}}})
ok(len(leaks(fake, "TB")) == 3, f"F. Negative control: work out of nothing, work for a Doubtful back and another team's player are each caught ({'; '.join(leaks(fake, 'TB'))})")
rng, broken, moved_n = random.Random(26), [], 0
for _ in range(400):   # any room, not only this one: both limits hold whatever the availability, volume and depth
    pos, stat = rng.choice(list(cw.PHI)); n_ = rng.randint(2, 6); i = 0 if stat == "rush_att" else 1
    use_ = [(rng.uniform(0, 20), rng.uniform(0, 10)) for _ in range(n_)]
    rm = [dict(sid=str(j), a=rng.choice([0, 0.04, 0.3, 0.5, 0.68, 0.98, 1]), line=line(*(v * rng.uniform(0.6, 1.3) for v in use_[j])), order=[j + 1]) for j in range(n_)]
    got, _t = cw.room_moves(pos, stat, rm, {w: {str(j): use_[j] for j in range(n_)} for w in (1, 2, 3)})
    vac = sum((1 - r["a"]) * r["line"][stat] for r in rm); short = sum(u_[i] for u_ in use_) - sum(r["a"] * r["line"][stat] for r in rm)
    moved_n += bool(got)
    if sum(got.values()) > min(vac, max(short, 0)) + 1e-9 or any(x < 0 or rm[int(s)]["a"] < 0.5 for s, x in got.items()): broken.append((pos, stat, got))
ok(not broken and moved_n > 100, f"F. 400 random rooms ({moved_n} with moved work): never more than vacated or than the room is short of, none of it to a player unlikely to play {broken[:1]}")

# nothing crosses teams or positions
ok(tb(chain({**OUTS, "at1": "Out", "aw1": "Out"}, {**OUTS, "at1": "Out", "aw1": "Out"}, off_chart=("at2",))) == tb(hit) == tb(chain(OUTS, OUTS, only=("TB",))),
   "F. Tampa Bay's moved work is the same whoever is Out in Atlanta, or with no other team in the files")
backs = {s: v for s, v in OUTS.items() if LEAGUE[s][1] == "RB"}
ok(rb_part(chain(backs, backs)) == rb_part(hit) and set(tb(chain({"tw1": "Out"}, {"tw1": "Out"}))["players"]) == {"tw2", "tw3"}, "F. A receiver's absence moves nothing to or from the backs")

# byes: Week 4's report and calendar say nothing about a team that doesn't play until Week 5
bye = chain({"no1": "Out"}, {"no1": "Out"}); r, e = bye["roles"]["no1"], bye["work"]["teams"].get("NO", {})
ok(r[7] == 5 and r[0] == 0.3 and r[8] == 0, f"F. On a bye, last week's Out only lowers his chance for the next game: Week {r[7]}, {r[0]:.0%}, no report for it yet")
ok(set(bye["work"]["teams"]) == {"NO"} and e["week"] == 5 and e["kick"] == "2026-10-11T17:00Z" and set(e["players"]) == {"no2"} and not leaks(bye, "NO"), f"F. … and the work he may leave is filed for Week 5, never the bye week {leaks(bye, 'NO')}")
ok(bye["wrote"] == ["current_week.json", "projections/2026/current/wk05.json", "roles.json"], f"F. … recorded under Week 5 only ({', '.join(bye['wrote'])})")
ok(not chain({"no1": "Out"}, {"no1": "Out"}, made={s: 4 for s in LEAGUE})["work"]["teams"], "F. A projection dated in the bye week moves nothing")

# this week only: later weeks, the projections and the ROS model
ir = chain({**OUTS, "tb1": "IR"}, {})["roles"]
ok(hit["roles"]["tb1"][:2] == [0, 0.85] and hit["roles"]["tb4"][:2] == [0.04, 0.85] and hit["roles"]["tb2"][:2] == [1, 1] and ir["tb1"][:2] == [0, 0],
   "F. Out and Doubtful this week keep their 85% for later weeks, healthy stays 100%, only IR carries over")
ok(hit["same"] and hit["wrote"] == ["current_week.json", "projections/2026/current/wk04.json", "roles.json"], f"F. Stats, depth charts and projections (ROS, Next 4) are left byte for byte; only this week's files are written ({', '.join(hit['wrote'])})")
after = chain(now="2026-10-06T14:00", played=True, old=hit["work"])
ok(not after["work"]["teams"] and after["roles"]["tb1"][:2] == [1, 1] and after["roles"]["tb1"][7] == 5, "F. The week after, with everyone back: nothing of Week 4's change is left")
import ros_model
def ros(report):
    row = lambda w, c, t: [{"w": w, "tm": "TB", "opp": "Y", "snap": 0.6, "rush_att": c, "rush_yd": 4 * c, "rec_tgt": t, "rec": t, "rec_yd": 6 * t}.get(k, 0) for k in cols]
    cols = ros_model.STATS + ["w", "tm", "opp", "snap"]
    S_ = {"season": 2026, "through_week": 3, "cols": cols, "short": {}, "players": {s: {"n": s, "p": "RB", "g": [row(w, *LEAGUE[s][2]) for w in (1, 2, 3)]} for s in ("tb1", "tb2")},
          "injuries": {"week": 4, "cols": ["sid", "status"], "teams": {"TB": [[s, v] for s, v in report.items()]}}}
    env, ros_model.team_env = ros_model.team_env, lambda *a, **k: ({}, {"TB": [(5, "Y", 22.0), (6, "Y", 22.0)]})   # on its bye in Week 4
    try: return ros_model.project_from(ros_model.prepare(S_, None, 3, rates=ros_model.league_rates([ros_model.frame(S_, ros_model.scoring())]))).set_index("sleeper_id")
    finally: ros_model.team_env = env
a_, b_ = ros({}), ros({"tb1": "Out"})
ok(b_.conf["tb1"] < a_.conf["tb1"] and all(a_[c].equals(b_[c]) for c in ("line", "proj_ppg", "n4_ppg", "n1_ppg", "proj_rank")) and list(a_.n1_week) == [5, 5],
   "F. The ROS model: a player ruled Out only lowers his confidence label; his and his teammate's lines, ROS, Next 4 and ranks are the same, and a bye team's next game is the one after it")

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
# the same team on its bye in Week 4: its next game, its projections and any moved work are Week 5's
BYE_ST, BYE_PROJ, BYE_ROLES = copy.deepcopy(ST), copy.deepcopy(PROJ), copy.deepcopy(ROLES)
BYE_ST["schedule"]["TB"] = [r for r in ST["schedule"]["TB"] if r[0] != WK]
for v in BYE_PROJ["f"].values(): v[13] = WK + 1
for v in BYE_ROLES["players"].values(): v[7] = WK + 1
BYE = cw.build(2026, BYE_ST, BYE_PROJ, BYE_ROLES, {"updated": "2026-10-02T15:00Z"}, None, U("2026-10-02T15:00"), None, None)
other_week = copy.deepcopy(CUR); other_week["teams"]["TB"]["week"] = WK + 1   # the same work, filed for the week after his projection's
FILES = {"bye, none": None, "bye, used": BYE, "none": None, "used": CUR, "other projections": {**CUR, "proj": "2026-09-22T14:40Z"}, "old": {**CUR, "updated": "2026-09-27T15:00Z"}, "broken entry": bad, "another week": other_week, "not an object": [1]}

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
        for f, o in zip(("stats/2026.json", "projections.json", "roles.json"), (BYE_ST, BYE_PROJ, BYE_ROLES) if name.startswith("bye") else (ST, PROJ, ROLES)): pg.route(f"**/data/{f}*", js(o))
        pg.route("**/data/current_week.json*", js(body) if body is not None else (lambda r: r.fulfill(status=404, body="")))
        pg.route(re.compile(r"https://(sleepercdn\.com|a\.espncdn\.com|api\.sleeper\.(app|com)|use\.typekit\.net)/.*"), lambda r: r.abort())
        pg.goto(BASE + "/#rankings"); pg.wait_for_function("() => window.SPM && SPM.weekOutlookOf")
        got[name] = pg.evaluate("""async ([w, ...ids]) => { const o = {}; for (const s of ids) o[s] = [await SPM.weekOutlookOf(s, w), await SPM.weekOutlookOf(s, w + 1)];
          const pc = await SPM.projectionCheck(); o.bad = pc.filter(x => !x.pass).map(x => x.check); o.board = [...document.querySelectorAll('#rank-body tr.player')].map(t => t.textContent.replace(/\\s+/g, ' ')).join('|'); return o; }""", [WK, NEXT, LEAD, THIRD])
        if name in ("none", "used"):   # Next 4 is only shown on his page
            pg.locator("#rank-body tr.player", has_text=ST["players"][THIRD]["n"]).locator(".pl-name").first.click()
            got[name]["n4"] = pg.locator("#player-modal .pd-item.n4 b").first.inner_text()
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
# read on THIRD: he takes on work and is on the frozen board (NEXT isn't, so he has no ROS PPG to compare)
ok(u[THIRD][0]["cond"] > n[THIRD][0]["cond"] + 0.3 and n[THIRD][0]["ros"] > 0 and all(u[s][0][k] == n[s][0][k] for s in (THIRD, LEAD) for k in ("ros", "rosRank"))
   and all(u[s][1]["cond"] == n[s][1]["cond"] for s in (NEXT, THIRD)), f"E. ROS PPG, its rank and next week's projection don't move for a player whose week does ({n[THIRD][0]['cond']:.1f} → {u[THIRD][0]['cond']:.1f} this week, ROS {n[THIRD][0]['ros']:.1f})")
ok(u["n4"] == n["n4"] and float(u["n4"]) > 0, f"E. Next 4 on his page doesn't move ({n['n4']})")
ok(u[LEAD][1]["kind"] == "upcoming" and u[LEAD][1]["est"] > 0, f"E. Out this week only: the week after is projected as usual ({u[LEAD][1]['est']:.1f})")
bn, bu = got["bye, none"][THIRD], got["bye, used"][THIRD]
ok(bu[0]["kind"] == bn[0]["kind"] == "bye" and bu[0]["est"] == 0 and bu[1]["cond"] > bn[1]["cond"] + 0.3 and bu[1]["ros"] == bn[1]["ros"] > 0,
   f"E. On a bye he's projected 0, and the extra work is in the next game only ({bn[1]['cond']:.1f} → {bu[1]['cond']:.1f}), not in ROS PPG")
ok(u["board"] == n["board"] and len(n["board"]) > 5000, "E. The Rankings board (ranks, tiers, values) is identical")
ok(all(got["another week"][s_][i]["cond"] == n[s_][i]["cond"] for s_ in (NEXT, THIRD) for i in (0, 1)),
   f"E. Work filed for another week than his projection's is used in neither week ({got['another week'][NEXT][0]['cond']:.1f}, {got['another week'][NEXT][1]['cond']:.1f})")
for k in ("other projections", "old", "broken entry", "not an object"):
    ok(got[k][NEXT][0]["cond"] == n[NEXT][0]["cond"], f"E. File from {k}: his projection is left as it was" if k == "other projections" else f"E. {k[0].upper() + k[1:]} file: his projection is left as it was")
ok(u["bad"] == n["bad"], f"E. The page's own projection check reads the same with the file {u['bad'][:2]}")
ok(not errs, "E. No page errors" + (": " + "; ".join(errs[:3]) if errs else ""))
print(f"\n{len(failures)} failure(s)")
sys.exit(1 if failures else 0)
