"""Consistency between the two AM boards (Alan, Dec 2, 2026; CLAUDE.md §2.16d).

Rule: positional order is the same on AM PPR and AM SF PPR TE+, and tier membership at QB / RB / WR / TE is the same
(QB / TE since Dec 11), unless Alan recorded the difference as an intentional override (data/board_overrides.json,
written only by the editor's "<board> only" answer). Values, overall ranks and tier numbers / names are each board's own.

Runs the real editor and publishing code against an in-memory GitHub repository (tests/gh_mock.py) holding this
checkout's page with both rankings blocks replaced by a consistent pair (tests/fixtures/board-consistent/sf.csv: SF after
the Week 12 RB / WR alignment with its QB / TE groupings following AM PPR, and tests/fixtures/sf-tier-follow-w12/ppr.csv,
AM PPR as it was then). Nothing touches GitHub or the files on disk.

Run from the repo root:  CHROMIUM=/path/to/chromium python3 tests/board_consistency_check.py     (SHOTS=dir saves screenshots)

Checks:
A. pipeline/board_consistency.py and the page's boardDiffs() agree on every variant (the consistent pair, a swapped
   order, an RB / WR / QB / TE tier change on either board, today's live boards); QB / TE tier groupings count (Dec 11),
   tier numbers and names, values, Out for season and value 0 never count; align_tiers makes a QB / TE grouping
   difference agree without touching a rank or value; an override covers exactly the difference it records (Dec 3: RB4 / RB5 recorded doesn't cover RB4 /
   RB15), an override whose difference is gone is stale, in both; the module exits 1 / 0 and 1 on a stale override.
B. An AM PPR RB tier change (same rank, no order change) asks at publish. Both formats moves SF's RB tier boundary with
   SF's own editor code: only that RB's tier and value change on SF, every QB and TE row and every other value stays;
   ONE commit; the two published boards have no difference; no override is written.
C. AM PPR only: the publish records the intentional difference in data/board_overrides.json in the same single commit
   (name, kind, board, reason, by, time), the other board's block is untouched, and the published pair passes the CI
   check with that file.
D. An AM PPR order change with AM PPR only records an order override the same way, naming the players he now stands
   differently against.
G. A further move of the same player is a new difference: the prompt asks again. Moving him back ends the record: the
   publish removes it in the same commit and says so. The Review panel lists every override with its status; Remove
   works only for one that is no longer needed.
E. An SF-side RB tier change can't be carried onto AM PPR's overall tiers: Both formats is off with the reason, and
   AM SF PPR TE+ only records the override.
F. Phone and dark theme: the prompt fits the screen. No page errors.
"""
import csv, functools, http.server, io, json, os, re, socketserver, subprocess, sys, tempfile, threading
from playwright.sync_api import sync_playwright
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gh_mock import Repo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "pipeline"))
import board_consistency as BC

SHOTS = os.environ.get("SHOTS")
FIX = os.path.join(ROOT, "tests/fixtures/sf-tier-follow-w12")
SF0, PPR0 = open(os.path.join(ROOT, "tests/fixtures/board-consistent/sf.csv")).read().strip(), open(os.path.join(FIX, "ppr.csv")).read().strip()
OVF = "data/board_overrides.json"

def rd(p): return open(os.path.join(ROOT, p), "rb").read()
def block_re(name): return re.compile(r"(const " + name + r" = `\n)([\s\S]*?)(\n`;)")
RX = {"sf-tep": block_re("RANKINGS_CSV"), "ppr": block_re("RANKINGS_CSV_PPR")}
def put(html, b, text): m = RX[b].search(html); return html[:m.start(2)] + text + html[m.end(2):]
def block(html, b): return RX[b].search(html)[2]
LIVE = rd("index.html").decode()
PAGE = put(put(LIVE, "sf-tep", SF0), "ppr", PPR0)
FILES = {"index.html": PAGE.encode(), "data/rank_history.json": rd("data/rank_history.json"), "data/injury_overrides.json": rd("data/injury_overrides.json"),
         "data/boards/ppr/rank_history.json": rd("data/boards/ppr/rank_history.json"),
         OVF: json.dumps({"version": 1, "note": "test", "overrides": []}).encode()}
for d in ("data/rank_snapshots", "data/boards/ppr/rank_snapshots"):
    for f in os.listdir(os.path.join(ROOT, d)): FILES[f"{d}/{f}"] = rd(f"{d}/{f}")

def table(text):
    rows = list(csv.reader(io.StringIO(text.strip()))); h = rows[0]
    return h, [dict(zip(h, r)) for r in rows[1:]]
def to_csv(h, rows):
    out = io.StringIO(); w = csv.writer(out, lineterminator="\n"); w.writerow(h)
    for r in rows: w.writerow([r.get(c, "") for c in h])
    return out.getvalue().strip()
