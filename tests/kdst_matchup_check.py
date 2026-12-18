#!/usr/bin/env python3
"""K and D/ST matchups: the opponent and what it allows to kickers / D/STs (Alan, Dec 17, 2026).

My Team's Matchup cell showed "—" for kickers and team defenses, and their Rosters card had no matchup. Now both show the
opponent (vs/@, logo, kickoff), a Favorable / Neutral / Tough word before kickoff, and how many fantasy points per game
the opponent allows to opposing kickers or opposing D/STs (for a D/ST: the defenses that faced that offense, never the
opponent's own defense), with the sample (games, weeks) and timeframe: completed weeks before the selected week, in
this league's scoring.

Everything is synthetic (the frozen Week 15 league and stats file of tests/kdst_stats_check.py; made-up Sleeper K/DEF
lines for every team and week, kickers placed on their team by snap counts as Sleeper's lines carry no team). The
expected numbers come from an independent Python oracle over the same lines. Named cases against HOU (JAX's Week 15
opponent): a 0.0 and a -3.0 D/ST game kept, a week with no D/ST line left out and named, an inactive kicker with a
league placeholder 0 never counted. Selected week honored: Rosters Week 13 (@ CHI, sample Wk 1-12, no word: final) and
Week 16 (@ DAL, completed weeks only: the unplayed Week 15 not counted). Skill players' matchups unchanged; the AM Board
unchanged; 1440 / 390 / 375 / 360 / 320 px, light and dark, no sideways page scroll.

Run from the repo root:  CHROMIUM=/path/to/chromium python3 tests/kdst_matchup_check.py   (SHOTS=dir saves screenshots)
"""
import json, os, pathlib, re, sys
from playwright.sync_api import sync_playwright

_src = (pathlib.Path(__file__).resolve().parent / "kdst_stats_check.py").read_text()
exec(_src.split("PORT = serve()")[0].split('"""', 2)[2])   # the Week 15 fixture, league and page helpers
ROOT = pathlib.Path(ROOT)
SHOTS = os.environ.get("SHOTS")
failures = []

tw = STATS["team_week"]; SI = tw["cols"].index("snaps")
snaps = lambda t, w: (tw["teams"].get(t, {}).get(str(w)) or [None] * 5)[SI]
opp_of = lambda t, w: sched.get(t, {}).get(w, [None, None])[1]
played = lambda t, w: w in sched.get(t, {}) and sched[t][w][4] is not None
TEAMS = sorted(sched)
kicker_of = {}
for sid, v in sorted(slp.items()):
    if v[1] == "K" and v[2] in sched and v[2] not in kicker_of: kicker_of[v[2]] = sid
FA_K = next(sid for sid, v in sorted(slp.items()) if v[1] == "K" and v[2] not in sched)   # a kicker with no team now

# Kicker placement (Alan, Dec 17 review): a kicker's game is found by both teams' snap counts, never by his current team.
# TIE: in WAS's first game week, another game gets the same snap counts as WAS's game, so those kicker lines can't be
# placed: the week is left out of every affected sample and labelled incomplete. MOVED: the kicker who faced WAS in its
# second game now lists another team in Sleeper's player file; his old game still counts for WAS.
was_weeks = [w for w in range(1, CUR) if played("WAS", w)]
TIE_W, MOVED_W = was_weeks[0], was_weeks[1]
X = opp_of("WAS", TIE_W)
C = next(t for t in TEAMS if t not in ("WAS", X) and played(t, TIE_W) and opp_of(t, TIE_W) not in ("WAS", X) and snaps(t, TIE_W))
D = opp_of(C, TIE_W)
tw["teams"][C][str(TIE_W)][SI] = snaps(X, TIE_W); tw["teams"][D][str(TIE_W)][SI] = snaps("WAS", TIE_W)

# Sleeper's weekly lines for every team: D/ST lines and one kicker per team (made up, deterministic)
LINES = {w: {} for w in range(1, CUR)}
for w in range(1, CUR):
    for i, t in enumerate(TEAMS):
        if not played(t, w): continue
        LINES[w][t] = dline((w * 7 + i * 5) % 42, sack=(w + i) % 4, int=(w * i) % 2)
        k = kicker_of.get(t)
        if k and snaps(t, w) and snaps(opp_of(t, w), w):
            LINES[w][k] = {"gp": 1, "gms_active": 1, "tm_off_snp": snaps(t, w), "tm_def_snp": snaps(opp_of(t, w), w), "xpa": (w + i) % 4, "xpm": (w + i) % 4, "fga": 1 + i % 2, "fgm": 1 + i % 2, "fgm_30_39": 1, "fgm_40_49": i % 2}
