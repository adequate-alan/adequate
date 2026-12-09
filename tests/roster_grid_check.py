#!/usr/bin/env python3
"""Trade calculator: the roster picker is a stationary grid (audit H4, Alan Dec 8).

In a 2-team league trade the partner's roster is a wrapped grid, highest value first, ABOVE the players already in
the trade: adding or removing players never moves it, and the selected players keep their place and order. A roster
that doesn't fit scrolls inside a capped height, keeps its scroll position and focus through adds, and gets compact
All / QB / RB / WR / TE filters that never change the grid's height or the trade. Clear and Undo leave the grid where
it is. 3-team mode keeps its send-to list, also above the trade. Synthetic league only.

Run: python3 tests/roster_grid_check.py
"""
import os, re, sys, pathlib
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
src = (ROOT / "tests" / "league_hub_check.py").read_text()
exec(src.split("failures = []")[0])   # sleeper(), serve(), L1

failures = []
def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok or detail == "" else f"  [{detail}]"))
    if not ok: failures.append(name)

G = """s => { const box = document.getElementById('teamroster-' + s), g = box.querySelector('.rs-strip'), list = document.getElementById('roster-' + s); if (!g) return null;
  const r = g.getBoundingClientRect(), cards = [...g.querySelectorAll('.rs-card')], num = e => Number((e.querySelector('.rs-val') || { textContent: '-1' }).textContent.replace(/,/g, ''));
  const rows = [...list.querySelectorAll('li')].filter(li => li.querySelector('.pl-link, .tc-name, b'));
  return { top: Math.round(r.top + scrollY), h: Math.round(r.height), n: cards.length, vals: cards.filter(c => c.matches('button')).map(num), st: g.scrollTop, scrolls: g.scrollHeight > g.clientHeight + 2, sideways: g.scrollWidth > g.clientWidth + 2,
    above: !!(box.compareDocumentPosition(list) & Node.DOCUMENT_POSITION_FOLLOWING), on: cards.filter(c => c.classList.contains('on')).map(c => c.dataset.id),
    faces: cards.filter(c => c.querySelector('.face')).length, pos: cards.filter(c => c.querySelector('.pos, .pos-plain')).length, names: cards.filter(c => c.querySelector('.rs-name').textContent.trim()).length,
    filt: [...box.querySelectorAll('.rs-pos button')].map(b => [b.dataset.rsPos, b.getAttribute('aria-pressed'), b.textContent]), listTop: Math.round(list.getBoundingClientRect().top + scrollY),
    rowTops: [...list.children].map(li => Math.round(li.getBoundingClientRect().top + scrollY)), over: document.documentElement.scrollWidth - innerWidth }; }"""
def setsel(pg, id_, v):
    pg.evaluate("([id, v]) => { const s = document.getElementById(id); s.value = v; s.dispatchEvent(new Event('change', { bubbles: true })); }", [id_, v]); pg.wait_for_timeout(500)
def tap(pg, side, i):   # a real click handler call that doesn't scroll anything (the test measures scroll itself)
    pg.evaluate("([s, i]) => document.querySelectorAll('#teamroster-' + s + ' button.rs-card')[i].click()", [side, i]); pg.wait_for_timeout(300)

