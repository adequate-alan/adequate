"""Playoff Scenarios (Alan, Dec 8): League → Standings → Scenarios, exact clinch / elimination scenarios and the
what-if simulator.

Synthetic leagues only (CLAUDE.md §2.16), mocked Sleeper API. Checks:
  1. The engine (`SPM.psSolve`) against an independent brute force written here: every win / loss / tie of the games
     left AND every finishing order a tie on record could take (points for: a settled team's points are fixed, a team
     with a game to finish can still score any amount). Clinched = in under every one, eliminated = in under none, for a
     playoff spot, the division, a bye and the #1 seed, on 160 seeded random leagues (with and without divisions, half
     records, settled and unsettled teams, already-final and picked results). Every listed combination of this week's
     results really clinches (or eliminates) under every result of the other games, ties included, and together they
     cover every win / loss result that does.
  2. Named cases on a 12-team, 3-division, 6-team, 2-bye league (the AFL's shape, invented teams): a division winner
     with a worse record seeded 3 above better wild cards, already clinched and eliminated teams, a bye race, a tie on
     record decided by points for (never by projections: "pf" path, not clinched), a three-way tie, the final week,
     a game already final but not yet in the records, a league without divisions, and the "Something else" tiebreaker
     setting (every record tie left open).
  3. The page: Standings strip (counts), proven-status tags with a text legend, the Scenarios view (your team first,
     record and seed, clinch / elimination lists with "or", winning out, filters, Show matchups with who to root for),
     the what-if simulator (picks update the standings, seeds and the bracket, labelled Hypothetical, Reset, nothing
     written to storage, picks kept per league), both themes at 1440 and 390 with no sideways scroll, no page errors.
Screenshots go to SHOTS=dir when set. Run from the repo root:  python3 tests/playoff_scenarios_check.py
"""
import functools, http.server, itertools, json, os, random, re, socketserver, threading
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHOTS = os.environ.get("SHOTS")
failures = []
def ok(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond: failures.append(msg)

# ---------- the independent brute force ----------
def seeds_of(order, T, R):
    spots = min(R["spots"], len(T)); divs = R.get("divs")
    if divs and len(divs) <= spots:
        win = [next(i for i in order if T[i]["div"] == d) for d in divs if any(T[i]["div"] == d for i in order)]
        win.sort(key=order.index)
        return win + [i for i in order if i not in win], set(win)
    return list(order), set()

def orderings(W, T, pf, done, custom):
    groups = {}
    for i in range(len(T)): groups.setdefault(W[i], []).append(i)
    def ok_(perm):
        if custom: return True
        for a in range(len(perm)):
            for b in range(a + 1, len(perm)):
                i, j = perm[a], perm[b]   # i above j
                if done[i] and done[j] and pf[i] < pf[j]: return False
                if done[i] and not done[j] and pf[j] > pf[i]: return False   # j is already past i and can only climb
        for a, u in enumerate(perm):
            if done[u]: continue
            above = [pf[x] for x in perm[:a] if done[x]]; below = [pf[x] for x in perm[a + 1:] if done[x]]
            if above and below and max(below) > min(above): return False
        return True
    per = [[p for p in itertools.permutations(groups[k]) if ok_(p)] for k in sorted(groups, reverse=True)]
    for combo in itertools.product(*per): yield [i for g in combo for i in g]

def apply(G, w0, order_games, digits):
    W = w0[:]
    for k, v in zip(order_games, digits):
        g = G[k]
        if v == 0: W[g["a"]] += 1
        elif v == 1: W[g["b"]] += 1
        else: W[g["a"]] += .5; W[g["b"]] += .5
    return W

def brute(c, fixed=None, ahead=None):
    """status per team and target; `fixed` = {game index: 0 | 1 | 2} narrows the outcomes (this week's cell);
    `ahead` = (x, [j…]) keeps only finishing orders where x is above each j level with it on record (x finishes ahead
    of them on points for), every other tie still any way"""
    T, G, R = c["teams"], c["games"], c["rules"]; n = len(T)
    openg = [i for i, g in enumerate(G) if not g["res"]]
    w0 = [t["w"] for t in T]
    for g in G:
        if g["res"] == "a": w0[g["a"]] += 1
        elif g["res"] == "b": w0[g["b"]] += 1
        elif g["res"] == "t": w0[g["a"]] += .5; w0[g["b"]] += .5
    done = [t["done"] or not any(i in (G[k]["a"], G[k]["b"]) for k in openg) for i, t in enumerate(T)]
    pf = [t["pf"] for t in T]; spots = min(R["spots"], n); byes = R["byes"]; custom = R.get("tb") == "custom"
    res = [{k: [True, False] for k in ("po", "dv", "bye", "one")} for _ in range(n)]
    free = [k for k in openg if not fixed or k not in fixed]
    for out in itertools.product((0, 1, 2), repeat=len(free)):
        dig = dict(zip(free, out)); dig.update(fixed or {})
        W = apply(G, w0, list(dig), list(dig.values()))
        for order in orderings(W, T, pf, done, custom):
            if ahead and any(W[j] == W[ahead[0]] and order.index(j) < order.index(ahead[0]) for j in ahead[1]): continue
            sd, win = seeds_of(order, T, R)
            for x in range(n):
                s = sd.index(x)
                for k, v in (("po", s < spots), ("dv", x in win), ("bye", s < byes), ("one", s == 0)):
                    res[x][k][0] &= v; res[x][k][1] |= v
    return [{k: ("c" if a else "e" if not e else "o") for k, (a, e) in r.items()} for r in res]

def norm(c, st):
    R = c["rules"]; divs_ok = R.get("divs") and len(R["divs"]) <= min(R["spots"], len(c["teams"]))
    return [{**s, "dv": s["dv"] if divs_ok else "e"} for s in st]

def rand_league(rng):
    n = rng.choice([4, 6, 6, 8]); nd = (rng.choice([0, 2, 2, 3]) if n >= 6 else rng.choice([0, 2]))
    T = [{"id": i + 1, "div": (i % nd) + 1 if nd else 0, "w": rng.choice([3, 4, 4, 5, 5, 6]) + (0.5 if rng.random() < .08 else 0),
          "pf": rng.choice([1000, 1050, 1100, 1150]) + (rng.choice([0, 0, 12.5]) if rng.random() < .3 else 0), "done": False} for i in range(n)]
    weeks = rng.choice([1, 2]) if n <= 6 else 1
    G = []
    for wk in range(weeks):
        p = list(range(n)); rng.shuffle(p)
        for a in range(0, n, 2): G.append({"a": p[a], "b": p[a + 1], "wk": 13 + wk, "res": rng.choice([None, None, None, "a", "b"])})
    if rng.random() < .3:
        for i in range(n):
            if not any(not g["res"] and i in (g["a"], g["b"]) for g in G): T[i]["done"] = True
    spots = rng.choice([2, 3, 4]) if n <= 6 else rng.choice([4, 6])
    return {"teams": T, "games": G, "rules": {"spots": spots, "divs": list(range(1, nd + 1)) if nd else None, "byes": rng.choice([0, 1, 2]),
            "tb": "custom" if rng.random() < .1 else "pf"}}

# ---------- named cases: a 12-team AFL-shaped league (invented teams) ----------
def afl(recs, games, byes=2, spots=6, divs=(1, 2, 3), tb="pf"):
    """recs: [(div, wins, pf, done)] for teams 0..11; games: [(a, b, week, res)]"""
    return {"teams": [{"id": i + 1, "div": d, "w": w, "pf": pf, "done": dn} for i, (d, w, pf, dn) in enumerate(recs)],
            "games": [{"a": a, "b": b, "wk": wk, "res": r} for a, b, wk, r in games],
            "rules": {"spots": spots, "divs": list(divs) if divs else None, "byes": byes, "tb": tb}}

# ---------- the page ----------
# every engine path against what the cards list (data-ps-path = roster|goal|kind|care|val|rivals)
PATHS_JS = """() => { const b = SPM.psState(), res = b.res, inp = b.inp, missing = []; let n = 0, listed = 0, covered = 0;
  const shown = [...document.querySelectorAll('[data-ps-path]')].map(e => { const [rid, goal, kind, care, val, vs] = e.dataset.psPath.split('|');
    return { rid, goal, kind, care: +care, val: +val, vs, also: e.dataset.psAlso === 'dv' }; });
  res.st.forEach((s, x) => { const rid = String(inp.teams[x].id), c = res.cells[x]; if (s.po === 'e' || !c) return;
    const mine = shown.filter(p => p.rid === rid);
    ['po', 'dv', 'bye', 'one'].forEach(g => { if (s[g] !== 'o' || !c[g]) return;
      const goals = p => p.goal === g || (g === 'dv' && p.goal === 'po' && p.also) || (g === 'po' && p.goal === 'dv');
      [['sure', c[g].sure], ['pf', c[g].pf], ['out', g === 'po' || g === 'dv' ? c[g].elim : []]].forEach(([kind, list]) => list.forEach(cb => { n++;
        const vs = kind === 'pf' ? (cb.vs ? cb.vs.join('.') : 'any') : '';
        if (mine.some(p => (kind === 'out' ? p.kind === 'out' && (p.goal === g || p.goal === 'po') : goals(p) && p.kind === kind) && p.care === cb.care && p.val === cb.val && p.vs === vs)) { listed++; return; }
        const within = p => goals(p) && p.kind !== 'out' && (p.care & ~cb.care) === 0 && (cb.val & p.care) === p.val
          && (p.kind === 'sure' || (kind === 'pf' && cb.vs && p.vs !== 'any' && p.vs.split('.').every(j => cb.vs.includes(+j))));
        if (kind !== 'out' && mine.some(within)) { covered++; return; }
        missing.push([rid, g, kind, cb.care, cb.val, vs]); })); }); });
  return { n, listed, covered, missing }; }"""
DIVS = {1: "Swamp", 2: "East", 3: "North"}
# 9 games played of 11 (playoff_week_start 12): two weeks, 12 games left. (wins, losses, pf, division)
L1_REC = {1: (8, 1, 1247.7, 2), 2: (7, 2, 1293.9, 3), 3: (5, 4, 1181.2, 3), 4: (5, 4, 1144.7, 3), 5: (5, 4, 1060.5, 2),
          6: (4, 5, 1252.6, 2), 7: (4, 5, 1244.8, 1), 8: (4, 5, 1147.4, 3), 9: (4, 5, 1040.7, 1), 10: (3, 6, 988.1, 2),
          11: (3, 6, 1123.3, 1), 12: (1, 8, 1067.5, 1)}
# one week left (playoff_week_start 11): team 7 (4-5) plays team 8 (5-4, sixth) and trails it by 49.50 points for
L3_REC = {i: (8, 1, 1400 - i, 0) if i <= 5 else (5, 4, 1200.0, 0) if i == 8 else (4, 5, 1150.5, 0) if i == 7 else (1, 8, 1000 - i, 0) for i in range(1, 13)}
# a few ranked players' Sleeper ids from the board (different rows, so one team's bye can't empty the list)
def _starters():
    import csv, io
    src = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
    blk = re.search(r"(player,[^\n]*sleeper_id[^\n]*\n(?:[^\n]+\n){12})", src).group(1)
    return [r["sleeper_id"] for r in csv.DictReader(io.StringIO(blk)) if r.get("sleeper_id")][:10]
STARTERS = _starters()
L2_REC = {i: (9 - (i + 1) // 2, (i + 1) // 2, 1300 - 10 * i, 0) for i in range(1, 13)}

def league(lid, rec, divs=None, spots=6, start=12, me=11):
    rosters = [{"roster_id": i, "owner_id": "u1" if i == me else f"o{i}", "co_owners": [], "players": [], "starters": [], "reserve": [], "taxi": [],
                "settings": {"wins": w, "losses": l, "ties": 0, "fpts": int(pf), "fpts_decimal": round(pf % 1 * 100), "fpts_against": 1100, "division": dv if divs else None}}
               for i, (w, l, pf, dv) in rec.items()]
    users = [{"user_id": r["owner_id"], "display_name": r["owner_id"], "metadata": {"team_name": f"{'My Team' if r['owner_id'] == 'u1' else 'Team'} {lid}-{r['roster_id']}"}, "avatar": ""} for r in rosters]
    lg = {"league_id": lid, "name": f"League {lid}", "season": "2026", "status": "in_season", "total_rosters": 12, "metadata": {f"division_{k}": n for k, n in (divs or {}).items()},
          "roster_positions": ["QB", "RB", "RB", "WR", "WR", "WR", "TE", "FLEX", "SUPER_FLEX"] + ["BN"] * 6,
          "scoring_settings": {"rec": 1, "pass_td": 4, "pass_yd": 0.04, "rush_yd": 0.1, "rec_yd": 0.1, "rush_td": 6, "rec_td": 6},
          "settings": {"num_teams": 12, "type": 0, "playoff_teams": spots, "playoff_week_start": start, "playoff_round_type": 0, "divisions": len(divs) if divs else 0, "leg": 10}}
    return [lg, users, rosters]

class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
srv = socketserver.TCPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=ROOT)); threading.Thread(target=srv.serve_forever, daemon=True).start()

with sync_playwright() as p:
    kw = {"executable_path": os.environ["CHROMIUM"]} if os.environ.get("CHROMIUM") else {}
    br = p.chromium.launch(**kw); errs = []

    def page(datas, theme="dark", width=1440, starters=()):
        all_ = {x[0]["league_id"]: x for x in datas}; lid = datas[0][0]["league_id"]
        SL = {"source": "sleeper", "username": "u1", "userId": "u1", "displayName": "u1", "season": "2026",
              "leagues": [{"id": k, "name": v[0]["name"], "season": "2026", "status": "in_season", "format": ""} for k, v in all_.items()],
              "activeId": lid, "data": {k: {"league": v[0], "users": v[1], "rosters": v[2]} for k, v in all_.items()}, "view": "league"}
        def sleeper(route):
            path = route.request.url.split("/v1", 1)[-1].split("?")[0]
            body = []
            mw = re.match(r"/league/(L\d)/matchups/(\d+)$", path)
            m = re.match(r"/league/(L\d)(/users|/rosters|/winners_bracket)?$", path)
            if m and m.group(1) not in all_: m = None
            if mw and mw.group(1) in all_:
                w = int(mw.group(2)); ids = [r["roster_id"] for r in all_[mw.group(1)][2]]
                rot = [ids[0]] + (ids[1:][-(w % (len(ids) - 1)):] + ids[1:][:-(w % (len(ids) - 1))] if w % (len(ids) - 1) else ids[1:])
                half = len(rot) // 2
                body = [{"roster_id": rid, "matchup_id": k + 1, "points": 0, "starters": list(starters)} for k in range(half) for rid in (rot[k], rot[-1 - k])]
            elif m and m.group(2) == "/winners_bracket": return route.fulfill(status=404, body="null")
            elif m: body = all_[m.group(1)][{None: 0, "/users": 1, "/rosters": 2}[m.group(2)]]
            elif path == "/state/nfl": body = {"season": "2026", "week": 10, "display_week": 10, "season_type": "regular"}
            elif path == "/user/u1/leagues/nfl/2026": body = [v[0] for v in all_.values()]
            route.fulfill(status=200, content_type="application/json", body=json.dumps(body))
        pg = br.new_page(viewport={"width": width, "height": 900})
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.route("https://api.sleeper.app/**", sleeper)
        pg.route(re.compile(r"https://(sleepercdn\.com|a\.espncdn\.com|api\.sleeper\.com|api\.github\.com|fonts\..*|use\.typekit\.net)/.*"), lambda r: r.abort())
        pg.add_init_script(f"if (!sessionStorage.getItem('t')) {{ sessionStorage.setItem('t', '1'); localStorage.clear(); localStorage.setItem('spm_sleeper', {json.dumps(json.dumps(SL))}); localStorage.setItem('spm_theme', '{theme}'); }}")
        pg.goto(f"http://127.0.0.1:{srv.server_address[1]}/#league"); pg.wait_for_timeout(1500)
        pg.click('[data-lsub="standings"]'); pg.wait_for_function("document.querySelector('.ps-strip b')", timeout=20000)
        return pg

    # 1. engine vs brute force
    pg = page([league("L1", L1_REC, DIVS)])
    solve = lambda c: pg.evaluate("c => SPM.psSolve(c)", c)
    rng = random.Random(20261208); bad = 0; cube_bad = 0; checked = 0
    for _ in range(160):
        c = rand_league(rng); o = solve(c); want = norm(c, brute(c))
        got = [{k: s[k] for k in ("po", "dv", "bye", "one")} for s in o["st"]]
        if got != want:
            bad += 1
            if bad <= 2: print("  mismatch", json.dumps(c), got, want)
        # the listed combinations (this week only): each one settles it under every other result, and they cover every
        # win / loss result of this week that does
        if o["mode"] != "exact" or not o["wkGames"]: continue
        wk = o["wkGames"]; k = len(wk)
        cellst = {}
        def at(digs):
            key = tuple(digs)
            if key not in cellst: cellst[key] = brute(c, dict(zip(wk, digs)))
            return cellst[key]
        for x, cs in enumerate(o["cells"]):
            for tg, v in cs.items():
                if not v: continue
                for kind, need in (("sure", "c"), ("elim", "e")):
                    for cube in v[kind]:
                        checked += 1
                        free = [p for p in range(k) if not cube["care"] >> p & 1]
                        for rest in itertools.product((0, 1, 2), repeat=len(free)):
                            digs = [None] * k
                            for p in range(k):
                                if cube["care"] >> p & 1: digs[p] = cube["val"] >> p & 1
                            for p, d_ in zip(free, rest): digs[p] = d_
                            if at(digs)[x][tg] != need: cube_bad += 1; break
                    covered = lambda m: any((m & cb["care"]) == cb["val"] for cb in v[kind])
                    for m in range(1 << k):
                        digs = [m >> p & 1 for p in range(k)]
                        if at(digs)[x][tg] == need and not covered(m): cube_bad += 1
    ok(bad == 0, f"engine matches brute force on 160 random leagues (statuses for playoffs, division, bye, #1 seed; {bad} differ)")
    # points-for paths that name rivals: finishing ahead of exactly those teams on points (every other tie lost) is
    # enough under every result the combination allows, ties in other games and every later game included
    rng = random.Random(20261209); pf_checked = 0; pf_bad = 0; pf_named = 0
    for _ in range(160):
        c = rand_league(rng); o = solve(c)
        if o["mode"] != "exact" or not o["wkGames"]: continue
        wk = o["wkGames"]; k = len(wk)
        for x, cs in enumerate(o["cells"]):
            for tg, v in cs.items():
                for cube in (v or {}).get("pf", []):
                    pf_checked += 1
                    if cube.get("vs") is None: continue
                    pf_named += 1
                    if not cube["vs"]: pf_bad += 1; continue
                    free = [p for p in range(k) if not cube["care"] >> p & 1]
                    for rest in itertools.product((0, 1, 2), repeat=len(free)):
                        digs = [None] * k
                        for p in range(k):
                            if cube["care"] >> p & 1: digs[p] = cube["val"] >> p & 1
                        for p, d_ in zip(free, rest): digs[p] = d_
                        if brute(c, dict(zip(wk, digs)), (x, cube["vs"]))[x][tg] != "c": pf_bad += 1; break
    ok(pf_bad == 0 and pf_named > 10, f"points-for paths name whom to finish ahead of, and that is enough every time ({pf_named} of {pf_checked} named, {pf_bad} wrong)")
    ok(cube_bad == 0 and checked > 50, f"every listed this-week combination holds under every other result and they cover every one that does ({checked} combinations, {cube_bad} wrong)")
    ok(pg.evaluate("SPM.psMinimize([0, 1, 2], 2).length") == 1, "combinations are merged to the shortest form (two cells → one condition)")

    # 2. named cases (AFL shape: 3 divisions, 6 teams, 2 byes)
    # div 1 leader at 6-7 with one game left; wild cards 8-5 and 7-6 in other divisions
    base = [(1, 6, 1500, False), (1, 5, 1600, False), (1, 3, 1400, False), (1, 2, 1300, False),
            (2, 11, 1700, False), (2, 8, 1650, False), (2, 6, 1450, False), (2, 4, 1350, False),
            (3, 10, 1690, False), (3, 8, 1640, False), (3, 7, 1550, False), (3, 5, 1500, False)]
    last = [(0, 1, 14, None), (2, 3, 14, None), (4, 5, 14, None), (6, 7, 14, None), (8, 9, 14, None), (10, 11, 14, None)]
    c = afl(base, last); o = solve(c); st = o["st"]
    ok(norm(c, brute(c)) == [{k: s[k] for k in ("po", "dv", "bye", "one")} for s in st], "AFL shape, final week: engine = brute force")
    ok(st[4]["po"] == "c" and st[4]["bye"] == "c" and st[4]["dv"] == "c", "11-win leader: clinched division and bye")
    ok(st[0]["dv"] == "o" and st[0]["destinyDv"] == "c", "6-win leader vs 5-win rival head to head: division still open; winning out wins it")
    sure0 = o["cells"][0]["dv"]["sure"]
    ok(len(sure0) == 1 and sure0[0]["care"] == 1 and sure0[0]["val"] == 0, f"6-win leader clinches the division with one result: its own win ({sure0})")
    ok(o["cells"][0]["dv"]["pf"] and not o["cells"][0]["dv"]["elim"], "…and otherwise it's on points for (listed as a tiebreaker path, never clinched or eliminated)")
    ok(st[3]["po"] == "e", "2-win team: eliminated")
    # division winner with a worse record seeded 3: the 6-6 leader is in when it wins out, ahead of 8-5 wild cards
    o2 = solve(afl(base, [(0, 1, 14, "a")] + last[1:]))
    ok(o2["st"][0]["dv"] == "c" and o2["st"][0]["po"] == "c" and o2["st"][0]["bye"] == "e", "a 7-win division winner is in (seeded 3, no bye) while an 8-win wild card waits")
    # points for: a tie on record with both teams settled is decided by the points; unsettled stays open
    tie = afl([(1, 7, 1500, True), (1, 7, 1490, True)] + base[2:], last[1:])
    ot = solve(tie); ok(ot["st"][0]["dv"] == "c" and ot["st"][1]["dv"] == "e", "settled points for decide a level record (1,500 over 1,490)")
    tie2 = afl([(1, 6, 1500, False), (1, 6, 1490, False)] + base[2:], [(0, 4, 14, "b"), (1, 5, 14, "b")] + last[1:2] + last[4:])
    tie2["games"] = [g for g in tie2["games"] if g["a"] not in (6, 7)] + [{"a": 6, "b": 7, "wk": 14, "res": None}]
    ot2 = solve(tie2)
    ok(ot2["st"][0]["dv"] == "c" and ot2["st"][1]["dv"] == "e", "both level and finished (games final): the higher points for clinches")
    live = afl([(1, 6, 1500, False), (1, 6, 1490, False)] + base[2:], [(0, 2, 14, None), (1, 3, 14, None)] + last[2:])
    ol = solve(live)
    ok(ol["st"][0]["dv"] == "o" and ol["cells"][0]["dv"]["pf"], "level records with points still to score: never clinched on projected points, a points-for path instead")
    # Sleeper's own example (Alan, Dec 8): 7-6 vs 6-7 for the last spot, final week, the leader 8.28 ahead on points
    sl = afl([(0, 7, 1500, False), (0, 6, 1491.72, False), (0, 10, 1700, False), (0, 9, 1650, False), (0, 5, 1400, False), (0, 4, 1300, False)],
             [(0, 4, 14, None), (1, 5, 14, None), (2, 3, 14, None)], byes=0, spots=3, divs=None)
    osl = solve(sl); a, b = osl["cells"][0]["po"], osl["cells"][1]["po"]
    ok(a["sure"] == [{"care": 1, "val": 0}, {"care": 2, "val": 2}] and a["pf"] == [{"care": 0, "val": 0, "vs": [1]}],
       f"7-6 team: its win OR the 6-7 team's loss OR stay ahead of it on points ({a})")
    ok(not b["sure"] and b["pf"] == [{"care": 3, "val": 1, "vs": [0]}], f"6-7 team: its win + the 7-6 team's loss + outscore it ({b})")
    # three-way tie for the last spot
    three = afl([(1, 7, 1500, False), (2, 7, 1500, False), (3, 7, 1500, False)] + base[3:], [(0, 3, 14, None), (1, 7, 14, None), (2, 11, 14, None), (4, 5, 14, None), (6, 8, 14, None), (9, 10, 14, None)])
    ok(norm(three, brute(three)) == [{k: s[k] for k in ("po", "dv", "bye", "one")} for s in solve(three)["st"]], "three teams level on record and points: engine = brute force")
    # custom tiebreaker: nothing is decided by points for
    cu = afl([(1, 7, 1500, True), (1, 7, 1490, True)] + base[2:], last[1:], tb="custom")
    ok(solve(cu)["st"][0]["dv"] == "o", "'Something else' tiebreaker: a level record stays open even with settled points")
    # no divisions
    nd = afl([(0, w, pf, d) for (_, w, pf, d) in base], last, divs=None)
    ond = solve(nd)
    ok(norm(nd, brute(nd)) == [{k: s[k] for k in ("po", "dv", "bye", "one")} for s in ond["st"]] and all(s["dv"] == "e" for s in ond["st"]), "league without divisions: engine = brute force, no division status")
    # already final, not yet in the records: a fixed result, never counted twice
    fin = afl(base, [(0, 1, 14, "b")] + last[1:])
    ok(solve(fin)["st"][1]["dv"] != "e" and solve(fin)["open"] == 5, "a final game not yet in the records counts once as a result, the rest stay open")
    # many games left: only bounds, never a full listing
    many = afl(base, [(a, b, w, None) for w in (12, 13, 14) for (a, b, _, __) in last])
    om = solve(many)
    ok(om["mode"] == "bounds" and "cells" not in om, "18 games left: proven bounds only, no scenario listing")
    ok(om["st"][4]["po"] in ("c", "o") and om["st"][3]["po"] in ("e", "o"), "bounds stay sound (a leader is never eliminated, a 2-win team never clinched)")
    # 2b. which result helps (res.root), against an independent brute force: in the last week, for every other game,
    # every result of the remaining games (ties included) and every way the points tiebreaks against x could fall,
    # is x in under one winner and not under the other? 1 = first team's win better somewhere, 2 = second's, 3 = both
    def root_brute(c):
        T, G, R = c["teams"], c["games"], c["rules"]; n = len(T); k = len(G)
        spots = min(R["spots"], n); divs = R["divs"] if R.get("divs") and len(R["divs"]) <= spots else None; byes = max(0, min(spots, R["byes"]))
        def bits(W, x, L):
            A = [j for j in range(n) if j != x and (W[j] > W[x] or (W[j] == W[x] and j in L))]
            if divs:
                dA = len({T[j]["div"] for j in A if T[j]["div"] in divs}); win = T[x]["div"] in divs and not any(T[j]["div"] == T[x]["div"] for j in A)
                seed = dA if win else len(divs) + len(A) - dA
            else: win = False; seed = len(A)
            return (1 if seed < spots else 0) | (2 if win else 0) | (4 if seed < byes else 0) | (8 if seed == 0 else 0)
        def rec(digs):
            W = [t["w"] for t in T]
            for g, v in zip(G, digs):
                if v == 0: W[g["a"]] += 1
                elif v == 1: W[g["b"]] += 1
                else: W[g["a"]] += .5; W[g["b"]] += .5
            return W
        out = []
        for x in range(n):
            ownp = next((p for p, g in enumerate(G) if x in (g["a"], g["b"])), -1); ownwin = -1 if ownp < 0 else (0 if G[ownp]["a"] == x else 1)
            others = [j for j in range(n) if j != x]
            rx = {}
            for b, tg in enumerate(("po", "dv", "bye", "one", "wc")):
                rx[tg] = []
                wcard = tg == "wc"; b = 0 if wcard else b   # wild card: a playoff spot, counted only where the division is won under neither result
                if wcard and not divs: continue
                for p in range(k):
                    if p == ownp: rx[tg].append(None); continue
                    code = [0, 0]
                    for digs in itertools.product(*[(0,) if q == p else ((0, 1) if q == ownp else (0, 1, 2)) for q in range(k)]):
                        ctx = 0 if ownp < 0 or digs[ownp] == ownwin else 1
                        Wa = rec(digs); d2 = list(digs); d2[p] = 1; Wb = rec(d2)
                        lv = [j for j in others if Wa[j] == Wa[x] or Wb[j] == Wb[x]]   # only teams level with x in either table can matter
                        for L in (set(q) for r in range(len(lv) + 1) for q in itertools.combinations(lv, r)):
                            fa = bits(Wa, x, L); fb = bits(Wb, x, L); qa = fa >> b & 1; qb = fb >> b & 1
                            if wcard and (fa & 2 or fb & 2): continue
                            if qa and not qb: code[ctx] |= 1
                            elif qb and not qa: code[ctx] |= 2
                    rx[tg].append(code)
            out.append(rx)
        return out
    rng = random.Random(77); bad = []; nchk = 0
    for it in range(30):
        n = rng.choice([4, 6, 6, 6]); nd = rng.choice([0, 2, 2, 3]) if n >= 6 else rng.choice([0, 2]); order = list(range(n)); rng.shuffle(order)
        c = {"teams": [{"id": i + 1, "div": (i % nd) + 1 if nd else 0, "w": rng.choice([4, 5, 5, 6, 6, 7]), "pf": 1000 + rng.choice([0, 20, 40, 60]) + i, "done": False} for i in range(n)],
             "games": [{"a": order[a], "b": order[a + 1], "wk": 14, "res": None} for a in range(0, n, 2)],
             "rules": {"spots": rng.choice([2, 3, 4]) if n <= 6 else rng.choice([4, 6]), "divs": list(range(1, nd + 1)) if nd else None, "byes": rng.choice([0, 1, 2]), "tb": "custom" if it % 5 == 4 else "pf"}}
        o = solve(c); want = root_brute(c)
        for x in range(n):
            for tg, arr in (o["root"][x] or {}).items():   # the engine lists only the targets still open for x
                nchk += 1
                if arr != want[x][tg]: bad.append((it, x, tg, arr, want[x][tg]))
    ok(nchk > 100 and not bad and o.get("rootExact") is True, f"which result helps: engine = brute force on {nchk} team-targets over 30 final-week leagues, tied games and 6 own-tiebreaker leagues included ({bad[:2]})")
    # weeks left after this one: the comparison isn't exhaustive and says so (rootExact false, no wild-card reading)
    c2 = rand_league(random.Random(5)); 
    while len({g["wk"] for g in c2["games"] if not g["res"]}) < 2: c2 = rand_league(rng)
    o2 = solve(c2)
    ok(o2.get("rootExact") is False and all("wc" not in (r or {}) for r in o2["root"]), "which result helps, weeks left: flagged as not exhaustive, no wild-card reading")
    # the case Alan reported (AFL shape, invented numbers): team 0 is 6-7, plays the 7-6 division rival it trails on points
    c = afl([(1, 6, 1500, False), (3, 7, 1460, False), (2, 9, 1490, False), (1, 4, 1300, False), (2, 5, 1510, False), (1, 7, 1560, False),
             (2, 7, 1300, False), (2, 6, 1330, False), (3, 6, 1480, False), (1, 5, 1290, False), (3, 9, 1640, False), (3, 7, 1570, False)],
            [(0, 5, 14, None), (9, 3, 14, None), (8, 1, 14, None), (6, 2, 14, None), (11, 10, 14, None), (7, 4, 14, None)])
    r0 = solve(c)["root"][0]
    ok(all(v is None or v == [0, 0] for v in r0["dv"]), f"reported case: no other game matters for the division ({r0['dv']})")
    ok([v and v[0] for v in r0["wc"]] == [None, 0, 3, 2, 2, 2] and all(v is None or v[1] == 0 for v in r0["wc"]), f"reported case: the wild-card reading is its own (not the division's), only with a win ({r0['wc']})")
    ok([v and v[0] for v in r0["po"]] == [None, 0, 3, 2, 2, 2], f"reported case, with a win: the 7-6 teams losing helps the wild card (second team in games 4-6), and the game between two rivals can help either way ({r0['po']})")
    rb = root_brute(c)[0]
    ok(r0["po"] == rb["po"] and r0["wc"] == rb["wc"] and r0["dv"] == rb["dv"], "reported case: engine = brute force")
    pg.close()

    # 3. the page
    for theme in ("dark", "light"):
        for width in (1440, 390):
            pg = page([league("L1", L1_REC, DIVS), league("L2", L2_REC, None, me=2)], theme, width)
            tag = f"{theme} {width}"
            strip = pg.inner_text(".ps-strip")
            ok("playoff picture · week 10" in strip.lower() and "clinched" in strip and "eliminated" in strip, f"{tag}: Standings strip ({strip!r})")
            pg.wait_for_function("document.querySelectorAll('.st-table .ps-tag').length > 0", timeout=20000)
            tags = pg.eval_on_selector_all(".st-table .ps-tag", "els => els.map(e => e.textContent.trim())")
            ok(any("Eliminated" in t for t in tags), f"{tag}: proven statuses beside names ({tags})")
            ok(pg.locator(".st-legend .ps-tag").count() >= 4, f"{tag}: a text legend under the table")
            if SHOTS and width == 1440: pg.screenshot(path=f"{SHOTS}/standings_{theme}_{width}.png")
            pg.click('.st-view [data-ps-mode="scen"]'); pg.wait_for_selector(".ps-card", timeout=20000)
            first = pg.inner_text(".ps-card >> nth=0")
            ok("My Team L1-11" in first, f"{tag}: your team first")
            ok(re.search(r"\d+-\d+ · [\d,.]+ PF", first) and re.search(r"Still alive|In playoff position|Clinched playoffs|Eliminated", first), f"{tag}: record and the outcome first ({first[:80]!r})")
            txt = pg.inner_text(".ps-grid")
            states = pg.eval_on_selector_all(".ps-card .ps-state b", "els => els.map(e => e.textContent)")
            ok(len(states) == 12 and set(states) <= {"Clinched playoffs", "In playoff position", "Still alive", "Eliminated"} and "Not clinched yet" not in txt, f"{tag}: one of the four statuses on every card ({sorted(set(states))})")
            # the status follows the engine and today's standings: clinched / inside the field / outside it / out
            bad = pg.evaluate("""() => { const b = SPM.psState(), out = [];
                document.querySelectorAll('.ps-card').forEach(c => { const rid = c.querySelector('[data-standing-team]').dataset.standingTeam, i = b.inp.teams.findIndex(t => String(t.id) === rid), s = b.res.st[i],
                    h = c.querySelector('.ps-state b').textContent, seeded = !!c.querySelector('.ps-seed-now');
                  const want = s.po === 'c' ? 'Clinched playoffs' : s.po === 'e' ? 'Eliminated' : seeded ? 'In playoff position' : 'Still alive';
                  if (h !== want) out.push([rid, h, want]); });
                return out; }""")
            ok(not bad, f"{tag}: each status matches the engine ({bad[:3]})")
            ok(pg.locator(".ps-card.elim .ps-path, .ps-card.elim [data-ps-open]").count() == 0, f"{tag}: eliminated cards are one line")
            ok(pg.locator(".ps-path-k").count() >= 1 and set(pg.eval_on_selector_all(".ps-path-k", "els => els.map(e => e.textContent)")) <= {"Guaranteed", "Depends on points"}, f"{tag}: every path says Guaranteed or Depends on points")
            ok("Eliminated" in txt, f"{tag}: eliminated teams named")
            # every path the engine lists is on the page: as its own path, as a playoff path that also wins the division,
            # or covered by a listed path that needs only some of the same results (and no other points condition)
            miss = pg.evaluate(PATHS_JS)
            ok(miss["n"] > 20 and not miss["missing"], f"{tag}: all {miss['n']} engine paths shown ({miss['listed']} listed, {miss['covered']} covered by a simpler listed path; missing {miss['missing'][:3]})")
            # a path that needs no game result says so (it holds under every result, ties included); one that needs results never does
            nr = pg.evaluate("""() => [...document.querySelectorAll('[data-ps-path]')].filter(e => !e.classList.contains('out')).map(e => [+e.dataset.psPath.split('|')[3], /Any results this week/.test(e.textContent) && /ties included/.test(e.textContent)])""")
            ok(nr and all((care == 0) == said for care, said in nr), f"{tag}: paths with no required result are worded as such ({sum(1 for c, _ in nr if c == 0)} of {len(nr)})")
            # the other ways open in place, without moving the page
            mb = pg.locator(".ps-more[aria-expanded='false']").first
            if mb.count():
                mb.scroll_into_view_if_needed(); y0 = pg.evaluate("window.scrollY"); mb.click(); pg.wait_for_timeout(120)
                ok(pg.locator(".ps-more[aria-expanded='true'] + .ps-more-b:not([hidden])").count() == 1 and pg.evaluate("window.scrollY") == y0, f"{tag}: other ways open in place")
                pg.locator(".ps-more[aria-expanded='true']").first.click(); pg.wait_for_timeout(80)
            else: ok(False, f"{tag}: an “other ways” button")
            gaps = pg.eval_on_selector_all(".ps-req.g2", "els => els.map(e => e.textContent.trim())")
            ok(gaps and all(re.search(r"(Stay ahead of .+ on total points.*[\d,]+\.\d\dpts ahead|Outscore .+[\d,]+\.\d\d\+pts margin|Score enough .+[\d,]+\.\d\d\+pts|Win the points-for tiebreaker)", t) for t in gaps),
               f"{tag}: points requirements give the gap as a figure ({gaps[:2]})")
            pg.click('[data-ps-filter="mine"]'); pg.wait_for_timeout(150)
            ok(pg.locator(".ps-card").count() == 1, f"{tag}: My team filter")
            pg.click('[data-ps-filter="elim"]'); pg.wait_for_timeout(150)
            n_el = pg.locator(".ps-card").count()
            pg.click('[data-ps-filter="all"]'); pg.wait_for_timeout(150)
            ok(0 < n_el < 12 and pg.locator(".ps-card").count() == 12, f"{tag}: Elimination and All filters ({n_el} / {pg.locator('.ps-card').count()})")
            sh = pg.locator("[data-ps-show]").first
            if sh.count():
                for i in range(pg.locator("[data-ps-show]").count()): pg.locator("[data-ps-show]").nth(i).click(); pg.wait_for_timeout(60)
                pg.wait_for_timeout(200)
                ok(pg.locator(".ps-mx-g").count() >= 1 and pg.locator(".ps-root").count() >= 1, f"{tag}: Show matchups lists the games with what each result means")
                roots = pg.eval_on_selector_all(".ps-root", "els => els.map(e => e.textContent)")
                ok(roots and "Root for" not in roots and all(re.match(r"(Must win( · clinches .+)?|Win clinches .+|Win needed, not enough alone|Win avoids elimination this week|Either result (can|could) help|((If you (win|lose)|With a (win|loss)): )?([Hh]elps|[Bb]etter this week for) .+)", t) for t in roots), f"{tag}: no blanket Root for; each label names what the result helps ({sorted(set(roots))[:5]})")
                why = pg.locator(".ps-mx-g[data-ps-side] .ps-mx-why").count()
                ok(why == pg.locator(".ps-mx-g[data-ps-side]").count(), f"{tag}: every labelled game says why ({why})")
                # two weeks left: nothing is called a help outright, and the reason says the comparison isn't complete
                gl = [t for t in roots if re.search(r"elps|etter", t)]; whys = pg.eval_on_selector_all(".ps-mx-why", "els => els.map(e => e.textContent)")
                ok(not any("elps" in t for t in gl) and all("isn't a full comparison" in t for t in whys), f"{tag}: with weeks left the guidance is worded as this week's outlook ({gl[:2]}, {whys[:1]})")
                # "clinches" only where the win alone does it: the card's own guaranteed path is that single result
                cl = pg.evaluate("""() => [...document.querySelectorAll('.ps-card')].filter(c => [...c.querySelectorAll('.ps-root')].some(e => /clinches/.test(e.textContent)))
                    .map(c => [...c.querySelectorAll('.ps-path.sure')].some(e => { const k = e.dataset.psPath.split('|'); const care = +k[3]; return care && !(care & (care - 1)); }))""")
                ok(all(cl), f"{tag}: “Win clinches” only on cards whose guaranteed path is that one win ({len(cl)})")
            else: ok(False, f"{tag}: Show matchups button")
            ok(pg.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth"), f"{tag}: Scenarios fit without sideways scroll")
            if SHOTS: pg.screenshot(path=f"{SHOTS}/scenarios_{theme}_{width}.png", full_page=True)
            # what-if
            store0 = pg.evaluate("JSON.stringify(Object.keys(localStorage).sort().map(k => [k, localStorage.getItem(k)]))")
            pg.click('[data-ps-mode="sim"]'); pg.wait_for_selector(".ps-pick")
            ok(pg.locator(".ps-sim-g").count() == 12, f"{tag}: every game left is pickable")
            seeds0 = pg.eval_on_selector_all(".ps-table tbody tr", "rs => rs.map(r => r.dataset.standingTeam)")
            # a pick never moves the page (Alan, Dec 8: every pick jumped to the top while the answer was worked out):
            # scrolled down to a late game, the scroll position is the same right after the tap and once the answer lands
            last_g = pg.locator(".ps-sim-g").nth(11).locator(".ps-pick").nth(0)
            last_g.scroll_into_view_if_needed(); pg.evaluate("window.scrollBy(0, 120)"); pg.wait_for_timeout(100)
            y0 = pg.evaluate("window.scrollY")
            ys = pg.evaluate("""() => new Promise(done => { const seen = []; document.querySelectorAll('.ps-sim-g')[11].querySelector('.ps-pick').click();
                seen.push(window.scrollY); const t0 = performance.now();
                const tick = () => { seen.push(window.scrollY); if (performance.now() - t0 > 2500 && !document.querySelector('.ps-busy')) done(seen); else requestAnimationFrame(tick); }; tick(); })""")
            ok(y0 > 200 and all(abs(y - y0) <= 2 for y in ys), f"{tag}: picking a winner keeps the scroll position (was {y0}, saw {min(ys)}–{max(ys)} over {len(ys)} frames)")
            ok(pg.locator(".ps-pick.on").count() == 1 and not pg.locator(".lg-loading").count(), f"{tag}: the pick is shown and the view never collapses to a loading note")
            pg.locator(".ps-sim-g").nth(11).locator(".ps-pick").nth(0).click(); pg.wait_for_function("!document.querySelector('.ps-busy') && !document.querySelector('.ps-pick.on')", timeout=20000)
            pg.evaluate("window.scrollTo(0, 0)")
            # the 1-8 team wins everything it plays; its rival in its division loses
            for k in range(12):
                pg.wait_for_selector(".ps-sim-g >> nth=11", timeout=20000)
                g = pg.locator(".ps-sim-g").nth(k)
                names = g.locator(".ps-pick-n").all_inner_texts()
                side = 0 if "L1-12" in names[0] or "L1-7" in names[1] else 1
                g.locator(".ps-pick").nth(side).click(); pg.wait_for_timeout(60)
            pg.wait_for_function("document.querySelectorAll('.ps-pick.on').length === 12 && document.querySelector('.ps-table')", timeout=20000)
            pg.wait_for_timeout(400)
            hyp = pg.inner_text(".ps-hypo")
            ok("hypothetical" in hyp.lower() and "12 of 12" in hyp, f"{tag}: picks labelled Hypothetical ({hyp[:60]!r})")
            seeds1 = pg.eval_on_selector_all(".ps-table tbody tr", "rs => rs.map(r => r.dataset.standingTeam)")
            ok(seeds1 != seeds0, f"{tag}: the standings follow the picks")
            # what a pick changed (audit M6, Alan Dec 8): moved teams carry a labelled reference to today's standings,
            # and the rows the last pick moved flash once (not at all under reduced motion)
            was = pg.eval_on_selector_all(".ps-table tbody tr", "rs => Object.fromEntries(rs.map(r => [r.dataset.standingTeam, (r.querySelector('.ps-was') || {}).textContent || '']))")
            ordn = lambda n: f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"
            want = {rid: (f"Today: {ordn(seeds0.index(rid) + 1)}" if seeds0.index(rid) != i else "") for i, rid in enumerate(seeds1)}
            ok(was == want and any(want.values()), f"{tag}: teams the picks moved say where they stand today, the others say nothing ({[v for v in was.values() if v][:3]})")
            flashed = None
            for k in range(12):
                g = pg.locator(".ps-sim-g").nth(k); off = 0 if g.locator(".ps-pick").nth(1).get_attribute("aria-pressed") == "true" else 1
                g.locator(".ps-pick").nth(off).click(); pg.wait_for_function("!document.querySelector('.ps-busy')", timeout=20000); pg.wait_for_timeout(120)
                now = pg.eval_on_selector_all(".ps-table tbody tr", "rs => rs.map(r => [r.dataset.standingTeam, r.classList.contains('flash'), getComputedStyle(r.cells[0]).animationName])")
                moved = {r[0] for i, r in enumerate(now) if seeds1[i] != r[0]}
                if moved:
                    flashed = ({r[0] for r in now if r[1]} == moved, {r[2] for r in now if r[1]}, len(moved))
                    pg.emulate_media(reduced_motion="reduce"); still = pg.eval_on_selector_all(".ps-table tbody tr.flash", "rs => rs.map(r => getComputedStyle(r.cells[0]).animationName)"); pg.emulate_media(reduced_motion="no-preference")
                g.locator(".ps-pick").nth(1 - off).click(); pg.wait_for_function("!document.querySelector('.ps-busy')", timeout=20000); pg.wait_for_timeout(120)
                if moved: break
            ok(bool(flashed) and flashed[0] and flashed[1] == {"rowFlash"}, f"{tag}: exactly the rows a pick moved flash once ({flashed})")
            ok(bool(flashed) and all(a == "none" for a in still), f"{tag}: no flash under reduced motion ({flashed and still[:2]})")
            ok(pg.eval_on_selector_all(".ps-table tbody tr", "rs => rs.map(r => r.dataset.standingTeam)") == seeds1, f"{tag}: undoing that pick puts the standings back")
            rec12 = pg.inner_text('.ps-table tr[data-standing-team="12"]')
            ok("3-8" in rec12, f"{tag}: picked results added to the record (team 12 now 3-8: {rec12!r})")
            gr = pg.eval_on_selector_all(".ps-table .ps-gap-row", "els => els.map(e => e.textContent.trim())")
            ok(gr and all(re.search(r"^([\d,]+\.\d\d PF (ahead of|behind) |Level on PF with )", t) for t in gr), f"{tag}: teams level on record show the points-for gap ({gr[:2]})")
            ok(pg.locator(".ps-sim-br .br-match").count() >= 3 and "Bracket with your picks" in pg.inner_text(".ps-sim-br"), f"{tag}: the bracket follows the picks")
            ok(pg.evaluate("JSON.stringify(Object.keys(localStorage).sort().map(k => [k, localStorage.getItem(k)]))") == store0, f"{tag}: picks are never saved")
            if SHOTS: pg.screenshot(path=f"{SHOTS}/whatif_{theme}_{width}.png", full_page=True)
            ok(pg.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth"), f"{tag}: what-if fits without sideways scroll")
            pg.click('[data-ps-mode="scen"]'); pg.wait_for_timeout(300)
            ok("hypothetical" in pg.inner_text(".ps-wrap").lower(), f"{tag}: scenarios say when they assume picks")
            pg.click("[data-ps-reset]"); pg.wait_for_timeout(300)
            ok("hypothetical" not in pg.inner_text(".ps-wrap").lower(), f"{tag}: Reset clears the picks")
            if theme == "dark" and width == 1440:
                # rules setting, then league switching keeps nothing from L1
                pg.click("[data-ps-rules]"); pg.click('[data-ps-tb="custom"]'); pg.wait_for_timeout(300)
                ok("not resolved here" in pg.inner_text(".ps-head"), "rules: 'Something else' tiebreaker shown in the rule line")
                ok(json.loads(pg.evaluate("localStorage.getItem('spm_po_rules')")) == {"L1": {"tb": "custom"}}, "rules: saved for this league only")
                pg.click('[data-ps-tb="pf"]'); pg.wait_for_timeout(200)
                ok(pg.evaluate("localStorage.getItem('spm_po_rules')") == "{}", "rules: back to Sleeper's default")
                pg.close()
                pg = page([league("L2", L2_REC, None, me=2), league("L1", L1_REC, DIVS)], theme, width)
                pg.click('.st-view [data-ps-mode="scen"]'); pg.wait_for_selector(".ps-card", timeout=20000)
                ok("My Team L2-2" in pg.inner_text(".ps-card >> nth=0") and pg.locator('[data-ps-filter="dv"]').count() == 0, "another league (no divisions): its own teams and rules")
            pg.close()
    # he plays the team he has to pass on points, in the only game either has left: one sentence carries both conditions
    for theme, width in (("dark", 1440), ("light", 390)):
        pg = page([league("L3", L3_REC, None, start=11, me=7)], theme, width)
        pg.click('.st-view [data-ps-mode="scen"]'); pg.wait_for_selector(".ps-card", timeout=20000)
        mine = pg.locator(".ps-card.mine"); t = " ".join(mine.inner_text().split())
        ok("Still alive" in t and "A win alone isn't enough" in t, f"final week {theme} {width}: outside the field, a win isn't enough ({t[:90]!r})")
        ok("Depends on points" in mine.locator(".ps-path-k").first.text_content() and re.search(r"Beat Team L3-8 by at least 49\.51 points this week Current points-for deficit: 49\.50", t), f"final week {theme} {width}: “Beat … by at least 49.51 points this week” with the deficit ({t[:200]!r})")
        ok(mine.locator(".ps-path.solo").count() == 1 and mine.locator(".ps-path.solo .ps-req").count() == 1, f"final week {theme} {width}: one requirement, not two")
        ok("Lose and you're eliminated" in t, f"final week {theme} {width}: the losing side is stated")
        # the same fact from the other side stays a lead to protect, and results-only paths stay Guaranteed
        rival = " ".join(pg.locator('.ps-card:has([data-standing-team="8"])').inner_text().split())
        ok("In playoff position" in rival and "Currently the #6 seed" in rival, f"final week {theme} {width}: the rival is in playoff position ({rival[:120]!r})")
        miss = pg.evaluate(PATHS_JS)
        ok(miss["n"] >= 2 and not miss["missing"], f"final week {theme} {width}: all {miss['n']} engine paths shown (missing {miss['missing'][:3]})")
        ok(pg.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth"), f"final week {theme} {width}: fits without sideways scroll")
        if SHOTS: mine.screenshot(path=f"{SHOTS}/final_week_mine_{theme}_{width}.png")
        if theme == "dark":
            # a what-if pick decides the winner, not the score: level on record after the pick, both teams stay open
            # (picking the 49.50-point underdog used to show its rival as clinched and it as eliminated)
            pg.click('.st-view [data-ps-mode="sim"]'); pg.wait_for_selector(".ps-pick")
            pg.locator('.ps-pick:has-text("My Team L3-7")').click()
            pg.wait_for_function("!document.querySelector('.ps-busy') && document.querySelector('.ps-pick.on')", timeout=20000); pg.wait_for_timeout(300)
            st7 = pg.inner_text('.ps-table tr[data-standing-team="7"] .ps-st'); st8 = pg.inner_text('.ps-table tr[data-standing-team="8"] .ps-st')
            ok("Alive" in st7 and "Alive" in st8, f"what-if: a picked win leaves teams level on record open, points aren't final (7: {st7!r}, 8: {st8!r})")
            pg.click("[data-ps-reset]"); pg.wait_for_function("!document.querySelector('.ps-busy') && !document.querySelector('.ps-pick.on')", timeout=20000)
            pg.click('.st-view [data-ps-mode="scen"]'); pg.wait_for_selector(".ps-card", timeout=20000)
        if theme == "dark":
            # the league's own tiebreaker: no points-for requirement is presented as decisive, anywhere on the page
            pg.click("[data-ps-rules]"); pg.click('[data-ps-tb="custom"]'); pg.wait_for_timeout(300)
            pg.wait_for_function("!document.querySelector('.ps-busy') && document.querySelector('.ps-card')", timeout=20000)
            g = " ".join(pg.inner_text(".ps-wrap").split()); t = " ".join(pg.locator(".ps-card.mine").inner_text().split())
            labels = set(pg.eval_on_selector_all(".ps-path-k", "els => els.map(e => e.textContent)"))
            ok(labels <= {"Guaranteed", "Depends on the tiebreaker"} and "Depends on the tiebreaker" in labels, f"custom tiebreaker: paths say Depends on the tiebreaker ({labels})")
            ok(pg.locator(".ps-req-n, .ps-path.solo").count() == 0 and not re.search(r"points-for (deficit|lead|tiebreaker)|by at least|Outscore|Stay ahead of", g), f"custom tiebreaker: no points-for figure or requirement ({t[:260]!r})")
            ok("You also need the league's own tiebreaker" in t and "Win the league's own tiebreaker" in t and "isn't worked out here" in g, f"custom tiebreaker: says the league's tiebreaker decides and isn't resolved ({t[:260]!r})")
            miss = pg.evaluate(PATHS_JS)
            ok(miss["n"] >= 2 and not miss["missing"], f"custom tiebreaker: all {miss['n']} engine paths shown (missing {miss['missing'][:3]})")
        pg.close()
    # under way at 0-0: the starters' NFL games have kicked off (week 10 is long over on the schedule) but no points are in.
    # The one-sentence form is for a matchup that hasn't started; here the rows stay separate and say the gap is live
    pg = page([league("L3", L3_REC, None, start=11, me=7)], starters=STARTERS)
    pg.click('.st-view [data-ps-mode="scen"]'); pg.wait_for_selector(".ps-card", timeout=20000)
    st = pg.evaluate("(() => { const b = SPM.psState(); return b.inp.games.filter(g => !g.final).map(g => [g.started, g.pa, g.pb]); })()")
    ok(st and all(x[0] is True and not x[1] and not x[2] for x in st), f"0-0 under way: games count as started with no points ({st[:2]})")
    t = " ".join(pg.locator(".ps-card.mine").inner_text().split())
    ok(pg.locator(".ps-card.mine .ps-path.solo").count() == 0 and "by at least" not in t, f"0-0 under way: no pre-kickoff sentence ({t[:200]!r})")
    ok(re.search(r"Beat Team L3-8 .*Outscore Team L3-8 from here .*live scores included", t), f"0-0 under way: separate rows, gap marked live ({t[:260]!r})")
    pg.close()
    ok(not errs, f"no page errors ({errs[:3]})")
    br.close()
srv.shutdown()
print(f"\n{'FAILED: ' + str(len(failures)) + ' failure(s)' if failures else 'OK: 0 failure(s)'}")
raise SystemExit(1 if failures else 0)
