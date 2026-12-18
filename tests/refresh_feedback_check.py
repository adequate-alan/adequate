"""Refresh scores reports its outcome (Alan, Dec 8): League → Standings → Playoff scenarios, League → Matchups; Update rosters on the league chip; Transactions Refresh.

The button acknowledges the press and then says what Sleeper did: "Refreshing…" with a spinner while the request is
out, "Scores updated" (green check) only when the week's scores really changed, "Already up to date" (neutral check)
when Sleeper answered with the same scores, "Refresh failed" (brick ×) when it didn't answer. The result holds about
two seconds (four for a failure), then the button returns to "Refresh scores".

Synthetic league, mocked Sleeper API, matchup requests held and answered by the test. Checks: each state's label and
data-fb; a second click while busy sends no second request; the screen-reader announcement; the button's width and
the Playoff rules button's position never change across states; focus stays on the button; the what-if picks and the
page's scroll position survive; a league switch while a request is out shows no stale result; reduced motion swaps
states with no transition; both themes at 1440 and 390; no page errors. SHOTS=dir saves screenshots.
Run from the repo root:  python3 tests/refresh_feedback_check.py
"""
import functools, http.server, json, os, re, socketserver, threading
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHOTS = os.environ.get("SHOTS")
failures = []
def ok(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond: failures.append(msg)

DIVS = {1: "Swamp", 2: "East", 3: "North"}
REC = {1: (8, 1, 1247.7, 2), 2: (7, 2, 1293.9, 3), 3: (5, 4, 1181.2, 3), 4: (5, 4, 1144.7, 3), 5: (5, 4, 1060.5, 2), 6: (4, 5, 1102.0, 1),
       7: (4, 5, 1150.4, 1), 8: (4, 5, 1099.9, 2), 9: (3, 6, 1180.0, 3), 10: (3, 6, 1050.1, 1), 11: (3, 6, 1123.3, 1), 12: (1, 8, 1067.5, 1)}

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

    def page(datas, theme="dark", width=1440, reduce=False):
        all_ = {x[0]["league_id"]: x for x in datas}; lid = datas[0][0]["league_id"]
        SL = {"source": "sleeper", "username": "u1", "userId": "u1", "displayName": "u1", "season": "2026",
              "leagues": [{"id": k, "name": v[0]["name"], "season": "2026", "status": "in_season", "format": ""} for k, v in all_.items()],
              "activeId": lid, "data": {k: {"league": v[0], "users": v[1], "rosters": v[2]} for k, v in all_.items()}, "view": "league"}
        st = {"pts": 0, "fail": False, "fail_all": False, "bump": 0, "tx": []}
        st["body"] = lambda lg_id, w: body_for(lg_id, w)
        def body_for(lg_id, w):
            ids = [r["roster_id"] for r in all_[lg_id][2]]
            rot = [ids[0]] + (ids[1:][-(w % (len(ids) - 1)):] + ids[1:][:-(w % (len(ids) - 1))] if w % (len(ids) - 1) else ids[1:])
            half = len(rot) // 2
            return [{"roster_id": rid, "matchup_id": k + 1, "points": st["pts"] if w == st.get("mxw", 10) else 0, "starters": []} for k in range(half) for rid in (rot[k], rot[-1 - k])]
        def answer(route, lg_id, w):
            if st["fail"]: return route.fulfill(status=500, body="oops")
            route.fulfill(status=200, content_type="application/json", body=json.dumps(body_for(lg_id, w)))
        def sleeper(route):
            path = route.request.url.split("/v1", 1)[-1].split("?")[0]
            mw = re.match(r"/league/(L\d)/matchups/(\d+)$", path)
            m = re.match(r"/league/(L\d)(/users|/rosters|/winners_bracket)?$", path)
            if m and m.group(1) not in all_: m = None
            if mw and mw.group(1) in all_:
                return answer(route, mw.group(1), int(mw.group(2)))
            body = []
            if m and m.group(2) == "/winners_bracket": return route.fulfill(status=404, body="null")
            elif re.match(r"/league/L\d/transactions/\d+$", path):
                if st["fail"]: return route.fulfill(status=500, body="oops")
                body = st["tx"] if path.endswith("/transactions/1") else []
            elif m and st["fail_all"] and m.group(2) == "/rosters": return route.fulfill(status=500, body="oops")
            elif m:
                body = all_[m.group(1)][{None: 0, "/users": 1, "/rosters": 2}[m.group(2)]]
                if m.group(2) == "/rosters" and st["bump"]: body = [dict(r, settings=dict(r["settings"], wins=r["settings"]["wins"] + st["bump"])) for r in body]
            elif path == "/state/nfl": body = {"season": "2026", "week": 10, "display_week": 10, "season_type": "regular"}
            elif path == "/user/u1/leagues/nfl/2026": body = [v[0] for v in all_.values()]
            route.fulfill(status=200, content_type="application/json", body=json.dumps(body))
        ctx = br.new_context(viewport={"width": width, "height": 900}, reduced_motion="reduce" if reduce else "no-preference")
        pg = ctx.new_page()
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.route("https://api.sleeper.app/**", sleeper)
        pg.route(re.compile(r"https://(sleepercdn\.com|a\.espncdn\.com|api\.sleeper\.com|api\.github\.com|fonts\..*|use\.typekit\.net)/.*"), lambda r: r.abort())
        # matchup requests can be held in the page and released by the test; every one is counted
        pg.add_init_script("""window.__mx = []; window.__held = []; const _f = window.fetch;
          window.fetch = (u, o) => { if (!String(u).includes('/matchups/')) return _f(u, o); window.__mx.push(String(u).split('/v1')[1]);
            return window.__hold ? new Promise(r => window.__held.push(() => r(_f(u, o)))) : _f(u, o); };
          window.__release = () => { window.__hold = false; const h = window.__held; window.__held = []; h.forEach(f => f()); };""")
        pg.add_init_script(f"if (!sessionStorage.getItem('t')) {{ sessionStorage.setItem('t', '1'); localStorage.clear(); localStorage.setItem('spm_sleeper', {json.dumps(json.dumps(SL))}); localStorage.setItem('spm_theme', '{theme}'); }}")
        pg.goto(f"http://127.0.0.1:{srv.server_address[1]}/#league"); pg.wait_for_timeout(1500)
        pg.click('[data-lsub="standings"]'); pg.wait_for_function("document.querySelector('.ps-strip b')", timeout=20000)
        pg.click('.st-view [data-ps-mode="scen"]'); pg.wait_for_selector(".ps-card", timeout=20000)
        return pg, st

    hold = lambda pg: pg.evaluate("window.__hold = true; window.__mx = []")
    release = lambda pg: pg.evaluate("window.__release()")

    BTN = "[data-ps-refresh]"
    state = lambda pg: pg.get_attribute(BTN, "data-fb")
    label = lambda pg: pg.evaluate("s => { const b = document.querySelector(s); const v = [...b.querySelectorAll('.fb-st')].find(x => getComputedStyle(x).visibility === 'visible'); return v ? v.textContent : ''; }", BTN)
    geom = lambda pg: pg.evaluate("""s => { const b = document.querySelector(s).getBoundingClientRect(), r = document.querySelector('[data-ps-rules]').getBoundingClientRect();
        return [Math.round(b.width * 10), Math.round(b.height * 10), Math.round(r.left * 10), Math.round((r.top + scrollY) * 10)]; }""", BTN)
    live = lambda pg: pg.evaluate("(document.getElementById('fb-live') || {}).textContent || ''")

    for theme, width in (("dark", 1440), ("light", 390)):
        tag = f"{theme} {width}"
        pg, st = page([league("L1", REC, DIVS), league("L2", REC, DIVS)], theme, width)
        ok(state(pg) == "idle" and label(pg) == "Refresh scores", f"{tag}: default reads Refresh scores ({state(pg)}, {label(pg)!r})")
        g0 = geom(pg)

        # what-if picks and scroll survive a refresh
        pg.click('[data-ps-mode="sim"]'); pg.wait_for_selector(".ps-pick")
        pg.locator(".ps-pick").first.click(); pg.wait_for_selector(".ps-pick.on", timeout=10000)
        pg.wait_for_function("!document.querySelector('.ps-busy')", timeout=20000)   # the pick shows at once now; wait for its answer, as before
        on0 = pg.locator(".ps-pick.on").count()
        pg.evaluate("window.scrollTo(0, 120)"); y0 = pg.evaluate("scrollY")

        # 1. busy, then unchanged
        hold(pg)
        pg.focus(BTN); pg.keyboard.press("Enter"); pg.wait_for_timeout(250)
        ok(state(pg) == "busy" and label(pg) == "Refreshing…" and pg.get_attribute(BTN, "aria-disabled") == "true", f"{tag}: busy reads Refreshing… ({state(pg)}, {label(pg)!r})")
        ok(pg.locator(f"{BTN} .fb-spin").count() == 1, f"{tag}: busy shows the spinner")
        g1 = geom(pg)
        pg.evaluate("s => { const b = document.querySelector(s); b.click(); b.click(); }", BTN); pg.wait_for_timeout(150)   # Playwright's own click waits out aria-disabled
        reqs = pg.evaluate("window.__mx"); ok(len(reqs) == 1, f"{tag}: clicks while busy send no second request ({reqs})")
        release(pg)
        pg.wait_for_function(f"document.querySelector('{BTN}').dataset.fb === 'same'", timeout=5000)
        pg.wait_for_timeout(200)
        ok(label(pg) == "Already up to date", f"{tag}: same scores read Already up to date ({label(pg)!r})")
        ok("no new scores" in live(pg), f"{tag}: announced to screen readers ({live(pg)!r})")
        ok("no new scores" in (pg.get_attribute(BTN, "title") or ""), f"{tag}: the explanation is on the button's title")
        g2 = geom(pg)
        ok(pg.evaluate("document.activeElement && document.activeElement.matches('[data-ps-refresh]')"), f"{tag}: focus stays on the button")
        ok(pg.locator(".ps-pick.on").count() == on0 and on0 >= 1, f"{tag}: what-if picks kept ({on0})")
        ok(abs(pg.evaluate("scrollY") - y0) <= 1, f"{tag}: scroll position kept ({y0} → {pg.evaluate('scrollY')})")
        if SHOTS: pg.locator(".ps-head-r").screenshot(path=f"{SHOTS}/refresh_same_{theme}_{width}.png")
        pg.wait_for_function(f"document.querySelector('{BTN}').dataset.fb === 'idle'", timeout=4000)
        pg.wait_for_timeout(200)
        ok(label(pg) == "Refresh scores", f"{tag}: back to Refresh scores after the hold")

        # 2. changed scores
        st["pts"] = 101.5
        pg.click(BTN); pg.wait_for_function(f"document.querySelector('{BTN}').dataset.fb === 'done'", timeout=5000); pg.wait_for_timeout(200)
        ok(label(pg) == "Scores updated" and pg.locator(f"{BTN} .fb-ok").count() == 1, f"{tag}: changed scores read Scores updated ({label(pg)!r})")
        ok("Scores updated" in live(pg), f"{tag}: update announced")
        g3 = geom(pg)
        if SHOTS: pg.locator(".ps-head-r").screenshot(path=f"{SHOTS}/refresh_done_{theme}_{width}.png")
        pg.wait_for_function(f"document.querySelector('{BTN}').dataset.fb === 'idle'", timeout=4000)
        # the same new scores again: not an update
        pg.click(BTN); pg.wait_for_function(f"document.querySelector('{BTN}').dataset.fb === 'same'", timeout=5000)
        ok(True, f"{tag}: the same new scores a second time read Already up to date")
        pg.wait_for_function(f"document.querySelector('{BTN}').dataset.fb === 'idle'", timeout=4000)

        # 3. failure
        st["fail"] = True
        pg.click(BTN); pg.wait_for_function(f"document.querySelector('{BTN}').dataset.fb === 'fail'", timeout=5000); pg.wait_for_timeout(200)
        ok(label(pg) == "Refresh failed" and pg.locator(f"{BTN} .fb-bad").count() == 1, f"{tag}: failure reads Refresh failed ({label(pg)!r})")
        ok("500" in live(pg) and "unchanged" in live(pg), f"{tag}: failure explained ({live(pg)!r})")
        ok(pg.locator(".ps-pick.on").count() == on0, f"{tag}: picks kept after a failure")
        g4 = geom(pg)
        if SHOTS: pg.locator(".ps-head-r").screenshot(path=f"{SHOTS}/refresh_fail_{theme}_{width}.png")
        pg.wait_for_timeout(2500)
        ok(state(pg) == "fail", f"{tag}: a failure stays readable longer than a success")
        pg.wait_for_function(f"document.querySelector('{BTN}').dataset.fb === 'idle'", timeout=4000)
        st["fail"] = False
        ok(g0 == g1 == g2 == g3 == g4, f"{tag}: no width change or shift in any state ({g0} {g1} {g2} {g3} {g4})")

        # 4. a league switch while a request is out shows no stale result
        hold(pg); pg.click(BTN); pg.wait_for_timeout(100)
        has_switch = pg.evaluate("(() => { document.getElementById('league-chip').click(); const b = document.querySelector('.lm-league[data-league=\"L2\"]'); if (b) b.click(); return !!b; })()")
        ok(has_switch, f"{tag}: switched to League L2 mid-request")
        pg.wait_for_timeout(600); release(pg); pg.wait_for_timeout(400)
        if pg.locator(BTN).count(): ok(state(pg) == "idle" and pg.get_attribute(BTN, "data-fb-key") == "ps-refresh|L2", f"{tag}: League L2's button shows no stale result ({state(pg)})")
        pg.context.close()

    # Matchups tab (F1, Dec 8): the same states; a failure keeps the matchups on screen; a week switch mid-request
    # shows no stale result on the other week's button
    MB = ".fb-btn[data-mx-refresh]"
    for theme, width in (("dark", 1440), ("light", 390)):
        tag = f"Matchups {theme} {width}"
        pg, st = page([league("L1", REC, DIVS)], theme, width)
        pg.click('[data-lsub="matchups"]'); pg.wait_for_selector(MB, timeout=20000); pg.wait_for_timeout(500)
        st["mxw"] = int(pg.evaluate("() => document.getElementById('mx-week').value"))   # the week Matchups opened on: the upcoming week once it is past the mock's week 10 (M12)
        mstate = lambda: pg.get_attribute(MB, "data-fb")
        mlabel = lambda: pg.evaluate("s => { const v = [...document.querySelector(s).querySelectorAll('.fb-st')].find(x => getComputedStyle(x).visibility === 'visible'); return v ? v.textContent : ''; }", MB)
        mgeom = lambda: pg.evaluate("s => { const b = document.querySelector(s).getBoundingClientRect(); return [Math.round(b.width * 10), Math.round(b.height * 10), Math.round(b.left * 10), Math.round((b.top + scrollY) * 10)]; }", MB)
        body0 = pg.inner_text(".mx-wrap")
        ok(mstate() == "idle" and mlabel() == "Refresh scores", f"{tag}: default reads Refresh scores")
        g0 = mgeom()
        hold(pg); pg.click(MB); pg.wait_for_timeout(200)
        ok(mstate() == "busy" and mlabel() == "Refreshing…", f"{tag}: busy reads Refreshing… ({mstate()})")
        pg.evaluate("s => { const b = document.querySelector(s); b.click(); b.click(); }", MB); pg.wait_for_timeout(150)
        reqs = pg.evaluate("window.__mx"); ok(len(reqs) == 1, f"{tag}: clicks while busy send no second request ({reqs})")
        g1 = mgeom(); release(pg)
        pg.wait_for_function(f"document.querySelector('{MB}').dataset.fb === 'same'", timeout=5000); pg.wait_for_timeout(200)
        ok(mlabel() == "Already up to date" and "no new scores" in live(pg), f"{tag}: same scores read Already up to date ({mlabel()!r})")
        g2 = mgeom()
        pg.wait_for_function(f"document.querySelector('{MB}').dataset.fb === 'idle'", timeout=4000)
        st["pts"] = 77.25
        pg.click(MB); pg.wait_for_function(f"document.querySelector('{MB}').dataset.fb === 'done'", timeout=5000); pg.wait_for_timeout(200)
        ok(mlabel() == "Scores updated", f"{tag}: changed scores read Scores updated ({mlabel()!r})")
        draw = pg.evaluate("s => { const b = document.querySelector(s); const r = b.querySelector('.fb-st[data-s=\"done\"] .fb-ring'), t = b.querySelector('.fb-st[data-s=\"done\"] .fb-tick'); return { ring: !!r, tick: !!t, names: [...b.querySelectorAll('.fb-st[data-s=\"done\"] *')].flatMap(e => e.getAnimations().map(a => a.animationName)), rm: matchMedia('(prefers-reduced-motion: reduce)').matches, off: r ? getComputedStyle(r).strokeDashoffset : null }; }", MB)
        ok(draw["ring"] and draw["tick"] and "fb-draw" in draw["names"] and float(str(draw["off"]).replace("px", "") or 1) < .02, f"{tag}: success draws the ring and the tick ({draw})")   # motion pattern 8 (Dec 18): the ring, then the tick
        ok("77.2" in pg.inner_text(".mx-wrap") or "77.3" in pg.inner_text(".mx-wrap"), f"{tag}: the new scores are on screen")
        g3 = mgeom(); body1 = pg.inner_text(".mx-wrap")
        pg.wait_for_function(f"document.querySelector('{MB}').dataset.fb === 'idle'", timeout=4000)
        st["fail"] = True
        pg.click(MB); pg.wait_for_function(f"document.querySelector('{MB}').dataset.fb === 'fail'", timeout=5000); pg.wait_for_timeout(200)
        ok(mlabel() == "Refresh failed" and "500" in live(pg), f"{tag}: failure reads Refresh failed ({live(pg)!r})")
        ok(not pg.evaluate("s => [...document.querySelector(s).querySelectorAll('*')].some(e => e.getAnimations().some(a => a.animationName === 'fb-draw'))", MB), f"{tag}: a failure never draws a check")
        ok(pg.locator(".mx-wrap .lg-error").count() == 0 and "77.2" in pg.inner_text(".mx-wrap") or "77.3" in pg.inner_text(".mx-wrap"), f"{tag}: a failed refresh keeps the matchups on screen")
        g4 = mgeom(); st["fail"] = False
        ok(g0 == g1 == g2 == g3 == g4, f"{tag}: no width change or shift ({g0} {g1} {g2} {g3} {g4})")
        if SHOTS: pg.locator(".mx-filters").screenshot(path=f"{SHOTS}/mx_fail_{theme}_{width}.png")
        pg.wait_for_function(f"document.querySelector('{MB}').dataset.fb === 'idle'", timeout=6000)
        # a week switch while the request is out: the other week's button stays idle
        hold(pg); pg.click(MB); pg.wait_for_timeout(100)
        pg.select_option("#mx-week", "9"); pg.wait_for_timeout(300); release(pg); pg.wait_for_timeout(500)
        ok(pg.get_attribute(MB, "data-fb") == "idle" and pg.get_attribute(MB, "data-fb-key").endswith("|9"), f"{tag}: Week 9's button shows no stale result")
    # Update rosters (F2, Dec 8): the league chip reports the outcome in place of the toasts
    for theme, width in (("dark", 1440), ("light", 390)):
        tag = f"Update rosters {theme} {width}"
        pg, st = page([league("L1", REC, DIVS)], theme, width)
        CH = "#league-chip"
        cstate = lambda: pg.get_attribute(CH, "data-fb")
        cgeom = lambda: pg.evaluate("() => { const b = document.getElementById('league-chip').getBoundingClientRect(); return [Math.round(b.width * 10), Math.round(b.height * 10)]; }")
        def update():
            pg.click(CH); pg.click('#league-menu [data-act="refresh"]')
        g0 = cgeom(); fmt0 = pg.inner_text("#lc-format-text")
        ok(cstate() == "idle" and fmt0, f"{tag}: chip idle with its format ({fmt0!r})")
        toasts = []
        pg.evaluate("() => { window.__toasts = []; new MutationObserver(() => { const t = document.getElementById('toast'); if (!t.hidden && t.textContent) window.__toasts.push(t.textContent); }).observe(document.getElementById('toast'), { childList: true, characterData: true, subtree: true, attributes: true }); }")
        update(); pg.wait_for_function("document.getElementById('league-chip').dataset.fb === 'same'", timeout=10000); pg.wait_for_timeout(200)
        ok("no roster changes" in live(pg) and pg.get_attribute(CH, "title").startswith("Already up to date"), f"{tag}: unchanged rosters read Already up to date ({live(pg)!r})")
        vis = pg.evaluate("() => [...document.querySelectorAll('#league-chip .fb-st')].filter(x => getComputedStyle(x).visibility === 'visible').map(x => x.dataset.s)")
        ok(vis == ["same", "same"], f"{tag}: label and icon both show the result ({vis})")
        g1 = cgeom()
        if SHOTS: pg.locator(".league-pick").screenshot(path=f"{SHOTS}/chip_same_{theme}_{width}.png")
        pg.wait_for_function("document.getElementById('league-chip').dataset.fb === 'idle'", timeout=4000)
        st["bump"] = 1
        update(); pg.wait_for_function("document.getElementById('league-chip').dataset.fb === 'done'", timeout=10000); pg.wait_for_timeout(200)
        ok("Rosters updated" in live(pg), f"{tag}: changed rosters read Rosters updated")
        g2 = cgeom()
        if SHOTS: pg.locator(".league-pick").screenshot(path=f"{SHOTS}/chip_done_{theme}_{width}.png")
        pg.wait_for_function("document.getElementById('league-chip').dataset.fb === 'idle'", timeout=4000)
        st["fail_all"] = True
        update(); pg.wait_for_function("document.getElementById('league-chip').dataset.fb === 'fail'", timeout=10000); pg.wait_for_timeout(200)
        ok("Update failed" in live(pg) and "unchanged" in live(pg), f"{tag}: failure reads Update failed ({live(pg)!r})")
        g3 = cgeom(); st["fail_all"] = False
        if SHOTS: pg.locator(".league-pick").screenshot(path=f"{SHOTS}/chip_fail_{theme}_{width}.png")
        ok(g0 == g1 == g2 == g3, f"{tag}: chip size unchanged ({g0} {g1} {g2} {g3})")
        ok(not pg.evaluate("window.__toasts"), f"{tag}: no toasts ({pg.evaluate('window.__toasts')})")
        pg.wait_for_function("document.getElementById('league-chip').dataset.fb === 'idle'", timeout=6000)
        ok(pg.inner_text("#lc-format-text") == fmt0 and pg.get_attribute(CH, "aria-disabled") is None, f"{tag}: back to its format, never aria-disabled")
    # Transactions Refresh (F3, Dec 8): new moves counted, unchanged, failed (the list stays)
    def fa(n): return {"transaction_id": f"t{n}", "type": "free_agent", "status": "complete", "leg": 1, "created": 1760000000000 + n, "status_updated": 1760000000000 + n,
                       "roster_ids": [1], "adds": {"4046": 1}, "drops": None, "settings": None, "metadata": None, "draft_picks": [], "waiver_budget": []}
    for theme, width in (("dark", 1440), ("light", 390)):
        tag = f"Transactions {theme} {width}"
        pg, st = page([league("L1", REC, DIVS)], theme, width)
        st["tx"] = [fa(1)]
        pg.click('[data-lsub="tx"]'); TB = ".fb-btn[data-th-refresh]"; pg.wait_for_selector(TB, timeout=20000); pg.wait_for_timeout(800)
        tstate = lambda: pg.get_attribute(TB, "data-fb")
        tlabel = lambda: pg.evaluate("s => { const v = [...document.querySelector(s).querySelectorAll('.fb-st')].find(x => getComputedStyle(x).visibility === 'visible'); return v ? v.textContent : ''; }", TB)
        tgeom = lambda: pg.evaluate("s => { const b = document.querySelector(s).getBoundingClientRect(); return [Math.round(b.width * 10), Math.round(b.height * 10)]; }", TB)
        ok(tstate() == "idle" and tlabel() == "Refresh", f"{tag}: default reads Refresh ({tlabel()!r})")
        g0 = tgeom()
        pg.click(TB); pg.wait_for_function(f"document.querySelector('{TB}').dataset.fb === 'same'", timeout=10000); pg.wait_for_timeout(200)
        ok(tlabel() == "Already up to date" and "no new moves" in live(pg), f"{tag}: no new moves read Already up to date ({tlabel()!r})")
        g1 = tgeom()
        pg.wait_for_function(f"document.querySelector('{TB}').dataset.fb === 'idle'", timeout=4000)
        st["tx"] = [fa(1), fa(2), fa(3)]
        pg.click(TB); pg.wait_for_function(f"document.querySelector('{TB}').dataset.fb === 'done'", timeout=10000); pg.wait_for_timeout(200)
        ok(tlabel() == "2 new moves" and "2 new moves" in live(pg), f"{tag}: new moves counted ({tlabel()!r})")
        g2 = tgeom()
        if SHOTS: pg.locator(".tx-filters").screenshot(path=f"{SHOTS}/tx_done_{theme}_{width}.png")
        pg.wait_for_function(f"document.querySelector('{TB}').dataset.fb === 'idle'", timeout=4000); pg.wait_for_timeout(200)
        ok(tlabel() == "Refresh", f"{tag}: back to Refresh")
        st["fail"] = True
        pg.click(TB); pg.wait_for_function(f"document.querySelector('{TB}').dataset.fb === 'fail'", timeout=20000); pg.wait_for_timeout(200)
        ok(tlabel() == "Refresh failed" and "unchanged" in live(pg), f"{tag}: failure reads Refresh failed ({live(pg)!r})")
        ok(pg.locator(".tx-wrap .lg-error").count() == 0, f"{tag}: a failed refresh keeps the list on screen")
        g3 = tgeom(); st["fail"] = False
        ok(g0 == g1 == g2 == g3, f"{tag}: no width change ({g0} {g1} {g2} {g3})")
        pg.context.close()

    # reduced motion: states still change, nothing transitions or spins
    pg, st = page([league("L1", REC, DIVS)], "dark", 1440, reduce=True)
    hold(pg); pg.click(BTN); pg.wait_for_timeout(100)
    dur = pg.evaluate("[...document.querySelectorAll('[data-ps-refresh] .fb-st, [data-ps-refresh] .fb-spin')].map(e => getComputedStyle(e).transitionDuration + '/' + getComputedStyle(e).animationName)")
    ok(state(pg) == "busy" and all(d.split("/")[0].split(",")[0].strip() in ("0s",) for d in dur) and not any("fb-spin" in d for d in dur), f"reduced motion: busy shown with no transition or spin ({dur})")
    st["pts"] = 88.0; release(pg)   # a week's scores changed
    pg.wait_for_function(f"document.querySelector('{BTN}').dataset.fb !== 'busy'", timeout=5000)
    ok(state(pg) in ("done", "same"), f"reduced motion: the result still shows ({state(pg)})")
    pg.context.close()

    ok(not errs, f"no page errors ({errs[:3]})")
    br.close()

print(f"\n{len(failures)} failed" if failures else "\nall passed")
raise SystemExit(1 if failures else 0)
