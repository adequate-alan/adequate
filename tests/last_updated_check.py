"""Last updated on every ranking board (Alan, Dec 17, 2026): the Rankings summary rail and the header's "Updated" date
name the board on screen and its own last publication, read from that board's Ranking History (the newest event that
isn't a scheduled run), never the deploy time, the stats refresh, SITE.updated, the other board's date or a league sync.

Run from the repo root:  CHROMIUM=/path/to/chromium python3 tests/last_updated_check.py   (SHOTS=dir for screenshots)

Fixture: both history files are served with synthetic events and DIFFERENT dates (times in America/New_York):
  AM SF PPR TE+  publish Dec 15 2026 6:20 PM (M), an older order sync (O), a later scheduled run Dec 17 (S, ignored)
  AM PPR         publish Dec 9 2026 4:50 AM (M) listed BEFORE an older Dec 3 one (events aren't in time order),
                 a later scheduled run Dec 16 (S, ignored)
Checks, on the desktop rail (1440, both themes) and the header line at phone widths (390, 320):
  1. SF shows Board AM SF PPR TE+ and Last updated Dec 15; the header says Updated Dec 15; tooltips carry year and time.
  2. Switching to AM PPR shows Board AM PPR and Last updated Dec 9 (the same two rows), header Updated Dec 9.
  3. Switching back shows Dec 15 again; a reload keeps the picked board and its date.
  4. With AM PPR as the edited board, both directions still read each board's own date.
  5. A board whose history can't be read, or has only scheduled runs, reads "Date unavailable", never a guess, and the
     other board keeps its date.
  6. With a Sleeper league connected (synthetic Superflex league) the header line is hidden, so at 390 and 320 the phone
     summary line under the controls carries the date: the league's board in the League-adjusted view, and in the AM Board
     view "Updated Dec 15" / "Updated Dec 9" for the board picked, both ways, with no
     sideways scroll and the header line still hidden. At 561, 768, 1024 and 1279 (no rail, no summary line) the
     header's Updated line stays on with a league, follows the board both ways and adds no header height; from 1280
     the rail carries it and the header line is hidden as before.
  7. Rankings untouched: the first rows' values on each board equal the published blocks; no sideways scroll; no
     page errors.
"""
import json, os, re, sys, threading, functools, http.server
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
failures = []
def ok(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond: failures.append(msg)

def serve():
    class Q(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a): pass
    h = functools.partial(Q, directory=ROOT)
    s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), h)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s.server_address[1]

def ev(ts, src, extra=None):
    e = {"ts": ts, "by": "adequate-alan", "src": src, "v": "state-baseline-v1", "ranking": [], "manual": [], "auto": [], "repriced": 0, "snap": "2026-12"}
    if extra: e.update(extra)
    return e
SF_HIST = {"version": 1, "events": [ev("2026-12-02T15:00:00.000Z", "O", {"from": "ppr"}), ev("2026-12-15T23:20:00.000Z", "M"),
                                     ev("2026-12-17T14:00:00.000Z", "S")], "players": {}}
PPR_HIST = {"version": 1, "events": [ev("2026-12-09T09:50:00.000Z", "M"), ev("2026-12-03T16:00:00.000Z", "M"),
                                      ev("2026-12-16T14:00:00.000Z", "S")], "players": {}}
ONLY_S = {"version": 1, "events": [ev("2026-12-16T14:00:00.000Z", "S")], "players": {}}

def published_values(block):
    src = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
    m = re.search(r"const " + block + r" = `\n([\s\S]*?)\n`;", src)
    lines = m.group(1).splitlines(); head = lines[0].split(",")
    vi = head.index("value")
    import csv, io
    return [int(float(r[vi])) for r in list(csv.reader(io.StringIO("\n".join(lines[1:]))))[:5]]
SF_TOP, PPR_TOP = published_values("RANKINGS_CSV"), published_values("RANKINGS_CSV_PPR")

