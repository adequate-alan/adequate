"""Search across positions check (Alan, Dec 8, UI/UX audit M1).

Run from the repo root:  CHROMIUM=/path/to/chromium python3 tests/search_positions_check.py

The board's search looks inside the selected position. Searching "Lamb" on the RB tab said "No players match", though
the player is on the board at WR. Now the empty board names the matches at other positions; a name is a button that
goes to All and scrolls to him. The filter never changes while you type (Alan), only on that click.
The queries are picked from the board on the page, so the suite follows any rankings. Checks: the message for one
match, for several positions, for more than four matches and for no match anywhere; the typed case is kept; typing never
changes the position; a click goes to All with the search kept, his row on screen and flashed; keyboard; the Week and
production views; a league's Show filter narrows the names; phones; both themes; no page errors. SHOTS=dir saves screenshots.
"""
import os, re, sys, json
HERE = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(HERE, "league_hub_check.py"), encoding="utf-8").read()
exec(src.split("failures = []")[0])   # make_league, LEAGUES, L1, L2, sleeper(), serve()

failures = []
def ok(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond: failures.append(msg)

ROWS = """() => [...document.querySelectorAll('#rank-body tr.player')].map(tr => ({ id: tr.dataset.id, name: tr.querySelector('.pl-name').textContent.trim(),
  text: tr.querySelector('.pl-text').textContent.replace(/\\s+/g, ' ').trim().toLowerCase(), pos: (tr.querySelector('.pos') || {}).className.replace('pos', '').trim().split(' ')[0] }))"""
STATE = """() => { const e = document.querySelector('#rank-body td.empty'), on = document.querySelector('#pos-chips [aria-pressed=true]');
  return { empty: e ? e.textContent.replace(/\\s+/g, ' ').trim() : null, btns: e ? [...e.querySelectorAll('[data-rk-else]')].map(b => ({ id: b.dataset.rkElse, t: b.textContent.trim(), h: b.getBoundingClientRect().height })) : [],
    pos: on && on.dataset.pos, rows: document.querySelectorAll('#rank-body tr.player').length, q: document.getElementById('rank-search').value,
    doc: document.documentElement.scrollWidth - innerWidth }; }"""

port = serve()
with sync_playwright() as p:
    br = p.chromium.launch(**({"executable_path": os.environ["CHROMIUM"]} if os.environ.get("CHROMIUM") else {}))
    errs = []
    def page(w=1440, h=900, theme="dark", league=False, mobile=False):
        ctx = br.new_context(viewport={"width": w, "height": h}, device_scale_factor=1, **({"has_touch": True, "is_mobile": True} if mobile else {}))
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
    def pos(pg, f): pg.evaluate("f => document.querySelector(`#pos-chips [data-pos='${f}']`).click()", f); pg.wait_for_timeout(300)
    def typ(pg, q): pg.fill("#rank-search", q); pg.wait_for_timeout(350)
    def shot(pg, name):
        if os.environ.get("SHOTS"): os.makedirs(os.environ["SHOTS"], exist_ok=True); pg.screenshot(path=os.path.join(os.environ["SHOTS"], name + ".png"))

    # ---- pick the queries from the board on the page ----
    pg = page()
    board = [r for r in pg.evaluate(ROWS) if r["pos"] in ("QB", "RB", "WR", "TE")]
    ok(len(board) > 150, f"the board is on the page ({len(board)} players)")
    hit = lambda q: [r for r in board if q.lower() in r["text"]]
    one = next(r for r in board if r["pos"] == "WR" and len(r["name"].split()[-1]) >= 4 and [x["id"] for x in hit(r["name"].split()[-1])] == [r["id"]])
    Q1 = one["name"].split()[-1]
    subs = sorted({r["name"].lower()[i:i + 3] for r in board for i in range(len(r["name"]) - 2) if " " not in r["name"][i:i + 3]})
    multi = next(q for q in subs if not [r for r in hit(q) if r["pos"] == "QB"] and 2 <= len(hit(q)) <= 4 and len({r["pos"] for r in hit(q)}) >= 2)
    many = next(q for q in subs if not [r for r in hit(q) if r["pos"] == "QB"] and len(hit(q)) >= 6)
    print(f"     queries: one {Q1!r} ({one['name']}), several positions {multi!r} ({len(hit(multi))}), many {many!r} ({len(hit(many))})")

    # ---- one match at another position ----
    pos(pg, "RB"); typ(pg, Q1.upper()[:1] + Q1[1:])
    s = pg.evaluate(STATE)
    ok(s["empty"] == f"No RB matches “{Q1}”. 1 in WR: {one['name']}" and s["pos"] == "RB" and s["rows"] == 0, f"RB tab: the empty board names the match at WR ({s['empty']!r})")
    typ(pg, "  " + Q1.upper() + " "); s = pg.evaluate(STATE)
    ok(f"“{Q1.upper()}”" in s["empty"] and one["name"] in s["empty"], f"the message keeps the case as typed ({s['empty']!r})")
    ok(s["pos"] == "RB" and s["q"].strip() == Q1.upper(), "typing never changes the position")
    shot(pg, "one_match_1440_dark")
    pg.locator("[data-rk-else]").first.click(); pg.wait_for_timeout(900)
    s = pg.evaluate(STATE)
    row = pg.evaluate("id => { const tr = document.querySelector(`#rank-body tr[data-id='${id}']`); if (!tr) return null; const r = tr.getBoundingClientRect(); return { on: r.top >= 0 && r.bottom <= innerHeight, flash: tr.classList.contains('flash') }; }", one["id"])
    ok(s["pos"] == "ALL" and s["q"].strip() == Q1.upper() and s["rows"] == 1 and row and row["on"] and row["flash"], f"a click goes to All with the search kept, his row on screen and flashed ({s['pos']}, {s['rows']} rows, {row})")

    # ---- a match on the tab itself: the ordinary result, no message ----
    pos(pg, "WR"); s = pg.evaluate(STATE)
    ok(s["rows"] == 1 and s["empty"] is None, "on his own position the search finds him as before")

    # ---- several positions, more than four, and nobody ----
    pos(pg, "QB"); typ(pg, multi); s = pg.evaluate(STATE); want = hit(multi)
    ok(s["empty"].startswith(f"No QB matches “{multi}”. {len(want)} at other positions: ") and len(s["btns"]) == len(want) and all(any(b["id"] == r["id"] and b["t"].endswith(r["pos"]) for b in s["btns"]) for r in want),
       f"several positions: every match is named with its position ({s['empty']!r})")
    typ(pg, many); s = pg.evaluate(STATE); want = hit(many)
    ok(len(s["btns"]) == 5 and s["btns"][-1]["id"] == "" and s["btns"][-1]["t"] == f"and {len(want) - 4} more in All" and s["empty"].count(str(len(want))) >= 1, f"more than four: four names and the rest in All ({s['empty']!r})")
    pg.locator("[data-rk-else='']").click(); pg.wait_for_timeout(400); s = pg.evaluate(STATE)
    ok(s["pos"] == "ALL" and s["rows"] == len(want) and s["q"] == many, f"the rest opens All with the search kept ({s['rows']} rows)")
    pos(pg, "TE"); typ(pg, "zzqx"); s = pg.evaluate(STATE)
    ok(s["empty"] == "No TE matches “zzqx”." and not s["btns"], f"nobody anywhere: a plain message ({s['empty']!r})")
    pos(pg, "ALL"); s = pg.evaluate(STATE)
    ok(s["empty"] == "No players match “zzqx”.", f"All keeps its message ({s['empty']!r})")
    typ(pg, "<b>x"); s = pg.evaluate(STATE)
    ok("“<b>x”" in s["empty"] and pg.evaluate("() => !document.querySelector('#rank-body td.empty b')"), "typed text is shown as text")

    # ---- keyboard ----
    pos(pg, "RB"); typ(pg, Q1)
    pg.focus("#rank-search"); pg.keyboard.press("Tab")
    for _ in range(12):
        if pg.evaluate("() => document.activeElement.matches('[data-rk-else]')"): break
        pg.keyboard.press("Tab")
    foc = pg.evaluate("() => { const a = document.activeElement; return a.matches('[data-rk-else]') && getComputedStyle(a).outlineStyle !== 'none'; }")
    pg.keyboard.press("Enter"); pg.wait_for_timeout(700); s = pg.evaluate(STATE)
    ok(foc and s["pos"] == "ALL" and s["rows"] == 1, "keyboard: the name takes focus with a visible ring and Enter goes to him")

    # ---- other views: production and a week ----
    pos(pg, "RB")
    pg.evaluate("() => { const s = document.getElementById('rk-sort'); s.value = 'ppg'; s.dispatchEvent(new Event('change')); }"); pg.wait_for_timeout(900)
    s = pg.evaluate(STATE)
    ok(s["empty"] and s["empty"].startswith(f"No RB matches “{Q1}”. 1 in WR: "), f"Season PPG: the same message ({s['empty']!r})")
    pg.locator("[data-rk-else]").first.click(); pg.wait_for_timeout(900); s = pg.evaluate(STATE)
    ok(s["pos"] == "ALL" and pg.evaluate("() => document.getElementById('rk-sort').value") == "ppg", "the click changes the position only, never the sort")
    # the ROS PPG sort (the projection view from H2) recovers the same way (Alan, Dec 8)
    pos(pg, "RB")
    pg.evaluate("() => { const s = document.getElementById('rk-sort'); s.value = 'ros'; s.dispatchEvent(new Event('change')); }"); pg.wait_for_timeout(1500)
    s = pg.evaluate(STATE)
    ok(s["empty"] and s["empty"].startswith(f"No RB matches “{Q1}”. 1 in WR: "), f"ROS PPG: the same message ({s['empty']!r})")
    pg.locator("[data-rk-else]").first.click(); pg.wait_for_timeout(900); s = pg.evaluate(STATE)
    ok(s["pos"] == "ALL" and pg.evaluate("() => document.getElementById('rk-sort').value") == "ros" and pg.input_value("#rank-search") == Q1, f"ROS PPG: the click goes to All with the search and the sort kept ({s['pos']})")
    ok(pg.evaluate("() => !!document.querySelector('#rank-body tr.player.flash .pnum')"), "ROS PPG: his projected row is shown and flashed")
    pg.context.close()

    # ---- a league's Show filter narrows the names ----
    pg = page(league=True)
    mine = [r for r in pg.evaluate("""() => { const s = document.getElementById('owner-filter'); s.value = 'mine'; s.dispatchEvent(new Event('change')); return 1; }""") and (pg.wait_for_timeout(500) or pg.evaluate(ROWS))]
    mw = next((r for r in mine if r["pos"] == "WR"), None) or next(r for r in mine if r["pos"] != "QB")
    q = mw["name"].split()[-1]; other = "QB" if mw["pos"] != "QB" else "TE"
    pos(pg, other); typ(pg, q); s = pg.evaluate(STATE)
    ok(s["empty"] and any(b["id"] == mw["id"] for b in s["btns"]), f"with Show set to My Team, a rostered match is named ({s['empty']!r})")
    typ(pg, Q1); s = pg.evaluate(STATE)
    on_mine = any(r["id"] == one["id"] for r in mine)
    ok(on_mine or (s["empty"] == f"No {other} matches “{Q1}”." and not s["btns"]), f"a player the Show filter hides is not offered ({s['empty']!r})")
    pg.context.close()

    # ---- phones and themes ----
    for w, theme in [(390, "dark"), (390, "light"), (320, "dark"), (1440, "light")]:
        pg = page(w=w, h=844 if w < 600 else 900, theme=theme, mobile=w < 600)
        pos(pg, "QB"); typ(pg, many); s = pg.evaluate(STATE)
        ok(s["doc"] <= 0 and len(s["btns"]) == 5 and (w >= 600 or min(b["h"] for b in s["btns"]) >= 28), f"{w}px {theme}: the names fit, no sideways overflow, targets {sorted({round(b['h']) for b in s['btns']})}px")
        con = pg.evaluate("""() => { const lum = c => { const m = c.match(/[\\d.]+/g).map(Number).slice(0, 3).map(v => { v /= 255; return v <= .03928 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4; }); return .2126 * m[0] + .7152 * m[1] + .0722 * m[2]; };
          const bg = e => { for (; e; e = e.parentElement) { const c = getComputedStyle(e).backgroundColor; if (c && !/rgba\\(.*, 0\\)|transparent/.test(c)) return c; } return getComputedStyle(document.body).backgroundColor; };
          return ['#rank-body td.empty', '.rk-else', '.rk-else-pos'].map(q => { const e = document.querySelector(q), a = lum(getComputedStyle(e).color), b = lum(bg(e)); return Math.round((Math.max(a, b) + .05) / (Math.min(a, b) + .05) * 10) / 10; }); }""")
        ok(min(con) >= 4.5, f"{w}px {theme}: text contrast {con}")
        shot(pg, f"many_{w}_{theme}")
        pg.locator("[data-rk-else]").first.tap() if w < 600 else pg.locator("[data-rk-else]").first.click()
        pg.wait_for_timeout(900); s = pg.evaluate(STATE)
        ok(s["pos"] == "ALL" and s["rows"] == len(hit(many)), f"{w}px: the name goes to All")
        pg.context.close()

    ok(not errs, f"no page errors ({errs[:2]})")
    br.close()

print()
if failures:
    print(f"{len(failures)} FAILED"); [print("  - " + f) for f in failures]; sys.exit(1)
print("All search across positions checks passed.")
