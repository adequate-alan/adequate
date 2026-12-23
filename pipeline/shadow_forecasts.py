"""Shadow forecasts: a candidate projection model, stored before the games and scored after them beside the live one.
Nothing on the site reads them, and they never change projections.json, RANKINGS_CSV or the live forecasts.

    python3 shadow_forecasts.py [games.csv]     store the coming week
    python3 shadow_forecasts.py --score         score what is final

The candidate ("shared-ridge-1", shadow_model.json) takes the live model's forecast and adds a small correction learned on
2015-2025 from the player's usage, snaps, workload trend, last two seasons and team volume. It is one regression shared by
all four positions, with an offset per position. The coefficients are frozen: a refit gets a new name in shadow_model.json.

Four forecasts per player, each beside the live model's (`live`) and a plain average with last season worth four games (`blend`):
  weekly  his next game, if he plays a full one (a quarterback: at least half the snaps)
  next4   his average over his team's next four weeks, healthy games only
  ros     his average over the rest of the fantasy season, healthy games only
  avail   his points per remaining TEAM game: a missed game counts 0, so availability is part of the forecast
`shared` is the candidate; `half` is the average of the candidate and the live forecast (weekly, next4, ros).

Files, all under data/projections/<season>/shadow/:
  wk<N>.json     written only once every game of the last week is final and only before the week's first kickoff (the clock
                 is read again at the moment of writing). `made` and `kickoff` prove the order.
  archive/       a later run before kickoff replaces wk<N>.json only after copying it here byte for byte (index.json lists
                 each copy with its SHA-256, time and baseline). Archived forecasts are never scored.
  results.json   --score: each player's outcome per stored week, plus RMSE (primary), MAE, bias (forecast minus actual) and
                 rank correlation. next4 waits for its four weeks and ros / avail for the end of the season (Week 17).

Season: project_players.SEASON, the constant the live projections roll over with (docs/claude/08-scheduled-jobs.md, Season
rollover). Nothing here names a year. The job stops with an error, and writes nothing, when that rollover is missing or half
done: the calendar is in a later NFL season, a stats file is absent or holds another season, or the prior seasons don't
follow. A new season writes to its own folder, so earlier forecasts, archives and results are never touched.

Baseline: `live` is computed by the live model's own code in the same run, so the candidate always meets the current model.
Each file records that model's name and a fingerprint of its code; results are kept apart by fingerprint. The job refuses to
store when the live model has no schedule for a team that still has games: until Dec 23 that was the Rams (LA in games.csv,
LAR in the stats). The Week 16 forecast made with that bug is in 2026/shadow/archive/ and is not scored.
"""
import datetime, glob, hashlib, json, os, shutil, sys
import numpy as np, pandas as pd
import project_players as pp, ros_model as m, team_ratings as tr
from snapshot_projections import week_state

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "data", "projections")
POOL = {"QB": 32, "RB": 50, "WR": 70, "TE": 24}   # ranked by points per healthy game so far, never by what happens later
VARIANTS = {"live": {}, "eff0": dict(EFF_W=0.), "now": dict(K_PRIOR=.5), "hl4": dict(HALF_LIFE=4.)}
FORECAST = {"weekly": "n1_ppg", "next4": "n4_ppg", "ros": "proj_ppg", "avail": "proj_ppg"}
MIN_GAMES = {"weekly": 1, "next4": 3, "ros": 4, "avail": 0}

def model():
    return json.load(open(os.path.join(HERE, "shadow_model.json")))

def fail(why):
    """Fail closed: nothing is written, and the weekly job turns the exit code into a warning on the run."""
    sys.exit(f"SHADOW FORECASTS STOPPED: {why}")

def baseline():
    """The live model this run compares with: its name and a fingerprint of the code and scoring behind its numbers."""
    h = hashlib.sha256(json.dumps(m.scoring(), sort_keys=True).encode())
    for f in ("ros_model.py", "team_ratings.py"): h.update(open(os.path.join(HERE, f), "rb").read())
    return dict(name="ros-v4", code=h.hexdigest()[:12])

