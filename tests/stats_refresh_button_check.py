"""Refresh stats reports its outcome on the button (Alan, Dec 8, outcome-feedback audit F7).

Signed-in editors see "Refresh stats" beside "Stats updated …" in a player's drawer; it starts the stats-only
workflow run on GitHub. The button now says Starting… → "Refresh started" (green check) on GitHub's 204, "Not allowed"
on 403 / 404 and "Couldn't start" on anything else, while the toast keeps the words (when to reload, what the token
needs). Mocked GitHub API; a second click while it's starting sends nothing. Run from the repo root:
    python3 tests/stats_refresh_button_check.py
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

with sync_playwright() as p:
    br = p.chromium.launch(**({"executable_path": os.environ["CHROMIUM"]} if os.environ.get("CHROMIUM") else {}))
    errs = []
    st = {"status": 204, "calls": 0}
    def gh(route):
        url = route.request.url
        if "/dispatches" in url:
            st["calls"] += 1
            return route.fulfill(status=st["status"], body="" if st["status"] == 204 else json.dumps({"message": "no"}))
        if re.search(r"/repos/[^/]+/[^/]+$", url.split("?")[0]): return route.fulfill(status=200, content_type="application/json", body=json.dumps({"permissions": {"push": True}}))
        if url.endswith("/user"): return route.fulfill(status=200, content_type="application/json", body=json.dumps({"login": "tester"}))
        route.fulfill(status=404, body="{}")
    pg = br.new_page(viewport={"width": 1440, "height": 1000})
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.route("https://api.github.com/**", gh)
    pg.route(re.compile(r"https://(sleepercdn\.com|a\.espncdn\.com|api\.sleeper\.(app|com)|use\.typekit\.net|fonts\.(googleapis|gstatic)\.com)/.*"), lambda r: r.abort())
    pg.add_init_script("try { localStorage.setItem('spm_editor_token', 'test-token'); } catch (e) {}")
    pg.goto(f"http://127.0.0.1:{srv.server_address[1]}/#rankings"); pg.wait_for_selector("#rank-body tr.player"); pg.wait_for_timeout(1500)
    pg.locator("#rank-body tr.player .pl-name").first.click(); pg.wait_for_timeout(800)
    # the stamp sits in the drawer's stats sections: open tabs until it shows
    B = "[data-refresh-stats]"
    for tab in pg.locator("[data-pp-tab]").all():
        if pg.locator(B).count(): break
        try: tab.click(); pg.wait_for_timeout(400)
        except Exception: pass
    ok(pg.locator(B).count() >= 1, "Refresh stats is offered to a signed-in editor")
    if pg.locator(B).count():
        sel = B + " >> nth=0"
        fb = lambda: pg.locator(sel).get_attribute("data-fb")
        lab = lambda: pg.locator(sel).evaluate("b => { const v = [...b.querySelectorAll('.fb-st')].find(x => getComputedStyle(x).visibility === 'visible'); return v ? v.textContent : ''; }")
        w = lambda: pg.locator(sel).evaluate("b => Math.round(b.getBoundingClientRect().width * 10)")
        w0 = w()
        ok(fb() == "idle" and lab() == "Refresh stats", f"Default reads Refresh stats ({lab()!r})")
        pg.locator(sel).evaluate("b => { b.click(); b.click(); }"); pg.wait_for_function(f"document.querySelector('{B}').dataset.fb === 'done'", timeout=10000); pg.wait_for_timeout(200)
        ok(lab() == "Refresh started" and st["calls"] == 1, f"204: Refresh started, one request ({lab()!r}, {st['calls']})")
        ok("about 5 minutes" in pg.inner_text("#toast"), "The toast still says when to reload")
        w1 = w()
        pg.wait_for_function(f"document.querySelector('{B}').dataset.fb === 'idle'", timeout=4000)
        st["status"] = 403
        pg.locator(sel).click(); pg.wait_for_function(f"document.querySelector('{B}').dataset.fb === 'fail'", timeout=10000); pg.wait_for_timeout(200)
        ok(lab() == "Not allowed" and "didn't allow" in pg.inner_text("#toast"), f"403: Not allowed, with the reason in the toast ({lab()!r})")
        w2 = w()
        pg.wait_for_function(f"document.querySelector('{B}').dataset.fb === 'idle'", timeout=6000)
        st["status"] = 500
        pg.locator(sel).click(); pg.wait_for_function(f"document.querySelector('{B}').dataset.fb === 'fail'", timeout=10000); pg.wait_for_timeout(200)
        ok(lab() == "Couldn't start" and "500" in pg.inner_text("#toast"), f"500: Couldn't start ({lab()!r})")
        ok(w0 == w1 == w2 == w(), f"No width change ({w0} {w1} {w2} {w()})")
    ok(not errs, f"No page errors {errs[:2]}")
    br.close()

print(f"\n{len(failures)} failed" if failures else "\nall passed")
raise SystemExit(1 if failures else 0)