port = serve(); BASE = f"http://127.0.0.1:{port}"
SHOTS = os.environ.get("SHOTS")
RAIL = """() => { const r = document.getElementById('rk-rail'), vis = r && !r.hidden && getComputedStyle(r).display !== 'none';
  const row = c => { const d = r && r.querySelector('.rr-row.' + c); return d ? { dt: d.querySelector('dt').textContent.trim(), dd: d.querySelector('dd').textContent.trim(), dtLines: Math.round(d.querySelector('dt').getBoundingClientRect().height / parseFloat(getComputedStyle(d.querySelector('dt')).lineHeight)), title: d.querySelector('dd').title || '' } : null; };
  const m = document.getElementById('meta');
  return { vis, board: row('rr-board'), pub: row('rr-pub'), meta: m.textContent.trim(), metaTitle: m.title, metaShown: !m.hidden && getComputedStyle(m).display !== 'none' && m.scrollWidth <= m.clientWidth + 1,
           top: [...document.querySelectorAll('#rank-body tr.player')].slice(0, 5).map(tr => Number(((tr.querySelector('.val .num, .val .num-btn') || {}).textContent || '').replace(/\\D/g, ''))),
           sum: (() => { const e = document.getElementById('rk-sum'), p = e && e.querySelector('.rk-sum-pub'), r = p && p.getBoundingClientRect();
             return p ? { text: p.textContent.trim(), title: p.title, shown: !e.hidden && getComputedStyle(e).display !== 'none' && r.width > 0 && r.right <= innerWidth + 0.5 } : null; })(),
           sideways: document.documentElement.scrollWidth > document.documentElement.clientWidth + 1,
           sel: document.getElementById('rk-board').value }; }"""

