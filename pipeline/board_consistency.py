"""Consistency between the two AM boards (Alan, Dec 2, 2026; CLAUDE.md §2.16d).

Rule: positional order is the same on AM PPR and AM SF PPR TE+ by default, and RB / WR tier membership is the same;
QB / TE tiers, values and overall ranks are each board's own. A difference is allowed only when Alan recorded it as an
intentional override in data/board_overrides.json (the editor's "<board> only" choice writes one; nothing else does).

What is compared (the same rules as boardDiffs() in index.html; tests/board_consistency_check.py keeps the two equal):
  order  : at QB / RB / WR / TE, the players both boards list at that position, in each board's rank order. A player
           who is Out for season (a tag tier, 90+) or valued 0 on either board is a status, not an order, and is left out
           (Out for season is set on each board by hand). Every pair the boards order differently is a difference unless
           an "order" override records that exact pair with its direction.
  tiers  : at RB / WR, over that common order, every pair of neighbours a, b where AM PPR ranks a himself (source
           manual): "same tier" must read the same on both boards. AM PPR's tier is its overall tier; that's the
           grouping the SF board's positional RB / WR tiers follow. A tier override covers exactly one pair and reading.
           Below AM PPR's ranked players (Not on updated list, Provisional) nothing is compared, except that the first
           unranked player must start a new SF tier too.

An override pair whose recorded difference no longer exists is stale and fails too: a sync or an alignment must never erase
an intentional difference silently; Alan removes it (the editor's publish that ends it says so, or the Review panel).

Usage:  python3 pipeline/board_consistency.py [index.html] [--overrides data/board_overrides.json] [--list]
Exit 1 when there is an unrecorded difference or a stale override. --list prints every override and its status.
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


def _num(x, d=0):
    try:
        return int(float(x))
    except (TypeError, ValueError):
        return d


def _status(r):   # Out for season / tag tier, or valued 0: a status set on each board, never an order
    return _num(r.get("tier")) >= 90 or _num(r.get("value")) <= 0


def _ov_pairs(o):   # an order override's approved pairs as (higher on AM PPR, lower on AM PPR): SF has them the other way
    s, out = str(o.get("sid")), []
    for p in o.get("pairs") or []:
        if isinstance(p, dict) and p.get("ppr") in ("above", "below") and str(p.get("vs", "")).strip():
            out.append(((s, str(p["vs"])) if p["ppr"] == "above" else (str(p["vs"]), s), p))
    return out


def _tier_key(sid, other, ppr, sf):
    return (str(sid), str(other), ppr, sf)


def analyse(sf_csv, ppr_csv, overrides=()):
    """{'diffs': every unrecorded difference, 'stale': [{'ov', 'pairs', 'all'}] recorded pairs that no longer exist,
    'covered': overrides with every recorded pair still present}.

    An override authorizes specific differences, never a player in general (Alan, Dec 3, 2026):
      order: {kind: order, sid, pairs: [{vs, ppr: above | below}]}: each pair is one approved difference with its
             direction: on AM PPR sid stands above (or below) vs, and on SF the other way round. Every pair is tracked
             on its own: a pair whose difference is gone is resolved and retired alone (the rest stay approved), and a
             resolved pair coming back, or an approved pair reversing direction, is a new difference needing fresh
             approval. (Walker RB4 on AM PPR / RB6 on SF records two pairs; at RB5 one resolves and is retired.)
      tier : {kind: tier, sid, other, ppr, sf}: the pair other -> sid (neighbours down AM PPR's order) may read
             ppr ("same tier" / "new tier") on AM PPR and sf on SF; nothing else.
    A diff: {kind, pos, sid, name, ppr, sf, pairs?, vs?, other_sid?, other?}; an order diff's pairs are the
    differences an override would record (vs = the same players)."""
    approved = {}
    for o in overrides or ():
        if isinstance(o, dict) and o.get("kind") == "order":
            for k, _ in _ov_pairs(o):
                approved[k] = True
    tier_ov = {_tier_key(o.get("sid"), o.get("other"), o.get("ppr"), o.get("sf")): o
               for o in overrides or () if isinstance(o, dict) and o.get("kind") == "tier"}
    S = {r["sleeper_id"]: r for r in rows(sf_csv)}
    P = {r["sleeper_id"]: r for r in rows(ppr_csv)}
    out, inverted, tier_seen = [], set(), set()
    for pos in POSITIONS:
        both = lambda r: (r["sleeper_id"] in S and r["sleeper_id"] in P and S[r["sleeper_id"]]["pos"] == pos
                          and P[r["sleeper_id"]]["pos"] == pos and not _status(S[r["sleeper_id"]])
                          and not _status(P[r["sleeper_id"]]))
        def order(B):
            return [r["sleeper_id"] for r in sorted(B.values(), key=lambda r: _num(r["rank"])) if both(r)]
        po, so = order(P), order(S)
        ip, isf = {s: i for i, s in enumerate(po)}, {s: i for i, s in enumerate(so)}
        open_pairs = []
        for i, a in enumerate(po):
            for b in po[i + 1:]:
                if isf[a] > isf[b]:   # a above b on AM PPR, below him on SF
                    inverted.add((a, b))
                    if (a, b) not in approved:
                        open_pairs.append((a, b))
        # name the players out of place: repeatedly the one in the most unrecorded pairs (then the biggest move, then the
        # higher AM PPR spot), with the players he is out of order against
        while open_pairs:
            deg = {}
            for a, b in open_pairs:
                deg[a] = deg.get(a, 0) + 1; deg[b] = deg.get(b, 0) + 1
            s = min(deg, key=lambda x: (-deg[x], -abs(ip[x] - isf[x]), ip[x]))
            mates = sorted({b if a == s else a for a, b in open_pairs if s in (a, b)}, key=lambda x: ip[x])
            out.append({"kind": "order", "pos": pos, "sid": s, "name": P[s]["player"], "ppr": f"{pos}{ip[s] + 1}",
                        "sf": f"{pos}{isf[s] + 1}", "vs": mates,
                        "pairs": [{"vs": t, "ppr": "above" if ip[s] < ip[t] else "below"} for t in mates]})
            open_pairs = [(a, b) for a, b in open_pairs if s not in (a, b)]
        if pos not in TIER_POSITIONS:
            continue
        for a, b in zip(po, po[1:]):
            if P[a]["source"] != "manual":
                break
            ranked_b = P[b]["source"] == "manual"
            same_p = ranked_b and P[a]["tier"] == P[b]["tier"]
            same_s = S[a]["tier"] == S[b]["tier"]
            if same_p != same_s:
                rp, rs = ("same tier" if same_p else "new tier"), ("same tier" if same_s else "new tier")
                k = _tier_key(b, a, rp, rs)
                tier_seen.add(k)
                if k not in tier_ov:
                    out.append({"kind": "tier", "pos": pos, "sid": b, "name": P[b]["player"], "other_sid": a,
                                "other": P[a]["player"], "ppr": rp, "sf": rs})
    stale, covered = [], []
    for o in overrides or ():
        if not isinstance(o, dict):
            continue
        if o.get("kind") == "order":
            prs = _ov_pairs(o)
            gone = [p for k, p in prs if k not in inverted]
            if gone or not prs:
                stale.append({"ov": o, "pairs": gone, "all": len(gone) == len(prs)})
            else:
                covered.append(o)
        elif _tier_key(o.get("sid"), o.get("other"), o.get("ppr"), o.get("sf")) in tier_seen:
            covered.append(o)
        else:
            stale.append({"ov": o, "pairs": [], "all": True})
    return {"diffs": out, "stale": stale, "covered": covered}


def retire(overrides, stale):
    """The overrides with every resolved pair taken out (an entry with nothing left goes)."""
    drop = {id(x["ov"]): x for x in stale}
    out = []
    for o in overrides:
        x = drop.get(id(o))
        if x is None:
            out.append(o)
        elif not x["all"]:
            out.append({**o, "pairs": [p for p in o.get("pairs") or [] if p not in x["pairs"]]})
    return out


def diffs(sf_csv, ppr_csv, overrides=()):
    """[{kind: 'order'|'tier', pos, sid, name, ...}]: every unrecorded difference (see analyse)."""
    return analyse(sf_csv, ppr_csv, overrides)["diffs"]


def describe_override(o, names=None):
    nm = (lambda s: (names or {}).get(str(s), str(s)))
    if o.get("kind") == "order":
        return (f"{o.get('pos', '')} order: {o.get('name') or nm(o.get('sid'))} "
                + "; ".join(f"{p.get('ppr')} {nm(p.get('vs'))} on AM PPR (the other way on SF)" for p in o.get("pairs") or []))
    return (f"{o.get('pos', '')} tiers: {nm(o.get('other'))} / {o.get('name') or nm(o.get('sid'))}: "
            f"{o.get('ppr')} on AM PPR, {o.get('sf')} on AM SF PPR TE+")


def describe(d):
    if d["kind"] == "order":
        return f"{d['pos']} order: {d['name']} is {d['ppr']} on AM PPR but {d['sf']} on AM SF PPR TE+ (against {len(d.get('vs') or [])} player(s) no override covers)"
    return (f"{d['pos']} tiers: {d['other']} / {d['name']}: {d['ppr']} on AM PPR, {d['sf']} on AM SF PPR TE+")


def main(argv):
    args = [a for a in argv if not a.startswith("--")]
    ov_path = argv[argv.index("--overrides") + 1] if "--overrides" in argv else None
    html = open(args[0] if args else os.path.join(ROOT, "index.html"), encoding="utf-8").read()
    sf, ppr = blocks(html)
    ovs = load_overrides(ov_path)
    res = analyse(sf, ppr, ovs)
    if "--list" in argv:
        names = {r["sleeper_id"]: r["player"] for r in rows(ppr)}
        for o in ovs:
            st = next((x for x in res["stale"] if x["ov"] is o), None)
            state = "in use" if st is None else "no longer needed (stale)" if st["all"] else f"{len(st['pairs'])} pair(s) resolved"
            print(f"OVERRIDE [{state}] {describe_override(o, names)} · {o.get('reason', '')} · by {o.get('by')} at {o.get('at')}")
        print(f"{len(ovs)} recorded override(s)")
    for d in res["diffs"]:
        print("DIFF " + describe(d))
    for x in res["stale"]:
        what = "the recorded difference no longer exists" if x["all"] else f"{len(x['pairs'])} recorded pair(s) resolved"
        print("STALE " + describe_override(x["ov"]) + f" ({what}; a sync or alignment must not erase it: retire it deliberately)")
    print(f"board consistency: {len(res['diffs'])} unrecorded difference(s), {len(res['stale'])} stale override(s)")
    return 1 if res["diffs"] or res["stale"] else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
