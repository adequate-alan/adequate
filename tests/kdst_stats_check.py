#!/usr/bin/env python3
"""Kickers and team defenses get their stats, never AM rankings (Alan, Dec 17, 2026).

AM's stats file holds QB/RB/WR/TE game logs only, so a rostered D/ST or K had no GP / FPTS / PPG / Szn rk and its
Recent form read OUT and "Missed Wk N" for every game its team played: a missing stat line taken for an absence.
K/DEF results now come from Sleeper's weekly stats scored with the league's own settings, with this league's own
Sleeper matchup points winning for any week the player was on one of its rosters.

Everything here is synthetic: one made-up Sleeper league (SF PPR TEP with K and DEF slots), made-up K/DEF stat lines
and projections, a frozen clock (Wed Dec 16, 2026: Week 15 upcoming, Weeks 1-14 final) and a frozen copy of the
stats file. Kickers and the skill players are real board / Sleeper identities so they render; no real league data.

Checks:
  - D/ST and K rows show GP, FPTS, PPG and a Szn rk (DEF / K finish), in the league's scoring;
  - league matchup points win over the computed line (JAX Week 14: 11.0 in the league, 9.0 from the line);
  - a completed 0 and a negative week stay 0.0 and -3.0 (league points and computed lines alike);
  - a genuine bye reads BYE (NYJ Week 13), a missing line reads "—" with "no stats", never OUT / DNP / Missed;
  - Sleeper's stats endpoint failing reads "—" as well, never OUT;
  - a kicker's injury-report status still shows (Questionable), with no made-up "Missed";
  - Sleeper's K/DEF projections for Week 15 still show (6.1 and 8.0);
  - QB/RB/WR/TE unchanged: a skill player who really missed Week 14 still reads OUT + "Missed Wk 14", one who played
    doesn't, and their season cells still come from AM's stats file;
  - K and D/ST stay off the AM Board: no row, no AM rank, the board snapshot identical before and after;
  - Rosters and My Team at 1440, 390, 375, 360 and 320 px, light and dark: no sideways page scroll.

Run from the repo root:  CHROMIUM=/path/to/chromium python3 tests/kdst_stats_check.py   (SHOTS=dir saves screenshots)
"""
import copy, json, os, pathlib, re, sys
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
exec((ROOT / "tests" / "league_hub_check.py").read_text().split("failures = []")[0])   # rows, sids, serve()
ROOT = pathlib.Path(ROOT)
SHOTS = os.environ.get("SHOTS")

failures = []
def check(name, cond, detail=""):
    print(("PASS " if cond else "FAIL ") + name + ("" if cond or detail == "" else f"  [{detail}]"))
    if not cond: failures.append(name)

NOW = "2026-12-16T17:00:00Z"   # Wednesday noon ET of Week 15
CUR = 15
real = json.load(open(ROOT / "data/stats/2026.json"))
slp = json.load(open(ROOT / "data/sleeper_players.json"))

def fixture():
    d = copy.deepcopy(real)
    for rows_ in d["schedule"].values():
        for r in rows_:
            if r[0] >= CUR: r[4] = r[5] = None
    wi = d["cols"].index("w")
    for pl in d["players"].values(): pl["g"] = [g for g in pl["g"] if g[wi] < CUR]
    d["short"] = {k: [x for x in v if x[0] < CUR] for k, v in d.get("short", {}).items()}
    d["through_week"] = CUR - 1
    d["updated"] = "2026-12-16T12:00Z"
    return d
STATS = fixture()
sched = {t: {r[0]: r for r in rows_} for t, rows_ in STATS["schedule"].items()}
played_all = lambda t, ws: all(w in sched.get(t, {}) and sched[t][w][4] is not None for w in ws)

# two kickers on teams that played Weeks 12-14 (real Sleeper identities; their lines are made up)
kickers = sorted((sid, v) for sid, v in slp.items() if v[1] == "K" and v[2] and v[2] in sched and played_all(v[2], (12, 13, 14)))
assert len(kickers) >= 2, "need two kickers on teams that played Weeks 12-14"
K_A, K_B = kickers[0][0], next(sid for sid, v in kickers[1:] if v[2] != kickers[0][1][2])
K_B_TEAM = slp[K_B][2]
assert 13 not in sched["NYJ"] and played_all("JAX", (12, 13, 14)) and 7 not in sched["JAX"], "the fixture expects NYJ's bye in Week 13 and JAX's in Week 7"