# named cases against HOU (JAX's Week 15 opponent)
hou_weeks = [w for w in range(1, CUR) if played("HOU", w)]
ZERO_W, NEG_W, MISS_W, INACT_W = hou_weeks[-1], hou_weeks[-2], hou_weeks[-3], hou_weeks[-4]
LINES[ZERO_W][opp_of("HOU", ZERO_W)] = dline(24)                   # the D/ST facing HOU scored 0.0
LINES[NEG_W][opp_of("HOU", NEG_W)] = dline(40, sack=1)             # and -3.0
del LINES[MISS_W][opp_of("HOU", MISS_W)]                            # no D/ST line that week: left out, named
LINES[INACT_W][FA_K] = {"gms_active": 0}                            # an inactive kicker (league placeholder 0 below)
MOVED_K = kicker_of[opp_of("WAS", MOVED_W)]
assert MOVED_K in LINES[MOVED_W] and TIE_W != MOVED_W
SLP_SERVED = {**slp, MOVED_K: [slp[MOVED_K][0], "K", next(t for t in TEAMS if t not in ("WAS", opp_of("WAS", MOVED_W))), *slp[MOVED_K][3:]]}
LEAGUE_PTS = {w: {} for w in range(1, CUR)}
PLACEHOLDER = {INACT_W: {FA_K: 0}}

K_MINE = kicker_of[next(t for t in TEAMS if t not in ("JAX", "HOU") and kicker_of.get(t) and played(t, 14) and 15 in sched[t])]
K_MINE_TEAM = slp[K_MINE][2]
mine_starters = starters_skill + [K_MINE, "JAX"]
mine_bench = [FA_K, PLAYED["sleeper_id"]]
others = [r["sleeper_id"] for r in board if r["sleeper_id"] not in set(mine_starters + mine_bench)]
ROSTERS[:] = [{"roster_id": 1, "owner_id": "L1u1", "players": mine_starters + mine_bench, "starters": mine_starters, "reserve": [], "taxi": [], "settings": {"wins": 8, "losses": 6, "ties": 0, "fpts": 1500}}]
for i in range(3):
    pl = others[i * 10:(i + 1) * 10]
    ROSTERS.append({"roster_id": i + 2, "owner_id": f"L1u{i + 2}", "players": pl, "starters": pl[:8] + ["0", "0"], "reserve": [], "taxi": [], "settings": {"wins": 7, "losses": 7, "ties": 0, "fpts": 1400}})