def by_sid(text): return {r["sleeper_id"]: r for r in table(text)[1]}
def pos_rows(text, pos): return sorted([r for r in table(text)[1] if r["pos"] == pos and int(float(r["tier"])) < 90 and int(float(r["value"] or 0)) > 0], key=lambda r: int(r["rank"]))

failures = []
def ok(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond: failures.append(msg)
def sig(ds): return sorted((d["kind"], d["pos"], str(d["sid"]), str(d.get("other_sid", ""))) for d in ds)

# ---------- variants for A (built in Python, checked in Python and in the page)
def variant_tier_ppr():   # an AM PPR RB joins the overall tier of the RB ahead of him (SF keeps its break)
    h, rows = table(PPR0); rb = [r for r in pos_rows(PPR0, "RB") if r["source"] == "manual"]
    prev = {int(r["rank"]): r for r in rows}   # b must lead his overall tier, so joining the tier above splits nothing
    a, b = next((x, y) for x, y in zip(rb, rb[1:]) if x["tier"] != y["tier"] and prev[int(y["rank"]) - 1]["tier"] == x["tier"])
    for r in rows:
        if r["sleeper_id"] == b["sleeper_id"]: r["tier"] = a["tier"]
    return SF0, to_csv(h, rows), b["sleeper_id"]
def variant_tier_sf():    # an SF WR starts a new tier inside an AM PPR tier
    h, rows = table(SF0); wr = pos_rows(SF0, "WR"); ppr = by_sid(PPR0)
    a, b = next((x, y) for x, y in zip(wr, wr[1:]) if x["tier"] == y["tier"] and ppr[x["sleeper_id"]]["source"] == "manual")
    for r in rows:
        if r["pos"] == "WR" and int(float(r["tier"])) < 90 and int(r["rank"]) >= int(b["rank"]): r["tier"] = str(int(float(r["tier"])) + 1)
    return to_csv(h, rows), PPR0, b["sleeper_id"]
def variant_order():      # two SF WRs swap ranks (values swapped too, so the block stays valid)
    h, rows = table(SF0); wr = pos_rows(SF0, "WR"); a, b = wr[9], wr[10]
    for r in rows:
        if r["sleeper_id"] == a["sleeper_id"]: r["rank"], r["value"] = b["rank"], b["value"]
        elif r["sleeper_id"] == b["sleeper_id"]: r["rank"], r["value"] = a["rank"], a["value"]
    return to_csv(h, rows), PPR0, b["sleeper_id"]
def variant_qbte():       # QB / TE tier numbers and names shifted, groupings kept: no difference counts
    h, rows = table(SF0)
    for r in rows:
        if r["pos"] in ("QB", "TE") and int(float(r["tier"])) < 90: r["tier"] = str(int(float(r["tier"])) + 1); r["tier_name"] = (r["tier_name"] + " renamed") if r["tier_name"] else ""
    return to_csv(h, rows), PPR0, None
def variant_qb_split():   # an SF QB starts a new tier inside an AM PPR tier (Allen / Burrow, Dec 11): a tier difference
    h, rows = table(SF0); qb = pos_rows(SF0, "QB"); ppr = by_sid(PPR0)
    a, b = next((x, y) for x, y in zip(qb, qb[1:]) if x["tier"] == y["tier"] and ppr[x["sleeper_id"]]["source"] == "manual")
    for r in rows:
        if r["pos"] == "QB" and int(float(r["tier"])) < 90 and int(r["rank"]) >= int(b["rank"]): r["tier"] = str(int(float(r["tier"])) + 1)
    return to_csv(h, rows), PPR0, b["sleeper_id"]
def variant_te_merge():   # two SF TEs AM PPR keeps in separate tiers share one on SF: a tier difference
    h, rows = table(SF0); te = pos_rows(SF0, "TE"); ppr = by_sid(PPR0)
    a, b = next((x, y) for x, y in zip(te, te[1:]) if x["tier"] != y["tier"] and ppr[x["sleeper_id"]]["source"] == "manual" and ppr[y["sleeper_id"]]["source"] == "manual")
    for r in rows:
        if r["pos"] == "TE" and int(float(r["tier"])) < 90 and int(r["rank"]) >= int(b["rank"]): r["tier"] = str(int(float(r["tier"])) - 1)
    return to_csv(h, rows), PPR0, b["sleeper_id"]

class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
srv = socketserver.TCPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=ROOT))
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = f"http://127.0.0.1:{srv.server_address[1]}"

# ---------- A (module only)
ok(BC.diffs(SF0, PPR0) == [], "A: the fixture pair (SF after the Week 12 alignment, AM PPR then) has no difference")
sfv, pprv, sid = variant_tier_ppr(); d = BC.diffs(sfv, pprv)
ok(d and all(x["kind"] == "tier" and sid in (x["sid"], x["other_sid"]) for x in d), f"A: an AM PPR RB tier change is a tier difference beside that RB ({len(d)}: the tier he joins and the one he leaves)")
def ov_from(ds):   # the overrides the editor's "<board> only" answer writes for these differences
    return [({"kind": "order", "sid": d["sid"], "pairs": d["pairs"]} if d["kind"] == "order" else
             {"kind": "tier", "sid": d["sid"], "other": d["other_sid"], "ppr": d["ppr"], "sf": d["sf"]}) for d in ds]