# skill players from the board: one who played Weeks 12-14, one who played 13 and missed 14 while his team played
wi, ti = STATS["cols"].index("w"), STATS["cols"].index("tm")
weeks_of = lambda sid: {g[wi] for g in STATS["players"].get(sid, {"g": []})["g"]}
board = [r for r in rows if r["sleeper_id"] and r["pos"] in ("QB", "RB", "WR", "TE") and r["team"]]
PLAYED = next(r for r in board if {12, 13, 14} <= weeks_of(r["sleeper_id"]) and played_all(r["team"], (12, 13, 14)))
MISSED = next(r for r in board if {12, 13} <= weeks_of(r["sleeper_id"]) and 14 not in weeks_of(r["sleeper_id"]) and played_all(r["team"], (12, 13, 14)))
starters_skill = [r["sleeper_id"] for r in board if r["sleeper_id"] not in (PLAYED["sleeper_id"], MISSED["sleeper_id"])][:8]

SCORING = {"rec": 1, "pass_td": 4, "pass_yd": 0.04, "pass_int": -2, "rush_yd": 0.1, "rush_td": 6, "rec_yd": 0.1, "rec_td": 6, "fum_lost": -2, "bonus_rec_te": 0.5,
           "xpm": 1, "xpmiss": -1, "fgm_0_19": 3, "fgm_20_29": 3, "fgm_30_39": 3, "fgm_40_49": 4, "fgm_50p": 5, "fgmiss": -1,
           "sack": 1, "int": 2, "fum_rec": 2, "def_td": 6, "safe": 2, "ff": 0, "blk_kick": 2,
           "pts_allow_0": 10, "pts_allow_1_6": 7, "pts_allow_7_13": 4, "pts_allow_14_20": 1, "pts_allow_21_27": 0, "pts_allow_28_34": -1, "pts_allow_35p": -4}
POSITIONS = ["QB", "RB", "RB", "WR", "WR", "TE", "FLEX", "SUPER_FLEX", "K", "DEF"] + ["BN"] * 6

def dline(pa, **kw):
    b = next(k for hi, k in [(0, "pts_allow_0"), (6, "pts_allow_1_6"), (13, "pts_allow_7_13"), (20, "pts_allow_14_20"), (27, "pts_allow_21_27"), (34, "pts_allow_28_34"), (999, "pts_allow_35p")] if pa <= hi)
    return {"gp": 1, "pts_allow": pa, b: 1, **kw}
# Sleeper's weekly lines (made up). JAX: 3 a week, Wk 12 a zero, Wk 13 -3, Wk 14 9 from the line (11 in the league)
LINES = {w: {} for w in range(1, CUR)}
for w in range(1, CUR):
    if w in sched["JAX"]: LINES[w]["JAX"] = dline(24, gp=1) if w == 12 else dline(38, sack=1) if w == 13 else dline(9, sack=3, int=1) if w == 14 else dline(17, sack=2)
    if w in sched["NYJ"] and w < 14: LINES[w]["NYJ"] = dline(24) if w == 11 else dline(40, sack=1) if w == 12 else dline(20, int=1)   # no Wk 14 line: missing data
    if w in sched["BUF"]: LINES[w]["BUF"] = dline(17, sack=2)
    if w in sched[slp[K_A][2]]: LINES[w][K_A] = {"gms_active": 1} if w == 14 else {"gp": 1, "gms_active": 1, "xpa": 2, "xpm": 2, "fga": 1, "fgm": 1, "fgm_30_39": 1}
    if w in sched[K_B_TEAM] and w < 14: LINES[w][K_B] = {"gp": 1, "gms_active": 1, "xpa": 1, "xpm": 1, "fga": 1, "fgm": 1, "fgm_40_49": 1}   # no Wk 14 line
