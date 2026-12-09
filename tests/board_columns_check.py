"""Board columns check: This week and ROS PPG on the Rankings board, the ROS PPG sort, team names on the owner line
(Alan, Dec 8, UI/UX audit H2).

Run from the repo root:  CHROMIUM=/path/to/chromium python3 tests/board_columns_check.py

Display only: the board shows numbers the page already computes, so every ROS PPG cell is compared with the page's own
read-only SPM.weekOutlookOf (rosPPG, rosRank, rosBackup) for the same player, and AM ranks, tiers and values are compared
with the board as it rendered before the data arrived.

Fixture (nothing real about it is asserted): the frozen test board, a synthetic 12-team Superflex league, the live
projections file with one player's projection removed, and the live stats file with Weeks 1-12 played and Week 13
arranged around a frozen clock (Sunday, Dec 6 2026, 2:30 PM ET):
  FINAL    Thursday game with a score: one player gets a synthetic line (5 catches, 50 yards = 10.0 points in the
           league's scoring), a teammate has no line (the stats file was built after the game: DNP)
  LIVE     kicked off at 1:00 PM ET, no score yet
  PENDING  kicked off on Saturday, no score and the stats file is older than the game: Final, points not in
  BYE      both teams have no Week 13 game
  everyone else plays at 4:25 PM ET (upcoming)
Checks: each kind reads differently (projection, "If he starts", Out, no projection, kickoff, Live, Bye, actual points,
DNP, points pending); AM Rank stays the default order and nothing about ranks or values changes; the ROS PPG sort (header
and Sort menu, both directions, saved across a reload, AM Rank restores the board); the owner line shows the fantasy
team's name with the manager in the tooltip; which columns show at sampled widths, with the editor on and off, and the
phone line; tier bands span the visible columns; no sideways overflow; visitors with no league; both themes; no page
errors. SHOTS=dir saves screenshots.
"""
import functools, http.server, json, os, re, socketserver, sys, threading
from playwright.sync_api import sync_playwright
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fixture_board as FB

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
src = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
season = int(re.search(r"const STATS_SEASONS = \[(\d+)", src).group(1))
rows = FB.rows()
board = {r["sleeper_id"]: r for r in rows if r["sleeper_id"] and r["pos"] in ("QB", "RB", "WR", "TE")}
sid_of = {r["player"]: s for s, r in board.items()}
THRU, WK = 12, 13
NOW = "2026-12-06T19:30:00Z"
SC = {"pass_yd": 0.04, "pass_td": 4, "pass_int": -2, "pass_2pt": 2, "rush_yd": 0.1, "rush_td": 6, "rush_2pt": 2,
      "rec": 1, "rec_yd": 0.1, "rec_td": 6, "rec_2pt": 2, "fum_lost": -2}

def fixture():
    d = json.load(open(os.path.join(ROOT, f"data/stats/{season}.json")))
    ix = {c: i for i, c in enumerate(d["cols"])}
    sched = d["schedule"]
    for rws in sched.values():
        for r in rws:
            if r[0] <= THRU and r[4] is None: r[4], r[5] = 20, 17
            if r[0] > THRU: r[4] = r[5] = None
            if r[0] == WK: r[3], r[6] = "2026-12-06", "16:25"
    for pl in d["players"].values(): pl["g"] = [g for g in pl["g"] if g[0] <= THRU]
    d["through_week"] = WK; d["updated"] = "2026-12-04T12:00Z"
    live_ok = lambda s, r: r["pos"] in ("RB", "WR") and r["tier"] != "99" and float(r["value"] or 0) > 0 and s in d["players"]
    by_team = {}
    for s, r in board.items():
        if live_ok(s, r): by_team.setdefault(r["team"], []).append(s)
    games = []
    for t in sorted(sched):
        g = next((r for r in sched[t] if r[0] == WK), None)
        if g and g[2] and len(by_team.get(t, [])) >= 2 and len(by_team.get(g[1], [])) >= 1: games.append((t, g[1]))
    assert len(games) >= 5, "the schedule needs five Week 13 games with board players"
    def game(pair, **kw):
        for a, b in (pair, pair[::-1]):
            r = next(x for x in sched[a] if x[0] == WK)
            if "date" in kw: r[3], r[6] = kw["date"], kw["time"]
            if "score" in kw: r[4], r[5] = kw["score"] if a == pair[0] else kw["score"][::-1]
    game(games[0], date="2026-12-03", time="20:15", score=(27, 20))
    game(games[1], date="2026-12-06", time="13:00")
    game(games[2], date="2026-12-05", time="13:00")
    for t in games[3]: sched[t] = [r for r in sched[t] if r[0] != WK]
    who = {"FINAL": by_team[games[0][0]][0], "DNP": by_team[games[0][0]][1], "LIVE": by_team[games[1][0]][0],
           "PENDING": by_team[games[2][0]][0], "BYE": by_team[games[3][0]][0], "UPCOMING": by_team[games[4][0]][0]}
    a = [0] * len(d["cols"]); a[ix["w"]], a[ix["tm"]], a[ix["opp"]] = WK, games[0][0], games[0][1]
    for k in ("tgt_share", "air_share"): a[ix[k]] = 0.0
    a[ix["rec"]] = a[ix["rec_tgt"]] = 5; a[ix["rec_yd"]] = 50; a[ix["snap"]], a[ix["snaps"]] = 0.6, 40
    d["players"][who["FINAL"]]["g"].append(a)
    (d.get("short") or {}).pop(who["FINAL"], None)
    opp = {k: next((g for g in games if board[s]["team"] in g), None) for k, s in who.items()}
    return d, who, {k: (g[1] if g[0] == board[who[k]]["team"] else g[0]) for k, g in opp.items()}