ok(BC.diffs(sfv, pprv, ov_from(d)) == [], "A: overrides of exactly those pairs cover them")
flip = [dict(o, ppr="new tier" if o["ppr"] == "same tier" else "same tier", sf="new tier" if o["sf"] == "same tier" else "same tier") for o in ov_from(d)]
ok(BC.diffs(sfv, pprv, flip) != [], "A: a tier override with another reading of the same pair doesn't cover it")
ok(BC.diffs(sfv, pprv, [{"kind": "tier", "sid": sid}]) != [], "A: a tier override naming only the player (no pair) covers nothing (Dec 3)")
other = next(r["sleeper_id"] for r in pos_rows(PPR0, "RB")[-5:])
ok(BC.diffs(sfv, pprv, [{"kind": "tier", "sid": other, "other": sid, "ppr": "same tier", "sf": "new tier"}]) != [], "A: a tier override for another RB doesn't cover it")
st = BC.analyse(SF0, PPR0, ov_from(d))["stale"]
ok(len(st) == len(d), "A: the same overrides on the consistent pair are stale (the difference they record is gone)")
sfv, pprv, sid = variant_tier_sf(); d = BC.diffs(sfv, pprv)
ok(len(d) == 1 and d[0]["kind"] == "tier" and d[0]["sid"] == sid, "A: an SF WR tier break inside an AM PPR tier is one tier difference")
sfv, pprv, sid = variant_order(); d = BC.diffs(sfv, pprv)
ok(len(d) == 1 and d[0]["kind"] == "order" and len(d[0]["vs"]) == 1 and BC.diffs(sfv, pprv, ov_from(d)) == [], "A: two WRs swapped on SF is one order difference against one player, covered by an override of that pair")
ok(BC.diffs(sfv, pprv, [{"kind": "order", "sid": d[0]["sid"], "pairs": []}]) != [], "A: an order override without a pair covers nothing")
ok(BC.diffs(sfv, pprv, [{"kind": "order", "sid": d[0]["sid"], "vs": d[0]["vs"]}]) != [], "A: an old-style override naming only the players (vs, no direction) covers nothing")
# Alan's example (Dec 3): RB4 on AM PPR / RB5 on SF is recorded; RB4 / RB15 later is a new difference needing fresh approval
def sf_rb_move(text, frm, to):   # move SF's RB at position frm (0-based) to position to, ranks and values follow the spots
    h, rows = table(text); rb = pos_rows(text, "RB"); spots = [(r["rank"], r["value"]) for r in rb]
    order = [r["sleeper_id"] for r in rb]; order.insert(to, order.pop(frm))
    nb = {s: spots[i] for i, s in enumerate(order)}
    for r in rows:
        if r["sleeper_id"] in nb: r["rank"], r["value"] = nb[r["sleeper_id"]]
    return to_csv(h, rows), rb[frm]
s5, walker = sf_rb_move(SF0, 3, 4); d5 = BC.diffs(s5, PPR0); rec = ov_from(d5)
ok(len(d5) == 1 and BC.diffs(s5, PPR0, rec) == [], f"A: {walker['player']} RB4 on AM PPR / RB5 on SF is one difference, covered once recorded")
s15, _ = sf_rb_move(SF0, 3, 14); d15 = BC.diffs(s15, PPR0, rec)
ok(d15 and d15[0]["sid"] == walker["sleeper_id"] and d15[0]["sf"] == "RB15" and len(d15[0]["vs"]) == 10,
   f"A: the same player at RB15 on SF is a new difference the RB5 record doesn't cover ({[BC.describe(x) for x in d15][:1]})")
ok(BC.analyse(s15, PPR0, rec)["stale"] == [], "A: …and the RB5 record still counts as in use (its pair is still inverted)")
st = BC.analyse(SF0, PPR0, rec)["stale"]
ok(len(st) == 1 and st[0]["ov"] is rec[0] and st[0]["all"] and BC.retire(rec, st) == [], "A: with him back at RB4 the record is stale, and retiring it leaves nothing")
# Alan's Dec 3 correction: each approved pair is tracked on its own, with its direction
s6, _ = sf_rb_move(SF0, 3, 5); d6 = BC.diffs(s6, PPR0); rec6 = ov_from(d6)
ok(len(d6) == 1 and len(rec6[0]["pairs"]) == 2 and all(p["ppr"] == "above" for p in rec6[0]["pairs"]) and BC.diffs(s6, PPR0, rec6) == [],
   f"P: {walker['player']} RB4 on AM PPR / RB6 on SF records two pairs, each with its direction (above on AM PPR), covered once recorded")
