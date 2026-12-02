"""Consistency between the two AM boards (Alan, Dec 2, 2026; CLAUDE.md §2.16d).

Rule: positional order is the same on AM PPR and AM SF PPR TE+ by default, and RB / WR tier membership is the same;
QB / TE tiers, values and overall ranks are each board's own. A difference is allowed only when Alan recorded it as an
intentional override in data/board_overrides.json (the editor's "<board> only" choice writes one; nothing else does).

What is compared (the same rules as boardDiffs() in index.html; tests/board_consistency_check.py keeps the two equal):
  order  : at QB / RB / WR / TE, the players both boards list at that position, in each board's rank order. A player
           who is Out for season (a tag tier, 90+) or valued 0 on either board is a status, not an order, and is left out
           (Out for season is set on each board by hand). A player with an "order" override is left out.
  tiers  : at RB / WR, over that common order, every pair of neighbours a, b where AM PPR ranks a himself (source
           manual): "same tier" must read the same on both boards. AM PPR's tier is its overall tier; that's the
           grouping the SF board's positional RB / WR tiers follow. A pair with a "tier" override player is left out.
           Below AM PPR's ranked players (Not on updated list, Provisional) nothing is compared, except that the first
           unranked player must start a new SF tier too.

Usage:  python3 pipeline/board_consistency.py [index.html] [--overrides data/board_overrides.json]
Exit 1 when there is an unrecorded difference.
"""
import csv, io, json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SF_RE = re.compile(r"const RANKINGS_CSV = `\n([\s\S]*?)\n`;")
PPR_RE = re.compile(r"const RANKINGS_CSV_PPR = `\n([\s\S]*?)\n`;")
POSITIONS = ("QB", "RB", "WR", "TE")
TIER_POSITIONS = ("RB", "WR")
OVERRIDES = "data/board_overrides.json"


def rows(text):
    return list(csv.DictReader(io.StringIO(text.strip())))


def blocks(html):
    return SF_RE.search(html).group(1), PPR_RE.search(html).group(1)


def load_overrides(path=None):
    path = path or os.path.join(ROOT, OVERRIDES)
    if not os.path.exists(path):
        return []
    return json.load(open(path, encoding="utf-8")).get("overrides", [])


def override_sets(overrides):
    out = {"order": set(), "tier": set()}
    for o in overrides:
        if o.get("kind") in out:
            out[o["kind"]].add(str(o["sid"]))
    return out


def _num(x, d=0):
    try:
        return int(float(x))
    except (TypeError, ValueError):
        return d


def _status(r):   # Out for season / tag tier, or valued 0: a status set on each board, never an order
    return _num(r.get("tier")) >= 90 or _num(r.get("value")) <= 0


def diffs(sf_csv, ppr_csv, overrides=()):
    """[{kind: 'order'|'tier', pos, sid, name, other_sid, other, sf, ppr}] — every unrecorded difference."""
    ov = override_sets(overrides)
    S = {r["sleeper_id"]: r for r in rows(sf_csv)}
    P = {r["sleeper_id"]: r for r in rows(ppr_csv)}
    out = []
    for pos in POSITIONS:
        both = lambda r: (r["sleeper_id"] in S and r["sleeper_id"] in P and S[r["sleeper_id"]]["pos"] == pos
                          and P[r["sleeper_id"]]["pos"] == pos and not _status(S[r["sleeper_id"]])
                          and not _status(P[r["sleeper_id"]]))
        def order(B):
            return [r["sleeper_id"] for r in sorted(B.values(), key=lambda r: _num(r["rank"])) if both(r)]
        po = [s for s in order(P) if s not in ov["order"]]
        so = [s for s in order(S) if s not in ov["order"]]
        if po != so:
            # name each player out of place: the fewest players whose removal leaves the same order (longest common run)
            idx = {s: i for i, s in enumerate(so)}
            seq = [idx[s] for s in po]
            keep = _lis(seq)
            for i, s in enumerate(po):
                if i not in keep:
                    out.append({"kind": "order", "pos": pos, "sid": s, "name": P[s]["player"],
                                "ppr": f"{pos}{po.index(s) + 1}", "sf": f"{pos}{so.index(s) + 1}"})
        if pos not in TIER_POSITIONS:
            continue
        common = [s for s in po if s not in ov["tier"]]   # along AM PPR's order (the same players as SF's)
        for a, b in zip(common, common[1:]):
            if P[a]["source"] != "manual":
                break
            ranked_b = P[b]["source"] == "manual"
            same_p = ranked_b and P[a]["tier"] == P[b]["tier"]
            same_s = S[a]["tier"] == S[b]["tier"]
            if same_p != same_s:
                out.append({"kind": "tier", "pos": pos, "sid": b, "name": P[b]["player"], "other_sid": a,
                            "other": P[a]["player"], "ppr": "same tier" if same_p else "new tier",
                            "sf": "same tier" if same_s else "new tier"})
    return out


def _lis(seq):   # indexes of one longest increasing subsequence
    import bisect
    tails, tix, prev = [], [], [-1] * len(seq)
    for i, x in enumerate(seq):
        k = bisect.bisect_left(tails, x)
        if k == len(tails):
            tails.append(x); tix.append(i)
        else:
            tails[k] = x; tix[k] = i
        prev[i] = tix[k - 1] if k else -1
    keep, i = set(), tix[-1] if tix else -1
    while i >= 0:
        keep.add(i); i = prev[i]
    return keep


def describe(d):
    if d["kind"] == "order":
        return f"{d['pos']} order: {d['name']} is {d['ppr']} on AM PPR but {d['sf']} on AM SF PPR TE+"
    return (f"{d['pos']} tiers: {d['other']} / {d['name']}: {d['ppr']} on AM PPR, {d['sf']} on AM SF PPR TE+")


def main(argv):
    args = [a for a in argv if not a.startswith("--")]
    ov_path = argv[argv.index("--overrides") + 1] if "--overrides" in argv else None
    html = open(args[0] if args else os.path.join(ROOT, "index.html"), encoding="utf-8").read()
    sf, ppr = blocks(html)
    found = diffs(sf, ppr, load_overrides(ov_path))
    for d in found:
        print("DIFF " + describe(d))
    print(f"board consistency: {len(found)} unrecorded difference(s)")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