# Dec 17 pre-merge check: Sleeper lists every rostered player in a week's players_points, so a D/ST on its bye and an
# inactive kicker come back as placeholder zeros. Neither is a game played: BYE / inactive wins over a placeholder 0.
K_B_OUT = max(w for w in range(1, 12) if w in sched[K_B_TEAM])            # a documented inactive week for the bench kicker
LINES[K_B_OUT][K_B] = {"gms_active": 0}
PLACEHOLDER = {7: {"JAX": 0}, 13: {"NYJ": 0}, K_B_OUT: {K_B: 0}}            # JAX's Wk 7 bye, NYJ's Wk 13 bye, K_B inactive
dpts = lambda st: sum(SCORING.get(k, 0) * v for k, v in st.items())
# this league's Sleeper points: JAX and K_A every week (JAX Wk 14 = 11.0, not the line's 9.0); NYJ and K_B never
LEAGUE_PTS = {w: {} for w in range(1, CUR)}
for w in range(1, CUR):
    if "JAX" in LINES[w]: LEAGUE_PTS[w]["JAX"] = 11.0 if w == 14 else round(dpts(LINES[w]["JAX"]), 2)
    if K_A in LINES[w]: LEAGUE_PTS[w][K_A] = round(dpts(LINES[w][K_A]), 2)
    if "BUF" in LINES[w]: LEAGUE_PTS[w]["BUF"] = round(dpts(LINES[w]["BUF"]), 2)
JAX_SEASON = sum(v["JAX"] for v in LEAGUE_PTS.values() if "JAX" in v)
NYJ_SEASON = sum(dpts(v["NYJ"]) for v in LINES.values() if "NYJ" in v)
PROJ = {"JAX": {"sack": 2.5, "int": 1, "fum_rec": 0.3, "pts_allow": 18}, "NYJ": {"sack": 2, "int": 0.5, "fum_rec": 0.5, "pts_allow": 12},
        "BUF": {"sack": 2, "pts_allow": 20}, K_A: {"xpm": 2, "fgm_30_39": 1}, K_B: {"xpm": 2, "fgm_40_49": 1}}   # JAX 6.1, NYJ 8.0

# the injury report for Week 15: K_B Questionable (real availability information)
INJ = STATS["injuries"]; INJ["week"] = CUR
qrow = {c: None for c in INJ["cols"]}; qrow.update({"name": slp[K_B][0], "pos": "K", "sid": K_B, "status": "Questionable", "practice": "LP", "injury": "Right hamstring"})
INJ.setdefault("teams", {}).setdefault(K_B_TEAM, []).append([qrow[c] for c in INJ["cols"]])

# the league: team 1 is ours (D/ST and K in the lineup, two D/STs and a K on the bench), three other teams
mine_starters = starters_skill + [K_A, "BUF"]
mine_bench = ["JAX", "NYJ", K_B, PLAYED["sleeper_id"], MISSED["sleeper_id"]]
others = [r["sleeper_id"] for r in board if r["sleeper_id"] not in set(mine_starters + mine_bench)]
ROSTERS = [{"roster_id": 1, "owner_id": "L1u1", "players": mine_starters + mine_bench, "starters": mine_starters, "reserve": [], "taxi": [], "settings": {"wins": 8, "losses": 6, "ties": 0, "fpts": 1500}}]
for i in range(3):
    pl = others[i * 10:(i + 1) * 10]
    ROSTERS.append({"roster_id": i + 2, "owner_id": f"L1u{i + 2}", "players": pl, "starters": pl[:8] + ["0", "0"], "reserve": [], "taxi": [], "settings": {"wins": 7, "losses": 7, "ties": 0, "fpts": 1400}})
LEAGUE = {"league_id": "KD1", "name": "Kick League", "season": "2026", "status": "in_season", "total_rosters": 4, "roster_positions": POSITIONS,
          "scoring_settings": SCORING, "settings": {"num_teams": 4, "type": 0, "playoff_week_start": 15, "playoff_teams": 2}}
USERS = [{"user_id": f"L1u{i + 1}", "display_name": f"manager{i + 1}", "metadata": {"team_name": f"Kick Team {i + 1}"}} for i in range(4)]