S, WHO, OPP = fixture()
NAME = {k: board[s]["player"] for k, s in WHO.items()}
PJ = json.load(open(os.path.join(ROOT, "data/projections.json")))
NOPROJ = next(s for s, r in board.items() if not r["proj_ppg"] and r["tier"] != "99" and s not in WHO.values())
for k in ("ppg", "f", "line", "line4"): PJ.get(k, {}).pop(NOPROJ, None)
OUTS = [r["player"] for r in board.values() if r["tier"] == "99"]
OUT_NOPROJ = next(s for s, r in board.items() if r["tier"] == "99")   # an Out for season player with no projection at all must still read Out, never "no projection" (Alan, Dec 8)
for k in ("ppg", "f", "line", "line4"): PJ.get(k, {}).pop(OUT_NOPROJ, None)

sids = list(board)[:144]
LEAGUE = {"league_id": "L1", "name": "Columns League", "season": str(season), "status": "in_season", "total_rosters": 12,
          "roster_positions": ["QB", "RB", "RB", "WR", "WR", "WR", "TE", "FLEX", "SUPER_FLEX"] + ["BN"] * 6,
          "scoring_settings": SC, "settings": {"num_teams": 12, "type": 0}}
rosters = [{"roster_id": i + 1, "owner_id": f"u{i+1}", "co_owners": [], "players": sids[i::12], "starters": [], "reserve": [], "taxi": [],
            "settings": {"wins": 5, "losses": 5, "ties": 0, "fpts": 900}} for i in range(12)]
users = [{"user_id": f"u{i+1}", "display_name": f"mgr{i+1}", "team_name": f"Synthetic Team {i+1}", "metadata": {"team_name": f"Synthetic Team {i+1}"}, "avatar": ""} for i in range(11)] + \
        [{"user_id": "u12", "display_name": "mgr12", "avatar": ""}]   # the last manager never named his team
SL = {"source": "sleeper", "username": "mgr1", "userId": "u1", "displayName": "mgr1", "season": str(season),
      "leagues": [{"id": "L1", "name": "Columns League", "season": str(season), "status": "in_season", "format": ""}],
      "activeId": "L1", "data": {"L1": {"league": LEAGUE, "users": users, "rosters": rosters}}, "view": "league"}

def sleeper(route):
    path = route.request.url.split("/v1", 1)[-1].split("?")[0]
    m = re.match(r"/league/L1(/users|/rosters)?$", path)
    body = [] if not m else LEAGUE if not m.group(1) else users if m.group(1) == "/users" else rosters
    if path == "/state/nfl": body = {"season": str(season), "week": WK, "season_type": "regular"}
    route.fulfill(status=200, content_type="application/json", body=json.dumps(body))

def serve():
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a): pass
    srv = socketserver.TCPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=ROOT))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv.server_address[1]

