"""AM SF PPR TE+ Week 13: position order sync, then the QB and TE corrections Alan approved (Dec 2). No browser.

Two events on AM SF PPR TE+, pinned from its history and snapshots (history is append-only):

  A. The order sync (src O, from AM PPR; QB, RB, WR, TE; "spots stay"): 222 players take new spots and the set of
     spots (overall rank, position rank, tier, value) is identical before and after, so every position's total is too.
  B. The corrections (src M), values and tiers only, no position order change:
     Q2: Joe Milton III is new on the sheet at QB19. Synced, he took the QB19 spot and every quarterback below moved
         down a spot, which pushed Carson Beck across the board's biggest QB break (1,071 -> 258) although Alan never
         moved him. Milton gets a value of his own (2,542, between Bo Nix and the old QB19 spot) and every quarterback
         below him keeps the spot he would have had without Milton (Beck 1,071). QB total +2,540 (117,163).
     TE option B (Alan's pick): Kincaid, Okonkwo, Pitts, Strange and Loveland share one tier ("TE2"), Kincaid at 1,820
         (Warren -> Kincaid 28.0%, his sheet's 27.6% priced in this board's format), with the step Alan's AM PPR
         values have there priced in this board's format (about 2.25% a step, 8.6% from first to last):
         1,820 / 1,779 / 1,739 / 1,700 / 1,663. Loveland is 1,663, not the approved 1,662: Jordyn Tyson already holds
         1,662 and no two players share a value. TE total 58,568. Loveland -> Goedert is 65.2% (Goedert's spot value,
         579, is unchanged; no other TE is repriced).
     Tyler Shough takes the Q2 value (1,664): not Out for season, value above 0 (his injury is unconfirmed).
     RB and WR values, value-0 players, tag tiers and AM PPR are untouched.
  C. Today's board: Shough is not in Out for season unless Alan put him there (information only).

Run from the repo root:  python3 tests/sf_sync_w13_check.py
"""
import csv, io, json, math, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TS_SYNC, TS_FIX, OUT_TIER = "2026-12-02T06:20:00.000Z", "2026-12-02T06:30:00.000Z", 99
MILTON, BECK, SHOUGH, NIX, WARREN, GOEDERT = "11557", "13272", "12545", "11563", "12518", "5022"
TE5 = {"10236": 1820, "8210": 1779, "7553": 1739, "9480": 1700, "12517": 1663}   # Kincaid, Okonkwo, Pitts, Strange, Loveland
TE_TIER = 6
load = lambda *p: json.load(open(os.path.join(ROOT, *p), encoding="utf-8"))
FAILS = []


