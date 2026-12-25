"""Who gets the work this week: the current-week opportunity layer (Alan, Dec 25; Sean Tucker, Week 16).

A player's weekly projection is his own recency-weighted usage. When the back ahead of him is out nothing handed him that
work: Tucker was projected for 4.8 carries (4.7 points) with Bucky Irving Doubtful and Kenny Gainwell on IR, first on the
depth chart, a week after 21 carries. This job writes the missing part, for each team's next game only:

  room      a team's RBs (carries and targets) or WRs (targets). V = the room's usual volume per game this season,
            recency weighted. L = each player's projected carries / targets, a = his chance to play (data/roles.json).
  vacated   U = sum of (1 - a) x L: the work of the players likely to miss.
  gap       G = V - sum of a x L: how much of the room's volume nobody is projected for. Work teammates already took over
            in earlier games is in their own lines and closes the gap, so nothing is counted twice.
  moved     PHI x min(U, G), split over the players expected to play (a >= 0.5) by their projected work, their latest usage
            and, for running backs, their place on the depth chart. The rest is left out on purpose: large vacancies only
            passed on about two thirds of the work.
  points    his own yards, catches and TDs per carry / per target applied to the extra work (league rates under 0.3).

PHI and the shares were fitted on 2022-23 and checked once on 2024, 2025 and 2026 Weeks 2-15, each week with only what was
known before its games: RMSE on the rows it changes -6.7% for RBs (95% interval -8.9 to -4.7) and -2.3% for WRs (-3.2 to
-1.5), better in all three seasons, MAE no worse. Tight ends failed that check (interval across 0, MAE worse) and are not
adjusted. Plan, scripts and numbers: reports/current-role-2026-12-25/ in the project files.

Never touched: ROS and Next 4, rankings, tiers, values, stats, data/projections/<season>/wk<N>.json and its shadow/ files.
No player is named anywhere in here. A team whose game has kicked off keeps exactly what it had at kickoff (nothing when
nothing was stored). Reads data/projections.json, data/roles.json, data/depth_charts.json and data/stats/<season>.json, plus
ESPN's depth charts from nflverse as a second opinion on the running back order (optional: without it, Sleeper's alone).

Writes data/current_week.json: {updated, season, rule, proj, sources, note, teams: {tm: {week, kick, conf, why, out,
players: {sid: {car: [from, to], tgt: [from, to], add: {stat: extra}}}}}, since, checked: {kickoff: last run before it}}
(data_freshness.py warns from `checked` when a kickoff passed without a pregame run) and appends each change made before a kickoff to
data/projections/<season>/current/wk<N>.json, so what the site showed can be scored later without rewriting any forecast.

    python3 current_week.py [season]
"""
import csv, io, json, os, sys, urllib.request
from datetime import datetime, timedelta, timezone
import roles

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "..", "data")
RULE = "room-1"
# (position, stat): share of the vacated work that moves, and how it is split: projected work, latest usage, depth order
PHI = {("RB", "rush_att"): 0.65, ("RB", "rec_tgt"): 0.5, ("WR", "rec_tgt"): 0.3}
SPLIT = {"RB": (0.2, 0.4, 0.4), "WR": (0.25, 0.75, 0.0)}
DEPTH_SHARE = {1: 0.6, 2: 0.3, 3: 0.1}
HALF_LIFE = 4.0        # games, for the room's usual volume
MIN_MOVED = 1.0        # a vacancy under one carry or target a game moves nothing
PLAYS = 0.5            # chance to play from which a player can take on work
CAP = {"rush_att": 22.0, "rec_tgt": 11.0}   # nobody is projected past a lead role because of a vacancy
USES = {"rush_att": ("rush_yd", "rush_td"), "rec_tgt": ("rec", "rec_yd", "rec_td")}
LEAGUE = {"rush_yd": 4.2, "rush_td": 0.022, "rec": 0.68, "rec_yd": 5.5, "rec_td": 0.02}   # per carry / target, for a line under MIN_LINE
MIN_LINE = 0.3
SECOND_URL = "https://github.com/nflverse/nflverse-data/releases/download/depth_charts/depth_charts_{}.csv"
STAMP = "%Y-%m-%dT%H:%MZ"