def matchups(w):
    out = []
    for r in ROSTERS:
        pp = {}
        if w < CUR:
            for j, sid in enumerate(r["players"]):
                if sid in PLACEHOLDER.get(w, {}): pp[sid] = PLACEHOLDER[w][sid]; continue
                if sid in ("NYJ", K_B): continue                                   # no league points for them: the line path
                if sid in LEAGUE_PTS[w] or sid in ("JAX", "BUF", K_A): v = LEAGUE_PTS[w].get(sid)
                else: v = round(4 + (j * 1.7 + w) % 15, 2)
                if v is not None: pp[sid] = v
        st = [s for s in r["starters"]]
        out.append({"roster_id": r["roster_id"], "matchup_id": (r["roster_id"] + 1) // 2, "starters": st, "players": r["players"], "players_points": pp,
                    "starters_points": [pp.get(s, 0) for s in st], "points": round(sum(pp.get(s, 0) for s in st if s != "0"), 2)})
    return out

STATS_DOWN = {"on": False}
def sleeper(route):
    url = route.request.url
    if "api.sleeper.com" in url: return route.fulfill(status=404, body="")
    path = url.split("api.sleeper.app", 1)[1].split("?")[0]
    path = path[3:] if path.startswith("/v1") else path
    body = []
    m = re.match(r"/stats/nfl/regular/2026/(\d+)$", path)
    p = re.match(r"/projections/nfl/regular/2026/(\d+)$", path)
    lg = re.match(r"/league/KD1(/.*)?$", path)
    if m:
        if STATS_DOWN["on"]: return route.fulfill(status=503, body="")
        body = LINES.get(int(m.group(1)), {})
    elif p: body = PROJ if int(p.group(1)) == CUR else {}
    elif path.startswith("/players/nfl/trending/add"): body = []
    elif path == "/state/nfl": body = {"season": "2026", "league_season": "2026", "week": CUR, "display_week": CUR, "season_type": "regular"}
    elif path.startswith("/user/") and "/leagues/" in path: body = [LEAGUE]
    elif path.startswith("/user/"): body = {"user_id": "L1u1", "username": "tester", "display_name": "tester"}
    elif lg:
        rest = lg.group(1) or ""
        body = LEAGUE if rest == "" else USERS if rest == "/users" else ROSTERS if rest == "/rosters" else matchups(int(rest.rsplit("/", 1)[1])) if rest.startswith("/matchups/") else []
    route.fulfill(status=200, content_type="application/json", body=json.dumps(body))

ROW = """sid => { const tr = document.querySelector(`#league-body tr.ro-row[data-ro-open="${sid}"]`); if (!tr) return null;
  const td = [...tr.children]; return { wk: td[2].innerText.replace(/\\s+/g, ' ').trim(), srk: td[3].innerText.trim(), am: td[4].innerText.trim(), gp: td[5].innerText.trim(), fpts: td[6].innerText.trim(), ppg: td[7].innerText.trim() }; }"""
DETAIL = """sid => { const tr = document.querySelector(`#league-body tr.ro-row[data-ro-open="${sid}"]`); const d = tr && tr.nextElementSibling;
  if (!d || !d.classList.contains('ro-detail')) return null; return { text: d.innerText.replace(/\\s+/g, ' '), cells: [...d.querySelectorAll('.rf-col')].map(c => c.innerText.replace(/\\s+/g, ' ').trim()),
    tags: [...d.querySelectorAll('.rf-tag')].map(t => t.textContent), avail: [...d.querySelectorAll('.rf-avail')].map(t => t.textContent) }; }"""
close = lambda txt, want: bool(re.search(r"-?\d+\.\d", txt or "")) and abs(float(re.search(r"-?\d+\.\d", txt).group(0)) - want) <= 0.051

