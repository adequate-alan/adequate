"""Fantasy Performance tab check (Alan, Dec 7): the player drawer's Fantasy Performance tab on a synthetic season.

What it pins (CLAUDE.md §10 player-modal / nfl-game-status, "Fantasy Performance"):
- the key figures are one strip (Average · Best game · Worst game · Starter finishes), not four cards;
- the season chart keeps every week: a bye reads BYE, a game his team played without him reads OUT (with "Did not
  play" in its tooltip), and neither counts in the average or the game count (availability is not performance);
- a 0.0 game he played is a visible stub with its value, never an empty slot;
- an elite weekly finish carries the Game Log's green on its value label;
- an injury-shortened game stays in the average, faded with its + marker;
- Last 5 shows the OUT weeks between and after his last games without counting them;
- a screen-reader table lists every week.

The board is the frozen fixture (tests/fixture_board.py); one player's 2026 game log and his team's 2026 schedule are
replaced with synthetic rows, so no assertion depends on live stats.

Run from the repo root:  python3 tests/perf_tab_check.py   (CHROMIUM=/path/to/chromium if needed)
"""
import functools, http.server, json, os, re, socketserver, sys, threading
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tests"))
import fixture_board as FB

class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
srv = socketserver.TCPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=ROOT))
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = f"http://127.0.0.1:{srv.server_address[1]}"
failures = []
def ok(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond: failures.append(msg)

# --- synthetic 2026 season for one fixture TE -------------------------------------------------------------------
stats = json.load(open(os.path.join(ROOT, "data", "stats", "2026.json")))
SID = next(r["sleeper_id"] for r in FB.rows() if r["pos"] == "TE" and r["sleeper_id"] in stats["players"])
NAME = next(r["player"] for r in FB.rows() if r["sleeper_id"] == SID)
cols = stats["cols"]; pl = stats["players"][SID]; TEAM = pl["g"][-1][cols.index("tm")]
def game(w, opp, **kv):
    row = [0] * len(cols); row[cols.index("w")] = w; row[cols.index("tm")] = TEAM; row[cols.index("opp")] = opp
    for k, v in kv.items(): row[cols.index(k)] = v
    return row
# Full PPR, TE premium +0.5 (the base format): 12.5 · 5.0 · bye · 56.0 · 0.0 · OUT · 21.0 (left early) · OUT
pl["g"] = [game(1, "AAA", rec_tgt=6, rec=5, rec_yd=50, snap=0.8),
           game(2, "BBB", rec_tgt=3, rec=2, rec_yd=20, snap=0.8),
           game(4, "CCC", rec_tgt=14, rec=12, rec_yd=200, rec_td=3, snap=0.9),
           game(5, "DDD", snap=0.5),
           game(7, "FFF", rec_tgt=7, rec=6, rec_yd=60, rec_td=1, snap=0.3)]
sched = stats["schedule"][TEAM]
row0 = sched[0]
def srow(w, opp, home, a, b): r = list(row0); r[0] = w; r[1] = opp; r[2] = home; r[4] = a; r[5] = b; return r
stats["schedule"][TEAM] = [srow(1, "AAA", 1, 24, 17), srow(2, "BBB", 0, 10, 20), srow(4, "CCC", 1, 31, 30), srow(5, "DDD", 0, 13, 13),
                           srow(6, "EEE", 1, 27, 3), srow(7, "FFF", 0, 17, 21), srow(8, "GGG", 1, 20, 23)]
stats.setdefault("short", {})[SID] = [[7, 0.3, 0.8, "Ankle", 2.5]]
BODY = json.dumps(stats, separators=(",", ":"))

READ = """() => {
  const b = document.querySelector('#player-body'), c = b.querySelector('.pf-chart');
  return {
    cards: b.querySelectorAll('.pp-grid.four').length,
    keys: [...b.querySelectorAll('.pf-key .pf-k')].map(k => ({ label: k.querySelector('.pf-label').textContent, val: k.querySelector('.pf-val').textContent,
      sub: (k.querySelector('.pf-sub') || {}).textContent || '' })),
    xs: c ? [...c.querySelectorAll('.pf-x')].map(t => t.textContent) : [],
    marks: c ? [...c.querySelectorAll('.pf-mark')].map(t => t.classList.contains('bye') ? 'BYE' : t.textContent) : [],
    tips: c ? [...c.querySelectorAll('.hit')].map(h => h.dataset.tip) : [],
    vals: c ? [...c.querySelectorAll('text.pf-val')].map(t => [t.textContent, t.classList.contains('elite')]) : [],
    bars: c ? [...c.querySelectorAll('path.bar')].map(p => ({ h: p.getBBox().height, short: p.classList.contains('short') })) : [],
    inj: c ? c.querySelectorAll('.wk-inj').length : 0,
    legend: (b.querySelector('.pf-legend') || {}).textContent || '',
    aria: c ? c.getAttribute('aria-label') : '',
    sr: b.querySelectorAll('table.sr-only tbody tr').length,
    overflow: b.scrollWidth - b.clientWidth,
  }; }"""

with sync_playwright() as p:
    kw = {"executable_path": os.environ["CHROMIUM"]} if os.environ.get("CHROMIUM") else {}
    br = p.chromium.launch(**kw); errs = []
    for theme in ("dark", "light"):
        for vw, vh in ((1440, 1000), (390, 844)):
            T = f"[{theme} {vw}px] "
            ctx = br.new_context(viewport={"width": vw, "height": vh})
            ctx.add_init_script(f"localStorage.setItem('spm_theme', '{theme}')")
            pg = ctx.new_page(); pg.on("pageerror", lambda e: errs.append(str(e)))
            pg.route(re.compile(r"https://(sleepercdn\.com|a\.espncdn\.com|api\.sleeper\.app|api\.sleeper\.com|api\.github\.com)/.*"), lambda r: r.abort())
            FB.route(pg, BASE)
            pg.route(re.compile(r".*/data/stats/2026\.json.*"), lambda r: r.fulfill(status=200, content_type="application/json", body=BODY))
            pg.goto(BASE + "/#rankings"); pg.wait_for_timeout(3000)
            pg.evaluate("sid => document.querySelector(`#rank-body [data-player='${sid}']`).click()", SID); pg.wait_for_timeout(1200)
            pg.evaluate("() => document.querySelector('#player-body [data-pp-tab=perf]').click()"); pg.wait_for_timeout(500)
            pg.evaluate("() => document.querySelector(\"#player-body [data-pp-perf='2026']\").click()"); pg.wait_for_timeout(600)
            r = pg.evaluate(READ)
            k = {x["label"]: x for x in r["keys"]}
            ok(r["cards"] == 0 and list(k) == ["Average", "Best game", "Worst game", "Starter finishes"], T + f"{NAME}: one key-figure strip, no cards ({list(k)})")
            ok(k["Average"]["val"] == "18.9" and "5 games" in k["Average"]["sub"] and "2 missed" in k["Average"]["sub"] and "median 12.5" in k["Average"]["sub"],
               T + f"Average 18.9 over the 5 games played; byes and OUT weeks not counted ({k['Average']['val']} · {k['Average']['sub']})")
            ok(k["Best game"]["val"] == "56.0" and "Wk 4" in k["Best game"]["sub"] and k["Worst game"]["val"] == "0.0" and "Wk 5" in k["Worst game"]["sub"],
               T + f"best and worst games ({k['Best game']['val']} {k['Best game']['sub']} / {k['Worst game']['val']} {k['Worst game']['sub']})")
            ok(re.search(r"\d of 5$", k["Starter finishes"]["val"]) and "elite" in k["Starter finishes"]["sub"], T + f"starter finishes out of games played ({k['Starter finishes']['val']} · {k['Starter finishes']['sub']})")
            ok(r["xs"] == [str(w) for w in range(1, 9)], T + f"every week 1–8 on the axis, the bye included ({r['xs']})")
            ok(r["marks"] == ["BYE", "OUT", "OUT"], T + f"week 3 reads BYE, weeks 6 and 8 OUT ({r['marks']})")
            ok(any(t.startswith("Week 6") and "Did not play" in t for t in r["tips"]) and any(t.startswith("Week 3") and "Bye week" in t for t in r["tips"]),
               T + "OUT and BYE tooltips say so, never 0.0")
            ok(len(r["bars"]) == 5 and min(b["h"] for b in r["bars"]) >= 1.9, T + f"5 bars; the 0.0 game is a visible stub ({[round(b['h'], 1) for b in r['bars']]})")
            ok(["56.0", True] in r["vals"] and ["0.0", False] in r["vals"], T + f"the elite week's value is green, the 0.0 game is labelled ({r['vals']})")
            ok(sum(b["short"] for b in r["bars"]) == 1 and r["inj"] == 1 and any("21.0*" == v[0] for v in r["vals"]) if vw == 1440 else sum(b["short"] for b in r["bars"]) == 1 and r["inj"] == 1,
               T + "the injury-shortened game is faded with its + marker (and starred)")
            ok("Avg 18.9" in r["legend"] and "starter line" in r["legend"], T + f"legend names both reference lines ({r['legend']})")
            ok("2 missed" in r["aria"] and r["sr"] == 8, T + f"chart summary for screen readers and an 8-week table ({r['aria']}; {r['sr']} rows)")
            ok(r["overflow"] <= 1, T + f"no horizontal overflow ({r['overflow']}px)")
            # Last 5: his last 5 games, the OUT weeks between and after them shown but not counted
            pg.evaluate("() => document.querySelector(\"#player-body [data-pp-perf='l5']\").click()"); pg.wait_for_timeout(500)
            r = pg.evaluate(READ); k = {x["label"]: x for x in r["keys"]}
            ok(k["Average"]["val"] == "18.9" and "5 games" in k["Average"]["sub"] and r["marks"] == ["BYE", "OUT", "OUT"] and r["xs"][-1] == "8",
               T + f"Last 5: same 5 games, OUT weeks shown and not counted ({k['Average']['sub']}; {r['marks']})")
            if vw == 1440 and theme == "dark":
                pg.evaluate("() => document.querySelector(\"#player-body [data-pp-perf='2026']\").click()"); pg.wait_for_timeout(400)
                if os.environ.get("SHOTS"): pg.locator("#player-modal").screenshot(path=os.path.join(os.environ["SHOTS"], "perf_tab_synthetic.png"))
            ctx.close()
    br.close()
    ok(not errs, f"no page errors ({errs[:3]})")

srv.shutdown()
print(f"\n{'FAILED: ' + str(len(failures)) if failures else 'All Fantasy Performance checks passed.'}")
sys.exit(1 if failures else 0)
