"""Tab switches stay fast without losing anything (UI/UX audit H13, Dec 8).

Returning to Rankings used to restyle and re-lay out the whole board (~275 rows) because the hidden panel was
display:none. Hidden, #panel-rankings now keeps its rendering state (content-visibility: hidden). This suite checks
what that must not change, plus the tab-switch fixes that went with it:
  - while hidden, the board takes no room, is out of the tab order and the accessibility tree, and can't be found
    with find-in-page (checkVisibility() false, like display:none);
  - back on Rankings, every row is there, focusable and visible, with the same rows as before;
  - the switch's slide highlight lands in the masthead's visible strip and the section fade still runs;
  - a strip that fits forces no layout read on a switch, and one that overflows still keeps the open tab in view;
  - the other tabs still open with their own content, and nothing throws.
  - a browser without content-visibility keeps the hidden board display: none (the @supports fallback);
  - each section remembers its own page scroll, and a click on the open section's tab returns to its top (Dec 9).
No timings are asserted (they depend on the machine); the before/after measurements are in the PR.
Run from the repo root (Chromium by default; BROWSER=webkit or BROWSER=firefox once those are installed with
`python3 -m playwright install webkit firefox`, plus `install-deps webkit` on Linux):
    python3 tests/tab_switch_check.py
"""
import functools, http.server, json, os, socketserver, threading
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
failures = []
def ok(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond: failures.append(msg)

class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
srv = socketserver.TCPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=ROOT)); threading.Thread(target=srv.serve_forever, daemon=True).start()

rosters = [{"roster_id": i, "owner_id": "u1" if i == 1 else f"o{i}", "co_owners": [], "players": [], "starters": [], "reserve": [], "taxi": [],
            "settings": {"wins": 13 - i, "losses": i - 1, "ties": 0, "fpts": 1200 - i * 10, "fpts_decimal": 0, "fpts_against": 1100}} for i in range(1, 13)]
users = [{"user_id": r["owner_id"], "display_name": r["owner_id"], "metadata": {"team_name": f"Team {r['roster_id']}"}, "avatar": ""} for r in rosters]
LG = {"league_id": "L1", "name": "Synthetic League", "season": "2026", "status": "in_season", "total_rosters": 12, "metadata": {},
      "roster_positions": ["QB", "RB", "RB", "WR", "WR", "WR", "TE", "FLEX", "SUPER_FLEX"] + ["BN"] * 6,
      "scoring_settings": {"rec": 1, "bonus_rec_te": 0.5, "pass_td": 4}, "settings": {"num_teams": 12, "playoff_teams": 6, "playoff_week_start": 15, "leg": 14}}
SL = {"source": "sleeper", "username": "u1", "userId": "u1", "displayName": "u1", "season": "2026",
      "leagues": [{"id": "L1", "name": "Synthetic League", "season": "2026", "status": "in_season", "format": ""}],
      "activeId": "L1", "data": {"L1": {"league": LG, "users": users, "rosters": rosters}}, "view": "league"}

def sleeper(route):
    path = route.request.url.split("/v1", 1)[-1].split("?")[0]
    body = {"/league/L1": LG, "/league/L1/users": users, "/league/L1/rosters": rosters}.get(path, [])
    if path == "/state/nfl": body = {"season": "2026", "week": 14, "display_week": 14, "season_type": "regular"}
    if path.endswith("winners_bracket"): return route.fulfill(status=404, body="null")
    route.fulfill(status=200, content_type="application/json", body=json.dumps(body))

BOARD = """() => { const p = document.getElementById('panel-rankings'), rows = [...p.querySelectorAll('#rank-body tr.player')];
  return { hidden: p.hidden, cv: getComputedStyle(p).contentVisibility, h: p.getBoundingClientRect().height,
           seen: p.checkVisibility(), rowSeen: rows.length ? rows[0].checkVisibility() : null,
           n: rows.length, ids: rows.map(r => r.dataset.id || r.id || r.textContent.slice(0, 30)).join('|') }; }"""