def nfl_season(now):
    """The NFL season a date belongs to: September starts a new one."""
    return now.year if now.month >= 9 else now.year - 1

def load_season(now, stats_dir=None):
    """(this season's stats, last season's, the one before), or stop when the season rollover is missing or half done."""
    y = pp.SEASON
    if nfl_season(now) > y: fail(f"it is the {nfl_season(now)} NFL season but project_players.SEASON is still {y}; do the season rollover (docs/claude/08-scheduled-jobs.md)")
    if pp.HIST_SEASONS[-2:] != [y - 2, y - 1]: fail(f"project_players.HIST_SEASONS is {pp.HIST_SEASONS}, not the two seasons before {y}")
    out = []
    for s in (y, y - 1, y - 2):
        path = os.path.join(stats_dir, f"{s}.json") if stats_dir else pp.stats_path(s)
        if not os.path.exists(path): fail(f"{os.path.basename(path)} is missing from data/stats")
        d = m.load_stats(path)
        if d.get("season") != s: fail(f"data/stats/{s}.json holds season {d.get('season')}")
        if s != y and d["through_week"] < m.LAST_WEEK: fail(f"data/stats/{s}.json stops at week {d['through_week']}; a prior season must be complete")
        out.append(d)
    return out

def check_baseline(groups, stats, week):
    """Stop when the live model is missing scheduled games for a team (a team code that doesn't match between files)."""
    want, got = team_games(stats, week, m.LAST_WEEK), {}
    for g in groups: got[g["team"]] = max(got.get(g["team"], 0), len(g["fut_imp"]))
    bad = sorted(t for t, n in got.items() if n < want.get(t, 0))
    if bad: fail(f"the live model finds no market or matchup data for some games of {', '.join(bad)}, so its forecast isn't a fair baseline")

def starts(d):
    """Healthy games: not cut short by injury and, for a quarterback, not a relief appearance."""
    return d[(d.f >= 1) & ((d.pos != "QB") | (d.snap >= m.QB_START_SNAP))]

def team_games(stats, a, b):
    """team -> games on its schedule in weeks a..b"""
    w = (stats.get("schedule_cols") or ["w"]).index("w")
    return {t: sum(a <= r[w] <= b for r in rows) for t, rows in (stats.get("schedule") or {}).items()}

def inputs(stats, prior, prior2, games):
    """One row per player with everything the candidate reads, all of it known at the end of `through_week`."""
    c, sc = stats["through_week"], m.scoring()
    fp, fp2 = m.frame(prior, sc), m.frame(prior2, sc)
    ctx = m.prepare(stats, games, c, prior_stats=prior, rates=m.league_rates([fp2, fp]), use_future_lines=True, sc=sc, kw=m.prior_weights(fp2, fp))
    check_baseline(ctx["groups"], stats, c + 1)
    o = {k: m.project_from(ctx, dict(m.PARAMS, **v)).set_index("sleeper_id") for k, v in VARIANTS.items()}
    x = o["live"][["pos", "team", "games", "moved", "env1", "sched1", "sched"]].copy()
    for k in VARIANTS:
        for col in set(FORECAST.values()): x[f"{k}_{col}"] = o[k][col]
    d = m.frame(stats, sc); d = d[d.week <= c].sort_values("week")
    d["opp_n"] = d.rush_att + d.rec_tgt + d.pass_att
    g, h = d.groupby("id"), starts(d).groupby("id").pts
    x["ppg"], x["hsum"], x["hn"] = g.pts.mean(), h.sum(), h.size()
    x["hppg"] = h.mean(); x["hppg"] = x.hppg.fillna(x.ppg); x[["hsum", "hn"]] = x[["hsum", "hn"]].fillna(0)
    for k in ("rush_att", "rec_tgt", "pass_att", "rz_rush", "rz_tgt", "snap", "opp_n"): x["m_" + k] = g[k].mean()
    for k in ("snap", "opp_n"): x["r2_" + k] = g[k].apply(lambda s: s.tail(2).mean())
    tv = d.groupby(["team", "week"])[["pass_att", "rush_att"]].sum().groupby("team").mean()
    x["t_pass"], x["t_rush"] = x.team.map(tv.pass_att), x.team.map(tv.rush_att)
    p, p2 = starts(fp).groupby("id"), starts(fp2).groupby("id").pts
    x["pr_ppg"], x["pr_g"], x["pr_snap"] = p.pts.mean(), p.size(), p.snap.mean()
    x["p2_ppg"], x["p2_g"] = p2.mean(), p2.size()
    x[["pr_g", "p2_g"]] = x[["pr_g", "p2_g"]].fillna(0)
    x["blend"] = np.where(x.pr_ppg.notna(), (x.hsum + 4 * x.pr_ppg.fillna(0)) / (x.hn + 4), x.hppg)
    x["week"], x["last_week"] = c, g.week.max()
    x["team_games"], x["had_game"] = x.team.map(team_games(stats, 1, c)).fillna(0), x.team.map(team_games(stats, c, c)).fillna(0) > 0
    by = pd.concat([x.hppg, fp.groupby("id").pts.mean().reindex(x.index)], axis=1).max(axis=1) if c <= 3 else x.hppg
    return x[by.groupby(x.pos).rank(ascending=False) <= x.pos.map(POOL)].copy()

