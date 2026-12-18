"""Trade Finder result cache (Alan, Dec 8, UI/UX audit H13): a kept search is only ever shown when it is exactly
what a fresh search would return.

The Finder keeps the result of findTrades / findThree in memory (tfCached in index.html) and reuses it only while every
input is unchanged. This suite checks, on synthetic leagues (the mock leagues of tests/league_hub_check.py):
  1. Equivalence: across modes, goals, positions, packages, sorts, partners and 3-team ideas, the page drawn from a
     kept search is byte-for-byte the page drawn with the cache switched off, and every hit's kept result equals a
     fresh search (window.__SPM_TF_VERIFY re-runs the search on each hit and compares).
  2. Hits: reopening the tab, Show more, Full analysis and a sort change reuse the search (no new search).
  3. Invalidation, one input at a time, changed in place: a player's board value, league-adjusted value, tier, source
     and position; a roster's players, IR and taxi; whose team is yours; the league's scoring and lineup; the league
     depth and the view. Each one must search again, and what is drawn must equal a fresh search.
  4. Invalidation through the app: every search option, another league and back (nothing reused across leagues),
     AM Board / League-adjusted, a roster change arriving from Sleeper, and the market file arriving late (an older
     result is never put back). A ranking edit or publish rebuilds the board's players and the league values, which
     part 3 covers one field at a time (the editor needs a signed-in session, covered by its own suites).
  5. The cache is bounded and lives in memory only (nothing written to localStorage or sessionStorage).
No timings are asserted; the measurements are in the PR.
Run from the repo root:  CHROMIUM=/path/to/chromium python3 tests/finder_cache_check.py
"""
import os, re, sys, json, copy
HERE = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(HERE, "league_hub_check.py"), encoding="utf-8").read()
exec(src.split("failures = []")[0])   # make_league, LEAGUES, L1, L2, sleeper(), serve()