def connect(pg, port):
    pg.goto(f"http://127.0.0.1:{port}/#rankings"); pg.wait_for_selector("#rank-body tr.player", state="attached"); pg.wait_for_timeout(1500)
    snap = pg.evaluate("() => JSON.stringify(SPM.rankingSnapshot ? SPM.rankingSnapshot() : null)")
    pg.evaluate("() => { const b = document.createElement('button'); b.dataset.act = 'account'; document.getElementById('league-menu').append(b); b.click(); b.remove(); }")
    pg.wait_for_timeout(400); pg.fill("#sd-username", "tester"); pg.press("#sd-username", "Enter")
    pg.wait_for_selector("#sd-leagues [data-league='KD1']"); pg.click("#sd-leagues [data-league='KD1']")
    pg.wait_for_function("() => !document.querySelector('dialog[open]')"); pg.wait_for_timeout(1500)
    return snap

def rosters(pg, week=None):
    pg.click("#tab-league"); pg.wait_for_timeout(400); pg.click("[data-lsub='rosters']")
    pg.wait_for_selector("#league-body tr.ro-row", timeout=20000); pg.wait_for_timeout(800)
    if week is not None:
        pg.select_option("#ro-week", str(week)); pg.wait_for_timeout(900)

def opened(pg, sid):
    pg.click(f'#league-body tr.ro-row[data-ro-open="{sid}"]'); pg.wait_for_timeout(300)
    return pg.evaluate(DETAIL, sid)

def new_page(br, width, theme):
    ctx = br.new_context(viewport={"width": width, "height": 900}, **({"has_touch": True, "is_mobile": True} if width < 600 else {}))
    pg = ctx.new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.clock.install(time=NOW)
    pg.route("**/data/stats/2026.json", lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps(STATS)))
    pg.route(re.compile(r"https://api\.sleeper\.(app|com)/.*"), sleeper)
    pg.route(re.compile(r"https://(sleepercdn\.com|a\.espncdn\.com|fonts\.(googleapis|gstatic)\.com|use\.typekit\.net|p\.typekit\.net)/.*"), lambda r: r.abort())
    pg.add_init_script(f"if (!sessionStorage.getItem('t')) {{ sessionStorage.setItem('t', '1'); localStorage.clear(); localStorage.setItem('spm_theme', '{theme}'); }}")
    return ctx, pg, errs

