"""AM SF PPR TE+ QB / TE tiers show AM PPR's groupings, priced by SF's own tier blocks (Alan, Dec 11, 2026: "Match QB
and TE tiers", then "Match tiers, pin prices"; CLAUDE.md §2.16d).

Committed fixtures (tests/fixtures/qbte-tier-match/): before.csv = AM SF PPR TE+ on main that day, after.csv = the same
board with its QB / TE groupings following AM PPR (pipeline/board_consistency.py align_tiers) and the pricing tiers
pinned in price_tier, ppr.csv = AM PPR that day. Today's code prices both; nothing reads the live boards.

Run from the repo root:  CHROMIUM=/path/to/chromium python3 tests/qbte_tier_match_check.py

Checks:
A. Data: the same players; only tier, tier name and pricing tier differ, at QB and TE only; every rank, position rank,
   value and source is unchanged; every ranked QB / TE carries his old tier as his pricing tier; Out for season and
   value-0 rows carry none; the pair has no board difference; Allen and Burrow share QB Tier 1, priced as two blocks;
   align_tiers on before.csv gives after.csv exactly, and again changes nothing.
B. Prices: the league-adjusted value of every player is the same before and after in 36 Superflex / 2QB formats and
   12 1QB formats priced on this board, and the board's own format gives back every saved value; SPM.formatCheck()
   and SPM.valueCheck() say exactly the same things; SPM.boardCheck() passes.
C. "At the time" pricing: an exact snapshot of the after board carries each pricing tier as a 5th field, and pricing
   that snapshot in a format gives exactly the live league layer.
D. Editor: moving Burrow to QB Tier 2 at the same rank changes his shown tier only (every value and pricing tier stays);
   moving Purdy ahead of Burrow keeps his pricing tier (still one piece), moving Lawrence to QB1 gives him Allen's; the
   pricing blocks stay in one piece; undoing gives back the published board exactly; the pre-publish check passes.
E. Both formats: an AM PPR QB / TE tier boundary shift carried onto SF changes SF's shown tier only, never a value or pricing tier.
"""
import csv, functools, http.server, io, json, os, re, socketserver, sys, threading
from playwright.sync_api import sync_playwright
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fixture_board as FB

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "pipeline"))
import board_consistency as BC
FIX = os.path.join(ROOT, "tests", "fixtures", "qbte-tier-match")
BEFORE, AFTER, PPR = (open(os.path.join(FIX, n), encoding="utf-8").read().strip() for n in ("before.csv", "after.csv", "ppr.csv"))
SRC = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
RX = {"sf": re.compile(r"(const RANKINGS_CSV = `\n)([\s\S]*?)(\n`;)"), "ppr": re.compile(r"(const RANKINGS_CSV_PPR = `\n)([\s\S]*?)(\n`;)")}
def page_with(sf, ppr=PPR):
    h = SRC
    for k, t in (("sf", sf), ("ppr", ppr)):
        m = RX[k].search(h); h = h[:m.start(2)] + t + h[m.end(2):]
    return h
FORMATS = [dict(teams=t, qb=q, rec=r, tep=e) for t in (8, 10, 12, 14) for q in ("sf", "2") for r in (0, 0.5, 1) for e in (0, 0.5, 1) if (q == "sf" or r == 1)]
FORMATS += [dict(teams=t, qb="1", rec=r, tep=0.5) for t in (8, 10, 12, 14) for r in (0, 0.5, 1)]

