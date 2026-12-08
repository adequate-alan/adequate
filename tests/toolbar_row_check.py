"""Rankings toolbar check: switching AM Board / League-adjusted keeps one row (Alan, Dec 8, UI/UX audit M2).

Run from the repo root:  CHROMIUM=/path/to/chromium python3 tests/toolbar_row_check.py

With a league connected, the AM Board view adds the Board picker. It sat first on the row, so the view switch itself
moved 284px sideways and the search wrapped to a second row: the board dropped 42px on every switch. From 1280px the
picker now sits after Sort, in the free space before the search; the search gives up width before anything wraps.
Synthetic leagues only (tests/league_hub_check.py). Checks, at sampled widths 1280 to 1920px in both themes: switching
views moves neither the switch, the position chips, Week, Sort nor the first player; the toolbar is one row in both
views; the picker shows the board's name, its list and its aria-label still say "your format"; the search keeps at
least 120px and Show stays; picking the other board and switching back; no sideways overflow. Without a league the
toolbar is as before (Board first, with its label). Below 1280px the picker keeps its own row. No page errors.
"""
import os, re, sys, json
HERE = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(HERE, "league_hub_check.py"), encoding="utf-8").read()
exec(src.split("failures = []")[0])   # make_league, LEAGUES, L1, L2, sleeper(), serve()

