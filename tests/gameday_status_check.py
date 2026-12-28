"""Sleeper drops a Questionable just before kickoff (Alan, Dec 28: Jalen Coker, Week 16, stayed at 50% after he was cleared).

Real jobs on a synthetic team, no network: each refresh runs build_depth_charts.py (its download replaced), build_roles.py
and current_week.py on files in a temporary folder, exactly as the pregame run does. TB plays ATL in Week 4 on Oct 4 at
17:00 UTC; the refreshes are at 15:40 and 16:30.

  A. The rule: a clearance lifts the report's chance to 90%, keeps a higher one (98%), leaves later weeks, teammates and
     the projections alone, and is conserved with the moved work; Out, IR and Doubtful always win; never a quarterback.
  B. Capture: only a Questionable tag seen on this team and then explicitly gone counts. Negative controls: absent,
     ambiguous, stale, conflicting, wrong-game and malformed evidence change nothing.
  C. Kickoff: nothing learned after it counts, and what was known at kickoff stays.
  D. The page (frozen test board, both boards, light and dark, 1440 and 390): the projection, the words that explain it,
     and ranks, values, ROS, Next 4 and next week unmoved.

    python3 tests/gameday_status_check.py [--no-page]     (CHROMIUM=/path for a non-Playwright Chromium)
"""
import contextlib, copy, functools, hashlib, http.server, json, os, re, socketserver, sys, tempfile, threading
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "pipeline")); sys.path.insert(0, os.path.join(ROOT, "tests"))
import build_depth_charts as dc, build_roles, current_week as cw, roles

