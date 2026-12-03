"""Consistency between the two AM boards (Alan, Dec 2, 2026; CLAUDE.md §2.16d).

Rule: positional order is the same on AM PPR and AM SF PPR TE+ by default, and RB / WR tier membership is the same;
QB / TE tiers, values and overall ranks are each board's own. A difference is allowed only when Alan recorded it as an
intentional override in data/board_overrides.json (the editor's "<board> only" choice writes one; nothing else does).

What is compared (the same rules as boardDiffs() in index.html; tests/board_consistency_check.py keeps the two equal):
  order  : at QB / RB / WR / TE, the players both boards list at that position, in each board's rank order. A player
           who is Out for season (a tag tier, 90+) or valued 0 on either board is a status, not an order, and is left out
           (Out for season is set on each board by hand). Every pair the boards order differently is a difference unless
           an "order" override names that exact pair (sid + vs).
  tiers  : at RB / WR, over that common order, every pair of neighbours a, b where AM PPR ranks a himself (source
           manual): "same tier" must read the same on both boards. AM PPR's tier is its overall tier; that's the
           grouping the SF board's positional RB / WR tiers follow. A tier override covers exactly one pair and reading.
           Below AM PPR's ranked players (Not on updated list, Provisional) nothing is compared, except that the first
           unranked player must start a new SF tier too.

An override whose recorded difference no longer exists is stale and fails too: a sync or an alignment must never erase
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


def _ov_vs(overrides):   # sid -> the players he may stand in a different order against (order overrides)
    vs = {}
    for o in overrides or ():
        if isinstance(o, dict) and o.get("kind") == "order":
            vs.setdefault(str(o.get("sid")), set()).update(str(x) for x in (o.get("vs") or []))
    return vs


def _tier_key(sid, other, ppr, sf):
    return (str(sid), str(other), ppr, sf)


def analyse(sf_csv, ppr_csv, overrides=()):
    """{'diffs': every unrecorded difference, 'stale': overrides whose recorded difference no longer exists,
    'covered': recorded differences still present}.

    An override authorizes one specific difference, never a player in general (Alan, Dec 3, 2026):
      order: {kind: order, sid, vs: [sids]}: he may stand in a different order than on the other board against exactly
             these players. Any other pair the two boards order differently is a new difference needing fresh approval
             (Walker RB4 on AM PPR / RB5 on SF recorded against one player does not cover RB4 / RB15).
      tier : {kind: tier, sid, other, ppr, sf}: the pair other -> sid (neighbours down AM PPR's order) may read
             ppr ("same tier" / "new tier") on AM PPR and sf on SF; nothing else.
    A diff: {kind, pos, sid, name, ppr, sf, vs?, other_sid?, other?}; an order diff's vs lists the players he is
    newly out of order against (what a recorded override would name)."""
    vsmap = _ov_vs(overrides)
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
                if isf[a] > isf[b]:
                    inverted.add((a, b)); inverted.add((b, a))
                    if not (b in vsmap.get(a, ()) or a in vsmap.get(b, ())):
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
                        "sf": f"{pos}{isf[s] + 1}", "vs": mates})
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
            live = [x for x in (str(v) for v in o.get("vs") or []) if (str(o.get("sid")), x) in inverted]
        else:
            live = [1] if _tier_key(o.get("sid"), o.get("other"), o.get("ppr"), o.get("sf")) in tier_seen else []
        (covered if live else stale).append(o)
    return {"diffs": out, "stale": stale, "covered": covered}


def diffs(sf_csv, ppr_csv, overrides=()):
    """[{kind: 'order'|'tier', pos, sid, name, ...}]: every unrecorded difference (see analyse)."""
    return analyse(sf_csv, ppr_csv, overrides)["diffs"]


def describe_override(o, names=None):
    nm = (lambda s: (names or {}).get(str(s), str(s)))
    if o.get("kind") == "order":
        return f"{o.get('pos', '')} order: {o.get('name') or nm(o.get('sid'))} may differ against {', '.join(nm(x) for x in o.get('vs') or [])}"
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
            state = "no longer needed (stale)" if o in res["stale"] else "in use"
            print(f"OVERRIDE [{state}] {describe_override(o, names)} · {o.get('reason', '')} · by {o.get('by')} at {o.get('at')}")
        print(f"{len(ovs)} recorded override(s)")
    for d in res["diffs"]:
        print("DIFF " + describe(d))
    for o in res["stale"]:
        print("STALE " + describe_override(o) + " (the recorded difference no longer exists; a sync or alignment must not erase it: remove the override deliberately)")
    print(f"board consistency: {len(res['diffs'])} unrecorded difference(s), {len(res['stale'])} stale override(s)")
    return 1 if res["diffs"] or res["stale"] else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