failures = []
def ok(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond: failures.append(msg)

INIT = "window.__SPM_TEST_HOOKS = true; window.__SPM_TF_VERIFY = true; window.__SPM_TF_OPEN = true;"   # TF_OPEN: filters unfolded (H9), the suite drives the controls directly
# player photos are left out: an <img> removes itself when the photo host is blocked, as it is here
HTML = "(document.getElementById('tf-lead').innerHTML + '\\n' + document.getElementById('tf-body').innerHTML).replace(/<img[^>]*>/g, '').replace(/ tf-(front|back)/g, '')"   # offer depth (tfDepthPaint) is presentation, painted after the draw
DRAWN = "() => " + HTML
STAT = "() => SPM.finderCache()"
# draw again with nothing else changed (the sort handler with the same value)
AGAIN = "() => document.getElementById('tf-sort').dispatchEvent(new Event('change', { bubbles: true }))"
FRESH = "() => { window.__SPM_TF_CACHE_OFF = true; try { document.getElementById('tf-sort').dispatchEvent(new Event('change', { bubbles: true })); return " + HTML + "; } finally { window.__SPM_TF_CACHE_OFF = false; } }"
SET = "([id, v]) => { const el = document.getElementById(id); if (el.type === 'checkbox') el.checked = v; else el.value = v; el.dispatchEvent(new Event('change', { bubbles: true })); }"

def connect(pg, port, hash="#rankings"):
    pg.goto(f"http://127.0.0.1:{port}/{hash}"); pg.wait_for_timeout(4500)
    pg.evaluate("() => { const b = document.createElement('button'); b.dataset.act = 'account'; document.getElementById('league-menu').append(b); b.click(); b.remove(); }")
    pg.wait_for_timeout(400)
    pg.fill("#sd-username", "tester"); pg.press("#sd-username", "Enter"); pg.wait_for_timeout(800)
    pg.locator("#sd-leagues [data-league='L1']").click(); pg.wait_for_timeout(1500)

def same(pg, what):
    """the page as drawn now (from the kept search when there is one) against a search with the cache off"""
    shown = pg.evaluate(DRAWN); fresh = pg.evaluate(FRESH)
    pg.evaluate(AGAIN)   # back on the cache
    if shown != fresh: ok(False, f"{what}: the page drawn equals a fresh search")
    return shown == fresh

port = serve()
with sync_playwright() as p:
    br = p.chromium.launch(**({"executable_path": os.environ["CHROMIUM"]} if os.environ.get("CHROMIUM") else {}))
    errs = []
    pg = br.new_page(viewport={"width": 1440, "height": 1000})
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.add_init_script(INIT)
    pg.route("https://api.sleeper.app/**", sleeper)
    pg.route(re.compile(r"https://(sleepercdn\.com|a\.espncdn\.com|fonts\.(googleapis|gstatic)\.com)/.*"), lambda r: r.abort())
    connect(pg, port)
    pg.click("#tab-finder"); pg.wait_for_timeout(1500)

    # ---- 2. hits ----
    s0 = pg.evaluate(STAT)
    ok(s0["misses"] >= 1 and pg.locator(".tf-card").count() > 0, f"Opening the Finder searches once and shows ideas ({s0['misses']} searches, {pg.locator('.tf-card').count()} cards)")
    first = pg.evaluate(DRAWN)
    pg.click("#tab-myteam"); pg.wait_for_timeout(300); pg.click("#tab-finder"); pg.wait_for_timeout(300)
    s1 = pg.evaluate(STAT)
    ok(s1["misses"] == s0["misses"] and s1["hits"] == s0["hits"] + 1 and pg.evaluate(DRAWN) == first, "Reopening the tab reuses the search and draws the same page")
    if pg.locator("[data-tf-more]").count():
        pg.click("[data-tf-more]"); pg.wait_for_timeout(200)
    pg.locator("[data-tf-full]").first.click(); pg.wait_for_timeout(200)
    s2 = pg.evaluate(STAT)
    ok(s2["misses"] == s0["misses"] and s2["hits"] > s1["hits"], "Show more and Full analysis reuse the search")
    shown = pg.evaluate(DRAWN)
    fresh = pg.evaluate("() => { window.__SPM_TF_CACHE_OFF = true; try { document.querySelector('[data-tf-full]').click(); document.querySelector('[data-tf-full]').click(); return " + HTML + "; } finally { window.__SPM_TF_CACHE_OFF = false; } }")
    ok(shown == fresh and "tf-full" in shown, "With an analysis open, the page equals a fresh search")
    for srt in ("fair", "start", "roster", "oneone", "fewest", "best"):
        pg.evaluate(SET, ["tf-sort", srt]); pg.wait_for_timeout(60)
        same(pg, f"Sort {srt}")
    s3 = pg.evaluate(STAT)
    ok(s3["misses"] == s0["misses"], "A sort change reuses the search (sorting happens after it)")

    # ---- 1. equivalence sweep; every option is part of the key ----
    my = [x for x in L1["rosters"][0]["players"]][:4]
    n_cfg = n_ideas = 0; bad = []
    def sweep(label):
        global n_cfg, n_ideas
        n_cfg += 1; n_ideas += pg.locator(".tf-card").count()
        if not same(pg, label): bad.append(label)
    for sid in my[:3]:
        pg.evaluate(SET, ["tf-player", sid]); pg.wait_for_timeout(80)
        for goal in ("fair", "edge", "value", "market", "any"):
            pg.evaluate(SET, ["tf-goal", goal]); pg.wait_for_timeout(80); sweep(f"mine {sid} goal {goal}")
    pg.evaluate(SET, ["tf-goal", "fair"])
    for pos in ("QB", "RB", "WR", "TE", "ANY"):
        pg.evaluate(SET, ["tf-pos", pos]); pg.wait_for_timeout(60); sweep(f"position {pos}")
    for gap in [o for o in pg.eval_on_selector_all("#tf-gap option", "os => os.map(o => o.value)")][:4]:
        pg.evaluate(SET, ["tf-gap", gap]); pg.wait_for_timeout(60); sweep(f"max difference {gap}")
    pg.evaluate(SET, ["tf-fair", True]); pg.wait_for_timeout(60); sweep("fair only"); pg.evaluate(SET, ["tf-fair", False])
    pg.evaluate(SET, ["tf-three", True]); pg.wait_for_timeout(120); sweep("3-team ideas")
    three = pg.evaluate(STAT)
    pg.evaluate(AGAIN); pg.wait_for_timeout(60)
    ok(pg.evaluate(STAT)["hits"] >= three["hits"] + 2, "3-team ideas are kept and reused too")
    pg.evaluate(SET, ["tf-three", False])
    for rid in ("2", "5", "ANY"):
        pg.evaluate(SET, ["tf-against", rid]); pg.wait_for_timeout(60); sweep(f"trade with {rid}")
    for side, v in (("send", "2"), ("recv", "1"), ("send", "3"), ("recv", "any"), ("send", "1"), ("recv", "3"), ("send", "any"), ("recv", "any")):
        done = pg.evaluate("([s, v]) => { const b = document.querySelector(`#tf-pkg-pop [data-pkg=\"${s}\"][data-v=\"${v}\"]`); if (!b || b.disabled) return false; b.click(); return true; }", [side, v])
        pg.wait_for_timeout(120)
        if done: sweep(f"package {side} {v}")
    # a second player (a package), another starting team, Target a player, Any team
    two = pg.eval_on_selector_all("#tf-player2 option", "os => os.map(o => o.value).filter(Boolean)")
    if two:
        pg.evaluate(SET, ["tf-player2", two[0]]); pg.wait_for_timeout(120); sweep("two-player package")
        pg.evaluate(SET, ["tf-player2", ""])
    pg.evaluate(SET, ["tf-from", "3"]); pg.wait_for_timeout(120); sweep("from team 3"); pg.evaluate(SET, ["tf-from", "auto"])
    pg.click("#tf-src [data-src='target']"); pg.wait_for_timeout(300)
    for sid in L1["rosters"][3]["players"][:3]:
        pg.fill("#tf-q", name_of[sid].split()[-1]); pg.wait_for_timeout(300)
        if pg.evaluate(f"() => {{ const b = document.querySelector('#tf-results [data-tf-pick=\"{sid}\"]'); if (b) b.click(); return !!b; }}"):
            pg.wait_for_timeout(300)
            for goal in ("edge", "value", "market", "fair"):
                pg.evaluate(SET, ["tf-goal", goal]); pg.wait_for_timeout(100); sweep(f"target {sid} goal {goal}")
    pg.click("#tf-src [data-src='mine']"); pg.wait_for_timeout(300)
    pg.evaluate(SET, ["tf-goal", "fair"]); pg.evaluate(SET, ["tf-pos", "ANY"]); pg.evaluate(SET, ["tf-player", my[0]]); pg.wait_for_timeout(200)
    st = pg.evaluate(STAT)
    ok(not bad and n_cfg >= 40 and n_ideas >= 60, f"Equivalence: {n_cfg} searches ({n_ideas} cards) drawn from the kept result equal a fresh search{': ' + str(bad[:4]) if bad else ''}")
    ok(st["verified"] >= n_cfg and not st["mismatch"], f"Every hit's kept result equals a search run at that moment ({st['verified']} compared, {len(st['mismatch'])} different)")
    ok(st["size"] <= st["max"] and st["max"] <= 16, f"The cache is bounded ({st['size']} of at most {st['max']} searches kept after {st['misses']} searches)")
    stored = pg.evaluate("() => [localStorage, sessionStorage].flatMap(s => Object.keys(s)).filter(k => /finder|tf_|trade_ideas/i.test(k))")
    ok(not stored, f"Nothing about searches is written to browser storage ({stored})")

    # ---- 3. each input changed in place: must search again, and equal a fresh search ----
    target_sid = my[0]
    def poke(label, change, undo, differs=None):
        pg.evaluate(AGAIN); pg.wait_for_timeout(40)
        a = pg.evaluate(STAT); before = pg.evaluate(DRAWN)
        pg.evaluate(f"() => SPM.finderPoke(w => {{ {change} }})"); pg.evaluate(AGAIN); pg.wait_for_timeout(60)
        b = pg.evaluate(STAT); now = pg.evaluate(DRAWN); eq = same(pg, label)
        if pg.evaluate(STAT)["mismatch"]: print("MISMATCH after", label)
        ok(b["misses"] == a["misses"] + 1 and b["clears"] == a["clears"] + 1 and eq, f"In place · {label}: searched again, and the page equals a fresh search" + (" (page changed)" if now != before else " (page unchanged)"))
        if differs: ok(now != before, f"In place · {label}: the ideas shown changed")
        pg.evaluate(f"() => SPM.finderPoke(w => {{ {undo} }})"); pg.evaluate(AGAIN); pg.wait_for_timeout(60)
        c = pg.evaluate(STAT)
        ok(c["misses"] == b["misses"] + 1 and pg.evaluate(DRAWN) == before, f"In place · {label}: put back, searched again, and the first page returned")
    P = f"const p = w.players.find(x => x.sleeperId === '{target_sid}');"
    O = f"const p = w.players.find(x => x.sleeperId === '{L1['rosters'][1]['players'][0]}');"
    T2 = "const t = w.LG.teams.find(x => x.rosterId === 2), r = t.roster;"
    poke("his league-adjusted value", P + " window.__k = w.LG.adj.get(p.id); w.LG.adj.set(p.id, Math.round(window.__k * 0.7));", P + " w.LG.adj.set(p.id, window.__k);", differs=True)
    poke("another team's player's league-adjusted value", O + " window.__k = w.LG.adj.get(p.id); w.LG.adj.set(p.id, Math.round(window.__k * 0.5));", O + " w.LG.adj.set(p.id, window.__k);")
    poke("his board value", P + " window.__k = p.value; p.value = Math.round(p.value * 0.8);", P + " p.value = window.__k;")
    poke("his tier", P + " window.__k = p.tier; p.tier = Number(p.tier) + 1;", P + " p.tier = window.__k;")
    poke("his source (Manual / Auto)", P + " window.__k = p.source; p.source = p.source === 'auto' ? 'manual' : 'auto';", P + " p.source = window.__k;")
    poke("another player's position", O + " window.__k = p.pos; p.pos = p.pos === 'WR' ? 'RB' : 'WR';", O + " p.pos = window.__k;")
    poke("a roster loses a player", T2 + " window.__k = r.players.slice(); r.players = r.players.slice(1);", T2 + " r.players = window.__k;")
    poke("a player goes on IR", T2 + " window.__k = r.reserve; r.reserve = [r.players[0]];", T2 + " r.reserve = window.__k;")
    poke("a player goes on the taxi squad", T2 + " window.__k = r.taxi; r.taxi = [r.players[1]];", T2 + " r.taxi = window.__k;")
    poke("the league's scoring", "window.__k = w.data.league.scoring_settings.rec; w.data.league.scoring_settings.rec = 0.5;", "w.data.league.scoring_settings.rec = window.__k;")
    poke("the league's lineup", "window.__k = w.data.league.roster_positions.slice(); w.data.league.roster_positions = window.__k.filter((s, i) => !(s === 'WR' && i === window.__k.indexOf('WR')));", "w.data.league.roster_positions = window.__k;", differs=True)
    poke("the league depth", "window.__k = w.LG.depth; w.LG.depth = (w.LG.depth || 1) * 0.8;", "w.LG.depth = window.__k;")
    poke("the view (base values)", "window.__k = w.LG.mode; w.LG.mode = 'base'; w.LG.fmtOn = false;", "w.LG.mode = window.__k; w.LG.fmtOn = true;", differs=True)
    poke("the calculator's Team 2 pick (it words each idea's package note)", "const s = document.getElementById('team-B'); window.__k = s.value; s.value = [...s.options].map(o => o.value).filter(v => v && v !== s.value && v !== document.getElementById('team-A').value)[0];", "document.getElementById('team-B').value = window.__k;")
    poke("the league-adjusted values as a whole (a recalculation)", "window.__k = w.LG.adj; w.LG.adj = new Map(w.LG.adj);", "w.LG.adj = window.__k;")
    poke("the teams as a whole (a roster reload)", "window.__k = w.LG.teams; w.LG.teams = w.LG.teams.slice();", "w.LG.teams = window.__k;")

    # ---- 4. through the app ----
    def app(label, act, wait=400, differs=False, misses=True):
        pg.evaluate(AGAIN); pg.wait_for_timeout(40)
        a = pg.evaluate(STAT); before = pg.evaluate(DRAWN)
        act(); pg.wait_for_timeout(wait)
        if pg.evaluate("() => document.getElementById('panel-finder').hidden"): pg.click("#tab-finder"); pg.wait_for_timeout(300)
        b = pg.evaluate(STAT); now = pg.evaluate(DRAWN); eq = same(pg, label)
        if pg.evaluate(STAT)["mismatch"]: print("MISMATCH after", label)
        ok((b["misses"] > a["misses"]) == misses and eq, f"App · {label}: {'searched again' if misses else 'reused'}, and the page equals a fresh search")
        if differs: ok(now != before, f"App · {label}: the page changed")
        return before, now
    app("AM Board view on the Rankings tab", lambda: (pg.click("#tab-rankings"), pg.wait_for_timeout(300), pg.click("#league-controls [data-view='base']")), wait=600)
    app("back to League-adjusted", lambda: (pg.click("#tab-rankings"), pg.wait_for_timeout(300), pg.click("#league-controls [data-view='league']")), wait=600)
    def to_league(lid):   # the league menu's own league button
        pg.evaluate("lid => { const x = document.createElement('button'); x.dataset.league = lid; document.getElementById('league-menu').append(x); x.click(); x.remove(); }", lid)
        pg.wait_for_timeout(1800)
    c0 = pg.evaluate(STAT)
    _, l2_page = app("switch to the 10-team 1QB league", lambda: to_league("L2"), differs=True)
    c1 = pg.evaluate(STAT)
    ok(c1["clears"] > c0["clears"] and "Beta League" in pg.inner_text("#tf-sub"), "Switching league empties the cache: nothing is reused across leagues")
    _, back = app("switch back to the first league", lambda: to_league("L1"), differs=True)
    ok(pg.evaluate(STAT)["clears"] > c1["clears"] and "Alpha League" in pg.inner_text("#tf-sub"), "Back on the first league: searched again for that league")

    # a roster change arriving from Sleeper: two teams swap their best players, then Update rosters
    pg.evaluate(SET, ["tf-player", my[1]]); pg.wait_for_timeout(200)
    r1, r2 = L1["rosters"][1], L1["rosters"][2]
    keep = (r1["players"][:], r2["players"][:])
    def swap():
        a, b = r1["players"][0], r2["players"][0]
        r1["players"][0], r2["players"][0] = b, a
        pg.evaluate("() => { const b = document.createElement('button'); b.dataset.act = 'refresh'; document.getElementById('league-menu').append(b); b.click(); b.remove(); }")
    app("a trade between two other teams arrives from Sleeper", swap, wait=2500)
    r1["players"][:], r2["players"][:] = keep
    app("the rosters go back", lambda: pg.evaluate("() => { const b = document.createElement('button'); b.dataset.act = 'refresh'; document.getElementById('league-menu').append(b); b.click(); b.remove(); }"), wait=2500)
    ok(not pg.evaluate(STAT)["mismatch"], f"No kept result differed from a fresh one ({pg.evaluate(STAT)['mismatch'][:2]})")
    ok(not errs, f"No page errors ({errs[:2]})")
    pg.close()

    # ---- the market file arrives late: the search made without it is never shown once it is there ----
    pg = br.new_page(viewport={"width": 1440, "height": 1000})
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.add_init_script(INIT)
    pg.route("https://api.sleeper.app/**", sleeper)
    pg.route(re.compile(r"https://(sleepercdn\.com|a\.espncdn\.com|fonts\.(googleapis|gstatic)\.com)/.*"), lambda r: r.abort())
    held = []
    pg.route(re.compile(r".*/data/market/.*\.json.*"), lambda r: held.append(r))
    connect(pg, port)
    pg.click("#tab-finder"); pg.wait_for_timeout(800)
    pg.evaluate(SET, ["tf-goal", "edge"]); pg.wait_for_timeout(300)
    a = pg.evaluate(STAT); early = pg.evaluate(DRAWN)
    pg.evaluate(AGAIN); pg.wait_for_timeout(100)
    ok(pg.evaluate(STAT)["hits"] > a["hits"] and len(held) >= 1, f"Before the market file is in, the search is kept as usual ({len(held)} market requests waiting)")
    for r in held: r.continue_()
    pg.wait_for_timeout(2500)
    b = pg.evaluate(STAT); late = pg.evaluate(DRAWN)
    ok(b["clears"] > a["clears"] and b["misses"] > a["misses"], "When the market file arrives the Finder searches again (the earlier result is dropped)")
    ok(same(pg, "after the market file"), "After the market file arrives, the page equals a fresh search")
    ok(not pg.evaluate(STAT)["mismatch"], f"No kept result differed from a fresh one ({pg.evaluate(STAT)['mismatch'][:2]})")
    ok(not errs, f"No page errors with a late market file ({errs[:2]})")
    br.close()

print(f"\n{'OK' if not failures else 'FAILED'}: {len(failures)} failure(s)")
sys.exit(1 if failures else 0)