def play_share(x, mdl):
    """Share of his team's remaining games he is expected to play, from his position and the games he has just missed."""
    miss = (x.last_week < x.week) & x.had_game
    how = np.select([miss & (x.week - x.last_week >= 2), miss], ["missed2", "missed1"], "playing")
    return pd.Series([mdl["play_share"][p][k] for p, k in zip(x.pos, how)], index=x.index)

def features(x, task, live, blend, tuned):
    """The candidate's inputs, by name (shadow_model.json lists them in order)."""
    col = FORECAST[task]; r = x.hn / (x.hn + 4); mu = live.groupby(x.pos).transform("mean")
    f = dict(cur=live, blend=blend - live, eff0=x["eff0_" + col] - live, now=x["now_" + col] - live, hl4=x["hl4_" + col] - live,
             snap=x.m_snap, dsnap=(x.r2_snap - x.m_snap) * r, dopp=(x.r2_opp_n - x.m_opp_n) * r / (x.m_opp_n + 3),
             psnap=(x.m_snap - x.pr_snap).where(x.pr_g >= 4, 0), noprior=(x.pr_g < 4) * 1., r=r, wk=x.week / 10,
             lvl=mu, sq=(live - mu) ** 2 / 20, p2=(x.p2_ppg - live).where(x.p2_g >= 4, 0), miss=1 - x.games / x.team_games.clip(lower=1),
             tgt=x.m_rec_tgt, car=x.m_rush_att, rz=x.m_rz_tgt + x.m_rz_rush, att=x.m_pass_att,
             tpass=x.t_pass.fillna(34), trush=x.t_rush.fillna(26), moved=x.moved * 1., tb=tuned - live)
    if task == "weekly": f.update(env1=x.env1 - 1, sched1=x.sched1 - 1, e1=(x.env1 - 1) * live, s1=(x.sched1 - 1) * live)
    else: f["sc"] = x.sched - 1
    return pd.DataFrame(f).astype(float)

def forecast(x, task, mdl):
    """(live, blend, shared) for one task; avail multiplies live and blend by the expected play share first."""
    t = mdl["tasks"][task]; share = play_share(x, mdl) if task == "avail" else 1.
    k1, k2, a = (x.pos.map({p: v[i] for p, v in t["blend"].items()}) for i in range(3))
    k = k1 * (x.pr_g / 8).clip(upper=1); mu = x.blend.groupby(x.pos).transform("mean")
    tuned = (x.hsum + k * x.pr_ppg.fillna(0) + k2 * mu * a) / (x.hn + k + k2)
    live, blend = x["live_" + FORECAST[task]] * share, x.blend * share
    f = features(x, task, live, blend, tuned * share)[t["features"]]
    z = (f - np.array([t["mean"][p] for p in x.pos])) / np.array([t["sd"][p] for p in x.pos])
    return live, blend, live + z.clip(-4, 4).to_numpy() @ np.array(t["coef"]) + x.pos.map(t["offset"])

