"""Header navigation for every visitor (UI/UX audit Dec 8, C1 and M17).

C1: without a league the header used to squeeze the tabs ("Trade Calculato…" cut at 1440, only "Ra" at 1100) and My
Team, League and Trade Finder were hidden until a league was connected. Now all five tabs are always in the nav and fit
at every width from 320 to 1920 (with or without a league); the format chip is short below 1760px, with the full
format in its tooltip and accessible name; "Last updated" leaves the header only between 1100 and 1499px (the board's
rail shows it); Connect league is a sentence-case primary button. A league tab opened without a league shows what it
does and a Connect button (which opens the connect dialog), and swaps to the real panel once a league is connected.
M17: at 320px the Rankings board fits its box, so the value is never clipped.

Synthetic league, mocked Sleeper API. Both themes. No page errors. SHOTS=dir saves screenshots.
Run from the repo root:  python3 tests/nav_check.py
"""
import functools, http.server, json, os, re, socketserver, threading
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHOTS = os.environ.get("SHOTS")
failures = []
def ok(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond: failures.append(msg)

def league(lid="L1"):
    rosters = [{"roster_id": i, "owner_id": "u1" if i == 1 else f"o{i}", "co_owners": [], "players": [], "starters": [], "reserve": [], "taxi": [],
                "settings": {"wins": 13 - i, "losses": i - 1, "ties": 0, "fpts": 1200 - i * 10, "fpts_decimal": 0, "fpts_against": 1100}} for i in range(1, 13)]
    users = [{"user_id": r["owner_id"], "display_name": r["owner_id"], "metadata": {"team_name": f"Team {r['roster_id']}"}, "avatar": ""} for r in rosters]
    lg = {"league_id": lid, "name": "A Long Synthetic League Name", "season": "2026", "status": "in_season", "total_rosters": 12, "metadata": {},
          "roster_positions": ["QB", "RB", "RB", "WR", "WR", "WR", "TE", "FLEX", "SUPER_FLEX"] + ["BN"] * 6,
          "scoring_settings": {"rec": 1, "bonus_rec_te": 0.5, "pass_td": 4, "pass_yd": 0.04, "rush_yd": 0.1, "rec_yd": 0.1, "rush_td": 6, "rec_td": 6},
          "settings": {"num_teams": 12, "type": 0, "playoff_teams": 6, "playoff_week_start": 15, "divisions": 0, "leg": 14}}
    return [lg, users, rosters]

class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
srv = socketserver.TCPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=ROOT)); threading.Thread(target=srv.serve_forever, daemon=True).start()

NAV = """() => { const t = document.querySelector('.masthead .tabs'), w = innerWidth;
  const tabs = [...t.querySelectorAll('.tab')];
  return { sw: t.scrollWidth, cw: t.clientWidth, doc: document.documentElement.scrollWidth,
    shown: tabs.filter(b => !b.hidden && getComputedStyle(b).display !== 'none').length,
    out: tabs.filter(b => { const r = b.getBoundingClientRect(); return r.right > w + 0.5 || r.left < -0.5; }).map(b => b.textContent.trim()),
    mast: document.querySelector('.masthead').offsetHeight,
    meta: getComputedStyle(document.getElementById('meta')).display !== 'none' && !document.getElementById('meta').hidden && !!document.getElementById('meta').textContent };
}"""