PORT = serve()
with sync_playwright() as pw:
    br = pw.chromium.launch(**({"executable_path": os.environ["CHROMIUM"]} if os.environ.get("CHROMIUM") else {}))

    # ---- the full set of reads, desktop dark ----
    ctx, pg, errs = new_page(br, 1440, "dark")
    snap0 = connect(pg, PORT)
    rosters(pg)
    J, N, KA, KB = (pg.evaluate(ROW, s) for s in ("JAX", "NYJ", K_A, K_B))
    check("Week 15: JAX D/ST keeps Sleeper's projection in the league's scoring (6.1)", J and "proj" in J["wk"].lower() and close(J["wk"], 6.1), str(J))
    check("Week 15: NYJ D/ST keeps Sleeper's projection (8.0)", N and "proj" in N["wk"].lower() and close(N["wk"], 8.0), str(N))
    check(f"JAX D/ST season: 13 games (Wk 7 bye), {JAX_SEASON:.1f} pts from the league's own Sleeper points, PPG", J and J["gp"] == "13" and close(J["fpts"], JAX_SEASON) and close(J["ppg"], JAX_SEASON / 13), str(J))
    check(f"NYJ D/ST season: 12 games (Wk 13 bye, Wk 14 no line), {NYJ_SEASON:.1f} pts from Sleeper's lines", N and N["gp"] == "12" and close(N["fpts"], NYJ_SEASON) and close(N["ppg"], NYJ_SEASON / 12), str(N))
    check("D/ST and K get a DEF / K season finish, never an AM rank", all(x and re.match(r"^(DEF|K)\d+$", x["srk"]) and x["am"] == "—" for x in (J, N, KA, KB)), str([J, N, KA, KB]))
    ka_g, kb_g = sum(K_A in v for v in LINES.values()), sum(K_B in v for v in LINES.values()) - 1   # K_B's inactive week isn't a game
    check(f"K season lines: {ka_g} and {kb_g} games, points in this scoring (a 0-point week counts as played)", KA and KB and KA["gp"] == str(ka_g) and KB["gp"] == str(kb_g)
          and close(KA["fpts"], 5 * (ka_g - 1)) and close(KB["fpts"], 5 * kb_g), str((KA, KB)))
    dj = opened(pg, "JAX")
    check("JAX recent form: Wk 12 0.0, Wk 13 -3.0, Wk 14 11.0 (zero and negative kept, league points win)", dj and dj["cells"] == ["0.0 Wk 12", "-3.0 Wk 13", "11.0 Wk 14"], str(dj and dj["cells"]))
    check("JAX: no OUT and no Missed", dj and "OUT" not in dj["tags"] and not any("Missed" in a for a in dj["avail"]), str(dj))
    check("JAX: box score from Sleeper's lines (sacks, takeaways, points allowed)", dj and re.search(r"\d+ sacks? · \d+ takeaways? \(\d+ INT, \d+ FR\).*pts allowed/g", dj["text"]) is not None, dj and dj["text"][:200])
    dn = opened(pg, "NYJ")
    check("NYJ recent form: Wk 12 -3.0, Wk 13 BYE, Wk 14 — (a missing line, not an absence)", dn and dn["cells"] == ["-3.0 Wk 12", "BYE Wk 13", "— Wk 14"], str(dn and dn["cells"]))
    check("NYJ: no OUT and no Missed Wk", dn and "OUT" not in dn["tags"] and not any("Missed" in a for a in dn["avail"]) and "missed" not in dn["text"].lower(), str(dn))
    dk = opened(pg, K_B)
    check("Bench K: Wk 14 has no line → —, never OUT / Missed", dk and dk["cells"][-1] == "— Wk 14" and "OUT" not in dk["tags"] and "missed" not in dk["text"].lower(), str(dk))
    check("Bench K: his injury-report status still shows (Questionable)", dk and "Questionable" in dk["avail"], str(dk and dk["avail"]))
    check("Bench K: FG / XP box line", dk and re.search(r"FG (\d+)/\1 · XP (\d+)/\2", dk["text"]) is not None, dk and dk["text"][:200])
    # QB/RB/WR/TE unchanged
    dm, dp = opened(pg, MISSED["sleeper_id"]), opened(pg, PLAYED["sleeper_id"])
    check(f"{MISSED['player']} (really missed Wk 14) still reads OUT + Missed Wk 14", dm and "OUT" in dm["tags"] and any("Missed Wk 14" in a for a in dm["avail"]), str(dm))
    check(f"{PLAYED['player']} (played Wk 12-14) has no OUT", dp and "OUT" not in dp["tags"] and len([c for c in dp["cells"] if re.match(r"-?\d", c)]) == 3, str(dp))
    sk = pg.evaluate("""sid => { const tr = document.querySelector(`#league-body tr.ro-row[data-ro-open="${sid}"]`); return tr ? [...tr.children].slice(3).map(t => t.innerText.trim()) : null; }""", PLAYED["sleeper_id"])
    check("skill player keeps his AM rank and AM-stats season cells", sk and re.match(r"^(QB|RB|WR|TE)\d+$", sk[0]) and sk[1] != "—" and sk[2] != "—", str(sk))

    # past weeks: league points win, zero / negative kept, bye, missing data
    rosters(pg, 14)
    J, N, KA, KB = (pg.evaluate(ROW, s) for s in ("JAX", "NYJ", K_A, K_B))
    check("Wk 14: JAX 11.0 Final (this league's Sleeper points)", J and close(J["wk"], 11.0) and "final" in J["wk"].lower(), str(J))
    check("Wk 14: NYJ — Final · no stats (never OUT / DNP)", N and N["wk"].startswith("—") and "no stats" in N["wk"].lower() and "OUT" not in N["wk"] and "DNP" not in N["wk"], str(N))
    check("Wk 14: starting K with a completed 0 reads 0.0 Final", KA and KA["wk"].startswith("0.0") and "final" in KA["wk"].lower(), str(KA))
    check("Wk 14: bench K with no line reads — · no stats", KB and KB["wk"].startswith("—") and "no stats" in KB["wk"].lower(), str(KB))
    rosters(pg, 13)
    J, N = pg.evaluate(ROW, "JAX"), pg.evaluate(ROW, "NYJ")
    check("Wk 13: NYJ BYE (a real bye)", N and N["wk"] == "BYE", str(N))
    check("Wk 13: JAX -3.0 Final (negative kept)", J and J["wk"].startswith("-3.0"), str(J))
    rosters(pg, 12)
    J, N = pg.evaluate(ROW, "JAX"), pg.evaluate(ROW, "NYJ")
    check("Wk 12: JAX 0.0 Final (a zero from the league kept)", J and J["wk"].startswith("0.0") and "final" in J["wk"].lower(), str(J))
    check("Wk 12: NYJ -3.0 Final (a negative computed from the line in this scoring)", N and N["wk"].startswith("-3.0"), str(N))

    rosters(pg, 7)
    J = pg.evaluate(ROW, "JAX")
    check("Wk 7: JAX BYE even though the league lists a placeholder 0.0", J and J["wk"] == "BYE", str(J))
    rosters(pg, K_B_OUT)
    KB = pg.evaluate(ROW, K_B)
    check(f"Wk {K_B_OUT}: inactive K with a league placeholder 0.0 reads DNP, not 0.0 Final", KB and KB["wk"].startswith("DNP"), str(KB))
    # My Team
    pg.click("#tab-myteam"); pg.wait_for_selector("#myteam-body tr.mt-row"); pg.wait_for_timeout(800)
    forms = pg.evaluate("""() => [...document.querySelectorAll('#myteam-body tr.mt-row')].map(tr => ({ name: (tr.querySelector('.pl-text') || {}).innerText || '', form: tr.querySelector('.mt-l3') ? tr.querySelector('.mt-l3').innerText.replace(/\\s+/g, ' ').trim() : '',
      tags: [...tr.querySelectorAll('.mt-l3 .rf-tag')].map(t => t.textContent), wk: (tr.querySelector('.mt-wk') || {}).innerText || '' }))""")
    fo = lambda needle: next((f for f in forms if needle in f["name"]), None)
    mj, mn, mk = fo("JAX D/ST"), fo("NYJ D/ST"), fo(slp[K_B][0])
    check("My Team: JAX D/ST recent form 0.0 · -3.0 · 11.0, no OUT", mj and mj["form"].startswith("0.0 Wk 12 -3.0 Wk 13 11.0 Wk 14") and "OUT" not in mj["tags"], str(mj))
    check("My Team: NYJ D/ST recent form has BYE and —, no OUT / Missed", mn and "BYE" in mn["tags"] and "—" in mn["tags"] and "OUT" not in mn["tags"] and "missed" not in mn["form"].lower(), str(mn))
    check("My Team: bench K keeps Questionable, no Missed", mk and "questionable" in mk["form"].lower() and "missed" not in mk["form"].lower() and "OUT" not in mk["tags"], str(mk))
    check("My Team: D/ST this week is Sleeper's projection", mj and "proj" in mj["wk"].lower() and close(mj["wk"], 6.1), str(mj and mj["wk"]))
    mm = fo(MISSED["player"])
    check(f"My Team: {MISSED['player']} still OUT + Missed Wk 14", mm and "OUT" in mm["tags"] and "missed wk 14" in mm["form"].lower(), str(mm))

    # K / D/ST stay off the AM Board
    pg.click("#tab-rankings"); pg.wait_for_timeout(600)
    pos = pg.evaluate("() => [...document.querySelectorAll('#rank-body tr.player .pos-col .pos')].map(e => e.textContent.replace(/\\d+/g, ''))")
    check("the AM Board has no K or D/ST row", pos and not any(p in ("K", "DEF", "DST") for p in pos), str(set(pos)))
    snap1 = pg.evaluate("() => JSON.stringify(SPM.rankingSnapshot ? SPM.rankingSnapshot() : null)")
    check("AM Board ranks, tiers and values unchanged by the league's K/DEF stats", snap0 == snap1)
    check("no page errors (desktop)", not errs, str(errs[:3]))
    ctx.close()

    # ---- Sleeper's stats endpoint down: "—", never OUT ----
    STATS_DOWN["on"] = True
    ctx, pg, errs = new_page(br, 1440, "light")
    connect(pg, PORT); rosters(pg, 14)
    J, N = pg.evaluate(ROW, "JAX"), pg.evaluate(ROW, "NYJ")
    check("stats down, Wk 14: JAX still 11.0 from the league's own points", J and close(J["wk"], 11.0), str(J))
    check("stats down, Wk 14: NYJ — · no stats, never OUT / DNP", N and N["wk"].startswith("—") and "OUT" not in N["wk"] and "DNP" not in N["wk"], str(N))
    dn = opened(pg, "NYJ")
    check("stats down: NYJ recent form has no OUT and no Missed", dn is not None and "OUT" not in dn["tags"] and "missed" not in dn["text"].lower(), str(dn))
    check("no page errors (stats down)", not errs, str(errs[:3]))
    ctx.close(); STATS_DOWN["on"] = False

    # ---- a kicker's injury-shortened game is marked and skipped by his trend, like every other position's ----
    for flagged in (False, True):
        STATS.setdefault("short", {}).pop(K_A, None)
        if flagged: STATS["short"][K_A] = [[14, None, None, "Groin", 12.0]]
        ctx, pg, errs = new_page(br, 1440, "dark")
        connect(pg, PORT); rosters(pg); opened(pg, K_A)
        f = pg.evaluate("""sid => { const d = document.querySelector(`#league-body tr.ro-row[data-ro-open="${sid}"]`).nextElementSibling, t = d.querySelector('.rf-trend');
          return { trend: t ? t.textContent.replace(/^[^A-Za-z]+/, '') : '', tip: t ? t.title || t.dataset.tip || '' : '', stars: d.querySelectorAll('.rf .inj-star').length }; }""", K_A)
        if flagged: check("K hurt in Wk 14 (5, 5, then 0*): the game is marked and never makes him Falling / Cooling", f["trend"] == "Steady" and f["stars"] == 1, str(f))
        else: check("Control, K with a completed 0 (5, 5, 0): Falling / Cooling, no injury mark", f["trend"] in ("Falling", "Cooling") and f["stars"] == 0, str(f))
        check("no page errors (kicker injury)", not errs, str(errs[:3]))
        ctx.close()
    STATS["short"].pop(K_A, None)

    # ---- layouts: no sideways page scroll, both themes ----
    for width in (1440, 390, 375, 360, 320):
        for theme in ("light", "dark"):
            ctx, pg, errs = new_page(br, width, theme)
            connect(pg, PORT); rosters(pg)
            opened(pg, "JAX"); opened(pg, K_B)
            over = pg.evaluate("() => document.documentElement.scrollWidth - innerWidth")
            check(f"[{width} {theme}] Rosters with D/ST and K open: no sideways page scroll", over <= 0, str(over))
            if SHOTS:
                os.makedirs(SHOTS, exist_ok=True)
                pg.locator("#league-body tr.ro-row[data-ro-open='JAX']").scroll_into_view_if_needed()
                pg.screenshot(path=f"{SHOTS}/rosters-wk15-{width}-{theme}.png")
            rosters(pg, 14)
            if SHOTS:
                pg.locator("#league-body tr.ro-row[data-ro-open='NYJ']").scroll_into_view_if_needed()
                pg.screenshot(path=f"{SHOTS}/rosters-wk14-{width}-{theme}.png")
            pg.click("#tab-myteam"); pg.wait_for_selector("#myteam-body tr.mt-row"); pg.wait_for_timeout(700)
            over = pg.evaluate("() => document.documentElement.scrollWidth - innerWidth")
            check(f"[{width} {theme}] My Team with D/ST and K: no sideways page scroll", over <= 0, str(over))
            if SHOTS:
                pg.evaluate("() => { const r = [...document.querySelectorAll('#myteam-body tr.mt-row')].find(tr => tr.innerText.includes('JAX D/ST')); if (r) r.scrollIntoView({ block: 'center' }); }")
                pg.screenshot(path=f"{SHOTS}/myteam-{width}-{theme}.png")
            check(f"[{width} {theme}] no page errors", not errs, str(errs[:3]))
            ctx.close()
    br.close()

print(f"\n{'FAILED' if failures else 'OK'}: {len(failures)} failure(s)")
sys.exit(1 if failures else 0)