def archive(path, why):
    """Copy a stored forecast, byte for byte, to archive/ before it is replaced; index.json says what it was."""
    raw = open(path, "rb").read(); d = json.loads(raw); folder = os.path.join(os.path.dirname(path), "archive"); os.makedirs(folder, exist_ok=True)
    name = f"wk{d['week']:02d}.{d['made'].replace(':', '')}.json"; dest = os.path.join(folder, name); ix = os.path.join(folder, "index.json")
    if os.path.exists(dest):
        if open(dest, "rb").read() == raw: return
        fail(f"{name} is already archived with different content")
    shutil.copyfile(path, dest)
    rows = json.load(open(ix)) if os.path.exists(ix) else []
    rows.append(dict(file=name, sha256=hashlib.sha256(raw).hexdigest(), week=d["week"], made=d["made"], kickoff=d["kickoff"], model=d["model"], baseline=d["baseline"], scored=False, why=why))
    write(ix, rows, indent=1)

def write(path, data, **kw):
    """All or nothing: a run that dies half way leaves the old file."""
    with open(path + ".tmp", "w") as f: json.dump(data, f, **(kw or dict(separators=(",", ":")))); f.write("\n")
    os.replace(path + ".tmp", path)

def store(games_path=tr.GAMES_URL, out_dir=OUT, stats_dir=None, clock=lambda: datetime.datetime.now(datetime.timezone.utc)):
    stats, prior, prior2 = load_season(clock(), stats_dir); season, week = stats["season"], stats["through_week"] + 1
    if week < 2: print("no game has been played yet; the first shadow forecast is for Week 2"); return
    if week > m.LAST_WEEK: print("the fantasy season is over; no shadow forecast"); return
    if not week_state(stats, week - 1)[0]: print(f"Week {week - 1} still has games to play; no shadow forecast stored"); return
    kick = week_state(stats, week)[1]
    if kick is None: fail(f"the {season} schedule has no kickoff times for Week {week}")
    late = f"Week {week} has started; its shadow forecast is left as it was"
    if clock() >= kick: print(late); return
    mdl, base = model(), baseline()
    x = inputs(stats, prior, prior2, pd.read_csv(games_path))
    recs = {s: dict(pos=r.pos, team=r.team) for s, r in x.iterrows()}
    for task in FORECAST:
        live, blend, shared = forecast(x, task, mdl)
        for s in x.index:
            v = dict(live=live[s], blend=blend[s], shared=shared[s])
            if task != "avail": v["half"] = (live[s] + shared[s]) / 2
            recs[s][task] = {k: round(float(n), 2) for k, n in v.items()}
    fmt = "%Y-%m-%dT%H:%MZ"; folder = os.path.join(out_dir, str(season), "shadow"); os.makedirs(folder, exist_ok=True)
    out = os.path.join(folder, f"wk{week:02d}.json"); now = clock()
    if now >= kick: print(late); return   # the download and the fit took it past kickoff
    if os.path.exists(out): archive(out, "replaced by a later run before kickoff")
    write(out, dict(season=season, week=week, made=now.strftime(fmt), kickoff=kick.strftime(fmt), model=mdl["name"], trained=mdl["trained"], baseline=base, scoring="base", players=recs))
    print(f"stored {len(recs)} shadow forecasts for {season} week {week} in {out} (first kickoff {kick})"); return out