failures = []
def ok(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond: failures.append(msg)

STATE = """() => { const vis = e => !!e && !e.hidden && getComputedStyle(e).display !== 'none' && e.getClientRects().length > 0;
  const r = e => { if (!vis(e)) return null; const b = e.getBoundingClientRect(); return [Math.round(b.left), Math.round(b.top + scrollY), Math.round(b.width), Math.round(b.height)]; }, $ = id => document.getElementById(id);
  const row = document.querySelector('#rank-body tr.player'), c = document.querySelector('#panel-rankings .controls'), bl = $('rk-board-lab'), bb = bl.querySelector('.dd-btn');
  return { ctl: Math.round(c.getBoundingClientRect().height), row: Math.round(row.getBoundingClientRect().top + scrollY), sw: r(document.querySelector('.view-toggle')), chips: r($('pos-chips')), week: r($('rk-week-lab')), sort: r($('rk-sort-lab')),
    board: r(bl), boardLab: vis(bl.querySelector('span')), boardText: bb ? bb.querySelector('.dd-label').textContent : null, boardAria: bb ? bb.getAttribute('aria-label') : null, boardClip: bb ? bb.querySelector('.dd-label').scrollWidth - bb.querySelector('.dd-label').clientWidth : 0,
    opts: [...$('rk-board').options].map(o => o.textContent), search: r($('rank-search')), show: r($('owner-filter-wrap')), showLab: vis(document.querySelector('#owner-filter-wrap > span')),
    view: (document.querySelector('.vt-btn[aria-pressed=true]') || { dataset: {} }).dataset.view, doc: document.documentElement.scrollWidth - innerWidth }; }"""

port = serve()
with sync_playwright() as p:
    br = p.chromium.launch(**({"executable_path": os.environ["CHROMIUM"]} if os.environ.get("CHROMIUM") else {}))
    errs = []
    def page(w, h=900, theme="dark", league=True):
        ctx = br.new_context(viewport={"width": w, "height": h}, device_scale_factor=1)
        pg = ctx.new_page()
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.clock.install()
        pg.route("https://api.sleeper.app/**", sleeper)
        pg.route(re.compile(r"https://(sleepercdn\.com|a\.espncdn\.com|fonts\.(googleapis|gstatic)\.com)/.*"), lambda r: r.abort())
        pg.add_init_script(f"if (!sessionStorage.getItem('t')) {{ sessionStorage.setItem('t', '1'); localStorage.clear(); localStorage.setItem('spm_theme', '{theme}'); }}")
        pg.goto(f"http://127.0.0.1:{port}/#rankings"); pg.wait_for_selector("#rank-body tr.player"); pg.wait_for_timeout(1500)
        if league:
            pg.evaluate("() => { const b = document.createElement('button'); b.dataset.act = 'account'; document.getElementById('league-menu').append(b); b.click(); b.remove(); }")
            pg.wait_for_timeout(400)
            pg.fill("#sd-username", "tester"); pg.press("#sd-username", "Enter"); pg.wait_for_timeout(800)
            pg.locator("#sd-leagues [data-league='L1']").click(); pg.wait_for_timeout(1800)
            pg.evaluate("() => document.getElementById('tab-rankings').click()"); pg.wait_for_timeout(600)
        return pg
    def view(pg, v): pg.evaluate("v => document.querySelector(`.vt-btn[data-view='${v}']`).click()", v); pg.wait_for_timeout(450); return pg.evaluate(STATE)
    def shot(pg, name):
        if os.environ.get("SHOTS"): os.makedirs(os.environ["SHOTS"], exist_ok=True); pg.screenshot(path=os.path.join(os.environ["SHOTS"], name + ".png"))

    for w, theme in [(1280, "dark"), (1300, "light"), (1339, "dark"), (1340, "light"), (1366, "dark"), (1440, "light"), (1440, "dark"), (1920, "light")]:
        pg = page(w, theme=theme)
        lg = view(pg, "league"); shot(pg, f"league_{w}_{theme}")
        ba = view(pg, "base"); shot(pg, f"base_{w}_{theme}")
        same = [k for k in ("sw", "chips", "week", "sort", "row", "ctl") if lg[k] != ba[k]]
        ok(lg["view"] == "league" and ba["view"] == "base" and not same, f"{w}px {theme}: switching views moves neither the switch, the chips, Week, Sort nor the first player (moved: {same or 'nothing'}; first player {lg['row']} / {ba['row']})")
        ok(lg["ctl"] <= 60 and ba["ctl"] <= 60 and lg["board"] is None and ba["board"] and ba["board"][1] == ba["sort"][1] and ba["board"][0] > ba["sort"][0] + ba["sort"][2] and ba["board"][0] + ba["board"][2] < ba["search"][0],
           f"{w}px: one row in both views, the Board picker between Sort and the search ({ba['board']})")
        ok(ba["search"][2] >= 120 and ba["show"] and ba["show"][1] == ba["sort"][1] and ba["show"][0] + ba["show"][2] <= w and ba["doc"] <= 0 and lg["doc"] <= 0, f"{w}px: the search keeps {ba['search'][2]}px, Show stays on the row, no sideways overflow")
        ok(ba["boardText"] and "your format" not in ba["boardText"] and ba["boardClip"] <= 0 and "your format" in ba["boardAria"] and any("your format" in o for o in ba["opts"]),
           f"{w}px: the picker shows the board's name in full ({ba['boardText']!r}); its list and aria-label still mark your format")
        if w in (1280, 1440):
            other = pg.evaluate("() => { const s = document.getElementById('rk-board'); const o = [...s.options].find(o => !o.selected); s.value = o.value; s.dispatchEvent(new Event('change')); return o.textContent; }")
            pg.wait_for_timeout(700); b2 = pg.evaluate(STATE)
            ok(b2["boardText"] == other and b2["ctl"] <= 60 and all(b2[k] == ba[k] for k in ("sw", "chips", "week", "sort")), f"{w}px: picking the other board ({other!r}) keeps the row")
            l2 = view(pg, "league"); b3 = view(pg, "base")
            # the toolbar itself stays put; the "Edit <board>" offer under it, for a board that isn't the edited one, is a separate older shift this change doesn't touch
            ok(all(l2[k] == b3[k] for k in ("chips", "week", "sort", "ctl")) and l2["sw"][0] == b3["sw"][0], f"{w}px: and switching views still moves nothing in the toolbar")
        pg.context.close()

    # ---- keyboard order follows the screen closely enough: the picker is reachable, focus is visible ----
    pg = page(1440); view(pg, "base")
    pg.focus("#rk-board-lab .dd-btn")
    ok(pg.evaluate("() => { const a = document.activeElement; return a.matches('#rk-board-lab .dd-btn') && a.getBoundingClientRect().width > 0; }"), "the picker takes keyboard focus")
    pg.keyboard.press("Enter"); pg.wait_for_timeout(250)
    ok(pg.evaluate("() => [...document.querySelectorAll('[role=option]')].some(o => /your format/.test(o.textContent))"), "its open list marks your format")
    pg.keyboard.press("Escape"); pg.context.close()

    # ---- without a league: as before ----
    pg = page(1440, league=False); s = pg.evaluate(STATE)
    ok(s["sw"] is None and s["board"] and s["boardLab"] and s["board"][0] < s["chips"][0] and s["showLab"] is False or s["board"] and s["boardLab"] and s["board"][0] < s["chips"][0], f"no league, 1440px: Board first with its label, before the position chips ({s['board']}, chips {s['chips']})")
    ok(s["ctl"] <= 60 and s["search"][2] == 220, f"no league: one row, the search at its full 220px ({s['search']})")
    pg.context.close()

    # ---- below 1280px: the picker keeps its own row, with its label ----
    pg = page(1279); ba = view(pg, "base")
    ok(ba["board"] and ba["boardLab"] and ba["board"][1] < ba["sw"][1] and ba["showLab"] and ba["doc"] <= 0, f"1279px: the picker keeps its own row above the switch ({ba['board']}, switch {ba['sw']})")
    pg.context.close()

    ok(not errs, f"no page errors ({errs[:2]})")
    br.close()

print()
if failures:
    print(f"{len(failures)} FAILED"); [print("  - " + f) for f in failures]; sys.exit(1)
print("All toolbar row checks passed.")
