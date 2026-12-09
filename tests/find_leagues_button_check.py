"""Find my leagues shows it's working (Alan, Dec 8, outcome-feedback audit F8).

The Sleeper import dialog's "Find my leagues" now reads "Finding…" with the small spinner while it looks the
account up, at the same width, and a second submit while it looks sends nothing. There is no result state on the
button: the league list (found) or the error line (not found) is the outcome. Mocked Sleeper API with the account
lookup held in the page. Run from the repo root:
    python3 tests/find_leagues_button_check.py
"""
import functools, http.server, json, os, re, socketserver, threading
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
failures = []
def ok(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond: failures.append(msg)

class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
srv = socketserver.TCPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=ROOT)); threading.Thread(target=srv.serve_forever, daemon=True).start()

LG = {"league_id": "L1", "name": "Test League", "season": "2026", "status": "in_season", "total_rosters": 10,
      "roster_positions": ["QB", "RB", "RB", "WR", "WR", "TE", "FLEX", "BN"], "scoring_settings": {"rec": 1}, "settings": {}}

with sync_playwright() as p:
    br = p.chromium.launch(**({"executable_path": os.environ["CHROMIUM"]} if os.environ.get("CHROMIUM") else {}))
    errs = []
    def sleeper(route):
        path = route.request.url.split("/v1", 1)[-1].split("?")[0]
        if path == "/user/tester": body = {"user_id": "u1", "username": "tester", "display_name": "tester"}
        elif path == "/user/u1/leagues/nfl/2026": body = [LG]
        elif path.startswith("/user/"): body = None
        elif path == "/state/nfl": body = {"season": "2026", "league_season": "2026", "week": 10}
        else: body = []
        route.fulfill(status=200, content_type="application/json", body=json.dumps(body))
    ctx = br.new_context(viewport={"width": 1280, "height": 900})
    pg = ctx.new_page()
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.route("https://api.sleeper.app/**", sleeper)
    pg.route(re.compile(r"https://(sleepercdn\.com|a\.espncdn\.com|api\.sleeper\.com|api\.github\.com|fonts\..*|use\.typekit\.net)/.*"), lambda r: r.abort())
    # account lookups can be held in the page and released by the test; every one is counted
    pg.add_init_script("""window.__u = []; window.__held = []; const _f = window.fetch;
      window.fetch = (u, o) => { const s = String(u); if (!/\\/v1\\/user\\/[^/]+$/.test(s)) return _f(u, o); window.__u.push(s);
        return window.__hold ? new Promise(r => window.__held.push(() => r(_f(u, o)))) : _f(u, o); };
      window.__release = () => { window.__hold = false; const h = window.__held; window.__held = []; h.forEach(f => f()); };""")
    pg.goto(f"http://127.0.0.1:{srv.server_address[1]}/#rankings"); pg.wait_for_timeout(2500)
    pg.evaluate("() => { const b = document.createElement('button'); b.dataset.act = 'account'; document.getElementById('league-menu').append(b); b.click(); b.remove(); }")
    pg.wait_for_selector("#sd-username", state="visible")
    # dialog titles are sentence case and the Sleeper option promises what it takes (audit M15, Alan Dec 8)
    tt = pg.evaluate("() => [...document.querySelectorAll('dialog.signin h2')].map(h => getComputedStyle(h).textTransform)")
    ok(len(tt) >= 3 and all(t == "none" for t in tt), f"Dialog titles are not uppercased ({sorted(set(tt))})")
    so = pg.evaluate("() => document.querySelector('.league-option[data-src=\"sleeper\"] .lo-status').textContent")
    ok(so == "No password", f"The Sleeper option says No password, not One click ({so!r})")

    B = "#sd-find"
    fb = lambda: pg.get_attribute(B, "data-fb")
    lab = lambda: pg.evaluate("s => { const v = [...document.querySelector(s).querySelectorAll('.fb-st')].find(x => getComputedStyle(x).visibility === 'visible'); return v ? v.textContent : ''; }", B)
    w = lambda: pg.evaluate("s => Math.round(document.querySelector(s).getBoundingClientRect().width * 10)", B)
    w0 = w()
    ok(fb() == "idle" and lab() == "Find my leagues", f"Default reads Find my leagues ({fb()}, {lab()!r})")

    # found: busy while held, one lookup for two submits, then the league list
    pg.evaluate("window.__hold = true; window.__u = []")
    pg.fill("#sd-username", "tester"); pg.press("#sd-username", "Enter"); pg.wait_for_timeout(200)
    ok(fb() == "busy" and lab() == "Finding…" and pg.get_attribute(B, "aria-disabled") == "true", f"Busy reads Finding… ({fb()}, {lab()!r})")
    ok(pg.locator(f"{B} .fb-spin").count() == 1, "Busy shows the spinner")
    w1 = w()
    pg.evaluate("s => document.querySelector(s).click()", B); pg.press("#sd-username", "Enter"); pg.wait_for_timeout(150)
    ok(len(pg.evaluate("window.__u")) == 1, f"Submitting again while it looks sends nothing ({pg.evaluate('window.__u')})")
    pg.evaluate("window.__release()")
    pg.wait_for_selector("#sd-leagues [data-league='L1']", timeout=5000)
    ok(fb() == "idle", f"Found: the button is back to idle, the league list is the result ({fb()})")

    # not found: the error line is the result
    pg.click("#sd-back"); pg.wait_for_selector("#sd-username", state="visible")
    pg.fill("#sd-username", "nobody"); pg.press("#sd-username", "Enter")
    pg.wait_for_function("document.getElementById('sd-error').textContent.includes('No Sleeper account')", timeout=5000)
    ok(fb() == "idle" and lab() == "Find my leagues", f"Not found: idle again with the error line under the field ({fb()}, {lab()!r})")
    ok(w0 == w1 == w(), f"No width change ({w0} {w1} {w()})")
    ok(not errs, f"No page errors {errs[:3]}")
    ctx.close(); br.close()

print(f"\n{len(failures)} failed" if failures else "\nall passed")
raise SystemExit(1 if failures else 0)