def ok(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond:
        FAILS.append(msg)


src = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
board = {r["sleeper_id"]: r for r in csv.DictReader(io.StringIO(re.search(r"const RANKINGS_CSV = `\n([\s\S]*?)\n`;", src).group(1)))}
pos = {k: r["pos"] for k, r in board.items()}
hist = load("data", "rank_history.json")
snaps = load("data", "rank_snapshots", "2026-12.json")["snapshots"]
at = lambda ts: next((k for k, s in enumerate(snaps) if s["ts"] == ts), None)
total = lambda s, p: sum(v[3] for k, v in s.items() if pos.get(k) == p)
by_pos = lambda s, p: sorted((v for k, v in s.items() if pos.get(k) == p), key=lambda v: v[1])
ids_by_pos = lambda s, p: sorted((k for k in s if pos.get(k) == p), key=lambda k: s[k][1])

# A. the order sync
ev = [e for e in hist["events"] if e["ts"] == TS_SYNC]
ok(len(ev) == 1 and ev[0]["src"] == "O" and ev[0].get("from") == "ppr", "A. one order sync event from AM PPR")
i = at(TS_SYNC)
ok(i is not None and i > 0, "A. a board snapshot at the sync")
if i:
    a, b = snaps[i - 1]["players"], snaps[i]["players"]
    ok(set(a) == set(b), "A. the same players")
    ok(sorted(map(tuple, a.values())) == sorted(map(tuple, b.values())), "A. every spot keeps its rank, position rank, tier and value")
    moved = {k for k in a if a[k] != b[k]}
    ok(len(moved) == 222 and len(ev[0]["ranking"]) == 222 and not ev[0]["manual"], "A. 222 players take new spots, no value edit")
    ok(all(total(a, p) == total(b, p) for p in ("QB", "RB", "WR", "TE")), "A. every position's total is unchanged")
    ok(all(a[k] == b[k] for k in a if a[k][3] == 0 or a[k][2] >= 90), "A. value-0 and tag-tier players stay where they are")
    ok((a[SHOUGH][1], b[SHOUGH][1]) == (14, 26) and a[MILTON][3] == 2 and (b[MILTON][1], b[MILTON][3]) == (19, 2486),
       "A. Shough QB14 -> QB26, Milton placeholder -> QB19 spot (2,486)")

# B. the corrections
ev = [e for e in hist["events"] if e["ts"] == TS_FIX]
ok(len(ev) == 1 and ev[0]["src"] == "M", "B. one publish event for the corrections")
j = at(TS_FIX)
ok(j is not None and i is not None and j == i + 1, "B. its snapshot follows the sync's")
if j and i is not None and j == i + 1:
    a, b = snaps[i]["players"], snaps[j]["players"]
    changed = {k for k in a if a[k][3] != b[k][3]}
    ok(set(a) == set(b) and all(a[k][1] == b[k][1] for k in a), "B. the same players, every position rank unchanged")
    ok({pos[k] for k in changed} == {"QB", "TE"} and all(a[k][3] == b[k][3] and a[k][2] == b[k][2] for k in a if pos[k] in ("RB", "WR")),
       "B. only QB and TE values change; every RB and WR value and tier is the same")
    ok(sorted(m[0] for m in ev[0]["manual"]) == sorted(changed) and ev[0]["repriced"] == len(changed) == 32,
       "B. 32 value edits recorded (27 QB, 5 TE), nothing else repriced")
    ok(all(a[k][2:] == b[k][2:] for k in a if a[k][3] == 0 or a[k][2] >= 90), "B. value-0 and tag-tier players keep tier and value")
    # Q2
    qa, qb = by_pos(a, "QB"), by_pos(b, "QB")
    m = b[MILTON][1]
    ok(m == 19 and b[MILTON][3] == 2542 and b[NIX][3] > 2542 > qa[m - 1][3] and b[NIX][1] == 18, "B. Q2: Milton QB19 at 2,542, between Bo Nix and the old QB19 spot")
    live = [k for k in range(len(qa)) if qa[k][3] > 0 and qa[k][2] < 90]
    ok(all(qb[k][2:] == qa[k][2:] for k in live if k < m - 1), "B. Q2: every quarterback above Milton keeps tier and value")
    ok(all(qb[k][2:] == qa[k - 1][2:] for k in live if k > m - 1), "B. Q2: every quarterback below Milton takes the tier and value of the spot above")
    ok((a[BECK][3], b[BECK][3]) == (258, 1071), "B. Q2: Carson Beck keeps 1,071 (258 as synced)")
    ok(b[SHOUGH][1] == 26 and b[SHOUGH][3] == 1664 and b[SHOUGH][2] < 90, "B. Shough QB26 at 1,664, not Out for season")
    ok(total(b, "QB") == 117163 and total(b, "QB") - total(a, "QB") == 2540, "B. QB total 117,163 (+2,540: Milton's value replaces the placeholder's 2)")
    # T2 at the cap
    ta = ids_by_pos(a, "TE")
    ok(ta[10:15] == list(TE5), "B. T2: the five are TE11-TE15 in Week 13 order")
    ok({k: b[k][3] for k in TE5} == TE5 and all(b[k][2] == TE_TIER for k in TE5), "B. T2: the five values, one tier")
    ok({pos[k] for k in changed if pos[k] == "TE"} == {"TE"} and {k for k in changed if pos[k] == "TE"} == set(TE5), "B. T2: no other TE value changes")
    ok(all(a[k][2] == b[k][2] for k in a if pos[k] == "TE" and k not in TE5), "B. T2: no other TE changes tier")
    v = list(TE5.values())
    ok(v[0] == 1820 and abs(1 - v[0] / b[WARREN][3] - 0.280) < 0.001, "B. T2: Kincaid 1,820, Warren -> Kincaid 28.0%")
    steps = [1 - y / x for x, y in zip(v, v[1:])]
    ok(max(steps) <= 0.0245 and max(steps) - min(steps) < 0.003 and 0.08 < 1 - v[-1] / v[0] <= 0.087, "B. T2: even steps at the cap (about 2.25%), no more than the sheet's 8.7% from first to last")
    ok(b[WARREN][2] != TE_TIER and b[GOEDERT][2] != TE_TIER and b[WARREN][3] > v[0] and v[-1] > b[GOEDERT][3], "B. T2: Warren above and Goedert below are in other tiers")
    ok(a[GOEDERT][3] == b[GOEDERT][3] == 579 and abs(1 - 579 / v[-1] - 0.652) < 0.001, "B. T2: Goedert keeps 579 (Loveland -> Goedert 65.2%)")
    ok(total(b, "TE") == 58568, "B. TE total 58,568")
    order = sorted(b.values(), key=lambda x: x[0])
    ok([x[0] for x in order] == list(range(1, len(b) + 1)) and all(x[3] > y[3] or (x[3] == 0 and y[3] == 0) for x, y in zip(order, order[1:])),
       "B. overall ranks run 1..N and values run strictly down the board, only 0s tie")
ppr = load("data", "boards", "ppr", "rank_history.json")
ok(not any(e["ts"] in (TS_SYNC, TS_FIX) for e in ppr["events"]), "B. no AM PPR event: both steps are on AM SF PPR TE+ only")

# C. today's board (information)
me = board.get(SHOUGH)
print("INFO C. Tyler Shough today: " + (f"{me['pos']}{me['pos_rank']} · {me['value']}" + (" · Out for season" if int(me["tier"]) == OUT_TIER else "") if me else "not on the board"))

print(f"\n{'ALL PASS' if not FAILS else str(len(FAILS)) + ' FAILED'}")
sys.exit(1 if FAILS else 0)
