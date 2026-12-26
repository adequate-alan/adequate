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
    """Has main had a pregame refresh commit since `t`?"""
    out = json.loads(gh("-X", "GET", f"repos/{repo}/commits", "-f", "sha=main", "-f", f"since={t.strftime('%Y-%m-%dT%H:%M:%SZ')}", "-f", "per_page=50"))
    return any(c["commit"]["message"].startswith("Pregame roles refresh") for c in out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", action="store_true"); ap.add_argument("--now", default="")
    a = ap.parse_args()
    now = datetime.fromisoformat(a.now.replace("Z", "+00:00")) if a.now else datetime.now(timezone.utc)
    stats = latest_stats()
    plan, nxt = times(stats, now), handover(stats, now)
    print("Refresh times:", ", ".join(t.strftime("%a %H:%M UTC") for t in plan) or "none in reach", f"; next run at {nxt:%a %H:%M} UTC" if nxt else "")
    if a.plan: return
    repo = os.environ["REPO"]
    for t in plan:
        wait = (t - datetime.now(timezone.utc)).total_seconds()
        if wait > 0: time.sleep(wait)
        if started_since(repo, t):
            print(f"{t:%H:%M} UTC: already refreshed"); continue
        gh("-X", "POST", f"repos/{repo}/actions/workflows/site.yml/dispatches", "-f", "ref=main", "-F", "inputs[pregame]=true")
        print(f"{t:%H:%M} UTC: refresh started")
    if nxt:
        time.sleep(max(0, (nxt - datetime.now(timezone.utc)).total_seconds()))
        gh("-X", "POST", f"repos/{repo}/actions/workflows/pregame.yml/dispatches", "-f", "ref=main")
        print("Next run started")


if __name__ == "__main__":
    try: main()
    except subprocess.CalledProcessError as e:
        print(f"::error title=Pregame refresh not started::{e.stderr.strip()[:300]}"); sys.exit(1)