with sync_playwright() as p:
    br = p.chromium.launch(**({"executable_path": os.environ["CHROMIUM"]} if os.environ.get("CHROMIUM") else {}))

    LID = "LU1"
    LG = {"league_id": LID, "name": "Demo League", "season": "2026", "status": "in_season", "total_rosters": 2, "divisions": None,
          "roster_positions": ["QB", "RB", "RB", "WR", "WR", "TE", "FLEX", "SUPER_FLEX"] + ["BN"] * 6,
          "scoring_settings": {"rec": 1, "pass_td": 4, "pass_yd": 0.04, "rush_yd": 0.1, "rec_yd": 0.1, "rush_td": 6, "rec_td": 6, "bonus_rec_te": 0.5},
          "settings": {"num_teams": 2, "type": 0}}
    USERS = [{"user_id": f"u{i}", "display_name": f"mgr{i}", "metadata": {"team_name": f"Team {i}"}, "avatar": ""} for i in (1, 2)]
    ROSTERS = [{"roster_id": i, "owner_id": f"u{i}", "co_owners": [], "players": [], "starters": [], "reserve": [], "taxi": [],
                "settings": {"wins": 3, "losses": 3, "ties": 0, "fpts": 600, "pf": 600, "streak": "1W", "division": 0}} for i in (1, 2)]
    def sleeper_api(route):
        path = route.request.url.split("/v1", 1)[-1].split("?")[0]
        body = LG if path == f"/league/{LID}" else USERS if path.endswith("/users") else ROSTERS if path.endswith("/rosters") \
            else {"season": "2026", "week": 15, "season_type": "regular"} if path == "/state/nfl" else []
        route.fulfill(status=200, content_type="application/json", body=json.dumps(body))
    SL = {"source": "sleeper", "username": "mgr1", "userId": "u1", "displayName": "mgr1", "season": "2026",
          "leagues": [{"id": LID, "name": LG["name"], "season": "2026", "status": "in_season", "format": ""}],
          "activeId": LID, "data": {LID: {"league": LG, "users": USERS, "rosters": ROSTERS, "syncedAt": 0}}, "view": "league"}

    def page(width, theme="dark", ppr=PPR_HIST, sf=SF_HIST, edit=None, height=1000, league=False):
        ctx = br.new_context(viewport={"width": width, "height": height}, timezone_id="America/New_York", locale="en-US")
        errs = []
        if league: ctx.route("https://api.sleeper.app/**", sleeper_api)
        ctx.route(re.compile(r"https://(sleepercdn\.com|a\.espncdn\.com|api\.sleeper\.app|fonts\.(googleapis|gstatic)\.com|use\.typekit\.net|p\.typekit\.net)/.*"), lambda r: r.abort())
        def hist(body):
            return (lambda r: r.fulfill(status=404, body="") if body is None else r.fulfill(status=200, content_type="application/json", body=json.dumps(body)))
        ctx.route(re.compile(re.escape(BASE) + r"/data/rank_history\.json.*"), hist(sf))
        ctx.route(re.compile(re.escape(BASE) + r"/data/boards/ppr/rank_history\.json.*"), hist(ppr))
        init = f"if (!sessionStorage.getItem('t')) {{ sessionStorage.setItem('t', '1'); localStorage.clear(); localStorage.setItem('spm_theme', '{theme}');" \
               + (f" localStorage.setItem('spm_edit_board', '{edit}');" if edit else "") \
               + (f" localStorage.setItem('spm_sleeper', {json.dumps(json.dumps(SL))});" if league else "") + " }"
        ctx.add_init_script(init)
        pg = ctx.new_page(); pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(BASE + "/#rankings"); pg.wait_for_selector("#rank-body tr.player"); pg.wait_for_timeout(1500)
        return ctx, pg, errs

    def pick(pg, bid):
        pg.evaluate("bid => { const s = document.getElementById('rk-board'); s.value = bid; s.dispatchEvent(new Event('change', { bubbles: true })); }", bid)
        pg.wait_for_timeout(900)

    def expect(tag, st, label, date, rail=True, top=None):
        if rail:
            ok(st["vis"] and st["board"] and st["board"]["dt"] == "Board" and st["board"]["dd"].startswith(label),
               f"{tag}: rail names the board ({st['board']})")
            ok(st["pub"] and st["pub"]["dt"] == "Last updated" and st["pub"]["dd"] == date, f"{tag}: rail Last updated {date} ({st['pub']})")
            ok(st["pub"] and st["pub"]["dtLines"] == 1, f"{tag}: 'Last updated' fits on one line ({st['pub'] and st['pub']['dtLines']})")
            if date != "Date unavailable":
                ok(st["pub"] and st["pub"]["title"].startswith(f"{label} rankings last published {date}, 2026, "), f"{tag}: its tooltip has year and time ({st['pub'] and st['pub']['title']!r})")
        want = "Updated " + (date if date != "Date unavailable" else "date unavailable")
        ok(st["meta"] == want and st["metaShown"], f"{tag}: header reads {want!r} in full ({st['meta']!r}, shown {st['metaShown']})")
        ok(st["metaTitle"].startswith(label), f"{tag}: header tooltip names {label} ({st['metaTitle']!r})")
        if top is not None: ok(st["top"] == top, f"{tag}: first values are the published board's ({st['top']} vs {top})")
        ok(not st["sideways"], f"{tag}: no sideways page scroll")

    # 1-3. desktop rail, both themes, switching both ways and a reload
    for theme in ("dark", "light"):
        ctx, pg, errs = page(1440, theme)
        expect(f"1440 {theme} SF", pg.evaluate(RAIL), "AM SF PPR TE+", "Dec 15", top=SF_TOP)
        if SHOTS: pg.locator("#rk-rail").screenshot(path=os.path.join(SHOTS, f"rail_sf_{theme}.png"))
        pick(pg, "ppr")
        expect(f"1440 {theme} SF -> PPR", pg.evaluate(RAIL), "AM PPR", "Dec 9", top=PPR_TOP)
        if SHOTS: pg.locator("#rk-rail").screenshot(path=os.path.join(SHOTS, f"rail_ppr_{theme}.png"))
        pick(pg, "sf-tep")
        expect(f"1440 {theme} PPR -> SF", pg.evaluate(RAIL), "AM SF PPR TE+", "Dec 15", top=SF_TOP)
        pick(pg, "ppr"); pg.reload(); pg.wait_for_selector("#rank-body tr.player"); pg.wait_for_timeout(1500)
        st = pg.evaluate(RAIL)
        ok(st["sel"] == "ppr", f"1440 {theme}: the picked board survives a reload ({st['sel']})")
        expect(f"1440 {theme} PPR after reload", st, "AM PPR", "Dec 9", top=PPR_TOP)
        ok(not errs, f"1440 {theme}: no page errors ({errs[:2]})")
        ctx.close()

    # 4. AM PPR as the edited board: both directions
    ctx, pg, errs = page(1440, edit="ppr")
    pick(pg, "ppr"); expect("1440 edited PPR, PPR", pg.evaluate(RAIL), "AM PPR", "Dec 9")
    pick(pg, "sf-tep"); expect("1440 edited PPR, PPR -> SF", pg.evaluate(RAIL), "AM SF PPR TE+", "Dec 15")
    pick(pg, "ppr"); expect("1440 edited PPR, SF -> PPR", pg.evaluate(RAIL), "AM PPR", "Dec 9")
    ok(not errs, f"edited PPR: no page errors ({errs[:2]})")
    ctx.close()

    # phones: the rail is hidden under 1280px, the header line carries the same date
    for w in (390, 320):
        ctx, pg, errs = page(w, "dark", height=844)
        expect(f"{w} SF", pg.evaluate(RAIL), "AM SF PPR TE+", "Dec 15", rail=False)
        if SHOTS: pg.screenshot(path=os.path.join(SHOTS, f"phone{w}_sf.png"))
        pick(pg, "ppr"); expect(f"{w} SF -> PPR", pg.evaluate(RAIL), "AM PPR", "Dec 9", rail=False)
        if SHOTS: pg.screenshot(path=os.path.join(SHOTS, f"phone{w}_ppr.png"))
        pick(pg, "sf-tep"); expect(f"{w} PPR -> SF", pg.evaluate(RAIL), "AM SF PPR TE+", "Dec 15", rail=False)
        ok(not errs, f"{w}: no page errors ({errs[:2]})")
        ctx.close()

    # 6. a connected league on phones: the header line is hidden, the summary line under the controls carries the date
    for w in (390, 320):
        for theme in ("dark", "light"):
            ctx, pg, errs = page(w, theme, height=844, league=True)
            pg.wait_for_timeout(1500)
            st = pg.evaluate(RAIL); tag = f"{w} {theme} league, League-adjusted view"
            ok(st["sum"] and st["sum"]["text"] == "Updated Dec 15" and st["sum"]["shown"] and not st["metaShown"],
               f"{tag}: the league's own board (Superflex: AM SF PPR TE+) dates the line ({st['sum']})")
            pg.click(".vt-btn[data-view=base]"); pg.wait_for_timeout(900)   # the AM Board view, where the board picker switches boards
            ok(pg.evaluate("() => !document.getElementById('rk-board-lab').hidden"), f"{w} {theme} league: AM Board view shows the board picker")
            for step, (bid, label, date) in enumerate((("sf-tep", "AM SF PPR TE+", "Dec 15"), ("ppr", "AM PPR", "Dec 9"), ("sf-tep", "AM SF PPR TE+", "Dec 15"))):
                if step: pick(pg, bid)
                st = pg.evaluate(RAIL); tag = f"{w} {theme} league, {'start' if not step else 'to'} {label}"
                ok(st["sel"] == bid, f"{tag}: board picker on {bid} ({st['sel']})")
                ok(not st["metaShown"], f"{tag}: the header's Updated line stays hidden with a league connected")
                ok(st["sum"] and st["sum"]["text"] == f"Updated {date}" and st["sum"]["shown"], f"{tag}: the summary line shows 'Updated {date}' in view ({st['sum']})")
                ok(st["sum"] and st["sum"]["title"].startswith(f"{label} rankings last published {date}, 2026"), f"{tag}: its tooltip names the board ({st['sum'] and st['sum']['title']!r})")
                ok(not st["sideways"], f"{tag}: no sideways page scroll")
                if SHOTS and theme == "dark" and step < 2: pg.screenshot(path=os.path.join(SHOTS, f"league{w}_{bid}.png"))
            ok(not errs, f"{w} {theme} league: no page errors ({errs[:2]})")
            ctx.close()
    # 6b. a connected league at the in-between widths: the header line carries the date; from 1280 the rail does
    HEAD_H = """() => { const st = document.createElement('style'); st.textContent = 'body.has-league #meta { display: none !important; }'; document.head.append(st);
      const h = document.querySelector('.masthead').getBoundingClientRect().height; st.remove(); return [h, document.querySelector('.masthead').getBoundingClientRect().height]; }"""
    for w in (561, 768, 1024, 1279, 1280):
        for theme in ("dark", "light"):
            ctx, pg, errs = page(w, theme, height=900, league=True)
            pg.wait_for_timeout(1500)
            st = pg.evaluate(RAIL); tag = f"{w} {theme} league, League-adjusted view"
            if w < 1280: ok(st["meta"] == "Updated Dec 15" and st["metaShown"], f"{tag}: the header line shows the league board's date ({st['meta']!r}, shown {st['metaShown']})")
            pg.click(".vt-btn[data-view=base]"); pg.wait_for_timeout(900)
            for step, (bid, label, date) in enumerate((("sf-tep", "AM SF PPR TE+", "Dec 15"), ("ppr", "AM PPR", "Dec 9"), ("sf-tep", "AM SF PPR TE+", "Dec 15"))):
                if step: pick(pg, bid)
                st = pg.evaluate(RAIL); tag = f"{w} {theme} league, {'start' if not step else 'to'} {label}"
                ok(st["sel"] == bid, f"{tag}: board picker on {bid} ({st['sel']})")
                if w < 1280:
                    expect(tag, st, label, date, rail=False)
                    ok(not st["vis"], f"{tag}: no rail at this width")
                    ok(st["sum"] is None or not st["sum"]["shown"], f"{tag}: the phone summary line doesn't repeat it ({st['sum']})")
                    hh = pg.evaluate(HEAD_H)
                    ok(abs(hh[0] - hh[1]) < 0.5, f"{tag}: the date adds no header height ({hh[0]} without, {hh[1]} with)")
                else:
                    ok(st["pub"] and st["pub"]["dd"] == date and st["vis"], f"{tag}: the rail's Last updated reads {date} ({st['pub']})")
                    ok(not st["metaShown"], f"{tag}: the header line stays hidden with a league (unchanged)")
                    ok(not st["sideways"], f"{tag}: no sideways page scroll")
                if SHOTS and theme == "dark" and step == 1: pg.screenshot(path=os.path.join(SHOTS, f"league{w}_ppr.png"))
            ok(not errs, f"{w} {theme} league: no page errors ({errs[:2]})")
            ctx.close()

    # without a league the summary line doesn't repeat the header's date
    ctx, pg, errs = page(390, height=844)
    st = pg.evaluate(RAIL); ok(st["sum"] is None and st["metaShown"], f"390 no league: the date stays in the header only ({st['sum']}, {st['meta']!r})")
    ctx.close()

    # 5. missing metadata: unavailable, never a guess, and the other board keeps its own date
    for tag, body in (("history can't be read", None), ("only scheduled runs", ONLY_S)):
        ctx, pg, errs = page(1440, ppr=body)
        pick(pg, "ppr"); st = pg.evaluate(RAIL)
        expect(f"PPR {tag}", st, "AM PPR", "Date unavailable")
        if SHOTS and body is None: pg.locator("#rk-rail").screenshot(path=os.path.join(SHOTS, "rail_ppr_unavailable.png"))
        pick(pg, "sf-tep"); expect(f"PPR {tag}, back to SF", pg.evaluate(RAIL), "AM SF PPR TE+", "Dec 15")
        ok(not errs, f"PPR {tag}: no page errors ({errs[:2]})")
        ctx.close()
    br.close()

print(f"\n{'OK' if not failures else 'FAILED'}: {len(failures)} failure(s)")
sys.exit(1 if failures else 0)
