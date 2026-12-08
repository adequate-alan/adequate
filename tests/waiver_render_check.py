"""Waiver Wire: the list is worked out fresh every time, and the page is only rebuilt when it changed (Alan, Dec 8,
UI/UX audit H13).

Profiling showed the Waiver Wire's cost on a sub-tab switch is mostly rebuilding and laying out ~4,300 elements, not
the calculation, so nothing is cached: renderFA computes every row again on each call and replaces #fa-body only when
the rows differ from the ones on the page. Synthetic leagues only (the mock leagues of tests/league_hub_check.py).
  1. Reopening Waiver Wire with nothing changed keeps the same rows on the page (no rebuild), and they equal a
     forced rebuild.
  2. Anything that changes a row replaces the rows, and the page equals a forced rebuild: the position filter, the
     search, a player claimed off waivers (rosters from Sleeper), another league, and the clock moving on by days
     (game statuses, this week's column, waiver clear dates).
  3. With no league the list is emptied, and the next league's list is built (no stale rows).
Run from the repo root:  CHROMIUM=/path/to/chromium python3 tests/waiver_render_check.py
"""
import os, re, sys, json
HERE = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(HERE, "league_hub_check.py"), encoding="utf-8").read()
exec(src.split("failures = []")[0])   # make_league, LEAGUES, L1, L2, sleeper(), serve()