def load(path):
    try: return json.load(open(path, encoding="utf-8"))
    except (OSError, ValueError): return None


def parse(s):
    try: return datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    except ValueError: return None


def usage(stats):
    """(team, position) -> {week: {sid: (carries, targets)}} for every game played."""
    ci = {c: i for i, c in enumerate(stats["cols"])}
    out = {}
    for sid, p in stats["players"].items():
        if p["p"] not in SPLIT: continue
        for g in p["g"]:
            out.setdefault((g[ci["tm"]], p["p"]), {}).setdefault(g[ci["w"]], {})[sid] = (g[ci["rush_att"]] or 0, g[ci["rec_tgt"]] or 0)
    return out


def shares(raw):
    t = sum(raw.values())
    return {k: v / t if t > 0 else 0.0 for k, v in raw.items()}


def room_moves(pos, stat, room, weeks):
    """One room and stat. room: [{sid, a, line, order: [place on each chart]}]; weeks: {week: {sid: (car, tgt)}}.
    -> (moved work per player {sid: extra}, total moved)"""
    if not weeks or (pos, stat) not in PHI: return {}, 0.0
    col = 0 if stat == "rush_att" else 1
    last = max(weeks); w = {k: 0.5 ** ((last - k) / HALF_LIFE) for k in weeks}
    usual = sum(w[k] * sum(v[col] for v in g.values()) for k, g in weeks.items()) / sum(w.values())
    vacated = sum((1 - r["a"]) * r["line"][stat] for r in room)
    gap = usual - sum(r["a"] * r["line"][stat] for r in room)
    fill = min(vacated, gap)
    active = [r for r in room if r["a"] >= PLAYS]
    if fill < MIN_MOVED or not active: return {}, 0.0
    two = sorted(weeks)[-2:]
    used = lambda sid, ks: sum(weeks[k].get(sid, (0, 0))[col] for k in ks)
    charts = max(len(r["order"]) for r in active)
    place = {r["sid"]: 0.0 for r in active}
    for c in range(charts):   # his place among the players expected to play, averaged over the charts we have
        listed = sorted((r for r in active if c < len(r["order"]) and r["order"][c] is not None), key=lambda r: r["order"][c])
        for i, r in enumerate(listed): place[r["sid"]] += DEPTH_SHARE.get(i + 1, 0.0) / charts
    parts = [shares({r["sid"]: r["a"] * r["line"][stat] for r in active}),
             shares({r["sid"]: r["a"] * (0.7 * used(r["sid"], two) + 0.3 * used(r["sid"], [last])) for r in active}),
             shares({r["sid"]: r["a"] * place[r["sid"]] for r in active})]
    s = shares({r["sid"]: r["a"] * sum(k * p[r["sid"]] for k, p in zip(SPLIT[pos], parts)) for r in active})
    out = {}
    for r in active:
        x = min(PHI[(pos, stat)] * fill * s[r["sid"]], max(0.0, CAP[stat] - r["line"][stat]))
        if x >= 0.05: out[r["sid"]] = x
    return out, sum(out.values())


def extra_stats(line, stat, x):
    """The stat line of x more carries / targets at his own rates."""
    base = line[stat]
    out = {stat: x, **{k: x * (line[k] / base if base > MIN_LINE else LEAGUE[k]) for k in USES[stat]}}
    touches, now = x if stat == "rush_att" else out["rec"], line["rush_att"] + line["rec"]
    out["fum_lost"] = touches * min(0.02, line["fum_lost"] / now) if now > MIN_LINE else 0.0
    return out


def second_chart(season, src=None):
    """ESPN's latest running back order from nflverse: ({gsis id: place}, when it was taken); ({}, None) when unavailable."""
    try:
        f = open(src, "rb") if src else urllib.request.urlopen(urllib.request.Request(SECOND_URL.format(season), headers={"User-Agent": "adequate-depth-charts"}), timeout=90)
        best, rows = "", []
        with f:
            for r in csv.DictReader(io.TextIOWrapper(f, encoding="utf-8")):
                if r["pos_abb"] != "RB" or r["dt"] < best: continue
                if r["dt"] > best: best, rows = r["dt"], []
                rows.append(r)
        return {r["gsis_id"]: int(r["pos_rank"]) for r in rows if r["gsis_id"]}, best or None
    except Exception as e:   # a second opinion only: never blocks the first
        print(f"::warning title=Second depth chart unavailable::{e}", file=sys.stderr)
        return {}, None