failures = []
def ok(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond: failures.append(msg)
def table(t): return list(csv.DictReader(io.StringIO(t)))
B, A = {r["sleeper_id"]: r for r in table(BEFORE)}, {r["sleeper_id"]: r for r in table(AFTER)}
name = {r["player"]: r["sleeper_id"] for r in A.values()}
live = lambda r: int(r["tier"]) < 90 and int(r["value"]) > 0

# ---------- A. data
ok(set(B) == set(A), f"A: the same {len(A)} players")
other = [(A[s]["player"], c) for s in A for c in A[s] if c not in ("tier", "tier_name", "price_tier") and A[s][c] != B[s].get(c)]
ok(not other, f"A: only tier, tier name and pricing tier differ {other[:3]}")
moved = [A[s]["player"] for s in A if (A[s]["tier"], A[s]["tier_name"]) != (B[s]["tier"], B[s]["tier_name"])]
ok(moved and all(A[name[n]]["pos"] in ("QB", "TE") for n in moved), f"A: {len(moved)} rows regrouped, all at QB or TE")
pin = [A[s]["player"] for s in A if A[s]["pos"] in ("QB", "TE") and live(A[s]) and A[s]["price_tier"] != B[s]["tier"]]
ok(not pin, f"A: every ranked QB and TE is priced by his old tier {pin[:3]}")
ok(all(not A[s]["price_tier"] for s in A if A[s]["pos"] in ("RB", "WR") or not live(A[s])), "A: RB, WR, Out for season and value-0 rows carry no pricing tier")
ok(BC.diffs(AFTER, PPR) == [] and len(BC.diffs(BEFORE, PPR)) == 10, "A: the 10 QB / TE grouping differences of that day are gone, none added")
al, bu = A[name["Josh Allen"]], A[name["Joe Burrow"]]
ok(al["tier"] == bu["tier"] == "1" and al["price_tier"] != bu["price_tier"], f"A: Allen and Burrow share QB Tier 1 (as on AM PPR) and are still priced as two blocks ({al['price_tier']} / {bu['price_tier']}), values {al['value']} / {bu['value']}")
made, _ = BC.align_tiers(BEFORE, PPR, ("QB", "TE"))
ok(made.strip() == AFTER and BC.align_tiers(AFTER, PPR, ("QB", "TE"))[1] == [], "A: align_tiers gives after.csv exactly, and nothing more when run again")

# ---------- B-E. page
class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
srv = socketserver.TCPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=ROOT))
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = f"http://127.0.0.1:{srv.server_address[1]}"
TS = "2026-12-11T20:00:00.000Z"
def snap_of(text):   # what rankingSnapshot records: [rank, position rank, tier, value(, pricing tier)]
    out = {}
    for r in table(text):
        if r["pos"] not in ("QB", "RB", "WR", "TE") or not r["sleeper_id"]: continue
        a = [int(r["rank"]), int(r["pos_rank"]), int(r["tier"]), int(r["value"])]
        if r.get("price_tier") and r["price_tier"] != r["tier"]: a.append(int(r["price_tier"]))
        out[r["sleeper_id"]] = a
    return out

