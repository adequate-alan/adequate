#!/usr/bin/env python3
"""Trade calculator: a team sits on one side only (audit L5, Alan Dec 8).

Team 2's list no longer offers the team picked as Team 1 (picking it built a trade with yourself); Team 3's list
leaves out both. Team 1 keeps every team: picking one another side holds frees that side. Swap sides still works.
Synthetic league only.

Run: python3 tests/team_list_check.py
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

OPTS = "s => [...document.getElementById('team-' + s).options].filter(o => o.value && !o.disabled && !o.hidden).map(o => o.value)"
VAL = "() => ['A', 'B', 'C'].map(s => document.getElementById('team-' + s).value)"
def setsel(pg, id_, v):
    pg.evaluate("([id, v]) => { const s = document.getElementById(id); s.value = v; s.dispatchEvent(new Event('change', { bubbles: true })); }", [id_, v]); pg.wait_for_timeout(250)

PORT = serve()
with sync_playwright() as pw:
    br = pw.chromium.launch(**({"executable_path": os.environ["CHROMIUM"]} if os.environ.get("CHROMIUM") else {}))
    for width in (1440, 390):
        tag = str(width)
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
        pg.click("#tab-trade"); pg.wait_for_timeout(600)

        a, b, c = pg.evaluate(VAL); n = len(L1["rosters"])
        check(f"[{tag}] Team 1 starts as your team", a != "" and b == "", f"{a!r} {b!r}")
        oB = pg.evaluate(OPTS, "B"); oA = pg.evaluate(OPTS, "A")
        check(f"[{tag}] Team 2's list leaves out your team and offers every other team", a not in oB and len(oB) == n - 1, f"{len(oB)} of {n}")
        check(f"[{tag}] Team 1's list still has every team", len(oA) == n)

        t2 = oB[0]; setsel(pg, "team-B", t2)
        check(f"[{tag}] Team 2 can be picked", pg.evaluate(VAL)[1] == t2)
        check(f"[{tag}] Team 2's own pick stays in its list", t2 in pg.evaluate(OPTS, "B"))

        # Team 1 takes Team 2's team: Team 2 is freed, never a trade with yourself
        setsel(pg, "team-A", t2); v = pg.evaluate(VAL)
        check(f"[{tag}] picking Team 2's team as Team 1 frees Team 2", v[0] == t2 and v[1] == "", str(v))
        check(f"[{tag}] and Team 2's list now leaves that team out", t2 not in pg.evaluate(OPTS, "B") and a in pg.evaluate(OPTS, "B"))

        # Swap sides still works with both picked
        setsel(pg, "team-A", a); setsel(pg, "team-B", t2)
        pg.click("#swap-btn"); pg.wait_for_timeout(300); v = pg.evaluate(VAL)
        check(f"[{tag}] Swap sides exchanges the teams", v[0] == t2 and v[1] == a, str(v))
        check(f"[{tag}] after the swap each list leaves out the other side's team", t2 not in pg.evaluate(OPTS, "B") and a in pg.evaluate(OPTS, "B"))
        pg.click("#swap-btn"); pg.wait_for_timeout(300)

        # three teams
        pg.click("#add-third"); pg.wait_for_timeout(400)
        oC = pg.evaluate(OPTS, "C"); oB = pg.evaluate(OPTS, "B")
        check(f"[{tag}] Team 3's list leaves out Team 1 and Team 2", a not in oC and t2 not in oC and len(oC) == n - 2, f"{len(oC)}")
        t3 = oC[0]; setsel(pg, "team-C", t3)
        check(f"[{tag}] with three teams, Team 2's list leaves out Team 3 as well", t3 not in pg.evaluate(OPTS, "B") and a not in pg.evaluate(OPTS, "B") and t2 in pg.evaluate(OPTS, "B"))
        setsel(pg, "team-A", t3); v = pg.evaluate(VAL)
        check(f"[{tag}] picking Team 3's team as Team 1 frees Team 3 only", v == [t3, t2, ""], str(v))
        pg.click("#remove-third"); pg.wait_for_timeout(300)
        check(f"[{tag}] without the third team, its old pick no longer hides anything", len(pg.evaluate(OPTS, "B")) == n - 1)

        # players added from search still fill the other team (autoPickTeams), never your own into Team 2
        check(f"[{tag}] no side ever holds the same team twice", len([x for x in pg.evaluate(VAL)[:2] if x]) == len(set(x for x in pg.evaluate(VAL)[:2] if x)))
        check(f"[{tag}] no page errors", not errs, "; ".join(errs[:2]))
        ctx.close()
    br.close()
if failures:
    print(f"\n{len(failures)} failure(s):"); [print("  " + f) for f in failures]; sys.exit(1)
print("\nAll team list checks passed.")
