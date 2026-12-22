"""Header navigation for every visitor (UI/UX audit Dec 8, C1 and M17).

C1: without a league the header used to squeeze the tabs ("Trade Calculato…" cut at 1440, only "Ra" at 1100) and My
Team, League and Trade Finder were hidden until a league was connected. Now all five tabs are always in the nav; the
format chip is short below 1760px, with the full format in its tooltip, its accessible name and (on touch) the League
settings dialog it opens; "Updated Dec 7" stays in the header; Connect league is a sentence-case primary button. A
league tab opened without a league shows what it does and a Connect button, and swaps to the real panel once a
league is connected (live, no reload) or back to the explanation when it is disconnected.
M17: at 320px the Rankings board fits its box, so the value is never clipped.

Coverage (sampled, not every pixel): every CSS breakpoint boundary the header and board use (340/341, 359/360,
400/401, 430/431, 760/761, 1099/1100, 1199/1200, 1279/1280, 1499/1500, 1759/1760) plus 320, 390, 600, 1024,
1440 and 1920, each with and without a league, a long league name with a long scoring format, and the signed-in
owner, in both themes. Fonts and photos from other hosts are blocked here (the header uses the fallback font). REAL_FONTS=1 loads the
real Proxima Nova and Archivo instead (it needs use.typekit.net and the Google Fonts hosts reachable), and FIT_ONLY=1
runs the width sweep alone: REAL_FONTS=1 FIT_ONLY=1 python3 tests/nav_check.py.

Synthetic leagues, mocked Sleeper API. No page errors. SHOTS=dir saves screenshots.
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

def league(lid, name, long_fmt=False):
    rosters = [{"roster_id": i, "owner_id": "u1" if i == 1 else f"o{i}", "co_owners": [], "players": [], "starters": [], "reserve": [], "taxi": [],
                "settings": {"wins": 13 - i, "losses": i - 1, "ties": 0, "fpts": 1200 - i * 10, "fpts_decimal": 0, "fpts_against": 1100}} for i in range(1, 13)]
    users = [{"user_id": r["owner_id"], "display_name": r["owner_id"], "metadata": {"team_name": f"Team {r['roster_id']}"}, "avatar": ""} for r in rosters]
    sc = {"rec": 1, "bonus_rec_te": 0.5, "pass_td": 4, "pass_yd": 0.04, "rush_yd": 0.1, "rec_yd": 0.1, "rush_td": 6, "rec_td": 6}
    if long_fmt: sc.update({"bonus_rec_te": 1.5, "pass_td": 6, "rush_fd": 0.5, "rec_fd": 0.5})
    lg = {"league_id": lid, "name": name, "season": "2026", "status": "in_season", "total_rosters": 12, "metadata": {},
          "roster_positions": ["QB", "RB", "RB", "WR", "WR", "WR", "TE", "FLEX", "SUPER_FLEX"] + ["BN"] * 6, "scoring_settings": sc,
          "settings": {"num_teams": 12, "type": 2 if long_fmt else 0, "playoff_teams": 6, "playoff_week_start": 15, "divisions": 0, "leg": 14}}
    return [lg, users, rosters]
LEAGUES = {"L1": league("L1", "A Long Synthetic League Name"),
           "L2": league("L2", "The Extremely Long Dynasty League Name Of Champions 2026", long_fmt=True)}
def sl_state(lid):
    return {"source": "sleeper", "username": "u1", "userId": "u1", "displayName": "u1", "season": "2026",
            "leagues": [{"id": k, "name": v[0]["name"], "season": "2026", "status": "in_season", "format": ""} for k, v in LEAGUES.items()],
            "activeId": lid, "data": {lid: {"league": LEAGUES[lid][0], "users": LEAGUES[lid][1], "rosters": LEAGUES[lid][2]}}, "view": "league"}

class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
srv = socketserver.TCPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=ROOT)); threading.Thread(target=srv.serve_forever, daemon=True).start()

NAV = """() => { const t = document.querySelector('.masthead .tabs'), w = innerWidth;
  const tabs = [...t.querySelectorAll('.tab')], m = document.getElementById('meta');
  return { sw: t.scrollWidth, cw: t.clientWidth, doc: document.documentElement.scrollWidth,
    shown: tabs.filter(b => !b.hidden && getComputedStyle(b).display !== 'none').length,
    out: tabs.filter(b => { const r = b.getBoundingClientRect(); return r.right > w + 0.5 || r.left < -0.5; }).map(b => b.textContent.trim()),
    mast: document.querySelector('.masthead').offsetHeight,
    right: Math.max(...[...document.querySelectorAll('.mast-right > *')].filter(e => getComputedStyle(e).display !== 'none' && e.tagName !== 'SCRIPT').map(e => e.getBoundingClientRect().right)),
    meta: getComputedStyle(m).display !== 'none' && !m.hidden && /^Updated /.test(m.textContent) && m.scrollWidth <= m.clientWidth + 1 ? m.textContent : '' };
}"""
REAL_FONTS = os.environ.get("REAL_FONTS") == "1"   # load Proxima Nova (Adobe Fonts) and Archivo; needs those hosts reachable
FIT_ONLY = os.environ.get("FIT_ONLY") == "1"       # the width sweep alone
WIDTHS = (320, 340, 341, 359, 360, 390, 400, 401, 430, 431, 600, 760, 761, 1024, 1099, 1100, 1199, 1200, 1279, 1280, 1440, 1499, 1500, 1759, 1760, 1920)

with sync_playwright() as p:
    kw = {"executable_path": os.environ["CHROMIUM"]} if os.environ.get("CHROMIUM") else {}
    br = p.chromium.launch(**kw); errs = []

    def sleeper(route):
        path = route.request.url.split("/v1", 1)[-1].split("?")[0]
        m = re.match(r"/league/(L\d)(/users|/rosters)?$", path)
        body = []
        if m and m.group(1) in LEAGUES: body = LEAGUES[m.group(1)][{None: 0, "/users": 1, "/rosters": 2}[m.group(2)]]
        elif path == "/state/nfl": body = {"season": "2026", "week": 14, "display_week": 14, "season_type": "regular"}
        elif re.match(r"/user/[^/]+/leagues/nfl/2026$", path): body = [v[0] for v in LEAGUES.values()]
        elif re.match(r"/user/[^/]+$", path): body = {"user_id": "u1", "username": "u1", "display_name": "u1"}
        elif re.match(r"/league/L\d/winners_bracket$", path): return route.fulfill(status=404, body="null")
        route.fulfill(status=200, content_type="application/json", body=json.dumps(body))

    def page(width, theme="dark", lid=None, hash="#rankings", owner=False):
        ctx = br.new_context(viewport={"width": width, "height": 900}, is_mobile=width <= 760, has_touch=width <= 760)
        pg = ctx.new_page()
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.route("https://api.sleeper.app/**", sleeper)
        if REAL_FONTS:   # the kit serves only the live site's address, so font requests carry its referer
            pg.route(re.compile(r"https://(fonts\.googleapis\.com|fonts\.gstatic\.com|use\.typekit\.net|p\.typekit\.net)/.*"),
                     lambda r: r.continue_(headers={**r.request.headers, "referer": "https://adequate-alan.github.io/adequate/"}))
        pg.route(re.compile(r"https://(sleepercdn\.com|a\.espncdn\.com|api\.sleeper\.com|api\.github\.com" + ("" if REAL_FONTS else r"|fonts\..*|use\.typekit\.net") + r")/.*"), lambda r: r.abort())
        init = f"localStorage.setItem('spm_sleeper', {json.dumps(json.dumps(sl_state(lid)))});" if lid else ""
        if owner: init += "localStorage.setItem('spm_editor_token', 'test-token');"
        pg.add_init_script(f"if (!sessionStorage.getItem('t')) {{ sessionStorage.setItem('t', '1'); localStorage.clear(); {init} localStorage.setItem('spm_theme', '{theme}'); }}")
        pg.goto(f"http://127.0.0.1:{srv.server_address[1]}/{hash}"); pg.wait_for_timeout(900)
        if REAL_FONTS:
            f = pg.evaluate("async () => { await document.fonts.ready; return [...document.fonts].filter(x => x.status === 'loaded').map(x => x.family + ' ' + x.weight); }")
            ok(any(x.startswith("proxima-nova") for x in f) and any(x.startswith("Archivo") for x in f), f"{width}px: Proxima Nova and Archivo loaded ({f})")
        return pg

    def theme_to(pg, t):
        if pg.evaluate("document.documentElement.dataset.theme") != t: pg.click("#theme-toggle"); pg.wait_for_timeout(250)

    # every breakpoint boundary, no league / a league / a long name with a long format; both themes on each page
    # one page per league and device class (touch phones / desktop), resized through the widths: media queries follow
    # the viewport, and a fresh page per width added minutes without covering more
    for lid in (None, "L1", "L2"):
        pg = None
        for w in WIDTHS:
            if pg is None or (w <= 760) != (pg.viewport_size["width"] <= 760):
                if pg: pg.context.close()
                pg = page(w, "dark", lid)
            else:
                pg.set_viewport_size({"width": w, "height": 900}); pg.wait_for_timeout(120)
            tag = f"{'no league' if not lid else 'long league + long format' if lid == 'L2' else 'league'} {w}px"
            for t in ("dark", "light"):
                theme_to(pg, t)
                n = pg.evaluate(NAV)
                ok(n["shown"] == 5 and not n["out"] and n["sw"] <= n["cw"] + 1 and n["doc"] <= w and n["right"] <= w + 0.5,
                   f"{tag} {t}: five tabs fit and the header stays on screen ({n['sw']}/{n['cw']}, off screen {n['out']}, right edge {round(n['right'])}, page {n['doc']})")
                if w >= 1100: ok(n["mast"] <= 62, f"{tag} {t}: the header stays one line ({n['mast']}px)")
                if not lid: ok(bool(n["meta"]), f"{tag} {t}: \"Updated\" shows in full in the header ({n['meta']!r})")
            if w == 320:
                b = pg.evaluate("() => { const t = document.querySelector('#panel-rankings .table-scroll'); const n = document.querySelector('#rank-body tr.player .valbar .num'); const r = t.getBoundingClientRect(), q = n.getBoundingClientRect(); return [t.scrollWidth, t.clientWidth, q.right <= r.right + 0.5, n.textContent]; }")
                ok(b[0] <= b[1] and b[2], f"{tag}: M17 the board fits and the value is whole ({b})")
            if SHOTS and w in (320, 390, 1100, 1280, 1440, 1920):
                os.makedirs(SHOTS, exist_ok=True); pg.screenshot(path=os.path.join(SHOTS, f"nav_{lid or 'N'}_{w}.png"), clip={"x": 0, "y": 0, "width": w, "height": 200})
        pg.context.close()

    if FIT_ONLY:
        br.close(); srv.shutdown()
        print(f"\n{len(failures)} failed" if failures else "\nall passed"); raise SystemExit(1 if failures else 0)
    # the format chip and Connect league without a league
    pg = page(1440)
    chip = pg.evaluate("() => { const c = document.getElementById('fmt-chip'); return [c.getAttribute('aria-label'), c.title, document.getElementById('fc-short').textContent, getComputedStyle(document.getElementById('fc-short')).display, document.getElementById('meta').title]; }")
    ok(chip[2] == "12T · SF · PPR · TE+" and chip[3] != "none", f"short format shown at 1440 ({chip[2]!r})")
    ok("12-Team · Superflex · Full PPR · TE Premium +" in (chip[0] or "") and chip[0].startswith("Format 12T") and "12-Team" in chip[1], f"full format in the chip's accessible name (which starts with its visible text) and tooltip ({chip[0]!r})")
    ok(re.match(r"AM SF PPR TE\+ rankings last published [A-Z][a-z]{2} \d{1,2}, \d{4}, \d{1,2}:\d{2} [AP]M$", chip[4]), f"Updated's tooltip names the board and has the full publish date ({chip[4]!r})")
    cb = pg.evaluate("() => { const b = document.getElementById('sl-connect'), s = getComputedStyle(b); return [b.textContent, s.textTransform, b.classList.contains('primary')]; }")
    ok(cb == ["Connect league", "none", True], f"Connect league is a sentence-case primary button ({cb})")
    pg.context.close()
    # on touch the full format is one tap away: the chip opens League settings, whose summary spells it out
    pg = page(390, "light")
    pg.tap("#fmt-chip"); pg.wait_for_timeout(300)
    summ = pg.evaluate("() => document.querySelector('#fmt-dialog[open]') ? document.getElementById('fmt-summary').textContent : ''")
    ok("12-Team · Superflex · Full PPR · TE Premium +" in summ, f"390 touch: tapping the format chip shows the full format ({summ[:80]!r})")
    pg.context.close()

    # a league tab without a league: what it does + Connect; tabs stay selected; the hash keeps the tab
    for w, theme in ((1440, "dark"), (390, "light")):
        pg = page(w, theme)
        for t, word in (("myteam", "My Team shows"), ("league", "League has"), ("finder", "Trade Finder builds")):
            pg.click("#tab-" + t); pg.wait_for_timeout(150)
            s = pg.evaluate("t => ({ nl: !document.getElementById('panel-noleague').hidden, title: document.getElementById('nl-title').textContent, about: document.getElementById('nl-what').textContent, real: !document.getElementById('panel-' + t).hidden, sel: document.querySelector('.masthead .tab[aria-selected=true]').id, ctl: document.getElementById('tab-' + t).getAttribute('aria-controls'), lab: document.getElementById('panel-noleague').getAttribute('aria-labelledby'), hash: location.hash })", t)
            ok(s["nl"] and not s["real"] and s["title"] == "Connect your league" and word in s["about"] and s["sel"] == "tab-" + t and s["ctl"] == "panel-noleague" and s["lab"] == "tab-" + t and s["hash"] == "#" + t,
               f"{theme} {w}: {t} without a league explains itself and offers Connect ({s['title']!r}: {s['about'][:40]!r})")
        if SHOTS: pg.screenshot(path=os.path.join(SHOTS, f"nav_noleague_{w}_{theme}.png"))
        pg.context.close()

    pg = page(1440, hash="#finder")
    ok(pg.evaluate("() => !document.getElementById('panel-noleague').hidden && document.getElementById('tab-finder').getAttribute('aria-selected') === 'true'"), "an old #finder link without a league opens the Trade Finder explanation")
    pg.context.close()

    # the real connect flow from each locked tab, no reload: Connect league → Sleeper → username → league
    for t in ("myteam", "league", "finder"):
        for w in (1440, 390):
            pg = page(w, "dark" if w > 500 else "light", hash="#" + t)
            pg.evaluate("window.__noReload = 1")
            pg.click("#nl-connect"); pg.wait_for_selector("#import-dialog[open]", timeout=5000)
            pg.click('#import-dialog [data-src="sleeper"]'); pg.wait_for_selector("#sd-username", state="visible", timeout=5000)
            pg.fill("#sd-username", "u1"); pg.press("#sd-username", "Enter")
            pg.wait_for_selector("#sd-leagues [data-league='L1']", timeout=10000)
            pg.click("#sd-leagues [data-league='L1']")
            try: pg.wait_for_function("t => document.getElementById('panel-noleague').hidden && !document.getElementById('panel-' + t).hidden", arg=t, timeout=10000)
            except Exception: pass
            s = pg.evaluate("t => ({ same: window.__noReload === 1, nl: !document.getElementById('panel-noleague').hidden, real: !document.getElementById('panel-' + t).hidden, sel: document.querySelector('.masthead .tab[aria-selected=true]').id, ctl: document.getElementById('tab-' + t).getAttribute('aria-controls'), chip: !document.getElementById('league-pick').hidden, text: document.getElementById('panel-' + t).innerText.trim().length })", t)
            ok(s["same"] and not s["nl"] and s["real"] and s["sel"] == "tab-" + t and s["ctl"] == "panel-" + t and s["chip"] and s["text"] > 0,
               f"{w}px: connecting from the {t} explanation shows {t} itself, same page, no reload ({s})")
            n = pg.evaluate(NAV)
            ok(n["shown"] == 5 and n["sw"] <= n["cw"] + 1 and n["doc"] <= w, f"{w}px: after connecting from {t}, the tabs still fit")
            # disconnect while that tab is open: back to its explanation, the tab still selected
            pg.click("#league-chip"); pg.wait_for_selector('#league-menu [data-act="disconnect"]', state="visible", timeout=5000)
            pg.click('#league-menu [data-act="disconnect"]'); pg.wait_for_timeout(500)
            dlg = pg.locator("dialog[open] .btn.primary, dialog[open] .btn.danger")
            if pg.evaluate("() => !!document.querySelector('dialog[open]')") and dlg.count(): dlg.first.click(); pg.wait_for_timeout(400)
            s = pg.evaluate("t => ({ same: window.__noReload === 1, nl: !document.getElementById('panel-noleague').hidden, real: !document.getElementById('panel-' + t).hidden, sel: document.querySelector('.masthead .tab[aria-selected=true]').id, connect: !document.getElementById('sl-connect').hidden })", t)
            ok(s["same"] and s["nl"] and not s["real"] and s["sel"] == "tab-" + t and s["connect"], f"{w}px: disconnecting while on {t} shows its explanation again, the tab still selected ({s})")
            pg.context.close()

    # with a league: the real panels, never the explanation
    pg = page(1440, lid="L1", hash="#league")
    for t in ("league", "myteam", "finder", "trade", "rankings"):
        pg.click("#tab-" + t); pg.wait_for_timeout(250)
        ok(pg.evaluate("t => document.getElementById('panel-noleague').hidden && !document.getElementById('panel-' + t).hidden", t), f"with a league: {t} opens its own panel")
    pg.context.close()

    # the signed-in owner: the editor and its controls, the header and every tab, with and without a league
    for lid in (None, "L1"):
        for w in (1100, 1280, 1440, 390):
            pg = page(w, lid=lid, owner=True)
            n = pg.evaluate(NAV)
            ed = pg.evaluate("() => { const b = document.getElementById('editor-bar'); return !!b && !b.hidden && getComputedStyle(b).display !== 'none' && b.getBoundingClientRect().height > 0; }")
            ok(n["shown"] == 5 and n["sw"] <= n["cw"] + 1 and n["doc"] <= w and (w < 1100 or n["mast"] <= 62), f"owner {'league' if lid else 'no league'} {w}px: five tabs fit, one-line header ({n['sw']}/{n['cw']}, {n['mast']}px)")
            if w > 760: ok(ed, f"owner {'league' if lid else 'no league'} {w}px: the editor bar shows")
            for t in ("myteam", "league", "finder", "trade", "rankings"):
                pg.click("#tab-" + t); pg.wait_for_timeout(200)
            ok(pg.evaluate("() => document.getElementById('tab-rankings').getAttribute('aria-selected') === 'true' && !document.getElementById('panel-rankings').hidden"), f"owner {'league' if lid else 'no league'} {w}px: back on Rankings after every tab")
            pg.context.close()

    ok(not errs, f"no page errors ({errs[:3]})")
    br.close()

print(f"\n{len(failures)} failed" if failures else "\nall passed")
raise SystemExit(1 if failures else 0)