failures = []
def ok(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond: failures.append(msg)
U = lambda s: datetime.fromisoformat(s).replace(tzinfo=timezone.utc)
ms = lambda s: int(U(s).timestamp() * 1000)

# ---------------------------------------------------------------- a synthetic team and its refreshes
COLS = ["w", "tm", "rush_att", "rec_tgt", "snap"]
SCH = ["w", "opp", "home", "date", "pf", "pa", "time"]
INJ = ["name", "pos", "sid", "status", "practice", "injury", "wed", "thu", "fri"]
TEAM = {"w1": ("WR", 10, 9), "w2": ("WR", 7, 6), "w3": ("WR", 4, 3), "r1": ("RB", 3, 3), "q1": ("QB", 0, 0), "q2": ("QB", 0, 0)}   # targets a game, projected
SLOT = {"WR": "LWR", "RB": "RB", "QB": "QB"}
def line(t): return dict(rush_att=0.0, rush_yd=0.0, rush_td=0.0, rec_tgt=t, rec=0.65 * t, rec_yd=8.0 * t, rec_td=0.05 * t, fum_lost=0.0)
def stats(report, week=4, final=True):
    g = lambda w, opp, day, pf: [w, opp, 1, day, pf, pf and 17, "13:00"]
    return {"season": 2026, "updated": "S", "cols": COLS, "schedule_cols": SCH, "through_week": 3,
            "players": {s: {"n": s, "p": p, "g": [[w, "TB", 0, t, 0.8 if s != "q2" else 0.0] for w in (1, 2, 3)]} for s, (p, t, _) in TEAM.items()},
            "schedule": {"TB": [g(1, "Y", "2026-09-13", 20), g(2, "Y", "2026-09-20", 20), g(3, "Y", "2026-09-27", 20), g(4, "ATL", "2026-10-04", None), g(5, "NO", "2026-10-11", None)]},
            "injuries": {"week": week, "source_updated": "2026-10-04T07:01Z", "cols": INJ,
                         "teams": {"TB": [[s, TEAM[s][0], s, st if final else None, pr, "Knee", None, pr, pr] for s, (st, pr) in report.items()]}}}
def sleeper(changes):
    """Sleeper's response: everyone active and undesignated except `changes` {sid: {field: value}} (DROP removes a field)."""
    out = {f"x{i}": dict(team=f"X{i:02d}", status="Active", injury_status=None, depth_chart_position="QB", depth_chart_order=1, position="QB", full_name=f"x{i}") for i in range(29)}
    for i, (s, (p, _, _)) in enumerate(TEAM.items()):
        out[s] = dict(team="TB", status="Active", injury_status=None, depth_chart_position=SLOT[p], depth_chart_order=i + 1, position=p, full_name=s, news_updated=None)
    for s, c in changes.items():
        for k, v in c.items():
            if v is DROP: out[s].pop(k, None)
            else: out[s][k] = v
    return out
DROP = object()
Q = lambda st="Questionable", **k: dict(injury_status=st, **k)
def refresh(steps, report, week=4, final=True, edit=None, news=None):
    """Runs the pregame jobs once per (time, Sleeper changes); edit(file) changes the stored depth charts before the last one;
    news {step: (report, file time)} is what the injury report says from that refresh on."""
    saved, clock = (dc.OUT, dc.BOARD, dc.fetch, dc.datetime, cw.DATA, build_roles.DATA), {}
    class At(datetime):
        @classmethod
        def now(cls, tz=None): return clock["now"]
    runs = []
    with tempfile.TemporaryDirectory() as d:
        j = lambda f: os.path.join(d, f)
        os.makedirs(j("stats"))
        lines = {s: line(v[2]) for s, v in TEAM.items()}
        json.dump(stats(report, week, final), open(j("stats/2026.json"), "w"))
        json.dump({"updated": "P", "ppg": {s: 9.0 for s in TEAM}, "line": lines, "line4": {}, "f": {s: [0] * 13 + [4] for s in TEAM}}, open(j("projections.json"), "w"))
        open(j("second.csv"), "w").write("dt,pos_abb,pos_rank,gsis_id\n")
        digest = lambda: {f: hashlib.sha256(open(j(f), "rb").read()).hexdigest() for f in ("stats/2026.json", "projections.json")}
        start = digest()
        try:
            dc.OUT, dc.BOARD, dc.datetime, cw.DATA, build_roles.DATA = j("depth_charts.json"), None, At, d, d
            for k, (t, changes) in enumerate(steps):
                clock["now"] = U(t); dc.fetch = lambda url: sleeper(changes)
                if news and k in news:
                    s_ = stats(news[k][0], week, final); s_["injuries"]["source_updated"] = news[k][1]; json.dump(s_, open(j("stats/2026.json"), "w"))
                if edit and k == len(steps) - 1:
                    old = json.load(open(dc.OUT)); old = edit(old) or old; json.dump(old, open(dc.OUT, "w"))
                with contextlib.redirect_stdout(None):
                    dc.main()
                    R = build_roles.build(2026, clock["now"]); json.dump(R, open(j("roles.json"), "w"))
                    cw.main(2026, j("second.csv"), clock["now"])
                runs.append(dict(depth=json.load(open(dc.OUT)), roles=R["players"], work=json.load(open(j("current_week.json")))["teams"]))
            files = sorted(os.path.relpath(os.path.join(r, f), d) for r, _, fs in os.walk(d) for f in fs)
        finally: dc.OUT, dc.BOARD, dc.fetch, dc.datetime, cw.DATA, build_roles.DATA = saved
        runs[-1].update(same=digest() == start, files=files)
    return runs[-1]
EARLY, LATE = "2026-10-04T15:40", "2026-10-04T16:30"
BEFORE = {"w1": Q()}                                  # the 11:40 refresh still has the tag
CLEAR = {"w1": Q(None, news_updated=ms("2026-10-04T16:10"))}
DNP, FP, LP = {"w1": ("Questionable", "DNP")}, {"w1": ("Questionable", "FP")}, {"w1": ("Questionable", "LP")}
two = lambda now=CLEAR, report=DNP, before=BEFORE, t0=EARLY, t1=LATE, **k: refresh([(t0, before), (t1, now)], report, **k)
avail = lambda run, s="w1": run["roles"][s][0]
moved = lambda run: sum(p["add"]["rec_tgt"] for p in run["work"].get("TB", {}).get("players", {}).values())
bare = lambda run: {s: r[:9] for s, r in run["roles"].items()}

# ---------------------------------------------------------------- A. the rule
still, clr = two(BEFORE), two()
ok(avail(still) == 0.5 and moved(still) > 0, f"A. Still Questionable at the last refresh: the report's 50% stays and part of his work moves ({moved(still):.2f} targets)")
ok(avail(clr) == roles.CLEARED == 0.9 and moved(clr) == 0, "A. Sleeper dropped the tag 50 minutes before kickoff: 90%, and his work is no longer handed to teammates")
ok(clr["roles"]["w1"][5] == "Questionable" and clr["roles"]["w1"][8] == 1, "A. … the report's designation is kept beside it, never rewritten as healthy")
ok(clr["roles"]["w1"][9] == {"base": 0.5, "practice": "DNP", "seen": "2026-10-04T15:40Z", "at": "2026-10-04T16:30Z", "report": "2026-10-04T07:01Z"},
   "A. … with the report's own chance, practice and time, and the two refreshes around it")
ok(avail(two(report=LP)) == 0.9 and avail(two(report={"w1": ("Questionable", None)})) == 0.9, "A. Limited practice (68%) and no practice entry (75%) rise to 90% too")
full = two(report=FP)
ok(avail(full) == 0.98 and full["roles"]["w1"][9]["base"] == 0.98, "A. Full practice was already 98%: a clearance never lowers it to 90%")
ok({s: r[1] for s, r in clr["roles"].items()} == {s: r[1] for s, r in still["roles"].items()} and clr["roles"]["w1"][1] == 0.85, "A. Later weeks are the same with or without it")
ok({s: r for s, r in clr["roles"].items() if s != "w1"} == {s: r for s, r in still["roles"].items() if s != "w1"}, "A. Nobody else's chance changes")
ok(clr["same"] and not [f for f in clr["files"] if "wk" in f and "/current/" not in f] and not [f for f in clr["files"] if "shadow" in f], "A. Projections (ROS, Next 4) and stats are byte for byte the same; no stored or shadow forecast is written")
for st, want in (("Out", 0), ("Doubtful", 0.04)):
    ok(avail(two({"w1": Q(st)})) == want, f"A. {st} at the last refresh wins: {want:.0%}")
ok(two({"w1": Q("Out")})["roles"]["w1"][:2] == [0, 0.85] and moved(two({"w1": Q("Out")})) > moved(still), "A. … ruled out late: 0 this week, 85% later, and more of his work moves")
ok(avail(two(report={"w1": ("Out", "DNP")})) == 0 and avail(two(report={"w1": ("Doubtful", "DNP")})) == 0.04, "A. Out or Doubtful on the team's own report is never lifted by Sleeper going quiet")
ok(bare(two({"w1": Q("IR")})) == bare(refresh([(LATE, {"w1": Q("IR")})], DNP)) and avail(two({"w1": Q(None, status="Injured Reserve")}, {})) == 0 == two({"w1": Q("IR")}, {})["roles"]["w1"][1], "A. IR is never lifted, this week or later")
qb = {"q1": ("Questionable", "LP")}
q_on, q_off = two({"q1": Q(None, news_updated=ms("2026-10-04T16:10"))}, qb, {"q1": Q()}), two({"q1": Q()}, qb, {"q1": Q()})
ok("q1" in q_on["depth"]["cleared"] and q_on["roles"]["q1"] == q_off["roles"]["q1"] and q_on["roles"]["q2"] == q_off["roles"]["q2"] and q_off["roles"]["q2"][2] == 0.32, "A. A cleared quarterback is dressed, not named the starter: both start chances stay (68% / 32%)")
q_out = two({"q1": Q("Out")}, qb, {"q1": Q()})
ok(q_out["roles"]["q1"][2] == 0 and q_out["roles"]["q2"][2] == 1, "A. A starter ruled out late still hands the job to the next quarterback")

# ---------------------------------------------------------------- B. capture, and evidence that must change nothing
ok(clr["depth"]["cleared"] == {"w1": {"team": "TB", "seen": "2026-10-04T15:40Z", "at": "2026-10-04T16:30Z", "base": 0.5}} and still["depth"]["cleared"] == {}, "B. The depth chart file records who lost the tag, between which refreshes and what the report said then")
again = refresh([(EARLY, BEFORE), ("2026-10-04T16:20", CLEAR), ("2026-10-04T16:45", CLEAR)], DNP)
ok(avail(again) == 0.9 and again["depth"]["cleared"]["w1"]["at"] == "2026-10-04T16:20Z", "B. A later refresh keeps the first record of it")
ok(len({json.dumps(two({"w1": Q(None, news_updated=n)})["roles"]) for n in (None, "noon", ms("2026-10-02T12:00"), ms("2026-10-04T12:00"), ms("2026-10-04T16:10"))} | {json.dumps(clr["roles"])}) == 1,
   "B. Sleeper's news time is never read: none, unreadable, old or recent, the result is the same")
ok(avail(two(t0="2026-10-04T15:00")) == 0.9 and avail(two(t0="2026-10-04T14:59")) == 0.5, "B. The tag has to be seen inside the last two hours: exactly two hours before kickoff counts, a minute earlier doesn't")
SAT = "2026-10-03T21:00"
soon = lambda k: k["w1"]["base"] is not None and k["w1"]["seen"] == "2026-10-03T21:00Z"
eve = two(t0=SAT)   # news 50 minutes before kickoff, about anything
ok(soon(eve["depth"]["cleared"]) and avail(eve) == 0.5 and len(eve["roles"]["w1"]) == 9 and moved(eve) == moved(still), "B. Tag last seen the evening before, recent news about him: when it went is unknown, so the report's 50% stays")
# newer word on him from the injury report: its file's time says nothing about him, a changed row does
def reissue(row, stamp_, steps=((EARLY, BEFORE), (LATE, CLEAR)), at=1, report=DNP): return refresh(list(steps), report, news={at: (row, stamp_)})
same = reissue(DNP, "2026-10-04T16:25Z")
ok(avail(same) == 0.9 and same["roles"]["w1"][9]["report"] == "2026-10-04T16:25Z", "B. The report's file is rebuilt after the tag was seen with the same word on him: the clearance stands")
others = reissue({**DNP, "w2": ("Questionable", "LP")}, "2026-10-04T16:25Z")
ok(avail(others) == 0.9 and avail(others, "w2") == 0.68, "B. … and with news about a teammate only")
worse = reissue(DNP, "2026-10-04T16:25Z", report=LP)
ok(avail(worse) == 0.5 and len(worse["roles"]["w1"]) == 9, "B. The report changes its word on him (limited to did not practice) by the time the tag is gone: the newer report decides")
three = ((EARLY, BEFORE), ("2026-10-04T16:10", CLEAR), ("2026-10-04T16:30", CLEAR), ("2026-10-04T16:45", CLEAR))
late_q = reissue(DNP, "2026-10-04T16:25Z", three, 2, LP)
ok(avail(refresh(list(three), LP)) == 0.9 and avail(late_q) == 0.5, "B. … or after he had been cleared, and it still decides at the refresh after that")
new_q = reissue(DNP, "2026-10-04T16:25Z", report={"w2": ("Questionable", "LP")})
ok(avail(new_q) == 0.5 and new_q["depth"]["cleared"]["w1"]["base"] is None, "B. A Questionable the report didn't have when the tag was last seen isn't one that was cleared")
# the report's word at the refresh that saw the tag comes from that refresh's roles.json, or it isn't known
def word(src="2026-10-04T15:40Z", **k):
    row = {**dict(zip(("n", "l", "s", "sl", "depth", "status", "team", "week", "fresh"), (0.5, 0.85, None, None, 1, "Questionable", "TB", 4, 1))), **k}
    old = {"updated": "2026-10-04T15:40Z", "teams": {"TB": {"LWR": [["w1", "w1", "WR", "Questionable"]]}}}
    return dc.cleared(sleeper(CLEAR), old, U(LATE), {"source": f"Sleeper depth charts ({src}) + injury report (week 4)", "players": {"w1": list(row.values())}})["w1"]["base"]
ok(word() == 0.5 and [word(src="2026-10-04T13:00Z"), word(status="Out"), word(team="ATL"), word(fresh=0)] == [None] * 4, "B. The report's word then is read only from that refresh's roles, on this team, from a final report that had him Questionable")
again_q = refresh([(EARLY, BEFORE), ("2026-10-04T16:00", CLEAR), ("2026-10-04T16:20", BEFORE), (LATE, CLEAR)], DNP)
ok(avail(again_q) == 0.9 and again_q["depth"]["cleared"]["w1"]["seen"] == "2026-10-04T16:20Z", "B. Tagged again and cleared again: the later pair of refreshes is the one that counts")
def drop(**k): return lambda old: old["cleared"].__setitem__("w1", {**{"team": "TB", "seen": "2026-10-04T15:40Z", "at": "2026-10-04T16:20Z", "base": 0.5}, **k})
kept = lambda **k: refresh([(EARLY, BEFORE), ("2026-10-04T16:20", CLEAR), (LATE, CLEAR)], DNP, edit=drop(**k))
ok(avail(kept()) == 0.9, "B. (control: the stored record the next cases spoil does count when it is sound)")
NOTHING = {
    "absent: never seen Questionable, only a generic Active and no designation": lambda: two(before={}),
    "absent: no earlier file": lambda: refresh([(LATE, CLEAR)], DNP),
    "missing: the injury field isn't in the response": lambda: two({"w1": dict(injury_status=DROP, news_updated=ms("2026-10-04T16:10"))}),
    "ambiguous: last seen the evening before, no news": lambda: two({"w1": Q(None)}, t0=SAT),
    "ambiguous: last seen the evening before, unrelated news inside the last two hours": lambda: two(t0=SAT),
    "ambiguous: last seen that morning, a refresh with it gone inside the last two hours": lambda: two(t0="2026-10-04T13:30"),
    "ambiguous: seen and gone that morning, still gone near kickoff": lambda: refresh([("2026-10-04T13:00", BEFORE), ("2026-10-04T14:00", CLEAR), (EARLY, CLEAR), (LATE, CLEAR)], DNP),
    "ambiguous: no roles from the refresh that saw the tag": lambda: kept(base=None),
    "ambiguous: a designation Sleeper calls NA": lambda: two({"w1": Q("NA")}),
    "stale: the tag was last seen three days before": lambda: two(t0="2026-10-01T16:00"),
    "conflicting: the tag came back": lambda: refresh([(EARLY, BEFORE), ("2026-10-04T16:10", CLEAR), (LATE, BEFORE)], DNP),
    "conflicting: Out in between": lambda: refresh([(EARLY, BEFORE), ("2026-10-04T16:10", {"w1": Q("Out")}), (LATE, CLEAR)], DNP),
    "conflicting: inactive on Sleeper's roster status": lambda: two({"w1": Q(None, status="Inactive", news_updated=ms("2026-10-04T16:10"))}),
    "wrong team: the stored record is another team's": lambda: kept(team="ATL"),
    "wrong game: the tag went last week": lambda: kept(seen="2026-09-27T15:40Z", at="2026-09-27T16:30Z"),
    "malformed: no time": lambda: kept(at=None),
    "malformed: a time with no zone": lambda: kept(seen="2026-10-04T15:40"),
    "malformed: a time from the future": lambda: kept(at="2026-10-04T16:50Z"),
    "malformed: gone before it was seen": lambda: kept(seen="2026-10-04T16:25Z"),
    "malformed: an unreadable chance at that refresh": lambda: kept(base="half"),
    "malformed: the record isn't a record": lambda: refresh([(EARLY, BEFORE), ("2026-10-04T16:20", CLEAR), (LATE, CLEAR)], DNP, edit=lambda old: old["cleared"].__setitem__("w1", ["cleared"])),
    "malformed: the whole list isn't one": lambda: refresh([(EARLY, BEFORE), ("2026-10-04T16:20", CLEAR), (LATE, CLEAR)], DNP, edit=lambda old: old.__setitem__("cleared", "yes")),
    "malformed: the last file has broken rows": lambda: two(edit=lambda old: old["teams"]["TB"].__setitem__("LWR", [["w1"]])),
}
for why, f in NOTHING.items():
    r = f()
    ok(avail(r) == 0.5 and len(r["roles"]["w1"]) == 9 and moved(r) == moved(still), f"B. Changes nothing · {why}")
ok(two({"w1": Q("NA")})["depth"]["cleared"] == {}, "B. Changes nothing · ambiguous: NA isn't recorded as a clearance either")
listed = lambda st: roles.team_roles(stats(DNP), {"teams": {"TB": {"LWR": [["w1", "w1", "WR", st]]}}, "cleared": clr["depth"]["cleared"]}, None, U(LATE))["w1"]
ok(listed("")["n"] == 0.9 and all(listed(st)["n"] <= 0.5 and not listed(st)["clear"] for st in ("Questionable", "Doubtful", "Out", "IR", "NA")), "B. Changes nothing · conflicting: a record beside any designation Sleeper lists now")
moves = {"w1": Q(None, team="ATL", news_updated=ms("2026-10-04T16:10"))}
ok(two(moves)["depth"]["cleared"] == {}, "B. Changes nothing · wrong team: he changed teams between the refreshes")
ok(bare(two(week=3)) == bare(refresh([(LATE, {})], DNP, week=3)) and len(two(week=3)["roles"]["w1"]) == 9, "B. Changes nothing · wrong game: the only report is last week's")
ok(len(two(final=False)["roles"]["w1"]) == 9, "B. Changes nothing · no final report yet (a practice-only one)")
ok(len(two(report={"w2": ("Questionable", "DNP")})["roles"]["w1"]) == 9, "B. Changes nothing · he isn't on the report")

# ---------------------------------------------------------------- C. kickoff
post = refresh([(EARLY, BEFORE), ("2026-10-04T17:20", {"w1": Q(None, news_updated=ms("2026-10-04T16:50"))})], DNP)
ok(avail(post) == 0.5 and len(post["roles"]["w1"]) == 9 and moved(post) == moved(still), "C. First seen after kickoff, whatever time Sleeper gives it: the pregame forecast stays as it was")
hold = refresh([(EARLY, BEFORE), (LATE, CLEAR), ("2026-10-04T18:00", {"w1": Q("Out")})], DNP)
ok(hold["roles"]["w1"] == clr["roles"]["w1"], "C. Hurt in the game after being cleared: what was known at kickoff stays")
at_ = lambda t: roles.clearance(dict(team="TB", seen="2026-10-04T15:40Z", at=t, base=0.5), "TB", U("2026-10-04T17:00"), U("2026-10-04T20:00"), 0.5)
ok(at_("2026-10-04T16:59Z") and not at_("2026-10-04T17:00Z"), "C. The minute before kickoff counts, kickoff itself doesn't")
rec = lambda **k: roles.clearance({**dict(team="TB", seen="2026-10-04T15:40Z", at="2026-10-04T16:20Z", base=0.5), **k}, "TB", U("2026-10-04T17:00"), U(LATE), 0.5)
ok(rec() and not any(rec(**k) for k in (dict(team="ATL"), dict(seen="2026-09-27T15:40Z", at="2026-09-27T16:30Z"), dict(at="2026-10-04T16:50Z"), dict(seen="2026-10-04T16:25Z"), dict(seen="2026-10-04T14:59Z"), dict(base=0.68), dict(base=None))), "C. The rule itself refuses another team's, another game's, a future and a backwards record, whatever the capture let through")
real, soft = roles.clearance, NOTHING["ambiguous: last seen the evening before, unrelated news inside the last two hours"]
roles.clearance = lambda ev, *a: ev
try: ok(avail(soft()) == 0.9, "C. Negative control: with the rule's safeguards removed the ambiguous record does lift him, so these checks can fail")
finally: roles.clearance = real

if "--no-page" in sys.argv:
    print(f"\n{len(failures)} failure(s)"); sys.exit(1 if failures else 0)

# ---------------------------------------------------------------- D. the page
from playwright.sync_api import sync_playwright
import fixture_board as FB
WK, SID, NAME = 4, "11584", "Bucky Irving"
ST = json.load(open(os.path.join(ROOT, "data/stats/2026.json")))
for rows in ST["schedule"].values():
    for r in rows:
        if r[0] >= WK: r[4] = r[5] = None
for p_ in ST["players"].values(): p_["g"] = [g for g in p_["g"] if g[0] < WK]
ST["short"], ST["through_week"] = {}, WK - 1
def page_files(practice, cleared):
    """The page's stats and roles files, the roles from roles.py on the same report and depth chart."""
    st = copy.deepcopy(ST)
    st["injuries"] = {"week": WK, "source_updated": "2026-10-04T07:01Z", "cols": INJ, "teams": {"TB": [[NAME, "RB", SID, "Questionable", practice, "Knee", None, practice, practice]]}}
    chart = {"teams": {"TB": {"RB": [[SID, NAME, "RB", "" if cleared else "Questionable"]]}}}
    if cleared: chart["cleared"] = {SID: {"team": "TB", "seen": "2026-10-04T15:40Z", "at": "2026-10-04T16:30Z", "base": roles.availability("Questionable", practice)}}
    r = roles.team_roles(st, chart, None, U("2026-10-04T16:31"))[SID]
    row = [r["n"], r["l"], None, None, 1, r["status"], "TB", r["week"], int(r["fresh"])] + ([{**r["clear"], "report": "2026-10-04T07:01Z"}] if r["clear"] else [])
    return st, {"updated": "2026-10-04T16:31Z", "players": {SID: row}}
kick = next(r for r in ST["schedule"]["TB"] if r[0] == WK)
ok(kick[3] == "2026-10-04" and kick[6] == "13:00", "D. (Tampa Bay's real Week 4 kickoff is the one these times are about)")
CASES = {"tag": page_files("DNP", False), "cleared": page_files("DNP", True), "full practice": page_files("FP", True)}
odd = copy.deepcopy(CASES["cleared"]); odd[1]["players"][SID][9] = {"base": "x"}; CASES["broken note"] = odd
LINE = {**dict.fromkeys(["pass_att", "pass_cmp", "pass_sack", "pass_yd", "pass_td", "pass_int"], 0.0), "rush_att": 16.0, "rush_yd": 70.0, "rush_td": 0.5, "rec_tgt": 3.0, "rec": 2.2, "rec_yd": 17.0, "rec_td": 0.1, "fum_lost": 0.05}
PROJ = {"updated": "2026-09-29T14:40Z", "ppg": {SID: 15.0}, "f": {SID: [3, 5, 1, 1, 1, 1, 5, 16, 0.7, 0.5, 0, 1.0, 1.0, WK]}, "line": {SID: LINE}, "line4": {}}

class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
srv = socketserver.ThreadingTCPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=ROOT)); srv.daemon_threads = True
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = f"http://127.0.0.1:{srv.server_address[1]}"
VIEWS = [(c, "sf", "dark", 1440) for c in CASES] + [("tag", "ppr", "dark", 1440), ("cleared", "ppr", "dark", 1440), ("cleared", "sf", "light", 1440), ("cleared", "sf", "dark", 390), ("cleared", "sf", "light", 390)]
got, errs = {}, []
with sync_playwright() as p:
    br = p.chromium.launch(**({"executable_path": os.environ["CHROMIUM"]} if os.environ.get("CHROMIUM") else {}))
    for v in VIEWS:
        case, board, theme, w = v; st, ro = CASES[case]
        pg = br.new_page(viewport={"width": w, "height": 1000}); pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.add_init_script(f"window.__SPM_TEST_HOOKS = true; localStorage.setItem('spm_theme', '{theme}');" + ("localStorage.setItem('spm_rk_board', 'ppr');" if board == "ppr" else ""))
        pg.clock.install(time="2026-10-04T16:35:00Z"); FB.route(pg, BASE)
        js = lambda o: (lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps(o)))
        for f, o in (("stats/2026.json", st), ("projections.json", PROJ), ("roles.json", ro)): pg.route(f"**/data/{f}*", js(o))
        pg.route("**/data/current_week.json*", lambda r: r.fulfill(status=404, body=""))
        pg.route(re.compile(r"https://(sleepercdn\.com|a\.espncdn\.com|api\.sleeper\.(app|com)|use\.typekit\.net)/.*"), lambda r: r.abort())
        pg.goto(BASE + "/#rankings"); pg.wait_for_function("() => window.SPM && SPM.weekOutlookOf")
        o = pg.evaluate("""async ([s, w]) => { const a = await SPM.weekOutlookOf(s, w), b = await SPM.weekOutlookOf(s, w + 1);
          return { a, b, theme: document.documentElement.dataset.theme || '', board: [...document.querySelectorAll('#rank-body tr.player')].map(t => t.querySelector('.pl-name')?.textContent + '|' + t.querySelector('.pos-col')?.textContent + '|' + t.querySelector('.val')?.textContent).join('\\n') }; }""", [SID, WK])
        pg.locator("#rank-body tr.player", has_text=NAME).locator(".pl-name").first.click()
        o["n4"] = pg.locator("#player-modal .pd-item.n4 b").first.inner_text()
        tile = pg.locator("#player-modal .tw-stat", has_text=re.compile("Wk 4 proj", re.I)).filter(visible=True).first; tile.scroll_into_view_if_needed()
        o["tile"] = tile.inner_text().replace("\n", " · ")
        o["fits"] = tile.evaluate("t => [...t.querySelectorAll('*'), t].every(x => (x.scrollWidth <= x.clientWidth + 1 && x.scrollHeight <= x.clientHeight + 2) || getComputedStyle(x).display === 'inline') && document.documentElement.scrollWidth <= innerWidth")
        if os.environ.get("SHOTS"): pg.wait_for_timeout(400); pg.screenshot(path=os.path.join(os.environ["SHOTS"], "-".join(map(str, v)).replace(" ", "_") + ".png"))
        got[v] = o; pg.close()
    br.close()