with sync_playwright() as p:
    br = p.chromium.launch(**({"executable_path": os.environ["CHROMIUM"]} if os.environ.get("CHROMIUM") else {}))
    errs = []
    def open_page(sf, board="sf-tep", ppr=PPR, history=None):
        pg = br.new_page(viewport={"width": 1440, "height": 1000}); pg.on("pageerror", lambda e: errs.append(str(e)))
        FB.freeze_stats(pg, 14)
        pg.route(re.compile(r"https?://(?!127\.0\.0\.1).*"), lambda r: r.abort())
        html = page_with(sf, ppr)
        pg.route(re.compile(re.escape(BASE) + r"/(index\.html)?([?#].*)?$"), lambda r: r.fulfill(status=200, content_type="text/html", body=html))
        if history:
            hist, snaps = history
            pg.route(re.compile(re.escape(BASE) + r"/data/rank_history\.json.*"), lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps(hist)))
            pg.route(re.compile(re.escape(BASE) + r"/data/rank_snapshots/.*"), lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps(snaps)) if "2026-12" in r.request.url else r.fulfill(status=404, body=""))
        pg.add_init_script(f"window.__SPM_TEST_HOOKS = true; window.__SPM_APPLY_OFF = false; try {{ if (!sessionStorage.getItem('i0')) {{ sessionStorage.setItem('i0', '1'); localStorage.setItem('spm_edit_board', '{board}'); }} }} catch (e) {{}}")
        pg.goto(BASE + "/#rankings"); pg.wait_for_function("() => window.SPM && SPM.adjFor && SPM.edit", timeout=90000); pg.wait_for_timeout(800)
        return pg
    price = lambda pg: {json.dumps(f, sort_keys=True): {r["sid"]: r["adj"] for r in pg.evaluate("([f]) => SPM.adjFor(f, 'sf-tep')", [f])} for f in FORMATS}
    checks = lambda pg: (pg.evaluate("async () => (await SPM.formatCheck()).map(c => [c.check, c.pass, JSON.stringify(c.values)])"),
                         pg.evaluate("() => SPM.valueCheck().map(w => w.text)"), pg.evaluate("async () => (await SPM.boardCheck()).filter(c => !c.pass).map(c => c.check)"))

    # B. prices before / after
    pb = open_page(BEFORE); P0, C0 = price(pb), checks(pb); pb.close()
    hist = {"version": 2, "players": {}, "events": [{"ts": TS, "by": "test", "src": "M", "v": "state-baseline-v1", "ranking": [], "manual": [], "auto": [], "repriced": 0, "snap": "2026-12"}]}
    snaps = {"version": 1, "snapshots": [{"ts": TS, "src": "M", "by": "test", "valueModelVersion": "state-baseline-v1", "players": snap_of(AFTER)}]}
    pa = open_page(AFTER, history=(hist, snaps)); P1, C1 = price(pa), checks(pa)
    diff = [(k, s, P0[k][s], P1[k].get(s)) for k in P0 for s in P0[k] if P1[k].get(s) != P0[k][s]]
    ok(not diff, f"B: every league-adjusted value is the same in {len(FORMATS)} formats on this board ({len(diff)} differ {diff[:3]})")
    nat = pa.evaluate("() => SPM.adjFor({ teams: 12, qb: 'sf', rec: 1, tep: 0.5 }, 'sf-tep')")
    ok(all(r["adj"] == int(A[r["sid"]]["value"]) for r in nat if r["sid"] in A), "B: the board's own format gives back every saved value")
    ok(C0[0] == C1[0], f"B: SPM.formatCheck() says exactly the same before and after ({sum(not c[1] for c in C1[0])} failing either way)")
    ok(C0[1] == C1[1], f"B: SPM.valueCheck() warnings are the same ({len(C1[1])})")
    ok(not C1[2], f"B: SPM.boardCheck() passes {C1[2][:2]}")
    # C. at the time
    snap = pa.evaluate("() => SPM.rankingSnapshot()")
    ok({k: v for k, v in snap.items() if k in snaps["snapshots"][0]["players"]} == snaps["snapshots"][0]["players"], "C: the page's snapshot is [rank, position rank, tier, value] plus the pricing tier where it differs (35 players)")
    for f in (dict(teams=12, qb="sf", rec=1, tep=0.5), dict(teams=10, qb="sf", rec=1, tep=0.5), dict(teams=8, qb="2", rec=0.5, tep=0), dict(teams=14, qb="sf", rec=1, tep=1)):
        then = pa.evaluate("async ([f, f2]) => await SPM.adjSnap('sf-tep', Date.parse(f2) + 3600e3, f)", [f, TS]) or {}
        now = P1[json.dumps(f, sort_keys=True)] if json.dumps(f, sort_keys=True) in P1 else {r["sid"]: r["adj"] for r in pa.evaluate("([f]) => SPM.adjFor(f, 'sf-tep')", [f])}
        off = [s for s in then if then[s] != now.get(s)]
        ok(len(then) > 200 and not off, f"C: the snapshot priced in {f} = the live league layer ({len(then)} players, {len(off)} differ)")
    snaps["snapshots"][0]["players"] = {k: v[:4] for k, v in snaps["snapshots"][0]["players"].items()}
    pn = open_page(AFTER, history=(hist, snaps)); f = dict(teams=8, qb="sf", rec=0.5, tep=0)
    no5 = pn.evaluate("async ([f, f2]) => await SPM.adjSnap('sf-tep', Date.parse(f2) + 3600e3, f)", [f, TS]) or {}
    ok(sum(no5[s] != P1[json.dumps(f, sort_keys=True)].get(s) for s in no5) > 10, "C: without the 5th field the same snapshot would be priced by its shown tiers and differ (why it is recorded)")
    pn.close()
    # D. editor
    E = lambda: {x["name"]: x for x in pa.evaluate("() => SPM.edit.board()")}
    pt = lambda: {r["player"]: r.get("price_tier", "") for r in table(pa.evaluate("() => SPM.edit.draft()"))}
    e0, pt0 = E(), pt()
    pa.evaluate(f"() => SPM.edit.movePlayer({e0['Joe Burrow']['id']}, {e0['Joe Burrow']['posNum']}, '2')"); pa.wait_for_timeout(300)
    e1, pt1 = E(), pt()
    ok(e1["Joe Burrow"]["tier"] == "2" and pt1 == pt0 and all(e1[n]["value"] == e0[n]["value"] for n in e0), "D: Burrow to QB Tier 2 at the same rank changes his shown tier only (no value, no pricing tier moves)")
    pa.evaluate("() => SPM.edit.reset()"); pa.evaluate("() => SPM.edit.cancel()"); pa.wait_for_timeout(300)
    ok(pa.evaluate("() => SPM.edit.draft()").strip() == AFTER, "D: undoing gives back the published board exactly")
    e0 = E()
    pa.evaluate(f"() => SPM.edit.movePlayer({e0['Brock Purdy']['id']}, 2)"); pa.wait_for_timeout(300)
    rows = sorted((r for r in table(pa.evaluate("() => SPM.edit.draft()")) if r["pos"] == "QB" and live(r)), key=lambda r: int(r["rank"]))
    seq = [r["price_tier"] for r in rows]; split = [t for i, t in enumerate(seq) if i and t != seq[i - 1] and t in seq[:i]]
    pu = next(r for r in rows if r["player"] == "Brock Purdy")
    ok(pu["pos_rank"] == "2" and pu["price_tier"] == A[name["Brock Purdy"]]["price_tier"] and not split,
       f"D: Purdy moved to QB2 keeps his pricing tier ({pu['price_tier']}) while that block stays in one piece, and no block splits")
    pa.evaluate("() => SPM.edit.reset()"); pa.evaluate("() => SPM.edit.cancel()"); pa.wait_for_timeout(300)
    e0 = E()
    pa.evaluate(f"() => SPM.edit.movePlayer({e0['Trevor Lawrence']['id']}, 1)"); pa.wait_for_timeout(300)
    rows = sorted((r for r in table(pa.evaluate("() => SPM.edit.draft()")) if r["pos"] == "QB" and live(r)), key=lambda r: int(r["rank"]))
    seq = [r["price_tier"] for r in rows]; split = [t for i, t in enumerate(seq) if i and t != seq[i - 1] and t in seq[:i]]
    tl = rows[0]
    ok(tl["player"] == "Trevor Lawrence" and tl["price_tier"] == A[name["Josh Allen"]]["price_tier"] and not split,
       f"D: Lawrence moved to QB1 can't keep his pricing tier (it would split), so he takes Allen's, his new tiermate ({tl['price_tier']}); no block splits")
    probs = pa.evaluate("() => SPM.validateRankings(SPM.edit.draft(), null, null)")
    ok(not probs, f"D: the pre-publish check passes {probs[:2]}")
    pa.evaluate("() => SPM.edit.reset()"); pa.evaluate("() => SPM.edit.cancel()"); pa.wait_for_timeout(300)
    bad = pa.evaluate("([t]) => SPM.validateRankings(t.replace(/^(.*Josh Allen.*),1$/m, '$1,7'), null, null)", [AFTER])
    ok(any("pricing tier" in x for x in bad), f"D: a pricing block split in two is refused ({bad[:1]})")
    pa.close()

    # E. Both formats from AM PPR: a QB / TE who leads his overall tier on AM PPR joins the tier above (a boundary shift;
    #    a split or a merge is the weekly alignment's job and switches Both formats off, as at RB / WR)
    pr = table(PPR); prk = sorted(pr, key=lambda r: int(r["rank"])); byrank = {int(r["rank"]): r for r in pr}
    pair = None
    for pos in ("QB", "TE"):
        g = [r for r in prk if r["pos"] == pos and r["source"] == "manual" and live(r)]
        pair = pair or next(((a, b) for a, b, c in zip(g, g[1:], g[2:]) if a["tier"] != b["tier"] and b["tier"] == c["tier"] and byrank[int(b["rank"]) - 1]["tier"] == a["tier"]), None)
    ok(pair is not None, "E: an AM PPR QB or TE who leads his overall tier, right after the tier holding the player above him")
    if pair:
        a, b = pair
        pe = open_page(AFTER, board="ppr")
        ids = {x["sid"]: x for x in pe.evaluate("() => SPM.edit.board()")}
        pe.evaluate(f"() => SPM.edit.movePlayer({ids[b['sleeper_id']]['id']}, {ids[b['sleeper_id']]['posNum']}, '{a['tier']}')"); pe.wait_for_timeout(400)
        pe.evaluate("() => SPM.edit.save()"); pe.wait_for_timeout(600)   # the plan is for the saved edits (no token: nothing is published)
        plan = pe.evaluate("() => SPM.applyPlan()")
        sfa = {r["sleeper_id"]: r for r in table(plan["csv"])} if plan and plan.get("csv") else {}
        chg = [(A[s]["player"], c) for s in A for c in ("rank", "value", "price_tier", "source") if s in sfa and sfa[s][c] != A[s][c]]
        ok(plan and not plan["blocked"] and sfa and sfa[b["sleeper_id"]]["tier"] == sfa[a["sleeper_id"]]["tier"] and not chg and not plan["values"],
           f"E: {b['player']} joining {a['player']}'s tier on AM PPR is carried onto SF as a shown-tier change only (no rank, value or pricing tier moves {chg[:3]}; blocked: {plan and plan['blocked']})")
        pe.close()
    ok(not errs, f"no page errors {errs[:2]}")
    br.close()
srv.shutdown()
print(f"\n{len(failures)} FAILED" if failures else "\nALL PASS")
sys.exit(1 if failures else 0)