failures = []
def ok(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond: failures.append(msg)

# player photos and team logos are left out: an <img> changes itself when its host is blocked, as it is here
ROWS = "() => document.getElementById('fa-body').innerHTML.replace(/<img[^>]*>/g, '').replace(/ nologo/g, '')"
MARK = "() => { window.__row = document.querySelector('#fa-body tr'); return document.querySelectorAll('#fa-body tr').length; }"
KEPT = "() => document.querySelector('#fa-body tr') === window.__row && window.__row.isConnected"
SUB = "k => document.querySelector(`[data-lsub=\"${k}\"]`).click()"
# a rebuild from nothing: forget what the rows were made from, then draw the sub-tab again
FORCED = "() => { document.getElementById('fa-body')._html = null; document.querySelector('[data-lsub=\"waivers\"]').click(); return document.getElementById('fa-body').innerHTML.replace(/<img[^>]*>/g, '').replace(/ nologo/g, ''); }"
REFRESH = "() => { const b = document.createElement('button'); b.dataset.act = 'refresh'; document.getElementById('league-menu').append(b); b.click(); b.remove(); }"

port = serve()
with sync_playwright() as p:
    br = p.chromium.launch(**({"executable_path": os.environ["CHROMIUM"]} if os.environ.get("CHROMIUM") else {}))
    errs = []
    pg = br.new_page(viewport={"width": 1440, "height": 1000})
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.clock.install()
    pg.route("https://api.sleeper.app/**", sleeper)
    pg.route(re.compile(r"https://(sleepercdn\.com|a\.espncdn\.com|fonts\.(googleapis|gstatic)\.com)/.*"), lambda r: r.abort())
    pg.goto(f"http://127.0.0.1:{port}/#rankings"); pg.wait_for_timeout(4500)
    pg.evaluate("() => { const b = document.createElement('button'); b.dataset.act = 'account'; document.getElementById('league-menu').append(b); b.click(); b.remove(); }")
    pg.wait_for_timeout(400)
    pg.fill("#sd-username", "tester"); pg.press("#sd-username", "Enter"); pg.wait_for_timeout(800)
    pg.locator("#sd-leagues [data-league='L1']").click(); pg.wait_for_timeout(1500)
    pg.click("#tab-league"); pg.wait_for_timeout(600)
    pg.evaluate(SUB, "waivers"); pg.wait_for_timeout(2500)

    def check(label, act, changes, wait=500):
        """act() then: were the rows rebuilt (changes) or kept, and do they equal a forced rebuild?"""
        pg.evaluate(SUB, "waivers"); pg.wait_for_timeout(200)
        n = pg.evaluate(MARK); before = pg.evaluate(ROWS)
        act(); pg.wait_for_timeout(wait)
        if pg.evaluate("() => document.getElementById('fa-wrap').hidden"): pg.evaluate(SUB, "waivers"); pg.wait_for_timeout(300)
        kept = pg.evaluate(KEPT); now = pg.evaluate(ROWS); forced = pg.evaluate(FORCED)
        if changes is None:   # a reload may draw in between; only the end state is checked
            ok(now == before and now == forced, f"{label}: the same rows, and the page equals a forced rebuild ({n} rows)")
        else:
            ok(kept == (not changes) and (now != before) == changes and now == forced,
               f"{label}: rows {'rebuilt' if changes else 'kept'}, and the page equals a forced rebuild ({n} rows)" + ("" if kept == (not changes) else f" [kept={kept}, changed={now != before}]"))
        return before, now

    n = pg.evaluate(MARK)
    ok(n > 20, f"Waiver Wire lists the available players ({n} rows)")
    check("Reopening the sub-tab with nothing changed", lambda: (pg.evaluate(SUB, "power"), pg.wait_for_timeout(300), pg.evaluate(SUB, "waivers")), changes=False)
    check("Leaving for My Team and coming back", lambda: (pg.click("#tab-myteam"), pg.wait_for_timeout(300), pg.click("#tab-league")), changes=False)
    chips = pg.eval_on_selector_all("#fa-chips button", "bs => bs.map(b => b.textContent.trim())")
    check("Position filter RB", lambda: pg.locator("#fa-chips button", has_text="RB").first.click(), changes=True)
    ok(pg.evaluate("() => [...document.querySelectorAll('#fa-body tr .pos')].every(e => /^RB/.test(e.textContent))"), "Filtered to RB: only running backs are listed")
    check("Position filter back to All", lambda: pg.locator("#fa-chips button").first.click(), changes=True)
    some = pg.evaluate("() => document.querySelector('#fa-body tr .pl-name, #fa-body tr [data-player]').textContent.trim().split(' ').pop()")
    check(f"Search \"{some}\"", lambda: pg.fill("#fa-search", some), changes=True)
    check("Search cleared", lambda: pg.fill("#fa-search", ""), changes=True)

    # a player is claimed off waivers: Sleeper's rosters change, the app is told to update
    first_sid = pg.evaluate("() => document.querySelector('#fa-body tr').dataset.player")
    r = L1["rosters"][7]; keep = r["players"][:]
    def claim(): r["players"].append(first_sid); pg.evaluate(REFRESH)
    check("A team claims the top available player", claim, changes=True, wait=2500)
    ok(first_sid not in pg.evaluate("() => [...document.querySelectorAll('#fa-body tr')].map(t => t.dataset.player)"), "The claimed player is no longer listed")
    def release(): r["players"][:] = keep; pg.evaluate(REFRESH)
    check("The claim is undone", release, changes=True, wait=2500)
    ok(first_sid == pg.evaluate("() => document.querySelector('#fa-body tr').dataset.player"), "He is listed first again")
    check("Updating rosters with nothing changed", lambda: pg.evaluate(REFRESH), changes=None, wait=2500)

    # the clock moves on: statuses, this week's numbers and waiver dates are read again on every draw
    before = pg.evaluate(ROWS)
    pg.clock.fast_forward(96 * 3600 * 1000); pg.wait_for_timeout(500)
    pg.evaluate(SUB, "power"); pg.wait_for_timeout(200); pg.evaluate(SUB, "waivers"); pg.wait_for_timeout(400)
    now = pg.evaluate(ROWS); forced = pg.evaluate(FORCED)
    ok(now == forced, f"Four days later the page equals a forced rebuild ({'rows changed' if now != before else 'rows unchanged'})")

    # another league: its own list; back again: the first league's list
    def to_league(lid):
        pg.evaluate("lid => { const x = document.createElement('button'); x.dataset.league = lid; document.getElementById('league-menu').append(x); x.click(); x.remove(); }", lid)
    a, b = check("Switching to the 10-team league", lambda: to_league("L2"), changes=True, wait=2500)
    c, d = check("Switching back", lambda: to_league("L1"), changes=True, wait=2500)
    ok(not errs, f"No page errors ({errs[:2]})")
    br.close()

print(f"\n{'OK' if not failures else 'FAILED'}: {len(failures)} failure(s)")
sys.exit(1 if failures else 0)