def gsis_ids():
    """Sleeper ID -> GSIS ID (DynastyProcess)."""
    import build_stats
    try: return {s: g for g, s in build_stats.sleeper_map().items()}
    except Exception as e:
        print(f"::warning title=Player IDs unavailable::{e}", file=sys.stderr)
        return {}


def confidence(out, first, reported):
    """high: every absence behind the change is on this game's final report or on IR and the charts agree on who is next;
    low: the charts disagree on who is next; medium otherwise."""
    if len(first) > 1: return "low"
    return "high" if reported and all(a == 0 for *_, a in out) else "medium"


def team_week(tm, week, kick, stats_use, lines, info, role, names, second):
    """One team's next game -> its entry, or None when nobody's work moves."""
    players, outs, why, moved, first = {}, {}, [], {}, set()
    for pos in SPLIT:
        room = []
        weeks = stats_use.get((tm, pos), {})
        for sid, line in lines.items():
            if info.get(sid, (None, None))[0] != pos: continue
            r = role.get(sid)
            if r:
                if r[6] != tm: continue
                a, order = r[0], [r[4]] + ([second.get(sid)] if second else [])
            else:
                if info[sid][1] != tm: continue
                # on no depth chart: gone unless he played the team's latest game (then a missing listing proves nothing)
                a, order = (1.0 if weeks and sid in weeks[max(weeks)] else 0.0), []
            room.append(dict(sid=sid, a=a, line=line, order=order))
        for (p, stat) in [k for k in PHI if k[0] == pos]:
            add, total = room_moves(pos, stat, room, weeks)
            if not add: continue
            moved[f"{pos} {stat}"] = round(total, 1)
            for sid, x in add.items():
                line = lines[sid]; e = players.setdefault(sid, {"add": {}})
                e["car" if stat == "rush_att" else "tgt"] = [round(line[stat], 1), round(line[stat] + x, 1)]
                for k, v in extra_stats(line, stat, x).items(): e["add"][k] = round(e["add"].get(k, 0.0) + v, 3)
            for r in room:
                if (1 - r["a"]) * r["line"][stat] >= 0.5:
                    st = (role.get(r["sid"]) or [None] * 6)[5]
                    outs[r["sid"]] = [names.get(r["sid"], r["sid"]), pos, st or "Not on the depth chart", r["a"]]
            if pos == "RB":
                act = [r for r in room if r["a"] >= PLAYS]
                for c in range(max(len(r["order"]) for r in act)):
                    has = [r for r in act if c < len(r["order"]) and r["order"][c] is not None]
                    if has: first.add(min(has, key=lambda r: r["order"][c])["sid"])
    if not players: return None
    reported = all((role.get(s) or [0] * 9)[8] or (role.get(s) or [None] * 6)[5] == "IR" for s in outs)
    return {"week": week, "kick": kick.strftime(STAMP), "conf": confidence(list(outs.values()), first, reported),
            "out": outs, "moved": moved, "players": players}


def build(season, stats, proj, roles_file, depth, old=None, now=None, second=None, second_at=None):
    """The whole file. second: {sleeper id: place} on the second chart."""
    now = now or datetime.now(timezone.utc)
    role, lines, f = roles_file["players"], proj["line"], proj["f"]
    ci = {c: i for i, c in enumerate(stats["cols"])}
    info = {sid: (p["p"], p["g"][-1][ci["tm"]] if p["g"] else None) for sid, p in stats["players"].items()}
    names = {sid: p["n"] for sid, p in stats["players"].items()}
    # his projection counts only for the game it was made for (a team already past that week waits for the next refresh)
    made_for = {sid: v[13] for sid, v in f.items() if len(v) > 13}
    use, teams, was = usage(stats), {}, (old or {}).get("teams") or {}
    for tm, (week, kick) in sorted(roles.kickoffs(stats).items()):
        if kick is None: continue
        prev = was.get(tm)
        if now >= kick:   # playing: locked as it stood at kickoff
            if prev and prev.get("week") == week: teams[tm] = prev
            continue
        e = team_week(tm, week, kick, use, {s: l for s, l in lines.items() if made_for.get(s) == week}, info, role, names, second or {})
        if e: teams[tm] = e
    return {"updated": now.strftime(STAMP), "season": season, "rule": RULE, "proj": proj.get("updated"),
            "sources": {"depth": depth.get("updated"), "roles": roles_file.get("updated"), "report": (stats.get("injuries") or {}).get("source_updated"),
                        "report_week": (stats.get("injuries") or {}).get("week"), "usage": stats.get("updated"), "second_chart": second_at},
            "note": "Work vacated in each team's next game, handed to the players expected to play. See pipeline/current_week.py.",
            "teams": teams, "since": (old or {}).get("since") or now.strftime(STAMP), "checked": checked(stats, old, now)}