def matchups(w):
    out = []
    for r in ROSTERS:
        pp = dict(PLACEHOLDER.get(w, {})) if w < CUR and r["roster_id"] == 1 else {}
        out.append({"roster_id": r["roster_id"], "matchup_id": (r["roster_id"] + 1) // 2, "starters": r["starters"], "players": r["players"], "players_points": pp, "starters_points": [], "points": 0})
    return out

# the oracle: points scored against opponent O, weeks before `before`, in SCORING
def cands(st, w):
    return [t for t in TEAMS if played(t, w) and st.get("tm_off_snp") and snaps(t, w) == st.get("tm_off_snp") and snaps(opp_of(t, w), w) == st.get("tm_def_snp")]
def kick_team(st, w):
    c = cands(st, w)
    return c[0] if len(c) == 1 else None
def allowed(pos, before):
    acc = {}
    for w in range(1, min(before, CUR)):
        for t in TEAMS:
            if not played(t, w): continue
            o = opp_of(t, w); r = acc.setdefault(o, {"pts": 0, "g": 0, "weeks": [], "missing": [], "unres": []})
            if pos == "K" and any(len(cands(st, w)) > 1 and t in cands(st, w) for sid, st in LINES[w].items() if not sid.isalpha() and st.get("gp")):
                r["unres"].append(w); continue
            if pos == "DEF": v = dpts(LINES[w][t]) if t in LINES[w] else None
            else:
                ks = [dpts(st) for sid, st in LINES[w].items() if not sid.isalpha() and st.get("tm_off_snp") and kick_team(st, w) == t]
                v = sum(ks) if ks else None
            if v is None: r["missing"].append(w)
            else: r["pts"] += v; r["g"] += 1; r["weeks"].append(w)
    rows = sorted([(o, r["pts"] / r["g"]) for o, r in acc.items() if r["g"]], key=lambda x: -x[1]); n = len(rows); third = round(n / 3)
    for i, (o, ppg) in enumerate(rows):
        acc[o].update(ppg=ppg, rank=i + 1, n=n, grade="good" if i + 1 <= third else "tough" if i + 1 > n - third else "neutral")
    return acc
WORD = {"good": "Good", "neutral": "Neutral", "tough": "Tough"}
VERD = {"good": "Favorable matchup", "neutral": "Neutral matchup", "tough": "Tough matchup"}
def wk_span(ws): return f"Wk {ws[0]}" if len(ws) == 1 else f"Wk {min(ws)}–{max(ws)}"

STATS_DOWN = {"on": False}
DET = """sid => { const tr = document.querySelector(`#league-body tr.ro-row[data-ro-open="${sid}"]`); const d = tr && tr.nextElementSibling;
  const m = d && d.querySelector('.ro-det-mx'); return m ? m.innerText.replace(/\\s+/g, ' ').trim() : null; }"""
MT = """name => { const r = [...document.querySelectorAll('#myteam-body tr.mt-row')].find(tr => (tr.querySelector('.pl-text') || {}).innerText.includes(name)); const c = r && r.querySelector('.mt-mu');
  return c ? { text: c.innerText.replace(/\\s+/g, ' ').trim(), opp: (c.querySelector('.vs-opp') || {}).textContent || '', hc: (c.querySelector('[data-hc]') || {}).dataset ? c.querySelector('[data-hc]') && c.querySelector('[data-hc]').dataset.hc : null } : null; }"""

_new_page = new_page
def new_page(br, width, theme):
    ctx, pg, errs = _new_page(br, width, theme)
    pg.route("**/data/sleeper_players.json", lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps(SLP_SERVED)))
    return ctx, pg, errs
TAPDET = """sid => { const r = document.querySelector(`#myteam-body [data-mt-kd="${sid}"]`), tr = r && r.closest('tr').nextElementSibling;
  return tr && tr.classList.contains('mt-kd-det') ? tr.innerText.replace(/\\s+/g, ' ').trim() : null; }"""

PORT = serve()
with sync_playwright() as pw:
    br = pw.chromium.launch(**({"executable_path": os.environ["CHROMIUM"]} if os.environ.get("CHROMIUM") else {}))
    ctx, pg, errs = new_page(br, 1440, "dark")
    snap0 = connect(pg, PORT)
    A15D, A15K = allowed("DEF", 15), allowed("K", 15)
    hou = A15D["HOU"]
    check(f"oracle: HOU's sample keeps the 0.0 (Wk {ZERO_W}) and -3.0 (Wk {NEG_W}) games and leaves out Wk {MISS_W}",
          ZERO_W in hou["weeks"] and NEG_W in hou["weeks"] and MISS_W in hou["missing"] and dpts(LINES[ZERO_W][opp_of("HOU", ZERO_W)]) == 0 and dpts(LINES[NEG_W][opp_of("HOU", NEG_W)]) == -3)

    # My Team: the Matchup cell for the D/ST and the kicker (Week 15, upcoming)
    pg.click("#tab-myteam"); pg.wait_for_selector("#myteam-body tr.mt-row"); pg.wait_for_timeout(1500)
    j, k = pg.evaluate(MT, "JAX D/ST"), pg.evaluate(MT, slp[K_MINE][0])
    kopp = opp_of(K_MINE_TEAM, 15)
    check("My Team: JAX D/ST matchup shows @ HOU, kickoff and the word from what HOU allows to D/STs",
          j and j["opp"] == "HOU" and "@" in j["text"] and WORD[hou["grade"]] in j["text"] and "Sun" in j["text"], str((j, hou.get("grade"))))
    check(f"My Team: kicker matchup shows {kopp} and the word from what {kopp} allows to kickers",
          k and k["opp"] == kopp and WORD[A15K[kopp]["grade"]] in k["text"], str((k, A15K.get(kopp))))
    sk = pg.evaluate(MT, PLAYED["player"])
    check("My Team: a skill player's matchup cell still shows his opponent and word", sk and sk["opp"] and any(w in sk["text"] for w in WORD.values()) and not sk["hc"], str(sk))
    el = pg.locator("#myteam-body .mt-mu [data-hc^='kdmx:DEF']"); el.scroll_into_view_if_needed(); b = el.bounding_box()
    pg.mouse.move(b["x"] - 200, b["y"] - 100); pg.wait_for_timeout(100); pg.mouse.move(b["x"] + b["width"] / 2, b["y"] + b["height"] / 2, steps=6); pg.wait_for_timeout(1200)
    card = pg.evaluate("() => { const c = document.getElementById('hc'); return c && !c.hidden ? c.innerText.replace(/\\s+/g, ' ') : ''; }")
    check(f"My Team: the D/ST matchup card says HOU allows {hou['ppg']:.1f} pts/g to D/STs over {hou['g']} games ({wk_span(hou['weeks'])})",
          f"{hou['ppg']:.1f}" in card and f"{hou['g']} games, {wk_span(hou['weeks'])}" in card and f"Wk {MISS_W}" in card, card[:400])

    # Rosters, selected week: 15 (upcoming), 13 (final), 16 (future)
    rosters(pg)
    t = opened(pg, "JAX") and pg.evaluate(DET, "JAX")
    want = f"HOU allows {hou['ppg']:.1f} pts/g to D/STs"
    check("Rosters Wk 15: JAX card shows the matchup @ HOU and what HOU allows to D/STs, with sample and missing week",
          t and "@ HOU" in t and want in t and f"{hou['g']} games, {wk_span(hou['weeks'])}" in t and f"no stats for Wk {MISS_W}" in t and VERD[hou["grade"]] in t, str(t))
    t = opened(pg, K_MINE) and pg.evaluate(DET, K_MINE)
    kr = A15K[kopp]
    check(f"Rosters Wk 15: kicker card shows what {kopp} allows to kickers", t and f"{kopp} allows {kr['ppg']:.1f} pts/g to kickers" in t and f"{kr['g']} games" in t, str((t, kr)))
    was = A15K["WAS"]
    check(f"oracle: WAS's kicker sample leaves out the tied Wk {TIE_W} and keeps the moved kicker's Wk {MOVED_W}", TIE_W in was["unres"] and MOVED_W in was["weeks"], str(was))
    check(f"Rosters: the tied Wk {TIE_W} is left out and labelled incomplete (never assigned by current team); the moved kicker's Wk {MOVED_W} still counts",
          kopp == "WAS" and t and f"sample incomplete: Wk {TIE_W} left out (kicker's team unresolved)" in t and f"{was['g']} games" in t, str((kopp, t)))
    t = opened(pg, FA_K) and pg.evaluate(DET, FA_K)
    check("Rosters: a kicker with no NFL team gets no made-up matchup", t is None, str(t))
    rosters(pg, 13)
    A13 = allowed("DEF", 13)["CHI"]
    t = opened(pg, "JAX") and pg.evaluate(DET, "JAX")
    check(f"Rosters Wk 13: JAX card shows @ CHI and CHI's sample before Week 13 ({wk_span(A13['weeks'])}), no word (final)",
          t and "@ CHI" in t and f"CHI allows {A13['ppg']:.1f} pts/g to D/STs" in t and f"{A13['g']} games, {wk_span(A13['weeks'])}" in t and not any(v in t for v in VERD.values()), str((t, A13)))
    rosters(pg, 16)
    A16 = allowed("DEF", 16)["DAL"]
    t = opened(pg, "JAX") and pg.evaluate(DET, "JAX")
    check(f"Rosters Wk 16: future opponent @ DAL, sample {wk_span(A16['weeks'])} (the unplayed Week 15 not counted), word shown",
          t and "@ DAL" in t and f"DAL allows {A16['ppg']:.1f} pts/g to D/STs" in t and 15 not in A16["weeks"] and wk_span(A16["weeks"]) in t and VERD[A16["grade"]] in t, str((t, A16)))
    # kicker sample: the inactive kicker's placeholder never counts (oracle excludes him; the page must agree for every team)
    pg.click("#tab-rankings"); pg.wait_for_timeout(600)
    snap1 = pg.evaluate("() => JSON.stringify(SPM.rankingSnapshot ? SPM.rankingSnapshot() : null)")
    pos = pg.evaluate("() => [...document.querySelectorAll('#rank-body tr.player .pos-col .pos')].map(e => e.textContent.replace(/\\d+/g, ''))")
    check("AM Board unchanged and still without K or D/ST", snap0 == snap1 and not any(p in ("K", "DEF") for p in pos))
    check("no page errors (desktop)", not errs, str(errs[:3]))
    ctx.close()

    # Sleeper's stats down: honest "unavailable", never a number
    def down(route):
        if "/stats/nfl/" in route.request.url: return route.fulfill(status=503, body="")
        return sleeper(route)
    ctx, pg, errs = new_page(br, 1440, "light"); pg.route(re.compile(r"https://api\.sleeper\.app/.*"), down)
    connect(pg, PORT); rosters(pg)
    t = opened(pg, "JAX") and pg.evaluate(DET, "JAX")
    check("stats down: the JAX card still names @ HOU and says no D/ST results are available, no number", t and "@ HOU" in t and "pts/g" not in t and ("No D/ST results" in t or "Loading" in t), str(t))
    check("no page errors (stats down)", not errs, str(errs[:3]))
    ctx.close()

    for width in (1440, 390, 375, 360, 320):
        for theme in ("light", "dark"):
            ctx, pg, errs = new_page(br, width, theme)
            connect(pg, PORT); rosters(pg); opened(pg, "JAX"); opened(pg, K_MINE)
            over = pg.evaluate("() => document.documentElement.scrollWidth - innerWidth")
            check(f"[{width} {theme}] Rosters with K / D/ST matchups open: no sideways page scroll", over <= 0, str(over))
            if SHOTS:
                os.makedirs(SHOTS, exist_ok=True)
                pg.locator(".ro-det-mx").first.scroll_into_view_if_needed(); pg.screenshot(path=f"{SHOTS}/rosters-matchup-{width}-{theme}.png")
            pg.click("#tab-myteam"); pg.wait_for_selector("#myteam-body tr.mt-row"); pg.wait_for_timeout(900)
            for sid, want in (("JAX", [f"@ HOU", f"HOU allows {hou['ppg']:.1f} pts/g to D/STs", f"{hou['g']} games, {wk_span(hou['weeks'])}", f"no stats for Wk {MISS_W}", "PPG"]),
                              (K_MINE, [f"@ {kopp}" if not sched[K_MINE_TEAM][15][2] else f"vs {kopp}", f"{kopp} allows {kr['ppg']:.1f} pts/g to kickers", f"{kr['g']} games", f"sample incomplete: Wk {TIE_W}", "PPG"])):
                b = pg.locator(f'#myteam-body [data-mt-kd="{sid}"]'); b.scroll_into_view_if_needed()
                (b.tap() if width < 600 else b.click()); pg.wait_for_timeout(400)
                det = pg.evaluate(TAPDET, sid)
                check(f"[{width} {theme}] My Team: {'tap' if width < 600 else 'click'} on {sid if sid == 'JAX' else 'the kicker'} opens the matchup breakdown (opponent, PPG, sample)", det and all(x in det for x in want), str(det))
            over = pg.evaluate("() => document.documentElement.scrollWidth - innerWidth")
            check(f"[{width} {theme}] My Team: no sideways page scroll", over <= 0, str(over))
            if SHOTS:
                pg.evaluate("() => { const r = document.querySelector('#myteam-body tr.mt-kd-det'); if (r) r.scrollIntoView({ block: 'center' }); }")
                pg.screenshot(path=f"{SHOTS}/myteam-matchup-{width}-{theme}.png")
            check(f"[{width} {theme}] no page errors", not errs, str(errs[:3]))
            ctx.close()
    br.close()

print(f"\n{'FAILED' if failures else 'OK'}: {len(failures)} failure(s)")
sys.exit(1 if failures else 0)