with sync_playwright() as p:
    kw = {"executable_path": os.environ["CHROMIUM"]} if os.environ.get("CHROMIUM") else {}
    br = p.chromium.launch(**kw); errs = []
    data = league()

    def sleeper(route):
        path = route.request.url.split("/v1", 1)[-1].split("?")[0]
        m = re.match(r"/league/L1(/users|/rosters)?$", path)
        body = []
        if m: body = data[{None: 0, "/users": 1, "/rosters": 2}[m.group(1)]]
        elif path == "/state/nfl": body = {"season": "2026", "week": 14, "display_week": 14, "season_type": "regular"}
        elif path == "/user/u1/leagues/nfl/2026": body = [data[0]]
        elif re.match(r"/league/L1/winners_bracket$", path): return route.fulfill(status=404, body="null")
        route.fulfill(status=200, content_type="application/json", body=json.dumps(body))

    def page(width, theme="dark", with_league=False, hash="#rankings"):
        ctx = br.new_context(viewport={"width": width, "height": 900}, is_mobile=width <= 760, has_touch=width <= 760)
        pg = ctx.new_page()
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.route("https://api.sleeper.app/**", sleeper)
        pg.route(re.compile(r"https://(sleepercdn\.com|a\.espncdn\.com|api\.sleeper\.com|api\.github\.com|fonts\..*|use\.typekit\.net)/.*"), lambda r: r.abort())
        SL = {"source": "sleeper", "username": "u1", "userId": "u1", "displayName": "u1", "season": "2026",
              "leagues": [{"id": "L1", "name": data[0]["name"], "season": "2026", "status": "in_season", "format": ""}],
              "activeId": "L1", "data": {"L1": {"league": data[0], "users": data[1], "rosters": data[2]}}, "view": "league"}
        init = f"localStorage.setItem('spm_sleeper', {json.dumps(json.dumps(SL))});" if with_league else ""
        pg.add_init_script(f"if (!sessionStorage.getItem('t')) {{ sessionStorage.setItem('t', '1'); localStorage.clear(); {init} localStorage.setItem('spm_theme', '{theme}'); }}")
        pg.goto(f"http://127.0.0.1:{srv.server_address[1]}/{hash}"); pg.wait_for_timeout(900)
        return pg

    # every width, with and without a league: all five tabs present, inside the screen, the tab row not scrolling
    for lg in (False, True):
        for w in (320, 360, 390, 430, 600, 768, 1024, 1099, 1100, 1180, 1280, 1366, 1440, 1499, 1500, 1600, 1760, 1920):
            pg = page(w, "dark" if w % 2 == 0 else "light", lg)
            n = pg.evaluate(NAV)
            tag = f"{'league' if lg else 'no league'} {w}px"
            ok(n["shown"] == 5 and not n["out"] and n["sw"] <= n["cw"] + 1 and n["doc"] <= w, f"{tag}: five tabs fit ({n['sw']}/{n['cw']}, off screen {n['out']}, page {n['doc']})")
            if w >= 1100: ok(n["mast"] <= 62, f"{tag}: the header stays one line ({n['mast']}px)")
            if not lg:
                want_meta = not (1100 <= w <= 1499)
                ok(n["meta"] == want_meta, f"{tag}: Last updated {'shown' if want_meta else 'left to the rail'} ({n['meta']})")
            if w == 320:
                b = pg.evaluate("() => { const t = document.querySelector('#panel-rankings .table-scroll'); const n = document.querySelector('#rank-body tr.player .valbar .num'); const r = t.getBoundingClientRect(), q = n.getBoundingClientRect(); return [t.scrollWidth, t.clientWidth, q.right <= r.right + 0.5, n.textContent]; }")
                ok(b[0] <= b[1] and b[2], f"{tag}: M17 the board fits and the value is whole ({b})")
            if SHOTS and w in (320, 390, 1100, 1440, 1920):
                os.makedirs(SHOTS, exist_ok=True); pg.screenshot(path=os.path.join(SHOTS, f"nav_{'L' if lg else 'N'}_{w}.png"), clip={"x": 0, "y": 0, "width": w, "height": 200})
            pg.context.close()

    # the format chip and Connect league without a league
    pg = page(1440)
    chip = pg.evaluate("() => { const c = document.getElementById('fmt-chip'); return [c.getAttribute('aria-label'), c.title, document.getElementById('fc-short').textContent, getComputedStyle(document.getElementById('fc-short')).display]; }")
    ok(chip[2] == "12T · SF · PPR · TE+" and chip[3] != "none", f"short format shown at 1440 ({chip[2]!r})")
    ok("12-Team · Superflex · Full PPR · TE Premium +" in (chip[0] or "") and "12-Team" in chip[1], f"full format kept in the chip's name and tooltip ({chip[0]!r})")
    cb = pg.evaluate("() => { const b = document.getElementById('sl-connect'), s = getComputedStyle(b); return [b.textContent, s.textTransform, b.classList.contains('primary')]; }")
    ok(cb == ["Connect league", "none", True], f"Connect league is a sentence-case primary button ({cb})")
    pg.click("#fmt-chip"); pg.wait_for_timeout(300)
    ok(pg.evaluate("() => [...document.querySelectorAll('dialog[open]')].length > 0"), "the format chip still opens League settings")
    pg.context.close()

    # a league tab without a league: what it does + Connect; tabs stay selected; the hash keeps the tab
    for w, theme in ((1440, "dark"), (390, "light")):
        pg = page(w, theme)
        for t, word in (("myteam", "team"), ("league", "league"), ("finder", "trades")):
            pg.click("#tab-" + t); pg.wait_for_timeout(150)
            s = pg.evaluate("t => ({ nl: !document.getElementById('panel-noleague').hidden, title: document.getElementById('nl-title').textContent, real: !document.getElementById('panel-' + t).hidden, sel: document.querySelector('.masthead .tab[aria-selected=true]').id, ctl: document.getElementById('tab-' + t).getAttribute('aria-controls'), lab: document.getElementById('panel-noleague').getAttribute('aria-labelledby'), hash: location.hash })", t)
            ok(s["nl"] and not s["real"] and word in s["title"] and s["sel"] == "tab-" + t and s["ctl"] == "panel-noleague" and s["lab"] == "tab-" + t and s["hash"] == "#" + t,
               f"{theme} {w}: {t} without a league explains itself and offers Connect ({s['title']!r})")
        if SHOTS: pg.screenshot(path=os.path.join(SHOTS, f"nav_noleague_{w}_{theme}.png"))
        pg.click("#nl-connect"); pg.wait_for_timeout(300)
        ok(pg.evaluate("() => !!document.querySelector('#import-dialog[open]')"), f"{theme} {w}: the panel's Connect league opens the connect dialog")
        pg.context.close()

    pg = page(1440, hash="#finder")
    ok(pg.evaluate("() => !document.getElementById('panel-noleague').hidden && document.getElementById('tab-finder').getAttribute('aria-selected') === 'true'"), "an old #finder link without a league opens the Trade Finder explanation")
    pg.context.close()

    # with a league: the real panels, never the explanation
    pg = page(1440, with_league=True, hash="#league")
    for t in ("league", "myteam", "finder", "trade", "rankings"):
        pg.click("#tab-" + t); pg.wait_for_timeout(250)
        ok(pg.evaluate("t => document.getElementById('panel-noleague').hidden && !document.getElementById('panel-' + t).hidden", t), f"with a league: {t} opens its own panel")
    pg.context.close()

    # connecting while the explanation is open swaps in the real panel (the league arrives in storage from another tab)
    pg = page(1440, hash="#league")
    SL = {"source": "sleeper", "username": "u1", "userId": "u1", "displayName": "u1", "season": "2026",
          "leagues": [{"id": "L1", "name": data[0]["name"], "season": "2026", "status": "in_season", "format": ""}],
          "activeId": "L1", "data": {"L1": {"league": data[0], "users": data[1], "rosters": data[2]}}, "view": "league"}
    pg.evaluate(f"localStorage.setItem('spm_sleeper', {json.dumps(json.dumps(SL))})"); pg.reload(); pg.wait_for_timeout(900)
    ok(pg.evaluate("() => document.getElementById('panel-noleague').hidden && !document.getElementById('panel-league').hidden"), "after connecting, League shows the league")
    pg.context.close()

    ok(not errs, f"no page errors ({errs[:3]})")
    br.close()

print(f"\n{len(failures)} failed" if failures else "\nall passed")
raise SystemExit(1 if failures else 0)