def outcomes(stats, fr, week):
    """task -> {sleeper_id: (points, games)} for a forecast made before `week`; only tasks whose window is over."""
    thru, last = stats["through_week"], m.LAST_WEEK
    if thru and not week_state(stats, thru)[0]: thru -= 1   # a week still being played is not a result yet
    h, out = starts(fr), {}
    for task, end in (("weekly", week), ("next4", week + m.NEXT_N - 1), ("ros", last)):
        if end <= min(thru, last):
            g = h[(h.week >= week) & (h.week <= end)].groupby("id").pts.agg(["mean", "size"])
            out[task] = {s: (r["mean"], int(r["size"])) for s, r in g.iterrows()}
    if thru >= last:
        out["avail"] = {s: (v, None) for s, v in fr[(fr.week >= week) & (fr.week <= last)].groupby("id").pts.sum().items()}
    return out

def score(out_dir=OUT, stats_dir=None, clock=lambda: datetime.datetime.now(datetime.timezone.utc)):
    stats = load_season(clock(), stats_dir)[0]; fr = m.frame(stats, m.scoring()); folder = os.path.join(out_dir, str(stats["season"]), "shadow")
    rows, kept = [], {}
    for fn in sorted(glob.glob(os.path.join(folder, "wk*.json"))):
        snap = json.load(open(fn)); wk = snap["week"]
        if not snap["made"] < snap["kickoff"]: print(f"{fn}: not made before kickoff; left out"); continue
        left = team_games(stats, wk, m.LAST_WEEK)
        for task, res in outcomes(stats, fr, wk).items():
            for s, p in snap["players"].items():
                if task == "avail":   # nobody is dropped: a player who never played again scored 0
                    if not left.get(p["team"]): continue
                    y, n = res.get(s, (0., None))[0] / left[p["team"]], left[p["team"]]
                else:
                    y, n = res.get(s, (None, 0))
                    if n < MIN_GAMES[task]: continue
                kept.setdefault(str(wk), {}).setdefault(task, {})[s] = [round(float(y), 2), n]
                rows.append(dict(model=snap["model"], baseline="{name}@{code}".format(**snap["baseline"]), task=task, week=wk, pos=p["pos"], y=float(y), **p[task]))
    if not rows: print("no shadow forecast has a final result yet"); return
    d = pd.DataFrame(rows); summary = []
    print("Shadow forecasts vs results (RMSE primary; MAE, bias and rank correlation are guardrails). Report only.")
    for (name, base, task), s in d.groupby(["model", "baseline", "task"], sort=False):   # never pooled across live-model versions
        for pos, q in [("all", s)] + list(s.groupby("pos")):
            for k in ("live", "blend", "shared", "half"):
                if k not in q or q[k].isna().all(): continue
                e = q[k] - q.y
                rho = [w[k].rank().corr(w.y.rank()) for _, w in q.groupby(["week", "pos"]) if len(w) > 5]
                r = dict(model=name, baseline=base, task=task, pos=pos, forecast=k, n=len(q), rmse=round(float((e ** 2).mean() ** .5), 3), mae=round(float(e.abs().mean()), 3),
                         bias=round(float(e.mean()), 3), rho=round(float(np.mean(rho)), 3) if rho else None)
                summary.append(r)
                if pos == "all": print(f"  {base} {task:7s} {k:7s} RMSE {r['rmse']:.3f}  MAE {r['mae']:.3f}  bias {r['bias']:+.2f}  rho {r['rho']}  n {r['n']}  weeks {sorted(int(w) for w in q.week.unique())}")
    out = os.path.join(folder, "results.json")
    old = json.load(open(out))["outcomes"] if os.path.exists(out) else {}
    gone = [f"week {w} {t}" for w, v in old.items() for t in v if t not in kept.get(w, {})]
    if gone: fail(f"results already archived would be lost ({', '.join(gone)}); results.json left as it was")
    write(out, dict(season=stats["season"], through_week=stats["through_week"], stats_updated=stats.get("updated"), summary=summary, outcomes=kept))
    return d

if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["--score"]: score()
    else: store(*a)
