"""One arrow press, one placement (Alan, Dec 9): moving between tiers and changing rank inside a tier are separate steps.

Before: ▲ on the first player of a tier swapped him straight past the last player of the tier above, so "bottom of the
tier above, same rank" could not be reached with the arrows (Trey McBride TE2 leading Tier 5 under Brock Bowers TE1 in
Tier 4 went straight to TE1). Now the first press joins the bottom of the tier above at the same rank, the second passes
the player; ▼ walks the same placements back. Checks, through real arrow clicks on the frozen test board:
  1. ▲ twice then ▼ twice (George Kittle TE3 leading Tier 2 under Trey McBride TE2 in Tier 1): tier step, rank step,
     and the exact reverse; the tier step changes only his row and no rank or position rank
  2. ▼ twice then ▲ twice (Joe Burrow QB6 closing Tier 3 above Jared Goff QB7 in Tier 4)
  3. a one-player tier (Lamar Jackson alone in QB Tier 2): out of it upward and downward leaves the tier as an empty
     band, the way back goes through it and restores the board exactly; another player passes through a one-player tier
     one placement at a time, two tier steps in a row included
  4. every tier boundary at QB, RB, WR and TE: ▲ on the tier's first player and ▼ on the previous tier's last player
     are tier steps (no rank changes), and the opposite arrow restores the board exactly
  5. where no tier bands are shown the arrows stay rank moves: the All view of AM SF PPR TE+ and a search
  6. Save, reload: the tier step is kept; the reverse arrow goes back
  7. AM PPR (overall tiers): the All view steps through its tiers the same way; its position tabs (no bands) swap ranks
Nothing is published (GitHub is blocked; no token).

Run from the repo root:  python3 tests/arrow_tier_step_check.py   (CHROMIUM=/path/to/chromium if needed)
"""
import functools, http.server, os, socketserver, sys, threading
from playwright.sync_api import sync_playwright
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fixture_board as FB

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
h = functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT); h.log_message = lambda *a: None
srv = socketserver.TCPServer(("127.0.0.1", 0), h); threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = f"http://127.0.0.1:{srv.server_address[1]}"
failures = []
def ok(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg, flush=True)
    if not cond: failures.append(msg)

STATE = """() => ({ csv: SPM.edit.draft(), board: SPM.edit.board().map(p => [p.id, p.rank, p.posNum, String(p.tier), p.value, p.source]).sort((a, b) => a[0] - b[0]),
  touched: SPM.edit.touched().sort(), unsaved: SPM.edit.unsaved() })"""
POS = "pos => SPM.edit.board().filter(p => p.pos === pos && p.posNum != null).sort((a, b) => a.posNum - b.posNum).map(p => ({ id: p.id, name: p.name, posNum: p.posNum, rank: p.rank, tier: String(p.tier), value: p.value }))"
ALL = "() => SPM.edit.board().filter(p => p.rank != null).sort((a, b) => a.rank - b.rank).map(p => ({ id: p.id, name: p.name, pos: p.pos, posNum: p.posNum, rank: p.rank, tier: String(p.tier), value: p.value }))"
EMPTY = "() => [...document.querySelectorAll('#rank-body tr.tier-drop')].map(r => r.dataset.tier).filter(t => Number(t) < 90)"