G = lambda c, b="sf", t="dark", w=1440: got[(c, b, t, w)]
t, c, f = G("tag"), G("cleared"), G("full practice")
ok(abs(t["a"]["est"] - 0.5 * t["a"]["cond"]) < 0.02 and abs(c["a"]["est"] - 0.9 * c["a"]["cond"]) < 0.02 and abs(f["a"]["est"] - 0.98 * f["a"]["cond"]) < 0.02,
   f"D. This week's projection follows the chance: {t['a']['est']:.1f} with the tag, {c['a']['est']:.1f} cleared, {f['a']['est']:.1f} after a full practice")
ok(t["a"]["cond"] == c["a"]["cond"] == f["a"]["cond"], f"D. What he scores if he plays ({c['a']['cond']:.1f}) is the same: availability never touches his workload")
why = c["a"]["inputs"][0]
ok(all(x in why for x in ("Questionable on the Week 4 injury report", "did not practice", "report file updated Oct 4, 3:01 AM EDT", "Sleeper dropped the tag between Oct 4, 11:40 AM EDT and Oct 4, 12:30 PM EDT, before kickoff", "90% chance to play, up from 50% on the report alone", "availability only, his workload could still be limited")), f"D. The inputs name the report, the clearance, the two refreshes around it and what it doesn't say ({why})")
ok("98% chance to play ·" in f["a"]["inputs"][0] and "up from" not in f["a"]["inputs"][0], "D. After a full practice it says 98% with no rise claimed")
ok("Sleeper" not in t["a"]["inputs"][0] and "50% chance to play" in t["a"]["inputs"][0], "D. With the tag still on, the words are the ones from before")
b = G("broken note")
ok(b["a"]["est"] == c["a"]["est"] and b["a"]["inputs"][0].startswith("Questionable: 90% chance to play"), "D. A broken note costs only the explanation")
ok("Tag dropped · 90% to play" in c["tile"] and "Tag dropped" not in t["tile"], f"D. His page says so under the projection ({c['tile']})")
for v in VIEWS[-3:]: ok(got[v]["fits"] and "Tag dropped · 90% to play" in got[v]["tile"], f"D. … and fits at {v[3]}px, {v[2]}")
ok(len(t["board"]) > 5000 and len({G(k)["board"] for k in CASES}) == 1 and G("tag", "ppr")["board"] == G("cleared", "ppr")["board"] != t["board"], "D. Ranks, position ranks and values are identical on both boards")
ok(t["a"]["ros"] > 0 and len({(G(k)["a"]["ros"], json.dumps(G(k)["a"]["rosRank"]), G(k)["n4"], G(k)["b"]["est"], G(k)["b"]["cond"], json.dumps(G(k)["b"]["inputs"])) for k in CASES}) == 1, f"D. ROS PPG ({t['a']['ros']:.1f}), its rank, Next 4 ({t['n4']}) and next week, words included, don't move")
ok(not errs, "D. No page errors" + (": " + "; ".join(errs[:3]) if errs else ""))
print(f"\n{len(failures)} failure(s)")
sys.exit(1 if failures else 0)
