"""Start site.yml's pregame refresh LEADS minutes before every kickoff (Alan, Dec 25; .github/workflows/pregame.yml).

    python3 pregame_watch.py [--plan] [--now 2026-12-27T14:00Z]      (--plan prints the refresh times and starts nothing)

Kickoffs come from data/stats/<season>.json. Times within MERGE of each other share one refresh. A run handles the times
in the next REACH hours, sleeping between them; a time already passed by less than LATE (a late start) is refreshed right
away, unless a pregame refresh has started since. When more kickoffs follow within AHEAD, the run starts its own successor
before it ends, so game days don't depend on GitHub's cron (Dec 26: 3 of 8 daily starts came, up to 9 hours apart). A refresh that can't be started fails the run (GitHub's failure notice).
"""
import argparse, json, os, re, subprocess, sys, time
from datetime import datetime, timedelta, timezone
import roles

HERE = os.path.dirname(os.path.abspath(__file__))
LEADS = (80, 30)
REACH = timedelta(hours=5, minutes=30)
MERGE = timedelta(minutes=20)
LATE = timedelta(minutes=45)
AHEAD = timedelta(hours=24)
SLACK = timedelta(minutes=2)   # clocks differ; refresh times are at least MERGE apart


def latest_stats():
    d = os.path.join(HERE, "..", "data", "stats")
    return json.load(open(os.path.join(d, max(f for f in os.listdir(d) if re.fullmatch(r"\d{4}\.json", f)))))


def times(stats, now, reach=REACH):
    """The refresh times still worth running in the next `reach`, earliest first. Every lead stays ahead of its kickoff."""
    kicks = sorted({k for _, k in roles.kickoffs(stats).values() if k and k > now})
    out = []
    for t in sorted(k - timedelta(minutes=m) for k in kicks for m in LEADS):
        if t < now - LATE or t > now + reach: continue
        if out and t - out[-1] < MERGE: continue
        out.append(t)
    past = [t for t in out if t <= now]
    return past[-1:] + [t for t in out if t > now]   # several missed at once need one refresh


def handover(stats, now):
    """When a run that started at `now` should start the next one: at the end of its reach, or half an hour before a
    refresh it can't cover itself. None when nothing follows within AHEAD."""
    later = [t for t in times(stats, now, AHEAD) if t > now + REACH]
    return min(now + REACH, later[0] - timedelta(minutes=30)) if later else None


def gh(*a):
    return subprocess.run(["gh", "api", *a], check=True, capture_output=True, text=True).stdout


def started_since(repo, t):
    """Is the refresh for `t` already done (its commit is on main) or under way? The commit lands about half a minute after
    the start, so the watcher's own starts count too: only this workflow starts site.yml as github-actions[bot]. A start
    that failed or was cancelled doesn't count. (Dec 27: a second watcher began 9 seconds after the first and refreshed again.)"""
    since = (t - SLACK).strftime("%Y-%m-%dT%H:%M:%SZ")
    runs = json.loads(gh("-X", "GET", f"repos/{repo}/actions/workflows/site.yml/runs", "-f", "event=workflow_dispatch", "-f", "per_page=30"))["workflow_runs"]
    if any(r["created_at"] >= since and (r.get("actor") or {}).get("login") == "github-actions[bot]" and r["conclusion"] in (None, "success") for r in runs): return True
    out = json.loads(gh("-X", "GET", f"repos/{repo}/commits", "-f", "sha=main", "-f", f"since={since}", "-f", "per_page=50"))
    return any(c["commit"]["message"].startswith("Pregame roles refresh") for c in out)


def watch(repo, stats, clock=lambda: datetime.now(timezone.utc), sleep=time.sleep):
    """One run: its refreshes, then its successor when more follow. One failed start doesn't stop the rest. -> all started?"""
    now, ok = clock(), True
    plan, nxt = times(stats, now), handover(stats, now)
    print("Refresh times:", ", ".join(t.strftime("%a %H:%M UTC") for t in plan) or "none in reach", f"; next run at {nxt:%a %H:%M} UTC" if nxt else "", flush=True)
    for t, name in [(t, "site.yml") for t in plan] + ([(nxt, "pregame.yml")] if nxt else []):
        sleep(max(0, (t - clock()).total_seconds()))
        try:
            if name == "site.yml" and started_since(repo, t):
                print(f"{t:%H:%M} UTC: already refreshed", flush=True); continue
            gh("-X", "POST", f"repos/{repo}/actions/workflows/{name}/dispatches", "-f", "ref=main", *(("-F", "inputs[pregame]=true") if name == "site.yml" else ()))
            print(f"{t:%H:%M} UTC: {'refresh' if name == 'site.yml' else 'next run'} started", flush=True)
        except subprocess.CalledProcessError as e:
            ok = False; print(f"::error title=Pregame {name} not started::{(e.stderr or '').strip()[:300]}", flush=True)
    return ok


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", action="store_true"); ap.add_argument("--now", default="")
    a = ap.parse_args()
    now = datetime.fromisoformat(a.now.replace("Z", "+00:00")) if a.now else datetime.now(timezone.utc)
    stats = latest_stats()
    if a.plan:
        nxt = handover(stats, now)
        print("Refresh times:", ", ".join(t.strftime("%a %H:%M UTC") for t in times(stats, now)) or "none in reach", f"; next run at {nxt:%a %H:%M} UTC" if nxt else "")
        return
    if not watch(os.environ["REPO"], stats): sys.exit(1)


if __name__ == "__main__": main()
