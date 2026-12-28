"""NFL depth charts for the player pages' Depth Chart tab, from Sleeper's player database.

Sleeper's documented, keyless /players/nfl endpoint carries each player's depth chart slot
(depth_chart_position: QB, RB, LWR, RWR, SWR, TE, LT ... LCB, FS, K ...) and order (1 = starter),
plus his injury status. Sleeper asks callers to fetch it at most about once a day, and it's ~5 MB,
so the browser never calls it: this job (run with every stats refresh) writes a small file instead.

Writes data/depth_charts.json:
  {"updated": "2026-10-04T15:02Z", "source": "Sleeper",
   "teams": {"KC": {"QB": [[sleeper_id, name, pos, injury_status], ...], "LWR": [...], ...}}}
Each list is in depth order (starter first). Only players Sleeper lists on a team's depth chart.
Also "cleared": {sid: {team, seen, at, base}}: players Sleeper listed Questionable in the last file and lists with no
designation now (`cleared`). seen / at = the last refresh with the tag and the first without it, base = the chance the
injury report gave him at `seen`. roles.py decides whether that says anything about his next game.

Run from the pipeline folder: python build_depth_charts.py [out_path] [--board ../index.html]
With --board it also brings every ranking set's NFL team column (RANKINGS_CSV, RANKINGS_CSV_PPR) in step with Sleeper
(sync_teams.py: team only, by Sleeper ID).
"""
import json, os, sys, time, urllib.request
from datetime import datetime, timedelta, timezone

URL = "https://api.sleeper.app/v1/players/nfl"
ARGS = sys.argv[1:]
BOARD = ARGS[ARGS.index("--board") + 1] if "--board" in ARGS else None
POS_ARGS = [a for i, a in enumerate(ARGS) if a != "--board" and (i == 0 or ARGS[i - 1] != "--board")]
OUT = POS_ARGS[0] if POS_ARGS else os.path.join("..", "data", "depth_charts.json")


def fetch(url, tries=3):
    for k in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "SPAM fantasy depth charts (github.com/adequate-alan/adequate)"})
            with urllib.request.urlopen(req, timeout=90) as r:
                return json.load(r)
        except Exception as e:  # network hiccup: retry, then give up without touching the old file
            if k == tries - 1:
                raise
            print("retrying after", e)
            time.sleep(5 * (k + 1))


def build(players):
    teams = {}
    for sid, p in (players or {}).items():
        if not isinstance(p, dict):
            continue
        team, slot, order = p.get("team"), p.get("depth_chart_position"), p.get("depth_chart_order")
        if not team or not slot or order is None:
            continue
        try:
            order = int(order)
        except (TypeError, ValueError):
            continue
        name = p.get("full_name") or " ".join(x for x in (p.get("first_name"), p.get("last_name")) if x)
        if not name:
            continue
        pos = p.get("position") or ""
        inj = p.get("injury_status") or ("IR" if p.get("status") == "Injured Reserve" else "")
        teams.setdefault(team, {}).setdefault(str(slot), []).append((order, name, [str(sid), name, pos, inj or ""]))
    out = {}
    for team in sorted(teams):
        out[team] = {slot: [row for _, _, row in sorted(lst, key=lambda x: (x[0], x[1]))] for slot, lst in sorted(teams[team].items())}
    return out


def stamp(s):
    try: t = datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    except ValueError: return None
    return t if t.tzinfo else None


def cleared(players, old, now, prior=None):
    """Who went from Questionable in the last file (`old`) to an explicit "no designation" in this response, on the same team.
    Only that change counts: a missing field, a player never seen Questionable or one who is Out or IR in between is not a
    clearance, and the roster status "Active" alone means nothing (players ruled Out carry it). The change is only known to
    lie between the two refreshes: Sleeper's `news_updated` is the time of his latest news of any kind, so it isn't read.
    prior: roles.json from the refresh that saw the tag; `base` is None when it isn't that refresh's or no final report
    listed him Questionable then. An earlier clearance is kept word for word while he stays undesignated on that team,
    for a day at most."""
    old = old if isinstance(old, dict) else {}
    seen, keep = stamp(old.get("updated")), old.get("cleared") if isinstance(old.get("cleared"), dict) else {}
    prior = prior if isinstance(prior, dict) and f"({old.get('updated')})" in str(prior.get("source")) else {}
    was, said = {}, prior.get("players") if isinstance(prior.get("players"), dict) else {}
    for tm, chart in (old.get("teams") or {}).items():
        for rows in chart.values():
            for r in rows: was[str(r[0])] = (tm, r[3])
    out, fmt = {}, "%Y-%m-%dT%H:%MZ"
    for sid, (tm, status) in was.items():
        p = players.get(sid)
        if not isinstance(p, dict) or p.get("team") != tm or p.get("status") != "Active": continue
        if "injury_status" not in p or p["injury_status"] not in (None, ""): continue
        if status == "Questionable" and seen and seen < now:
            r = said.get(sid)   # [n, l, s, sl, depth, status, team, week, fresh]
            reported = isinstance(r, list) and len(r) >= 9 and r[5] == "Questionable" and r[6] == tm and r[8] == 1
            out[sid] = {"team": tm, "seen": seen.strftime(fmt), "at": now.strftime(fmt), "base": r[0] if reported else None}
        elif not status and isinstance(keep.get(sid), dict) and keep[sid].get("team") == tm:
            at = stamp(keep[sid].get("at"))
            if at and timedelta(0) <= now - at <= timedelta(days=1): out[sid] = keep[sid]
    return dict(sorted(out.items()))


def main():
    try: old = json.load(open(OUT, encoding="utf-8"))
    except (OSError, ValueError): old = None
    try: prior = json.load(open(os.path.join(os.path.dirname(OUT), "roles.json"), encoding="utf-8"))
    except (OSError, ValueError): prior = None
    players = fetch(URL)
    teams = build(players)
    if len(teams) < 30:   # a broken or partial response: keep the last good file
        sys.exit(f"Only {len(teams)} teams with depth charts; not writing {OUT}")
    data = {"updated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"), "source": "Sleeper", "teams": teams, "cleared": {}}
    try: data["cleared"] = cleared(players, old, stamp(data["updated"]), prior)
    except Exception as e:   # an odd old file: no clearances, never a missing depth chart
        print(f"::warning title=Cleared designations::Not compared with the last file: {e}")
    with open(OUT, "w") as f:
        json.dump(data, f, separators=(",", ":"))
    print(f"Wrote {OUT}: {len(teams)} teams, {sum(len(v) for t in teams.values() for v in t.values())} players")
    if BOARD:
        import sync_teams
        try:
            sync_teams.apply(BOARD, players)
        except ValueError as e:   # never blocks the depth charts or the stats refresh
            print("Board teams not synced:", e)


if __name__ == "__main__":
    main()