with sync_playwright() as pw:
    br = pw.chromium.launch(**({"executable_path": os.environ["CHROMIUM"]} if os.environ.get("CHROMIUM") else {}))
    errs = []
    def context(board=None):
        ctx = br.new_context(viewport={"width": 1440, "height": 1000})
        ctx.route("https://api.github.com/**", lambda r: r.abort())
        ctx.route("https://*.sleepercdn.com/**", lambda r: r.abort())
        FB.route(ctx, BASE)   # the frozen test board, never the live rankings
        ctx.add_init_script("window.__SPM_APPLY_OFF = true; window.__SPM_TEST_HOOKS = true; window.__SPM_EDITOR_WIDE = true;")
        if board: ctx.add_init_script(f"try {{ localStorage.setItem('spm_edit_board', '{board}'); localStorage.setItem('spm_rk_board', '{board}'); }} catch (e) {{}}")
        pg = ctx.new_page(); pg.on("pageerror", lambda e: errs.append(str(e))); return ctx, pg
    ctx, pg = context()

    def load(tab="QB"):
        pg.goto(BASE + "/#rankings"); pg.wait_for_selector("#rank-body tr.player"); pg.wait_for_timeout(2500); show(tab)
    def show(tab):
        pg.click(f"#pos-chips button:has-text('{tab}')"); pg.wait_for_timeout(450)
    def state(): return pg.evaluate(STATE)
    def pos(p): return pg.evaluate(POS, p)
    def who(p, name): return next(x for x in pos(p) if x["name"] == name)
    def same(a, b): return a["csv"] == b["csv"] and a["board"] == b["board"] and a["touched"] == b["touched"] and a["unsaved"] == b["unsaved"]
    def changed(a, b):   # ids whose rank, position rank, tier or value differ
        A = {r[0]: r for r in a["board"]}; return sorted(r[0] for r in b["board"] if A.get(r[0]) != r)
    def ranks(s): return [(r[0], r[1], r[2]) for r in s["board"]]
    def arrow(pid, d):
        b = pg.locator(f'#rank-body tr.player[data-id="{pid}"] .arrow[data-dir="{d}"]')
        if b.is_disabled(): return False
        b.evaluate("b => b.click()"); pg.wait_for_timeout(350)
        if pg.locator("#ed-warn").is_visible() and pg.locator('#ed-warn [data-ed="close"]').count(): pg.click('#ed-warn [data-ed="close"]'); pg.wait_for_timeout(100)
        return True
    def toast(): return pg.inner_text("#toast")

    # 1. up across a boundary: tier step, then rank step, and back
    load("TE"); ref = state()
    k0, m0 = who("TE", "George Kittle"), who("TE", "Trey Mcbride")
    ok(k0["posNum"] == 3 and k0["tier"] == "2" and m0["posNum"] == 2 and m0["tier"] == "1", "Test board: McBride TE2 closes Tier 1, Kittle TE3 leads Tier 2")
    arrow(k0["id"], -1); s1 = state(); k = who("TE", "George Kittle")
    ok(k["posNum"] == 3 and k["rank"] == k0["rank"] and k["tier"] == "1", f"Kittle ▲: joins the bottom of Tier 1 and stays TE3 (TE{k['posNum']}, Tier {k['tier']})")
    ok(ranks(s1) == ranks(ref) and changed(ref, s1) == [k0["id"]], f"The tier step changes no rank or position rank, and only his row ({len(changed(ref, s1))} rows)")
    ok("TE3 unchanged" in toast() and "Tier 1" in toast(), f"It is confirmed as a tier move, not a rank move: {toast()!r}")
    arrow(k0["id"], -1); k, m = who("TE", "George Kittle"), who("TE", "Trey Mcbride")
    ok(k["posNum"] == 2 and k["tier"] == "1" and m["posNum"] == 3 and m["tier"] == "1", "Kittle ▲ again: passes McBride inside Tier 1 (TE2, McBride TE3)")
    arrow(k0["id"], 1); s3 = state(); k = who("TE", "George Kittle")
    ok(k["posNum"] == 3 and k["tier"] == "1" and same(s1, s3), "Kittle ▼: back under McBride, still in Tier 1 (exactly the state after the first press)")
    arrow(k0["id"], 1)
    ok(same(ref, state()), "Kittle ▼ again: back leading Tier 2, the board exactly as before")

    # 2. down across a boundary
    show("QB"); b0, g0 = who("QB", "Joe Burrow"), who("QB", "Jared Goff")
    ok(b0["posNum"] == 6 and b0["tier"] == "3" and g0["posNum"] == 7 and g0["tier"] == "4", "Test board: Burrow QB6 closes Tier 3, Goff QB7 leads Tier 4")
    arrow(b0["id"], 1); s1 = state(); b, g = who("QB", "Joe Burrow"), who("QB", "Jared Goff")
    ok(b["posNum"] == 6 and b["tier"] == "4" and g["posNum"] == 7 and ranks(s1) == ranks(ref) and changed(ref, s1) == [b0["id"]], f"Burrow ▼: leads Tier 4 and stays QB6, Goff stays QB7 (QB{b['posNum']}, Tier {b['tier']})")
    arrow(b0["id"], 1); b, g = who("QB", "Joe Burrow"), who("QB", "Jared Goff")
    ok(b["posNum"] == 7 and b["tier"] == "4" and g["posNum"] == 6 and g["tier"] == "4", "Burrow ▼ again: passes Goff inside Tier 4 (QB7)")
    arrow(b0["id"], -1); ok(same(s1, state()), "Burrow ▲: back above Goff, still in Tier 4")
    arrow(b0["id"], -1); ok(same(ref, state()), "Burrow ▲ again: back in Tier 3, the board exactly as before")

    # 3. one-player tiers
    lam, allen, purdy = who("QB", "Lamar Jackson"), who("QB", "Josh Allen"), who("QB", "Brock Purdy")
    ok(lam["tier"] == "2" and [x["tier"] for x in pos("QB")].count("2") == 1 and allen["tier"] == "1" and purdy["tier"] == "3", "Test board: Lamar is alone in QB Tier 2 between Allen (Tier 1) and Purdy (Tier 3)")
    arrow(lam["id"], -1); l = who("QB", "Lamar Jackson")
    ok(l["posNum"] == 2 and l["tier"] == "1" and pg.evaluate(EMPTY) == ["2"], f"Lamar ▲: bottom of Tier 1, still QB2; Tier 2 stays as an empty band ({pg.evaluate(EMPTY)})")
    arrow(lam["id"], -1); ok(who("QB", "Lamar Jackson")["posNum"] == 1, "Lamar ▲ again: passes Allen (QB1)")
    arrow(lam["id"], 1); l = who("QB", "Lamar Jackson"); ok(l["posNum"] == 2 and l["tier"] == "1", "Lamar ▼: under Allen in Tier 1")
    arrow(lam["id"], 1); ok(same(ref, state()) and pg.evaluate(EMPTY) == [], "Lamar ▼ again: back in his own Tier 2, the board exactly as before")
    arrow(lam["id"], 1); l = who("QB", "Lamar Jackson"); s_dn = state()
    ok(l["posNum"] == 2 and l["tier"] == "3" and ranks(s_dn) == ranks(ref) and pg.evaluate(EMPTY) == ["2"], "Lamar ▼ from Tier 2: leads Tier 3, still QB2")
    arrow(lam["id"], 1); l = who("QB", "Lamar Jackson"); ok(l["posNum"] == 3 and l["tier"] == "3", "Lamar ▼ again: passes Purdy (QB3)")
    arrow(lam["id"], -1); ok(same(s_dn, state()), "Lamar ▲: back above Purdy in Tier 3")
    arrow(lam["id"], -1); ok(same(ref, state()), "Lamar ▲ again: back in Tier 2 (not straight to Tier 1), the board exactly as before")
    seq = []
    for _ in range(4): arrow(purdy["id"], -1); p = who("QB", "Brock Purdy"); seq.append((p["posNum"], p["tier"]))
    ok(seq == [(3, "2"), (2, "2"), (2, "1"), (1, "1")], f"Purdy ▲ four times through Lamar's tier: QB3 Tier 2, QB2 Tier 2, QB2 Tier 1, QB1 {seq}")
    seq = []
    for _ in range(4): arrow(purdy["id"], 1); p = who("QB", "Brock Purdy"); seq.append((p["posNum"], p["tier"]))
    ok(seq == [(2, "1"), (2, "2"), (3, "2"), (3, "3")] and same(ref, state()), f"Purdy ▼ four times: the same placements back, the board exactly as before {seq}")
    burrow_dn = []
    arrow(lam["id"], -1)   # Lamar into Tier 1: Tier 2 empty between Allen/Lamar and Purdy
    arrow(purdy["id"], -1); p = who("QB", "Brock Purdy"); burrow_dn.append((p["posNum"], p["tier"]))
    arrow(purdy["id"], -1); p = who("QB", "Brock Purdy"); burrow_dn.append((p["posNum"], p["tier"]))
    ok(burrow_dn == [(3, "2"), (3, "1")], f"Two tier steps in a row through an empty tier: Purdy QB3 Tier 2, then QB3 Tier 1 {burrow_dn}")
    pg.evaluate("SPM.edit.cancel()"); pg.wait_for_timeout(400)
    ok(same(ref, state()), "Cancel: back to the board as it was")

    # 4. every boundary, both directions
    for P in ("QB", "RB", "WR", "TE"):
        show(P); L = pos(P); n = bad = 0; why = ""
        for i in range(1, len(L)):
            a, b = L[i - 1], L[i]
            if a["tier"] == b["tier"] or not a["tier"] or not b["tier"] or int(a["tier"]) >= 90 or int(b["tier"]) >= 90: continue
            for mover, d, want in ((b, -1, None), (a, 1, None)):
                arrow(mover["id"], d); s = state(); me = who(P, mover["name"]); n += 1
                good = ranks(s) == ranks(ref) and me["tier"] != mover["tier"] and int(me["tier"]) == int(mover["tier"]) + d
                arrow(mover["id"], -d)
                if not (good and same(ref, state())):
                    bad += 1; why = why or f"{mover['name']} {'▲' if d < 0 else '▼'}: tier {mover['tier']} → {me['tier']}, ranks kept {ranks(s) == ranks(ref)}, restored {same(ref, state())}"
                    pg.evaluate("SPM.edit.cancel()"); pg.wait_for_timeout(300)
        ok(n > 0 and bad == 0, f"{P}: {n} boundary presses are tier steps with every rank kept, and the opposite arrow restores the board ({bad} wrong) {why}")

    # 5. no bands, no tier step
    show("All"); A = pg.evaluate(ALL); x = A[20]
    arrow(x["id"], 1); y = next(q for q in pg.evaluate(ALL) if q["id"] == x["id"])
    ok(y["rank"] == x["rank"] + 1, f"All view of AM SF PPR TE+ (no tier bands to step through): ▼ moves one overall rank (#{x['rank']} → #{y['rank']})")
    arrow(x["id"], -1); ok(same(ref, state()), "…and ▲ restores the board")
    show("TE"); pg.fill("#rank-search", "kittle"); pg.wait_for_timeout(500)
    arrow(k0["id"], -1); k = who("TE", "George Kittle")
    ok(k["posNum"] == 2, f"In a search (no bands shown) ▲ is a rank move (Kittle TE{k['posNum']})")
    arrow(k0["id"], 1); pg.fill("#rank-search", ""); pg.wait_for_timeout(400)
    ok(same(ref, state()), "…and ▼ restores the board")

    # 6. Save, reload
    arrow(k0["id"], -1); pg.click("#eb-save"); pg.wait_for_timeout(1200)
    load("TE"); k = who("TE", "George Kittle")
    ok(k["posNum"] == 3 and k["tier"] == "1", "After Save and a reload Kittle is still TE3 at the bottom of Tier 1")
    arrow(k0["id"], 1); k = who("TE", "George Kittle"); s = state()
    ok(k["posNum"] == 3 and k["tier"] == "2" and s["board"] == ref["board"], "▼ after the reload: back leading Tier 2, ranks, tiers and values as published")
    ctx.close()

    # 7. AM PPR: overall tiers, stepped on the All view
    ctx, pg = context("ppr"); load("All")
    ok(pg.evaluate("() => SPM.boards().active") == "ppr", "AM PPR is the edited board")
    ref = state(); A = pg.evaluate(ALL)
    i = next(i for i in range(5, len(A)) if A[i]["tier"] != A[i - 1]["tier"] and int(A[i]["tier"]) < 90)
    up, me = A[i - 1], A[i]
    arrow(me["id"], -1); s1 = state(); now = next(q for q in pg.evaluate(ALL) if q["id"] == me["id"])
    ok(now["rank"] == me["rank"] and now["tier"] == up["tier"] and ranks(s1) == ranks(ref) and changed(ref, s1) == [me["id"]], f"All view: {me['name']} ▲ joins the bottom of Tier {up['tier']} and stays #{me['rank']} (#{now['rank']}, Tier {now['tier']})")
    arrow(me["id"], -1); now = next(q for q in pg.evaluate(ALL) if q["id"] == me["id"])
    ok(now["rank"] == me["rank"] - 1 and now["tier"] == up["tier"], f"▲ again passes {up['name']} (#{now['rank']})")
    arrow(me["id"], 1); ok(same(s1, state()), "▼: back under him, same tier")
    arrow(me["id"], 1); ok(same(ref, state()), "▼ again: back in his tier, the board exactly as before")
    arrow(up["id"], 1); s1 = state(); now = next(q for q in pg.evaluate(ALL) if q["id"] == up["id"])
    ok(now["rank"] == up["rank"] and now["tier"] == me["tier"] and ranks(s1) == ranks(ref), f"{up['name']} ▼ leads Tier {me['tier']} and stays #{up['rank']}")
    arrow(up["id"], -1); ok(same(ref, state()), "▲ restores the board")
    P = me["pos"]; show(P); L = pos(P); j = next(j for j in range(1, len(L)) if L[j]["tier"] != L[j - 1]["tier"] and int(L[j]["tier"]) < 90)
    arrow(L[j]["id"], -1); now = who(P, L[j]["name"])
    ok(now["posNum"] == L[j]["posNum"] - 1, f"AM PPR {P} tab (overall tiers, no bands there): ▲ is a rank move ({P}{L[j]['posNum']} → {P}{now['posNum']})")
    arrow(L[j]["id"], 1); ok(same(ref, state()), "…and ▼ restores the board")
    ctx.close()

    ok(not errs, f"No page errors {errs[:2]}")
    br.close()
srv.shutdown()
print(f"\n{len(failures)} failure(s)")
sys.exit(1 if failures else 0)