PORT = serve()
with sync_playwright() as pw:
    br = pw.chromium.launch(**({"executable_path": os.environ["CHROMIUM"]} if os.environ.get("CHROMIUM") else {}))
    for width in (1440, 390):
        tag = str(width); cap = 292 if width > 560 else 262
        ctx = br.new_context(viewport={"width": width, "height": 900}, **({"has_touch": True, "is_mobile": True} if width < 600 else {}))
        pg = ctx.new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.route("https://api.sleeper.app/**", sleeper)
        pg.route(re.compile(r"https://(sleepercdn\.com|a\.espncdn\.com|fonts\.(googleapis|gstatic)\.com)/.*"), lambda r: r.abort())
        pg.add_init_script("if (!sessionStorage.getItem('t')) { sessionStorage.setItem('t', '1'); localStorage.clear(); }")
        pg.goto(f"http://127.0.0.1:{PORT}/#rankings"); pg.wait_for_selector("#rank-body tr.player", state="attached"); pg.wait_for_timeout(1500)
        pg.evaluate("() => { const b = document.createElement('button'); b.dataset.act = 'account'; document.getElementById('league-menu').append(b); b.click(); b.remove(); }")
        pg.wait_for_timeout(400); pg.fill("#sd-username", "tester"); pg.press("#sd-username", "Enter")
        pg.wait_for_selector("#sd-leagues [data-league='L1']"); pg.wait_for_timeout(200)
        pg.click("#sd-leagues [data-league='L1']"); pg.wait_for_function("() => !document.querySelector('dialog[open]')"); pg.wait_for_timeout(1500)
        # opened straight on the calculator (the grid is drawn before the tab has a size): the position filters are
        # decided before the first add, so the first add doesn't push the grid down (Dec 9, final regression pass)
        pg.goto(f"http://127.0.0.1:{PORT}/#trade"); pg.wait_for_selector("#panel-trade .rs-strip"); pg.wait_for_timeout(2500)
        FIRST = "() => { const g = document.querySelector('#panel-trade .rs-strip'); return { top: Math.round(g.getBoundingClientRect().top + scrollY), h: Math.round(g.getBoundingClientRect().height), filters: document.querySelectorAll('#panel-trade .rs-pos').length }; }"
        f0 = pg.evaluate(FIRST)
        pg.evaluate("() => document.querySelector('#panel-trade .rs-strip button.rs-card').click()"); pg.wait_for_timeout(500)
        f1 = pg.evaluate(FIRST)
        check(f"[{tag}] opened straight on the calculator, the first add doesn't move the grid", f1["top"] == f0["top"] and f1["h"] == f0["h"] and f1["filters"] == f0["filters"], str((f0, f1)))
        pg.click("#clear-btn"); pg.wait_for_timeout(300)
        pg.click("#tab-trade"); pg.wait_for_timeout(600)
        t2 = pg.evaluate("() => [...document.getElementById('team-B').options].filter(o => o.value && !o.disabled && !o.hidden)[1].value"); setsel(pg, "team-B", t2); pg.wait_for_timeout(400)

        a0, b0 = pg.evaluate(G, "A"), pg.evaluate(G, "B")
        n = len(L1["rosters"][0]["players"])
        check(f"[{tag}] each side shows a roster grid above the players in the trade", bool(a0 and b0) and a0["above"] and b0["above"], str((a0 and a0["above"], b0 and b0["above"])))
        check(f"[{tag}] the whole roster is in the grid, none off to the side", a0["n"] >= 10 and b0["n"] >= 10 and not a0["sideways"] and not b0["sideways"] and a0["over"] <= 0, str((a0["n"], b0["n"], a0["over"])))
        check(f"[{tag}] highest value first", a0["vals"] == sorted(a0["vals"], reverse=True) and b0["vals"] == sorted(b0["vals"], reverse=True))
        check(f"[{tag}] every card keeps photo, position and name", a0["faces"] == a0["pos"] == a0["names"] == a0["n"])
        check(f"[{tag}] the grid's height is capped", a0["h"] <= cap + 1 and b0["h"] <= cap + 1, str((a0["h"], b0["h"])))

        # adding never moves the grid; the selected players keep their place and order
        pg.evaluate("() => { const g = document.querySelector('#teamroster-A .rs-strip'); g.scrollTop = 40; }"); st0 = pg.evaluate(G, "A")["st"]
        ids = pg.evaluate("() => [...document.querySelectorAll('#teamroster-A button.rs-card')].map(c => c.dataset.id)")
        tap(pg, "A", 1); a1 = pg.evaluate(G, "A"); tap(pg, "A", 4); a2 = pg.evaluate(G, "A"); tap(pg, "A", 6); a3 = pg.evaluate(G, "A")
        check(f"[{tag}] three adds: the grid hasn't moved or changed size", [x["top"] for x in (a1, a2, a3)] == [a0["top"]] * 3 and [x["h"] for x in (a1, a2, a3)] == [a0["h"]] * 3, str([(x["top"], x["h"]) for x in (a0, a1, a2, a3)]))
        check(f"[{tag}] the grid keeps its scroll position", a3["st"] == st0, f"{st0} -> {a3['st']}")
        check(f"[{tag}] added players are marked in the grid", sorted(a3["on"]) == sorted([ids[1], ids[4], ids[6]]), str(a3["on"]))
        check(f"[{tag}] selected players stay where they were as more are added", a3["rowTops"][:1] == a1["rowTops"][:1] and a3["rowTops"][:2] == a2["rowTops"][:2] and len(a3["rowTops"]) >= 3, str((a1["rowTops"], a3["rowTops"])))
        if width > 560:
            check(f"[{tag}] the other side's grid hasn't moved either", pg.evaluate(G, "B")["top"] == b0["top"])
        tap(pg, "A", 4); a4 = pg.evaluate(G, "A")
        check(f"[{tag}] clicking a selected card again removes him, grid still in place", sorted(a4["on"]) == sorted([ids[1], ids[6]]) and a4["top"] == a0["top"] and a4["st"] == st0, str(a4["on"]))
        # keyboard: focus stays on the card
        pg.evaluate("() => { document.querySelectorAll('#teamroster-A button.rs-card')[2].focus(); }"); pg.keyboard.press("Enter"); pg.wait_for_timeout(300)
        check(f"[{tag}] after Enter on a card, focus is still on that card", pg.evaluate("() => document.activeElement && document.activeElement.dataset.id") == ids[2])
        pg.keyboard.press("Enter"); pg.wait_for_timeout(300)

        # position filters (shown when the roster doesn't fit)
        g = pg.evaluate(G, "A")
        if g["filt"]:
            before = g; wr = next((f for f in g["filt"] if f[0] == "WR"), None)
            check(f"[{tag}] the filters start on All with counts", g["filt"][0][:2] == ["ALL", "true"] and str(g["n"]) in g["filt"][0][2] and wr is not None, str(g["filt"]))
            pg.evaluate("() => document.querySelector('#teamroster-A [data-rs-pos=\"WR\"]').click()"); pg.wait_for_timeout(300); g = pg.evaluate(G, "A")
            only = pg.evaluate("() => [...document.querySelectorAll('#teamroster-A .rs-card .pos, #teamroster-A .rs-card .pos-plain')].every(e => /^WR/.test(e.textContent.trim()))")
            check(f"[{tag}] WR shows only wide receivers, as many as its count", only and str(g["n"]) in wr[2] and ["WR", "true"] in [f[:2] for f in g["filt"]], str((g["n"], wr)))
            check(f"[{tag}] a filter changes neither the grid's place and height nor the trade", g["top"] == before["top"] and g["h"] == before["h"] and g["listTop"] == before["listTop"] and len(g["rowTops"]) == len(before["rowTops"]), str((before["top"], before["h"], g["top"], g["h"])))
            pg.evaluate("() => document.querySelector('#teamroster-A [data-rs-pos=\"ALL\"]').click()"); pg.wait_for_timeout(300)
            check(f"[{tag}] All brings the whole roster back", pg.evaluate(G, "A")["n"] == before["n"])
            pg.evaluate("() => document.querySelector('#teamroster-A [data-rs-pos=\"WR\"]').click()"); pg.wait_for_timeout(200)
        elif width <= 560:
            check(f"[{tag}] a roster that doesn't fit gets position filters", not g["scrolls"], "the grid scrolls but has no filters")

        # Clear and Undo (A3) leave the grid in place
        top = pg.evaluate(G, "A")["top"]; on0 = sorted(pg.evaluate(G, "A")["on"]); inTrade = pg.evaluate("() => document.querySelectorAll('#roster-A > li').length")
        pg.click("#clear-btn"); pg.wait_for_timeout(400); c = pg.evaluate(G, "A")
        check(f"[{tag}] Clear leaves the grid where it was, nobody marked", c["top"] == top and c["on"] == [], str((top, c["top"], c["on"])))
        if pg.locator("#clear-undo").is_visible():
            pg.click("#clear-undo"); pg.wait_for_timeout(400); u = pg.evaluate(G, "A")
            check(f"[{tag}] Undo brings the trade back with the grid in place", u["top"] == top and sorted(u["on"]) == on0 and pg.evaluate("() => document.querySelectorAll('#roster-A > li').length") == inTrade, str((u["top"], u["on"], on0)))

        # another team: the grid starts at the top, on All
        t3 = pg.evaluate("() => [...document.getElementById('team-B').options].filter(o => o.value && !o.disabled && !o.hidden)[2].value"); setsel(pg, "team-B", t3); pg.wait_for_timeout(400); g = pg.evaluate(G, "A")
        check(f"[{tag}] a new team starts at the top of its grid, on All", g["st"] == 0 and (not g["filt"] or g["filt"][0][:2] == ["ALL", "true"]), str((g["st"], g["filt"][:1])))

        # 3-team: the send-to list sits above the trade too and stays put
        pg.click("#add-third"); pg.wait_for_timeout(400)
        t4 = pg.evaluate("() => [...document.getElementById('team-C').options].filter(o => o.value && !o.disabled && !o.hidden)[0].value"); setsel(pg, "team-C", t4)
        pg.click("#rtoggle-A"); pg.wait_for_timeout(300)
        T3 = "() => { const b = document.getElementById('teamroster-A'), l = document.getElementById('roster-A'); return { top: Math.round(b.getBoundingClientRect().top + scrollY), above: !!(b.compareDocumentPosition(l) & Node.DOCUMENT_POSITION_FOLLOWING), rows: b.querySelectorAll('.tr-player').length, sent: b.querySelectorAll('.tr-player.in').length }; }"
        x0 = pg.evaluate(T3)
        pg.evaluate("() => document.querySelector('#teamroster-A .tr-send:not([disabled])').click()"); pg.wait_for_timeout(400); x1 = pg.evaluate(T3)
        check(f"[{tag}] 3-team: the roster list is above the trade and doesn't move when a player is sent", x0["above"] and x0["rows"] >= 10 and x1["top"] == x0["top"] and x1["sent"] == x0["sent"] + 1, str((x0, x1)))
        check(f"[{tag}] no page errors", not errs, "; ".join(errs[:2]))
        ctx.close()
    br.close()

print(f"\n{len(failures)} failure(s)")
sys.exit(1 if failures else 0)