failures = []
def ok(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond: failures.append(msg)

READ = """() => { const t = s => (s ? s.textContent.replace(/\\s+/g, ' ').trim() : null), v = s => (s ? s.innerText.replace(/\\s+/g, ' ').trim() : null);
  return [...document.querySelectorAll('#rank-body tr.player')].map(tr => ({
    name: t(tr.querySelector('.pl-name')), rk: t(tr.querySelector('td.rk')), val: t(tr.querySelector('.val .num, .val .num-btn, .val .num-2')),
    pos: t(tr.querySelector('.pos-col .pos')), tds: tr.children.length,
    ros: tr.querySelector('td.rk-ros') ? t(tr.querySelector('td.rk-ros b, td.rk-ros.rk-x')) : null, rosSub: t(tr.querySelector('td.rk-ros .rk-r-sub')),
    rosTip: (tr.querySelector('td.rk-ros') || {}).title || '', rosIf: !!tr.querySelector('td.rk-ros.if'),
    gm: tr.querySelector('td.rk-gm') ? t(tr.querySelector('td.rk-gm')) : null, gmSub: t(tr.querySelector('td.rk-gm .rk-g-sub')),
    gmLive: !!tr.querySelector('td.rk-gm .rk-g-sub.live'), gmTip: (tr.querySelector('td.rk-gm') || {}).title || '',
    sr: v(tr.querySelector('.rk-sub-ros')), sg: v(tr.querySelector('.rk-sub-gm')), own: t(tr.querySelector('.own-tag')), ownTip: (tr.querySelector('.own-tag') || {}).title || '',
    pnum: t(tr.querySelector('.pnum')), psub: t(tr.querySelector('.psub')), amrk: t(tr.querySelector('.spam-rk')) })); }"""
HOOK = """async sids => { const out = {}; for (const s of sids) { const o = await SPM.weekOutlookOf(s);
  out[s] = o ? { ros: o.ros, rank: o.rosRank ? o.rosRank.rank : null, n: o.rosRank ? o.rosRank.n : null, backup: !!o.backup } : null; } return out; }"""
LAYOUT = """() => { const t = document.getElementById('rank-body').closest('table'), sc = t.closest('.table-scroll');
  const vis = e => !!e && !e.hidden && getComputedStyle(e).display !== 'none';
  const row = document.querySelector('#rank-body tr.player'), band = document.querySelector('#rank-body tr.tier td');
  return { gm: vis(document.getElementById('rk-gm-head')), ros: vis(document.getElementById('rk-ros-head')), gmHead: (document.getElementById('rk-gm-head') || {}).textContent,
    cells: row ? row.children.length : 0, band: band ? band.colSpan : null, heads: [...document.querySelectorAll('#rk-head-row th')].filter(vis).length,
    over: sc.scrollWidth - sc.clientWidth, doc: document.documentElement.scrollWidth - innerWidth, lines: document.querySelectorAll('#rank-body .rk-sub-ros').length,
    wrapped: [...document.querySelectorAll('#rank-body .rk-sub')].filter(l => l.offsetHeight > 18).length,
    clash: [...document.querySelectorAll('#rank-body tr.player')].filter(tr => { const a = tr.querySelector('.rk-sub-ros'), b = tr.querySelector('.rk-sub-gm'), R = tr.getBoundingClientRect();
      const tx = e => { if (!e) return null; const g = document.createRange(); g.selectNodeContents(e); return g.getBoundingClientRect(); };
      const ra = tx(a), rb = tx(b), nm = tr.querySelector('.pl-text').getBoundingClientRect();
      return (ra && rb && ra.right > rb.left - 1) || (ra && ra.left < nm.right - 0.5) || [ra, rb].some(r => r && (r.right > innerWidth + 0.5 || r.bottom > R.bottom + 0.5 || r.width === 0)); }).length,
    rowH: (h => h.sort((x, y) => x - y)[h.length >> 1])([...document.querySelectorAll('#rank-body tr.player')].map(tr => Math.round(tr.getBoundingClientRect().height))),
    editing: document.body.classList.contains('editing') }; }"""
f1 = lambda v: f"{__import__("math").floor(v * 10 + 0.5) / 10:.1f}"   # Math.round in the page rounds a half up; Python's round goes to even (11.25 read 11.2 here, 11.3 on the page)

with sync_playwright() as p:
    kw = {"executable_path": os.environ["CHROMIUM"]} if os.environ.get("CHROMIUM") else {}
    port = serve(); base = f"http://127.0.0.1:{port}"
    br = p.chromium.launch(**kw)
    errs, fetched = [], []
    def page(w=1440, h=1000, theme="dark", league=True, store=None, mobile=False):
        ctx = br.new_context(viewport={"width": w, "height": h}, device_scale_factor=1, **({"has_touch": True, "is_mobile": True} if mobile else {}))
        pg = ctx.new_page()
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.on("request", lambda r: fetched.append(r.url.split("?")[0].split("/data/")[-1]) if "/data/" in r.url else None)
        pg.clock.install(time=NOW)
        FB.route(pg, base)
        pg.route("https://api.sleeper.app/**", sleeper)
        pg.route(re.compile(r"https://(sleepercdn\.com|a\.espncdn\.com|api\.sleeper\.com)/.*"), lambda r: r.abort())
        pg.route(re.compile(rf".*/data/stats/{season}\.json.*"), lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps(S)))
        pg.route(re.compile(r".*/data/projections\.json.*"), lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps(PJ)))
        init = f"localStorage.clear(); localStorage.setItem('spm_theme', '{theme}');"
        if league: init += f"localStorage.setItem('spm_sleeper', {json.dumps(json.dumps(SL))});"
        for k, v in (store or {}).items(): init += f"localStorage.setItem('{k}', {json.dumps(v if isinstance(v, str) else json.dumps(v))});"
        pg.add_init_script(f"window.__SPM_TEST_HOOKS = true; if (!sessionStorage.getItem('t')) {{ sessionStorage.setItem('t', '1'); {init} }}")
        pg.goto(f"{base}/#rankings"); pg.wait_for_selector("#rank-body tr.player"); pg.wait_for_timeout(1500)
        return pg
    def sel(pg, id_, v):
        pg.evaluate(f"() => {{ const s = document.getElementById('{id_}'); s.value = '{v}'; s.dispatchEvent(new Event('change')); }}"); pg.wait_for_timeout(350)
    def shot(pg, name):
        if os.environ.get("SHOTS"): os.makedirs(os.environ["SHOTS"], exist_ok=True); pg.screenshot(path=os.path.join(os.environ["SHOTS"], name + ".png"))
    row = lambda got, name: next((r for r in got if r["name"] == name), None)

    # ---- desktop, league ----
    pg = page()
    got = pg.evaluate(READ); lay = pg.evaluate(LAYOUT); exp = pg.evaluate(HOOK, list(board))
    shot(pg, "columns_1440_dark")
    ok(lay["gm"] and lay["ros"] and lay["gmHead"] == f"Week {WK}", f"1440px: both columns show, the game column is headed Week {WK} ({lay})")
    ok(pg.input_value("#rk-sort") == "spam", "AM Rank is still the default sort")
    nums = [int(re.match(r"\d+", r["rk"]).group()) for r in got]
    ok(nums == sorted(nums) and nums[0] == 1 and len(got) == len(board), f"the board is in AM rank order with every player ({len(got)})")
    bad, kinds = [], {"proj": 0, "if": 0, "out": 0, "none": 0}
    for r in got:
        s = sid_of[r["name"]]; e = exp[s]
        if r["name"] in OUTS: want = ("Out", None); kinds["out"] += 1
        elif e is None or e["ros"] is None: want = ("—", None); kinds["none"] += 1
        elif e["backup"]: want = (f1(e["ros"]), "If he starts"); kinds["if"] += 1
        else: want = (f1(e["ros"]), f"{board[s]['pos']}{e['rank']}"); kinds["proj"] += 1
        if (r["ros"], r["rosSub"]) != want: bad.append((r["name"], r["ros"], r["rosSub"], want))
    ok(not bad, f"every ROS PPG cell is the page's own projection and ROS position rank ({kinds}){': ' + str(bad[:4]) if bad else ''}")
    ok(kinds["proj"] > 150 and kinds["out"] == len(OUTS) == 2, f"projected players and the two Out for season players are told apart ({kinds})")
    ok(kinds["if"] >= 1 and all(r["rosIf"] and "if he starts" in r["rosTip"] and "no ROS rank" in r["rosTip"] for r in got if r["rosSub"] == "If he starts"), "a backup quarterback reads If he starts, with no ROS rank")
    np_ = row(got, board[NOPROJ]["player"])
    ok(np_["ros"] == "—" and "No rest-of-season projection" in np_["rosTip"], f"a player without a projection reads —, not a number ({np_['ros']!r})")
    ok(all("Projected" in r["rosTip"] for r in got if r["rosSub"] and r["rosSub"] != "If he starts"), "every projected number says Projected in its tooltip")
    r = row(got, NAME["FINAL"]); ok(r["gmSub"] == "Final · 10.0 pts" and "actual points" in r["gmTip"] and OPP["FINAL"] in r["gm"], f"a finished game shows his actual points ({r['gm']!r})")
    r = row(got, NAME["DNP"]); ok(r["gmSub"] == "Final · DNP", f"a finished game he didn't play in reads DNP ({r['gm']!r})")
    r = row(got, NAME["LIVE"]); ok(r["gmSub"] == "Live" and r["gmLive"], f"a game in progress reads Live ({r['gm']!r})")
    r = row(got, NAME["PENDING"]); ok(r["gmSub"] == "Final" and "aren't in yet" in r["gmTip"], f"a finished game without points yet reads Final, never a made-up number ({r['gm']!r})")
    # audit L6 (Alan, Dec 8): his drawer says the same thing in one phrase, not "Final" beside a bare "Pending", and names no posting time
    pg.locator("#rank-body tr.player", has_text=NAME["PENDING"]).first.locator(".pl-name").click(); pg.wait_for_selector(".tw-stat", state="attached"); pg.wait_for_timeout(400)
    tw = " | ".join(pg.eval_on_selector_all(".tw-stat", "els => els.filter(e => /points/.test(e.querySelector('.tw-label').textContent)).map(e => [...e.children].map(c => c.textContent.trim()).join(' / '))"))
    ok("Final · points aren't in yet" in tw and "Pending" not in tw and not re.search(r"(?i)tuesday|wednesday|\d ?(am|pm)", tw), f"the drawer's points tile explains a final game without points ({tw!r})")
    pg.keyboard.press("Escape"); pg.wait_for_timeout(300)
    r = row(got, NAME["BYE"]); ok(r["gm"] == "Bye", f"a bye reads Bye ({r['gm']!r})")
    r = row(got, NAME["UPCOMING"]); ok(r["gmSub"] == "Sun · 4:25 PM" and OPP["UPCOMING"] in r["gm"], f"an upcoming game shows the opponent and kickoff ({r['gm']!r})")
    ok(all(row(got, n)["gm"] == "—" and row(got, n)["ros"] == "Out" for n in OUTS), "Out for season players show no game and no projection")
    # the opponent's logo before his abbreviation (Alan, Dec 9). The logo host is blocked in this suite, so every logo
    # fails: it must hide itself and leave the text as it was; a logo that does load must not make the row taller
    lg = pg.evaluate("""async name => { const rows = [...document.querySelectorAll('#rank-body tr.player')], of = n => rows.find(tr => tr.querySelector('.pl-name').textContent.trim() === n);
      const tr = of(name), img = tr.querySelector('td.rk-gm .rk-g-top img.tlogo'); if (!img) return null;
      img.scrollIntoView({ block: 'center' }); for (let i = 0; i < 40 && !img.classList.contains('broken'); i++) await new Promise(r => setTimeout(r, 50));
      const o = { src: img.getAttribute('src'), alt: img.alt, lazy: img.loading, hidden: getComputedStyle(img).display === 'none', text: tr.querySelector('.rk-g-top').textContent.replace(/\\s+/g, ' ').trim(), h0: tr.getBoundingClientRect().height };
      img.classList.remove('broken'); img.removeAttribute('onerror'); img.src = "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 9 9'%3E%3Ccircle cx='4' cy='4' r='4'/%3E%3C/svg%3E"; await img.decode().catch(() => {});
      const b = img.getBoundingClientRect(); o.h1 = tr.getBoundingClientRect().height; o.w = b.width; o.h = b.height;
      o.plain = rows.filter(r => r.querySelector('td.rk-gm.rk-x img')).length; o.all = rows.filter(r => r.querySelector('td.rk-gm .rk-g-top')).every(r => r.querySelectorAll('td.rk-gm img.tlogo').length === 1); return o; }""", NAME["UPCOMING"])
    ok(lg and "espncdn.com/i/teamlogos/nfl" in lg["src"] and lg["alt"] and lg["lazy"] == "lazy" and lg["all"] and lg["plain"] == 0, f"every game shows the opponent's logo (lazy-loaded, named), Bye and no-game cells none ({lg})")
    ok(lg and lg["hidden"] and re.fullmatch(r"(vs|@) " + re.escape(OPP["UPCOMING"]), lg["text"]), f"a logo that can't load hides itself and the cell reads as before ({lg and lg['text']!r})")
    ok(lg and lg["h0"] == lg["h1"] and lg["w"] == 16 and lg["h"] == 16, f"a loaded logo is 16px and the row is no taller ({lg and (lg['h0'], lg['h1'], lg['w'], lg['h'])})")
    o = next(r for r in got if r["own"] and r["own"].lower().startswith("owned by"))
    ok(re.search(r"Synthetic Team \d+$", o["own"]) and "mgr" not in o["own"] and re.search(r"Manager: mgr\d+", o["ownTip"]), f"the owner line shows the fantasy team's name, the manager is in the tooltip ({o['own']!r} / {o['ownTip']!r})")
    ok(lay["cells"] == lay["heads"] == 6, f"rows and header agree on the column count ({lay})")
    un = next(r for r in got if r["own"] == "Owned by mgr12")
    ok(un["ownTip"] == "Fantasy team: mgr12", f"a team without a name still shows its manager ({un['own']!r})")
    ok(lay["over"] <= 0 and lay["doc"] <= 0, f"1440px: no sideways overflow ({lay})")
    base_rows = [(r["name"], r["rk"], r["val"], r["pos"]) for r in got]
    wp = pg.evaluate("() => SPM.weekPointsCheck()")
    ok(wp["n"] > 5000 and not wp["bad"], f"a week's points read straight from its line equal the season log's, every player and week ({wp['n']} compared){': ' + str(wp['bad'][:3]) if wp['bad'] else ''}")

    # position tab: tier bands span the visible columns; the picks tab has no columns
    pg.click('#pos-chips button[data-pos="QB"]'); pg.wait_for_timeout(400)
    lay = pg.evaluate(LAYOUT); qb = pg.evaluate(READ)
    ok(lay["cells"] == lay["heads"] and all(r["pos"].startswith("QB") for r in qb) and any(r["rosSub"] == "If he starts" for r in qb), f"QB tab: columns stay, backups marked ({lay})")
    pg.click('#pos-chips button[data-pos="ALL"]'); pg.wait_for_timeout(400)

    # ---- ROS PPG sort ----
    pg.click('#rk-ros-head [data-rk-sort="ros"]'); pg.wait_for_timeout(400)
    srt = pg.evaluate(READ)
    vals = [float(r["pnum"]) for r in srt]
    ok(pg.input_value("#rk-sort") == "ros" and vals == sorted(vals, reverse=True) and len(vals) == kinds["proj"], f"the ROS PPG header sorts the board by projection, highest first ({len(vals)} ranked)")
    ok(all(r["psub"].startswith("Proj · ") and r["amrk"].startswith("AM #") for r in srt), "every sorted row is marked Proj and keeps its AM rank beside the position")
    ok(not any(r["name"] in OUTS for r in srt) and not any(exp[sid_of[r["name"]]]["backup"] for r in srt) and not row(srt, board[NOPROJ]["player"]), "Out for season, backup quarterbacks and players without a projection are not ranked")
    ok([int(r["rk"]) for r in srt] == list(range(1, len(srt) + 1)) and all(r["pnum"] == f1(exp[sid_of[r["name"]]]["ros"]) for r in srt), "the row number is the ROS rank and each number is the page's own projection")
    note = pg.inner_text("#rank-count")
    ok("ROS PPG" in note and "projection" in note and f"{kinds['if']} backup quarterback" in note and "2 out for the season" in note and "without a projection" in note, f"the note says what is and isn't ranked ({note!r})")
    ok(pg.is_hidden("#rk-min") and pg.is_visible("#rk-dir"), "a projection has no minimum-games control; the direction button stays")
    shot(pg, "ros_sort_1440_dark")
    pg.click('#rk-head-row [data-rk-sort="ros"]'); pg.wait_for_timeout(400)
    asc = [float(r["pnum"]) for r in pg.evaluate(READ)]
    ok(asc == sorted(asc) and pg.inner_text("#rk-dir") == "Low → High", "clicking the header again flips the order")
    pg.click("#rk-dir"); pg.wait_for_timeout(300)
    pg.click('#pos-chips button[data-pos="WR"]'); pg.wait_for_timeout(400)
    wr = pg.evaluate(READ)
    ok(all(r["pos"].startswith("WR") for r in wr) and [r["psub"] for r in wr][:3] == ["Proj · WR1", "Proj · WR2", "Proj · WR3"], "a position tab ranks that position by ROS PPG")
    pg.click('#pos-chips button[data-pos="ALL"]'); pg.wait_for_timeout(300)
    # switching views keeps what was chosen and changes no number (Alan, Dec 8): position, search, the ROS sort, then back to AM Rank
    SNAP = "() => ({ sort: document.getElementById('rk-sort').value, pos: (document.querySelector('#pos-chips button[aria-pressed=\"true\"]') || {}).dataset?.pos, q: document.getElementById('rank-search').value })"
    pg.click('#pos-chips button[data-pos="WR"]'); pg.wait_for_timeout(300)
    pg.fill("#rank-search", "an"); pg.wait_for_timeout(350)
    wrq = pg.evaluate(READ); before = pg.evaluate(SNAP)
    ok(before["sort"] == "ros" and before["pos"] == "WR" and before["q"] == "an" and 0 < len(wrq) < len(wr), f"WR + a search in the ROS view ({before}, {len(wrq)} rows)")
    pg.click('.vt-btn[data-view="base"]'); pg.wait_for_timeout(500)
    ok(pg.evaluate(SNAP) == before and {r["name"]: r["pnum"] for r in pg.evaluate(READ)} == {r["name"]: r["pnum"] for r in wrq}, f"AM Board view: sort, position and search are kept and every projection is the same ({pg.evaluate(SNAP)})")
    pg.click('.vt-btn[data-view="league"]'); pg.wait_for_timeout(500)
    back = pg.evaluate(READ)
    ok(pg.evaluate(SNAP) == before and [(r["name"], r["pnum"], r["amrk"]) for r in back] == [(r["name"], r["pnum"], r["amrk"]) for r in wrq], "back on League-adjusted: the same rows, projections and AM ranks in the same order")
    pg.fill("#rank-search", ""); pg.wait_for_timeout(350)
    pg.click('#pos-chips button[data-pos="ALL"]'); pg.wait_for_timeout(300)
    pg.reload(); pg.wait_for_selector("#rank-body tr.player"); pg.wait_for_timeout(1500)
    ok(pg.input_value("#rk-sort") == "ros" and pg.evaluate(READ)[0]["name"] == srt[0]["name"], "the ROS PPG sort is remembered across a reload")
    sel(pg, "rk-sort", "spam")
    back = pg.evaluate(READ)
    ok([(r["name"], r["rk"], r["val"], r["pos"]) for r in back] == base_rows, "AM Rank restores the board exactly: same order, ranks, positions and values")
    ok(pg.is_hidden("#rk-prod-opts"), "AM Rank hides the sort options again")
    sel(pg, "rk-sort", "ros"); ok(pg.evaluate(READ)[0]["name"] == srt[0]["name"], "the Sort menu's ROS PPG option gives the same table")
    sel(pg, "rk-sort", "ppg"); ok(pg.evaluate(LAYOUT)["heads"] == 5 and not pg.query_selector("#rank-body td.rk-ros"), "Season PPG (actual production) keeps its own table, with no projection column")
    sel(pg, "rk-sort", "spam")
    pg.reload(); pg.wait_for_selector("#rank-body tr.player"); pg.wait_for_timeout(1200)
    ok(pg.input_value("#rk-sort") == "spam", "after going back to AM Rank a reload opens on AM Rank")

    # the editor (AM Board view): the edit column joins, the bands still span every column
    pg.click('#league-controls [data-view="base"]')
    pg.wait_for_timeout(600)
    pg.click("#rk-rail [data-ed-reveal]"); pg.wait_for_timeout(500)   # a visitor opens it with Edit rankings (H1)
    lay = pg.evaluate(LAYOUT); ed = pg.evaluate(READ)
    ok(lay["editing"] and lay["gm"] and lay["ros"] and lay["cells"] == lay["heads"] == 7 and lay["over"] <= 0, f"1440px with the editor on: both columns beside the edit column, no overflow ({lay})")
    pg.click('#pos-chips button[data-pos="RB"]'); pg.wait_for_timeout(400)
    lay = pg.evaluate(LAYOUT)
    ok(lay["editing"] and lay["band"] == lay["cells"] == lay["heads"] == 7 and pg.query_selector("#rank-body tr.tier-edit") is not None, f"the editor's tier headers span every column ({lay})")
    pg.click('#pos-chips button[data-pos="ALL"]'); pg.wait_for_timeout(400)
    ok(row(ed, NAME["FINAL"])["gmSub"] == "Final · 10.0 pts", "the editor's rows carry the same reads")
    shot(pg, "editor_1440_dark")
    pg.set_viewport_size({"width": 1100, "height": 900}); pg.wait_for_timeout(500)
    lay = pg.evaluate(LAYOUT)
    ok(lay["editing"] and not lay["gm"] and lay["ros"] and lay["cells"] == lay["heads"] == 6 and lay["over"] <= 0 and lay["doc"] <= 0, f"1100px with the editor on: ROS PPG only, no overflow ({lay})")
    pg.set_viewport_size({"width": 900, "height": 900}); pg.wait_for_timeout(500)
    lay = pg.evaluate(LAYOUT)
    ok(lay["editing"] and not lay["gm"] and not lay["ros"] and lay["cells"] == lay["heads"] == 5 and lay["over"] <= 0, f"900px with the editor on: the editor keeps its room ({lay})")
    pg.context.close()

    # ---- sampled widths, both themes ----
    for w, theme, gm, ros in [(1280, "light", True, True), (1024, "dark", True, True), (1023, "light", False, True), (768, "dark", False, True), (561, "light", False, True)]:
        pg = page(w=w, h=900, theme=theme)
        lay = pg.evaluate(LAYOUT)
        ok(lay["gm"] == gm and lay["ros"] == ros and lay["lines"] == 0 and lay["over"] <= 0 and lay["doc"] <= 0 and (lay["band"] is None or lay["band"] == lay["cells"]),
           f"{w}px {theme}: game column {'on' if gm else 'off'}, ROS PPG on, no phone line, no overflow ({lay})")
        shot(pg, f"columns_{w}_{theme}")
        pg.context.close()
    for w, theme in [(430, "light"), (390, "dark"), (390, "light"), (360, "dark"), (320, "light")]:
        pg = page(w=w, h=844, theme=theme, mobile=True)
        lay = pg.evaluate(LAYOUT); ph = pg.evaluate(READ)
        ok(not lay["gm"] and not lay["ros"] and lay["lines"] > 200 and lay["over"] <= 0 and lay["doc"] <= 0, f"{w}px {theme}: no extra columns, the two reads sit in the row, no overflow ({lay})")
        r = row(ph, NAME["UPCOMING"]); e = exp[sid_of[NAME["UPCOMING"]]]
        ok(r["sr"] == f"ROS {f1(e['ros'])}" and OPP["UPCOMING"] in r["sg"] and re.search(r" (Sun|Mon|Thu|Sat|Fri|Tue|Wed)$", r["sg"]), f"{w}px: ROS PPG under the position, the opponent and the day under the value ({r['sr']!r} / {r['sg']!r})")
        ok(pg.evaluate("() => document.querySelectorAll('#rank-body .rk-sub-gm img').length") == 0, f"{w}px: the game line under the value stays text only")
        ok(row(ph, NAME["BYE"])["sg"] == "Bye" and all(row(ph, n)["sr"] == "ROS Out" and not row(ph, n)["sg"] for n in OUTS) and row(ph, NAME["LIVE"])["sg"].endswith("Live"), f"{w}px: Bye, Out (with or without a projection) and Live read as on desktop")
        fl, dl = row(ph, NAME["FINAL"])["sg"], row(ph, NAME["DNP"])["sg"]
        ok(re.fullmatch(rf"(vs|@) {re.escape(OPP['FINAL'])} {'Final' if w > 350 else 'F'}", fl) and dl.endswith(f"{OPP['DNP']} DNP") and not re.search(r"\d+\.\d", fl + dl),
           f"{w}px: a finished game keeps its status ({'Final' if w > 350 else 'the short F'}, or DNP) and never shows actual points beside the projection ({fl!r} / {dl!r})")
        st = pg.evaluate("() => [...document.querySelectorAll('#rank-body .rk-sub-gm .rk-g-sub')].filter(e => !e.getClientRects().length || !e.innerText.trim()).length")
        ok(st == 0, f"{w}px: no game status is hidden ({st} hidden)")
        # the reads use the row's free space (under the position chip, under the value): they never wrap, touch each other, run under the name or off the row
        ok(lay["wrapped"] == 0 and lay["clash"] == 0, f"{w}px: the two reads stay on one line each and never collide ({lay['wrapped']} wrap, {lay['clash']} collide)")
        # H2 doesn't touch the Value column: the number may hang a few px left of its own cell (as on main), but it is never cut by the screen, hidden, or run into the position chip
        vc = pg.evaluate("""() => [...document.querySelectorAll('#rank-body tr.player')].filter(tr => { const n = tr.querySelector('.val .num, .val .num-btn, .val .num-2'); if (!n) return false;
          const r = n.getBoundingClientRect(), chip = tr.querySelector('.pos-col .pos').getBoundingClientRect(), cs = getComputedStyle(tr.querySelector('.val'));
          return r.right > innerWidth + 0.5 || r.width === 0 || n.scrollWidth > n.clientWidth + 1 || cs.overflow !== 'visible' || r.left < chip.right + (innerWidth <= 350 ? 4 : -3); }).length""")
        ok(vc == 0 and re.fullmatch(r"\d{1,2},\d{3}", row(ph, NAME["UPCOMING"])["val"] or ""), f"{w}px: every Value number shows in full ({vc} clipped; {row(ph, NAME['UPCOMING'])['val']!r})")
        key = pg.inner_text("#rank-count")
        ok("ROS AM's projected points per game" in key.replace("\n", " ") and "if only if he starts" in key and ("F final" in key) == (w <= 350), f"{w}px: the short forms are spelled out under the board, where touch can read them ({key!r})")
        if w == 390: ok(any(x["own"] and "Synthetic Team" in x["own"] for x in ph) and not any(x["own"] and "mgr" in x["own"] and "mgr12" not in x["own"] for x in ph), "390px: the owner line shows the team name")
        shot(pg, f"columns_{w}_{theme}")
        # the point of the layout (Alan, Dec 8: H2 must not cost H3's room): with the reads hidden the rows are the same height
        pg.add_style_tag(content="#rank-body .rk-sub { display: none !important; }"); pg.wait_for_timeout(100)
        bare = pg.evaluate(LAYOUT)["rowH"]
        ok(lay["rowH"] <= bare + 2, f"{w}px: the reads don't make a league row taller ({lay['rowH']}px with them, {bare}px without)")
        pg.context.close()

    # ---- a visitor with no league ----
    fetched.clear()
    pg = page(league=False, theme="light")
    got = pg.evaluate(READ); lay = pg.evaluate(LAYOUT); exp0 = pg.evaluate(HOOK, list(board))
    ok(lay["gm"] and lay["ros"] and not any(r["own"] for r in got), f"no league: the columns show and there is no owner line ({lay})")
    bad = [r["name"] for r in got if r["name"] not in OUTS and exp0[sid_of[r["name"]]]["ros"] is not None and r["ros"] != f1(exp0[sid_of[r["name"]]]["ros"])]
    ok(not bad and row(got, NAME["LIVE"])["gmSub"] == "Live", f"no league: the same reads in the site's own scoring{': ' + str(bad[:4]) if bad else ''}")
    ok(fetched.count("projections.json") == 1 and fetched.count("roles.json") == 1, f"the projections and roles files are each fetched once ({fetched.count('projections.json')}, {fetched.count('roles.json')})")
    pg.click('#pos-chips button[data-pos="PICK"]') if pg.query_selector('#pos-chips button[data-pos="PICK"]') else None
    pg.wait_for_timeout(300)
    lay = pg.evaluate(LAYOUT)
    ok(not pg.query_selector('#pos-chips button[data-pos="PICK"]') or (not lay["gm"] and not lay["ros"]), "the Picks tab has no game or projection columns")
    shot(pg, "columns_noleague_light")
    pg.context.close()

    ok(not errs, f"no page errors{': ' + '; '.join(errs[:3]) if errs else ''}")
    br.close()

print(f"\n{len(failures)} check(s) failed." if failures else "\nAll board column checks passed.")
sys.exit(1 if failures else 0)