# the fallback: the content-visibility rule only applies where the browser supports it (elsewhere display: none stays)
import re as _re
_html = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
_m = _re.search(r"@supports \(content-visibility: hidden\) \{[^{}]*#panel-rankings\[hidden\] \{[^}]*content-visibility: hidden", _html)
ok(bool(_m) and _html.count("#panel-rankings[hidden] {") == 1, "the hidden-board rule sits inside @supports (content-visibility: hidden)")

with sync_playwright() as p:
    BN = os.environ.get("BROWSER", "chromium")
    kw = {"executable_path": os.environ["CHROMIUM"]} if BN == "chromium" and os.environ.get("CHROMIUM") else {}
    br = getattr(p, BN).launch(**kw); errs = []
    print(f"NOTE {BN} {br.version}")
    for w in (1440, 390):
        mob = {"is_mobile": w <= 760} if BN != "firefox" else {}   # Firefox has no mobile emulation
        ctx = br.new_context(viewport={"width": w, "height": 900}, has_touch=w <= 760, **mob)
        pg = ctx.new_page(); pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.route("https://api.sleeper.app/**", sleeper)
        pg.route("**/*", lambda r: r.abort() if not r.request.url.startswith("http://127.0.0.1") and "api.sleeper.app" not in r.request.url else r.fallback())
        pg.add_init_script(f"if (!sessionStorage.getItem('t')) {{ sessionStorage.setItem('t', '1'); localStorage.clear(); localStorage.setItem('spm_sleeper', {json.dumps(json.dumps(SL))}); }}")
        pg.goto(f"http://127.0.0.1:{srv.server_address[1]}/#rankings"); pg.wait_for_timeout(1500)
        # window.find doesn't work in every Chromium build (the headless shell finds nothing), so find-in-page is
        # checked only where it finds text that is plainly on screen
        FIND = pg.evaluate("() => { const n = document.querySelector('#rank-body tr.player .pl-name').textContent.trim(); getSelection().removeAllRanges(); const f = window.find(n, false, false, true); getSelection().removeAllRanges(); return f; }")
        print(("" if FIND else "NOTE find-in-page not supported by this browser build: its checks are skipped\n"), end="")
        cv = pg.evaluate("CSS.supports('content-visibility', 'hidden')")
        before = pg.evaluate(BOARD)
        name_first = pg.evaluate("() => document.querySelector('#rank-body tr.player .pl-name').textContent.trim()")
        ok(before["n"] > 100 and before["seen"] and before["rowSeen"], f"{w}px: the board shows its rows ({before['n']})")

        for tab in ("finder", "myteam", "league", "trade"):
            pg.click("#tab-" + tab); pg.wait_for_timeout(400)
            b = pg.evaluate(BOARD)
            ok(b["hidden"] and b["h"] == 0 and not b["rowSeen"],
               f"{w}px on {tab}: the hidden board takes no room and is not visible ({b['cv']}, {b['h']}px, panel {b['seen']}, row {b['rowSeen']})")
            ok(not pg.evaluate(f"document.getElementById('panel-{tab}').hidden"), f"{w}px: {tab} shows its own panel")
            # tab order: nothing in the hidden board takes focus
            foc = pg.evaluate("""() => { const p = document.getElementById('panel-rankings'); const f = p.querySelector('button, a[href], input, [tabindex="0"]');
                if (!f) return 'none'; f.focus(); return document.activeElement === f ? 'focused' : 'skipped'; }""")
            ok(foc in ("skipped", "none"), f"{w}px on {tab}: a control inside the hidden board can't take focus ({foc})")
            if not cv: ok(pg.evaluate("getComputedStyle(document.getElementById('panel-rankings')).display") == "none", f"{w}px on {tab}: without content-visibility the hidden board is display: none")
            # accessibility tree (Playwright's ARIA snapshot): the board's controls and rows aren't exposed while hidden
            snap = pg.locator("body").aria_snapshot()
            # board-only labels (a player's name alone can appear on the other tabs too)
            leak = [l.strip()[:90] for l in snap.splitlines() if "Filter by position" in l or (l.strip().startswith(("- row", "- 'row")) and name_first in l)]
            ok(not leak, f"{w}px on {tab}: the hidden board is out of the accessibility tree ({leak[:3]})")
            # keyboard: Tab through the whole page never lands inside the hidden board
            pg.evaluate("() => { document.activeElement && document.activeElement.blur(); window.scrollTo(0, 0); }")
            landed, seen_ids = False, set()
            for _ in range(160):
                pg.keyboard.press("Tab")
                st = pg.evaluate("() => { const a = document.activeElement; return a && a !== document.body ? [!!a.closest('#panel-rankings'), a.id || a.className || a.tagName] : [false, 'body']; }")
                landed = landed or st[0]
                if st[1] == 'body' and seen_ids: break
                seen_ids.add(st[1])
            ok(not landed and len(seen_ids) > 3, f"{w}px on {tab}: Tab never lands in the hidden board ({len(seen_ids)} stops)")
            # find-in-page can't land inside it
            name = pg.evaluate("() => { const r = document.querySelector('#rank-body tr.player .pl-name'); return r ? r.textContent.trim() : ''; }")
            hit = pg.evaluate("n => { getSelection().removeAllRanges(); const f = window.find(n, false, false, true); const s = getSelection(); const node = s.rangeCount ? s.getRangeAt(0).startContainer : null; return f && !!node && !!(node.parentElement && node.parentElement.closest('#panel-rankings')); }", name) if name else False
            if FIND: ok(not hit, f"{w}px on {tab}: find-in-page doesn't land in the hidden board ({name!r})")

        pg.click("#tab-rankings"); pg.wait_for_timeout(400)
        after = pg.evaluate(BOARD)
        ok(after["seen"] and after["rowSeen"] and after["h"] > 500, f"{w}px: back on Rankings the board is visible ({after['h']:.0f}px)")
        ok(after["n"] == before["n"] and after["ids"] == before["ids"], f"{w}px: every row is still there, in the same order ({after['n']} / {before['n']})")
        foc = pg.evaluate("() => { const f = document.querySelector('#panel-rankings #rank-body button, #panel-rankings #rank-body a[href], #panel-rankings #pos-chips button'); f.focus(); return document.activeElement === f; }")
        ok(foc, f"{w}px: back on Rankings its controls take focus")
        snap = pg.locator("body").aria_snapshot()
        ok("Filter by position" in snap and any(l.strip().startswith(("- row", "- 'row")) and name_first in l for l in snap.splitlines()) and pg.evaluate("!document.getElementById('panel-rankings').hasAttribute('aria-hidden')"), f"{w}px: back on Rankings the board is in the accessibility tree again")
        # scroll (Alan, Dec 9, section memory): each section remembers where it was left. A first visit starts at the
        # top, coming back returns to the same place, and a click on the open section's own tab returns to its top.
        # (Until Dec 9 the sections shared one page scroll: a short tab clamped it and the board came back clamped.)
        # The checks above already opened Trade and may have left it scrolled (the keyboard pass does on phones), so
        # leave it at its top first: section memory would otherwise bring that place back, correctly.
        pg.click("#tab-trade"); pg.wait_for_timeout(400); pg.evaluate("scrollTo(0, 0)"); pg.wait_for_timeout(200)
        pg.click("#tab-rankings"); pg.wait_for_timeout(400)
        pg.evaluate("scrollTo(0, 2500)"); pg.wait_for_timeout(200)
        pg.click("#tab-trade"); pg.wait_for_timeout(400); y1 = pg.evaluate("scrollY")
        short = pg.evaluate("document.documentElement.scrollHeight - innerHeight"); part = min(300, short)
        pg.evaluate(f"scrollTo(0, {part})"); pg.wait_for_timeout(200)
        pg.click("#tab-rankings"); pg.wait_for_timeout(600); y2 = pg.evaluate("scrollY")
        ok(y1 <= 2 and abs(y2 - 2500) <= 2 and pg.evaluate(BOARD)["rowSeen"], f"{w}px: Trade left at its top opens at the top (not at the board's 2,500) and Rankings comes back where it was left ({y1}, {y2}, short tab max {short})")
        pg.click("#tab-trade"); pg.wait_for_timeout(600); y3 = pg.evaluate("scrollY")
        ok(abs(y3 - part) <= 2, f"{w}px: Trade comes back where it was left ({y3} of {part})")
        pg.click("#tab-trade"); pg.wait_for_timeout(1200); y4 = pg.evaluate("scrollY")
        pg.click("#tab-rankings"); pg.wait_for_timeout(600); y5 = pg.evaluate("scrollY")
        ok(y4 <= 2 and abs(y5 - 2500) <= 2, f"{w}px: a click on the open section's tab returns to its top, and the other section keeps its place ({y4}, {y5})")
        pg.evaluate("scrollTo(0, 0)")
        found = pg.evaluate("n => { getSelection().removeAllRanges(); return window.find(n, false, false, true); }", name) if name else False
        if FIND: ok(found, f"{w}px: back on Rankings find-in-page finds its rows ({name!r})")

        # the slide highlight goes into the masthead's visible strip; the section fade still runs
        pg.evaluate("""() => { window.__ind = []; new MutationObserver(m => { for (const r of m) for (const n of r.addedNodes) if (n.classList && n.classList.contains('sw-ind')) window.__ind.push(n.parentElement.matches('.masthead .tabs') && !n.parentElement.closest('[hidden]')); }).observe(document.body, { childList: true, subtree: true });
            window.__fade = 0; const og = Element.prototype.animate; Element.prototype.animate = function (k, o) { if (this.id === 'panel-finder' || this.id === 'panel-rankings') window.__fade++; return og.call(this, k, o); }; }   // Dec 12: the section entrance is a Web Animation (secIn)""")
        reduced = pg.evaluate("matchMedia('(prefers-reduced-motion: reduce)').matches")
        pg.click("#tab-finder"); pg.wait_for_timeout(450); pg.click("#tab-rankings"); pg.wait_for_timeout(450)
        ind, fade = pg.evaluate("[window.__ind, window.__fade]")
        if not reduced:
            ok(ind and all(ind), f"{w}px: the slide highlight runs in the visible tab strip ({ind})")
            ok(fade >= 2, f"{w}px: the section fade runs on each switch ({fade})")
        ok(pg.evaluate("!document.querySelector('.sw-ind')"), f"{w}px: the slide highlight is gone once it lands")

        # a strip that fits reads no layout on a switch; one that overflows keeps the open tab in view
        fits = pg.evaluate("document.querySelector('.masthead .tabs')._fits")
        ok(fits is True, f"{w}px: the masthead tabs are known to fit ({fits})")
        pg.set_viewport_size({"width": 300, "height": 900}); pg.wait_for_timeout(300)
        pg.evaluate("document.querySelector('.masthead .tabs').style.maxWidth = '160px'"); pg.wait_for_timeout(300)
        pg.click("#tab-trade"); pg.wait_for_timeout(300)
        v = pg.evaluate("() => { const n = document.querySelector('.masthead .tabs'), t = document.getElementById('tab-trade'), a = n.getBoundingClientRect(), b = t.getBoundingClientRect(); return [n._fits, b.left >= a.left - 1 && b.right <= a.right + 1, n.scrollLeft]; }")
        ok(v[0] is False and v[1] and v[2] > 0, f"{w}px: a strip that overflows scrolls the open tab into view ({v})")
        ctx.close()
    ok(not errs, f"no page errors ({errs[:3]})")
    br.close()

print(f"\n{len(failures)} failed" if failures else "\nall passed")
raise SystemExit(1 if failures else 0)