a5 = BC.analyse(s5, PPR0, rec6); gone = a5["stale"]
ok(a5["diffs"] == [] and len(gone) == 1 and not gone[0]["all"] and len(gone[0]["pairs"]) == 1, "P: at RB5 on SF exactly one of the two pairs is resolved (the record is partly stale)")
kept = BC.retire(rec6, gone)
ok(len(kept) == 1 and len(kept[0]["pairs"]) == 1 and kept[0]["pairs"][0] not in gone[0]["pairs"] and kept[0]["pairs"][0] in rec6[0]["pairs"],
   "P: retiring removes only the resolved pair and keeps the other approved pair")
ok(BC.analyse(s5, PPR0, kept) == {"diffs": [], "stale": [], "covered": kept}, "P: after retiring, the RB5 board passes the CI check with nothing stale")
ok(BC.analyse(s5, PPR0, rec6)["covered"] == [] and BC.analyse(s6, PPR0, rec6)["covered"] == rec6, "P: a partly resolved record isn't counted as fully in use")
back = BC.diffs(s6, PPR0, kept)
ok(len(back) == 1 and back[0]["sid"] == walker["sleeper_id"] and [p["vs"] for p in back[0]["pairs"]] == [p["vs"] for p in gone[0]["pairs"]],
   "P: the resolved pair returning (him back at RB6 on SF) is a new difference needing fresh approval")
ppr5, _ = sf_rb_move(PPR0, 3, 4); rv = BC.analyse(SF0, ppr5, rec)
ok(len(rv["diffs"]) == 1 and rv["diffs"][0]["pairs"] and len(rv["stale"]) == 1 and rv["stale"][0]["all"],
   "P: the same two players reversed (above on SF, below on AM PPR) is an uncovered difference, and the old record is stale")
rv2 = BC.analyse(SF0, ppr5, rec + ov_from(rv["diffs"]))
ok(rv2["diffs"] == [] and len(rv2["stale"]) == 1 and rv2["stale"][0]["ov"] is rec[0], "P: once the reversal is approved it is covered, and the record of the old direction still has to be retired")
ok(BC.diffs(*variant_qbte()[:2]) == [], "A: QB / TE tier numbers and names never count, only the groupings")
for nm, fn in (("an SF QB tier split inside an AM PPR tier", variant_qb_split), ("two SF TEs merged across an AM PPR tier break", variant_te_merge)):
    sfv, pprv, sid = fn(); d = BC.diffs(sfv, pprv)
    ok(len(d) == 1 and d[0]["kind"] == "tier" and d[0]["sid"] == sid and BC.diffs(sfv, pprv, ov_from(d)) == [], f"A: {nm} is one tier difference, covered by an override of that pair")
    al, chg = BC.align_tiers(sfv, pprv, (d[0]["pos"],))
    keep = lambda t: {r["sleeper_id"]: {k: v for k, v in r.items() if k not in ("tier", "tier_name", "price_tier")} for r in table(t)[1]}
    ok(BC.diffs(al, pprv) == [] and keep(al) == keep(sfv) and chg, f"A: align_tiers makes {nm} agree, changing tier numbers and names only ({len(chg)} rows)")
    ok(BC.align_tiers(sfv, pprv, (d[0]["pos"],), ov_from(d))[1] == [], f"A: align_tiers keeps a recorded tier override's reading ({nm})")
ok(BC.align_tiers(SF0, PPR0, ("QB", "RB", "WR", "TE"))[1] == [], "A: align_tiers changes nothing on boards that already agree")
with tempfile.TemporaryDirectory() as t:
    for name, html, want, ovs in (("ok", PAGE, 0, []), ("bad", put(PAGE, "ppr", variant_tier_ppr()[1]), 1, []), ("stale-override", PAGE, 1, rec)):
        p = os.path.join(t, name + ".html"); open(p, "w").write(html); ov = os.path.join(t, "ov.json"); open(ov, "w").write(json.dumps({"version": 1, "overrides": ovs}))
        rc = subprocess.run([sys.executable, os.path.join(ROOT, "pipeline/board_consistency.py"), p, "--overrides", ov], capture_output=True).returncode
        ok(rc == want, f"A: the command line exits {want} on the {name} pair")