def checked(stats, old, now):
    """Kickoff -> the last run before it: this run for the next day's kickoffs, older runs kept for a week."""
    keep = {k: v for k, v in ((old or {}).get("checked") or {}).items() if parse(k) and now - timedelta(days=7) < parse(k) <= now}
    ahead = {k for _, k in roles.kickoffs(stats).values() if k and now < k <= now + timedelta(days=1)}
    return dict(sorted({**keep, **{k.strftime(STAMP): now.strftime(STAMP) for k in ahead}}.items()))


def record(out, old, now, folder):
    """Append what changed for games that haven't kicked off to <folder>/wk<N>.json; earlier versions are never edited."""
    was, written = (old or {}).get("teams") or {}, []
    body = lambda e: {k: v for k, v in (e or {}).items() if k != "conf"}
    weeks = {}
    for tm in sorted(set(was) | set(out["teams"])):
        new, prev = out["teams"].get(tm), was.get(tm)
        e = new or prev
        if parse(e["kick"]) <= now or body(new) == body(prev): continue
        weeks.setdefault(e["week"], {})[tm] = new   # None: the change was withdrawn (a teammate is back)
    for wk, teams in weeks.items():
        os.makedirs(folder, exist_ok=True)
        path = os.path.join(folder, f"wk{wk:02d}.json")
        if os.path.exists(path):
            d = load(path)
            if d is None: raise SystemExit(f"{path} is unreadable; not overwritten")
        else: d = {"season": out["season"], "week": wk, "versions": []}
        d["versions"].append({"made": out["updated"], "rule": out["rule"], "proj": out["proj"], "sources": out["sources"], "teams": teams})
        with open(path, "w", encoding="utf-8") as f: json.dump(d, f, separators=(",", ":"))
        written.append(path)
    return written


def main(season=2026, second_src=None, now=None):
    now = now or datetime.now(timezone.utc)
    stats, proj = load(os.path.join(DATA, "stats", f"{season}.json")), load(os.path.join(DATA, "projections.json"))
    roles_file, depth = load(os.path.join(DATA, "roles.json")), load(os.path.join(DATA, "depth_charts.json"))
    path = os.path.join(DATA, "current_week.json"); old = load(path)
    if not stats or not proj or not proj.get("line") or not roles_file or not roles_file.get("players") or not depth:
        sys.exit("Stats, projections, roles or depth charts missing; data/current_week.json not written (kept the last file)")
    at = parse(depth.get("updated"))
    if at is None or now - at > timedelta(hours=36):
        sys.exit(f"Depth charts from {depth.get('updated')} are too old to move anyone's work; data/current_week.json not written")
    by_gsis, second_at = second_chart(season, second_src)
    ids = gsis_ids() if by_gsis else {}
    second = {s: by_gsis[g] for s, g in ids.items() if g in by_gsis}
    out = build(season, stats, proj, roles_file, depth, old, now, second, second_at)
    done = record(out, old, now, os.path.join(DATA, "projections", str(season), "current"))
    with open(path, "w", encoding="utf-8") as f: json.dump(out, f, separators=(",", ":"))
    print(f"Wrote {path}: {len(out['teams'])} teams with moved work; recorded {', '.join(map(os.path.basename, done)) or 'no change'}")


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 2026)