with sync_playwright() as p:
    br = p.chromium.launch(**({"executable_path": os.environ["CHROMIUM"]} if os.environ.get("CHROMIUM") else {}))
    errs = []
    def page(board, repo, viewport=None, theme=None):
        ctx = br.new_context(viewport=viewport or {"width": 1440, "height": 1000})
        pg = ctx.new_page(); pg.on("pageerror", lambda e: errs.append(str(e))); pg.add_init_script("window.__SPM_EDITOR_WIDE = true")  # H1: keep the editor open like a signed-in desktop session
        pg.route("https://api.github.com/**", repo.handle)
        pg.route(re.compile(r"https://(sleepercdn\.com|a\.espncdn\.com|api\.sleeper\.(app|com)|use\.typekit\.net|fonts\.(googleapis|gstatic)\.com)/.*"), lambda r: r.abort())
        pg.route(re.compile(re.escape(BASE) + r"/(index\.html)?([?#].*)?$"), lambda r: r.fulfill(status=200, content_type="text/html; charset=utf-8", body=repo.read("index.html")))
        pg.route(re.compile(re.escape(BASE) + r"/data/(rank_history\.json|rank_snapshots/|boards/ppr/|board_overrides\.json).*"), lambda r: (lambda b: r.fulfill(status=200, content_type="application/json", body=b) if b is not None else r.fulfill(status=404, body=""))(
            repo.read(r.request.url.split(BASE + "/")[1].split("?")[0])))
        first = f" localStorage.setItem('spm_edit_board', '{board}'); localStorage.setItem('spm_rk_board', '{board}'); localStorage.setItem('spm_editor_token', 'test-token');"
        if theme: first += f" localStorage.setItem('spm_theme', '{theme}');"
        pg.add_init_script("try { window.__SPM_TEST_HOOKS = true; if (!sessionStorage.getItem('i0')) { sessionStorage.setItem('i0', '1'); " + first + " } } catch (e) {}")
        pg.goto(BASE + "/#rankings"); pg.wait_for_selector("#rank-body tr.player"); pg.wait_for_timeout(1800)
        return pg
    DONE = "/Published|Publish failed|Publish stopped|Already live|Nothing to publish|Nothing was published|not confirmed|already had/"
    dlg = lambda pg: pg.evaluate("() => document.getElementById('apply-dialog').open")
    def press(pg):
        pg.evaluate("() => { const t = document.getElementById('toast'); t.textContent = ''; t.hidden = true; }")
        pg.click("#eb-publish" if pg.is_disabled("#eb-save") else "#eb-save")
        pg.wait_for_function("() => document.getElementById('apply-dialog').open || " + DONE + ".test(document.getElementById('toast').textContent)", timeout=30000)
        pg.wait_for_timeout(300)
        return "prompt" if dlg(pg) else pg.inner_text("#toast")
    def answer(pg, where=None):
        pg.evaluate("() => { const t = document.getElementById('toast'); t.textContent = ''; t.hidden = true; }")
        if where: pg.check(f"#apply-{where}")
        pg.click("#apply-confirm")
        pg.wait_for_function("() => " + DONE + ".test(document.getElementById('toast').textContent)", timeout=30000)
        pg.wait_for_timeout(400); return pg.inner_text("#toast")
    plan = lambda pg: pg.evaluate("() => SPM.applyPlan()")
    pid = lambda pg, sid: pg.evaluate("sid => SPM.edit.board().find(p => String(p.sid) === sid).id", sid)
    def shot(pg, name):
        if SHOTS: os.makedirs(SHOTS, exist_ok=True); pg.screenshot(path=os.path.join(SHOTS, name + ".png"))
    def overrides(repo): return json.loads(repo.read(OVF))["overrides"]
    def live_diffs(repo):
        html = repo.read("index.html").decode(); return BC.diffs(block(html, "sf-tep"), block(html, "ppr"), overrides(repo))

    # ---------- A (the page's twin)
    pg = page("ppr", Repo(dict(FILES)))
    for name, (sfv, pprv) in {"fixture pair": (SF0, PPR0), "AM PPR tier change": variant_tier_ppr()[:2], "SF tier break": variant_tier_sf()[:2],
                              "SF order swap": variant_order()[:2], "QB / TE tiers": variant_qbte()[:2], "today's live boards": (block(LIVE, "sf-tep"), block(LIVE, "ppr"))}.items():
        js = pg.evaluate("([s, p]) => SPM.boardDiffs(s, p, [])", [sfv, pprv])
        ok(sig(js) == sig(BC.diffs(sfv, pprv)) and [d.get("vs") for d in js] == [d.get("vs") for d in BC.diffs(sfv, pprv)], f"A: the page's boardDiffs equals the CI check on the {name} ({len(js)} difference(s))")
    for name, (sfv, pprv, ovs) in {"RB5 record vs RB15": (s15, PPR0, rec), "RB5 record vs RB5": (s5, PPR0, rec), "stale record": (SF0, PPR0, rec),
                                   "RB6 record vs RB6": (s6, PPR0, rec6), "RB6 record vs RB5 (one pair resolved)": (s5, PPR0, rec6), "RB6 record after retiring, back at RB6": (s6, PPR0, kept),
                                   "reversed pair": (SF0, ppr5, rec), "reversal approved, old direction stale": (SF0, ppr5, rec + ov_from(rv["diffs"]))}.items():
        js = pg.evaluate("([s, p, o]) => { const a = SPM.boardAnalyse(s, p, o); return [a.diffs, a.stale.map(x => [x.pairs, x.all]), SPM.retireOv(o, a.stale)]; }", [sfv, pprv, ovs]); py = BC.analyse(sfv, pprv, ovs)
        ok(sig(js[0]) == sig(py["diffs"]) and [d.get("pairs") for d in js[0]] == [d.get("pairs") for d in py["diffs"]] and js[1] == [[x["pairs"], x["all"]] for x in py["stale"]]
           and js[2] == BC.retire(ovs, py["stale"]), f"A: the page and the CI check agree with overrides, incl. which pairs are resolved and what retiring keeps ({name})")
    pg.context.close()

    # ---------- B. AM PPR RB tier change, Both formats
    repo = Repo(dict(FILES)); pg = page("ppr", repo)
    _, pprv, sid = variant_tier_ppr(); new_tier = by_sid(pprv)[sid]["tier"]; old = by_sid(PPR0)[sid]
    me = pid(pg, sid)
    pg.evaluate("([id, r, t]) => SPM.edit.moveOverall(id, r, undefined, t)", [me, int(old["rank"]), new_tier]); pg.wait_for_timeout(400)
    ok(pg.evaluate("id => SPM.edit.board().find(p => p.id === id).tier", me) == new_tier, f"B: {old['player']} moved into AM PPR Tier {new_tier} at the same rank")
    n0 = len(repo.log())
    r = press(pg); pl = plan(pg)
    ok(r == "prompt" and len(repo.log()) == n0, "B: a tier-only change asks at publish, and nothing is committed before the answer")
    ok(pl["onlyDiffs"] and all(x["kind"] == "tier" for x in pl["onlyDiffs"]) and not pl["bothDiffs"] and not pl["blocked"], "B: AM PPR only would leave one tier difference; Both formats leaves none and is offered")
    ok(pg.is_checked("#apply-both"), "B: Both formats is preselected")
    txt = pg.inner_text("#apply-dialog")
    pg.check("#apply-only"); pg.wait_for_timeout(200); txt2 = pg.inner_text("#apply-dialog"); pg.check("#apply-both"); pg.wait_for_timeout(200)
    ok("tier groupings" in txt and "board_overrides.json" not in txt and "board_overrides.json" in txt2 and "record" in txt, "B: the prompt names the tier grouping; picking AM PPR only shows which differences it records and where")
    shot(pg, "tier-prompt-desktop")
    sf_before = block(repo.read("index.html").decode(), "sf-tep")
    msg = answer(pg)
    html = repo.read("index.html").decode(); sf_after = block(html, "sf-tep"); new = repo.log()[n0:]
    ok("Published and confirmed" in msg and len(new) == 1, f"B: Both formats publishes in ONE commit ({msg[:90]!r})")
    ok(live_diffs(repo) == [] and overrides(repo) == [], "B: the published boards have no difference, and no override is recorded")
    s0, s1 = by_sid(sf_before), by_sid(sf_after)
    ok(s1[sid]["tier"] != s0[sid]["tier"], f"B: on SF {old['player']} changed tier (SF Tier {s0[sid]['tier']} → {s1[sid]['tier']})")
    ok(all(s0[x]["tier"] == s1[x]["tier"] for x in s0 if x != sid and s0[x]["pos"] == "RB"), "B: no other SF RB changed tier")
    vch = [x for x in s0 if s0[x]["value"] != s1[x]["value"] and x != sid]
    ok(all(abs(int(s0[x]["value"]) - int(s1[x]["value"])) <= 1 for x in vch), f"B: on SF only his value changes (others: {len(vch)} whole-point tail step(s))")
    ok(all((s0[x]["pos_rank"], s0[x]["tier"], s0[x]["value"]) == (s1[x]["pos_rank"], s1[x]["tier"], s1[x]["value"]) for x in s0 if s0[x]["pos"] in ("QB", "TE")), "B: every SF QB and TE row keeps its position rank, tier and value")
    pg.context.close()

    # ---------- C. AM PPR only records the override
    repo = Repo(dict(FILES)); pg = page("ppr", repo)
    me = pid(pg, sid)
    pg.evaluate("([id, r, t]) => SPM.edit.moveOverall(id, r, undefined, t)", [me, int(old["rank"]), new_tier]); pg.wait_for_timeout(400)
    n0 = len(repo.log()); sf_before = block(repo.read("index.html").decode(), "sf-tep")
    ok(press(pg) == "prompt", "C: the same change asks at publish"); pl_only = plan(pg)["onlyOv"]
    msg = answer(pg, "only")
    html = repo.read("index.html").decode(); new = repo.log()[n0:]; ov = overrides(repo)
    ok("Published and confirmed" in msg and len(new) == 1 and "intentional board difference" in new[0], f"C: AM PPR only publishes in ONE commit that says it records an intentional difference ({new[0].splitlines()[0] if new else ''!r})")
    ok(block(html, "sf-tep") == sf_before, "C: the SF block is untouched")
    ok(ov and len(ov) == len(pl_only) and all(o["kind"] == "tier" for o in ov) and any(str(o["sid"]) == sid for o in ov) and ov[0]["board"] == "ppr" and ov[0]["by"] == "tester" and ov[0]["reason"] and ov[0]["at"],
       f"C: data/board_overrides.json records it (kind tier, {old['player']}, board ppr, by @tester, reason and time)")
    ok(live_diffs(repo) == [], "C: the published pair passes the CI check with the recorded override")
    ok(by_sid(block(html, "ppr"))[sid]["tier"] == new_tier, "C: AM PPR carries the change")
    pg.context.close()

    # ---------- D. AM PPR order change, AM PPR only records an order override
    repo = Repo(dict(FILES)); pg = page("ppr", repo)
    wr = pg.evaluate("() => SPM.edit.board().filter(p => p.pos === 'WR' && p.posNum != null && Number(p.tier) < 90 && p.value > 0).sort((a, b) => a.posNum - b.posNum).map(p => [p.id, String(p.sid), p.name])")
    mv = wr[11]
    pg.evaluate("([id, n]) => SPM.edit.movePlayer(id, n)", [mv[0], 8]); pg.wait_for_timeout(400)
    ok(press(pg) == "prompt", "D: a WR order change asks at publish")
    ok(any(d["kind"] == "order" for d in plan(pg)["onlyDiffs"]), "D: AM PPR only would leave an order difference")
    n0 = len(repo.log()); msg = answer(pg, "only"); ov = overrides(repo)
    ok("Published and confirmed" in msg and len(repo.log()) == n0 + 1, "D: AM PPR only publishes in one commit")
    ok(any(o["kind"] == "order" and str(o["sid"]) == mv[1] and o.get("pairs") and all(q["ppr"] in ("above", "below") for q in o["pairs"]) for o in ov) and live_diffs(repo) == [], f"D: an order override for {mv[2]} is recorded, naming the players he now stands differently against, and the pair passes the CI check")
    pairs0 = next(o["pairs"] for o in ov if o["kind"] == "order")

    # ---------- G. a new discrepancy for the same player needs fresh approval; moving him back ends the record
    pg.evaluate("([id, n]) => SPM.edit.movePlayer(id, n)", [mv[0], 4]); pg.wait_for_timeout(400)
    r = press(pg)
    ok(r == "prompt" and plan(pg)["onlyDiffs"], f"G: moving {mv[2]} further (WR8 → WR4) is a new difference: the prompt asks again ({r[:80]!r})")
    ok(not pg.is_checked("#apply-only"), "G: and nothing is recorded without picking AM PPR only")
    n0 = len(repo.log()); msg = answer(pg, "only"); ov = overrides(repo)
    ok("Published and confirmed" in msg and len(repo.log()) == n0 + 1 and len(ov) >= 2 and live_diffs(repo) == [], f"G: AM PPR only records the new difference beside the first ({len(ov)} record(s))")
    pg.click("#eb-ovcheck"); pg.wait_for_selector("#rv-panel:not([hidden])"); pg.wait_for_timeout(200); panel = pg.inner_text("#rv-panel")
    ok("Board differences" in panel and panel.count("In use.") == len(ov) and pg.query_selector("[data-rv-ovrm]") is None,
       "G: the Review panel lists every recorded difference as in use, with no Remove while the boards still differ")
    shot(pg, "board-differences-panel")
    pg.click("[data-rv-close]")
    # P (editor): a move that resolves only some approved pairs retires those pairs alone, in the same single commit
    nord = lambda ov: len([o for o in ov if o["kind"] == "order"])
    npairs = lambda ov: sum(len(o.get("pairs") or []) for o in ov if o["kind"] == "order")
    ov_before = overrides(repo); pg.evaluate("([id, n]) => SPM.edit.movePlayer(id, n)", [mv[0], 6]); pg.wait_for_timeout(400)
    n0 = len(repo.log()); r = press(pg)
    if r == "prompt":
        ok(not [x for x in plan(pg)["onlyDiffs"] if x["kind"] == "order"] and any(x["ov"]["kind"] == "order" and not x["all"] and len(x["pairs"]) == 2 for x in plan(pg)["goneOnly"]), "P: WR4 → WR6 leaves no new order difference and resolves part of a record")
        r = answer(pg, "only")
    ov = overrides(repo)
    ok("Published and confirmed" in r and len(repo.log()) == n0 + 1 and "retired" in r and nord(ov) == nord(ov_before) and npairs(ov) == npairs(ov_before) - 2 and live_diffs(repo) == []
       and BC.analyse(block(repo.read('index.html').decode(), "sf-tep"), block(repo.read('index.html').decode(), "ppr"), ov)["stale"] == [],
       f"P: WR4 → WR6 retires the two resolved pairs alone in one commit; both order records and the other {npairs(ov)} pairs stay (a tier grouping the move changes is recorded as usual) ({r[-110:]!r})")
    old_pos = int(by_sid(PPR0)[mv[1]]["pos_rank"])
    pg.evaluate("([id, n]) => SPM.edit.movePlayer(id, n)", [mv[0], old_pos]); pg.wait_for_timeout(400)
    n0 = len(repo.log()); r = press(pg)
    if r == "prompt": r = answer(pg, "only")
    ov = overrides(repo); new = repo.log()[n0:]
    ok("Published and confirmed" in r and len(new) == 1 and ov == [] and "ended" in new[0] and "retired" in r,
       f"G: moving him back ends both records in the same single commit, and the toast says so ({r[-120:]!r})")
    ok(live_diffs(repo) == [] and BC.analyse(block(repo.read('index.html').decode(), "sf-tep"), block(repo.read('index.html').decode(), "ppr"), ov)["stale"] == [], "G: the published pair passes the CI check (no stale record left)")
    pg.context.close()
    # a stale record (the boards agree there) can be removed from the Review panel, in one commit of that file alone
    stale_ov = [{"kind": "order", "sid": mv[1], "name": mv[2], "pos": "WR", "pairs": pairs0, "board": "ppr", "reason": "test", "by": "tester", "at": "2026-12-03T00:00:00Z"}]
    repo.commit_file(OVF, json.dumps({"version": 1, "overrides": stale_ov}).encode())
    pg = page("ppr", repo); pg.wait_for_timeout(400)
    pg.click("#eb-ovcheck"); pg.wait_for_selector("[data-rv-ovrm]"); n0 = len(repo.log()); idx0 = repo.read("index.html")
    ok("No longer needed" in pg.inner_text("#rv-panel"), "G: a stale record reads 'No longer needed' with Remove")
    pg.click("[data-rv-ovrm]"); pg.wait_for_function("() => /Removed|Nothing was removed/.test(document.getElementById('toast').textContent)", timeout=30000)
    ok(overrides(repo) == [] and len(repo.log()) == n0 + 1 and repo.read("index.html") == idx0 and "removed by @tester" in repo.log()[-1], "G: Remove writes ONE commit of data/board_overrides.json alone")
    pg.context.close()

    # ---------- E. SF-side RB tier change: Both formats off, SF only records it
    repo = Repo(dict(FILES)); pg = page("sf-tep", repo)
    rb = pos_rows(SF0, "RB"); ppr = by_sid(PPR0)
    a, b = next((x, y) for x, y in zip(rb, rb[1:]) if x["tier"] != y["tier"] and ppr[x["sleeper_id"]]["source"] == "manual" and ppr.get(y["sleeper_id"], {}).get("source") == "manual")
    me = pid(pg, b["sleeper_id"])
    pg.evaluate("([id, n, t]) => SPM.edit.movePlayer(id, n, t)", [me, int(b["pos_rank"]), a["tier"]]); pg.wait_for_timeout(400)
    ok(pg.evaluate("id => SPM.edit.board().find(p => p.id === id).tier", me) == a["tier"], f"E: {b['player']} joined SF RB Tier {a['tier']} at the same position rank")
    ok(press(pg) == "prompt", "E: an SF RB tier change asks at publish")
    pl = plan(pg)
    ok(pl["blocked"] and pl["tierBlocked"] and pg.is_disabled("#apply-both"), f"E: Both formats is off with the reason ({(pl['blocked'] or '')[:90]!r})")
    ok(not pg.is_checked("#apply-only") and not pg.is_checked("#apply-both") and pg.is_disabled("#apply-confirm"),
       "E: nothing is preselected and Publish stays off until AM SF PPR TE+ only is picked (#154)")
    n0 = len(repo.log()); ppr_before = block(repo.read("index.html").decode(), "ppr")
    msg = answer(pg, "only"); ov = overrides(repo)
    ok("Published and confirmed" in msg and len(repo.log()) == n0 + 1 and block(repo.read("index.html").decode(), "ppr") == ppr_before, "E: SF only publishes one commit and leaves AM PPR untouched")
    ok(ov and all(o["kind"] == "tier" and o["board"] == "sf-tep" for o in ov) and live_diffs(repo) == [], "E: the override is recorded and the pair passes the CI check")
    pg.context.close()

    # ---------- F. phone, dark
    repo = Repo(dict(FILES)); pg = page("ppr", repo, viewport={"width": 390, "height": 844}, theme="dark")
    pg.evaluate("() => { const e = document.getElementById('ed-reveal'); if (e) e.click(); }")
    me = pid(pg, sid)
    pg.evaluate("([id, r, t]) => SPM.edit.moveOverall(id, r, undefined, t)", [me, int(old["rank"]), new_tier]); pg.wait_for_timeout(400)
    ok(press(pg) == "prompt", "F: the prompt opens on a phone")
    box = pg.evaluate("() => { const r = document.getElementById('apply-dialog').getBoundingClientRect(); return [r.left, r.right, document.documentElement.scrollWidth]; }")
    ok(box[0] >= 0 and box[1] <= 390 and box[2] <= 390, f"F: it fits a 390px screen with no sideways scroll ({box})")
    shot(pg, "tier-prompt-phone-dark")
    pg.context.close()

    ok(not errs, f"no page errors ({errs[:3]})")
    br.close()

srv.shutdown()
print(f"\n{'ALL PASS' if not failures else f'{len(failures)} FAILED'}")
sys.exit(1 if failures else 0)
