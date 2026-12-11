"""Moves into a one-point gap: the editor makes room by nudging the nearest values a point or two (Alan, Dec 7).

History: Week 13 (Dec 2) a drag between Shough 1,664 / Loveland 1,663 stepped unedited players down silently and the
publish check then refused the Save. #154 (Dec 2) refused such moves outright. Alan, Dec 7: "its locking me out of making
moves it should reallocate the values just slighty to make it fix". Now a move that needs a whole number where none is
left goes ahead, and the fewest neighbouring values move by the fewest points (order kept, value 0 stays 0, a typed value
is never the one nudged); a toast names every nudge and the rows carry a "Nudged" tag. The same covers the other board's
moves in Apply to both formats (Both formats stays available). Also Dec 7: a player in Out for season can be moved out
of it on either board; he loses the tag, takes his new neighbours' tier and a value fitted there.

This suite builds the one-point gaps itself on frozen boards: AM SF PPR TE+ = the frozen test board (tests/fixtures/board/),
AM PPR = the Nov 10 board (tests/fixtures/auto-step/ppr.csv); A, B, C are three overall neighbours set one point apart
(above 1,000 and around 796), and M from ten spots above is moved between them.

Run from the repo root:  CHROMIUM=/path/to/chromium python3 tests/one_point_gap_check.py
"""
import csv, functools, http.server, io, json, os, re, socketserver, sys, threading
from playwright.sync_api import sync_playwright
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gh_mock import Repo
import fixture_board as FB

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STRICT = os.environ.get("STRICT") == "1"
def rd(p): return open(os.path.join(ROOT, p), "rb").read()

def block_re(name): return re.compile(rb"(const " + name.encode() + rb" = `\n)([\s\S]*?)(\n`;)")
RX = {"sf-tep": block_re("RANKINGS_CSV"), "ppr": block_re("RANKINGS_CSV_PPR")}
LABEL = {"sf-tep": "AM SF PPR TE+", "ppr": "AM PPR"}

def parse(text):
    rows = list(csv.reader(io.StringIO(text))); return rows[0], rows[1:]
def unparse(h, rows):
    out = io.StringIO(); w = csv.writer(out, lineterminator="\n"); w.writerow(h); w.writerows(rows); return out.getvalue().rstrip("\n")

def make_gap(text, start=30):
    """A, B, C: three overall neighbours from `start` on, Manual, ladder tiers, the lowest worth 1,000+, with room to set
    them one point apart (B = A − 1, C = A − 2) above D. Returns the new block and the three Sleeper IDs."""
    h, rows = parse(text); c = {k: h.index(k) for k in ("rank", "value", "source", "tier", "sleeper_id", "pos")}
    rows.sort(key=lambda r: int(r[c["rank"]]))
    for i in range(start - 1, len(rows) - 3):
        a, b, cc, d = rows[i:i + 4]
        va, vd = int(a[c["value"]]), int(d[c["value"]])
        if all(r[c["source"]] == "manual" and int(r[c["tier"]]) < 90 for r in (a, b, cc)) and va - 2 >= 1000 and va - 2 > vd + 1:
            b[c["value"]] = str(va - 1); cc[c["value"]] = str(va - 2)
            return unparse(h, rows), [a[c["sleeper_id"]], b[c["sleeper_id"]], cc[c["sleeper_id"]]]
    raise RuntimeError("no room for a one-point gap")

def make_low_gap(text, top=796):
    """The same three neighbours under 1,000 (Alan, Dec 2: "an impossible insertion between 796 and 795 should be refused
    just like one between 1,664 and 1,663"): A = top, B = top − 1, C = top − 2, set where the players either side leave room."""
    h, rows = parse(text); c = {k: h.index(k) for k in ("rank", "value", "source", "tier", "sleeper_id", "pos")}
    rows.sort(key=lambda r: int(r[c["rank"]]))
    for i in range(30, len(rows) - 3):
        p, a, b, cc, d = rows[i - 1:i + 4]
        if all(r[c["source"]] == "manual" and int(r[c["tier"]]) < 90 for r in (a, b, cc)) and int(p[c["value"]]) > top + 1 and int(d[c["value"]]) < top - 3 \
           and abs(int(a[c["value"]]) - top) < 400:
            a[c["value"]], b[c["value"]], cc[c["value"]] = str(top), str(top - 1), str(top - 2)
            return unparse(h, rows), [a[c["sleeper_id"]], b[c["sleeper_id"]], cc[c["sleeper_id"]]]
    raise RuntimeError("no room for a one-point gap under 1,000")

def make_pos_gap(text, pos, floor=1000, below=None):
    """Y, Z: consecutive overall AND consecutive at `pos`, Manual, Z worth 1,000+; Z set to Y − 1. For the mirror check."""
    h, rows = parse(text); c = {k: h.index(k) for k in ("rank", "value", "source", "tier", "sleeper_id", "pos")}
    rows.sort(key=lambda r: int(r[c["rank"]]))
    for i in range(20, len(rows) - 2):
        y, z, n = rows[i:i + 3]
        vy, vn = int(y[c["value"]]), int(n[c["value"]])
        if y[c["pos"]] == z[c["pos"]] == pos and all(r[c["source"]] == "manual" and int(r[c["tier"]]) < 90 for r in (y, z)) \
           and vy - 1 >= floor and (below is None or vy < below) and vy - 1 > vn:
            z[c["value"]] = str(vy - 1)
            return unparse(h, rows), y[c["sleeper_id"]], z[c["sleeper_id"]]
    raise RuntimeError("no same-position pair for the mirror gap")

failures, pending = [], []
def ok(cond, msg, pend=False):
    if cond: print("PASS " + msg); return
    if pend and not STRICT: print("PENDING " + msg); pending.append(msg); return
    print("FAIL " + msg); failures.append(msg)

SF_TEXT = FB.CSV
PPR_TEXT = open(os.path.join(ROOT, "tests", "fixtures", "auto-step", "ppr.csv"), encoding="utf-8").read().rstrip("\n")
SF_GAP, SF_ABC = make_gap(SF_TEXT)
PPR_GAP, PPR_ABC = make_gap(PPR_TEXT)
SF_LOW, SF_LOWABC = make_low_gap(SF_TEXT)
PPR_LOW, PPR_LOWABC = make_low_gap(PPR_TEXT)

def page_html(sf, ppr):
    src = rd("index.html")
    for bid, text in (("sf-tep", sf), ("ppr", ppr)):
        m = RX[bid].search(src); src = src[:m.start(2)] + text.encode("utf-8") + src[m.end(2):]
    return src

def repo_files(sf, ppr):
    files = {"index.html": page_html(sf, ppr), "data/injury_overrides.json": rd("data/injury_overrides.json"),
             "data/boards/ppr/rank_history.json": rd("data/boards/ppr/rank_history.json")}
    files.update(FB.files())
    for f in os.listdir(os.path.join(ROOT, "data/boards/ppr/rank_snapshots")): files[f"data/boards/ppr/rank_snapshots/{f}"] = rd(f"data/boards/ppr/rank_snapshots/{f}")
    return files

class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
srv = socketserver.TCPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=ROOT))
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = f"http://127.0.0.1:{srv.server_address[1]}"

BOARD = "() => SPM.edit.board().map(p => ({ id: p.id, sid: String(p.sid), name: p.name, pos: p.pos, rank: p.rank, posNum: p.posNum, tier: String(p.tier), value: Math.round(p.value) }))"
SANE = """() => { const b = SPM.edit.board().sort((a, b) => a.rank - b.rank); let ranks = true, desc = true;
  b.forEach((p, i) => { if (p.rank !== i + 1) ranks = false; if (i && p.value > 0 && p.value >= b[i - 1].value) desc = false; });
  return ranks && desc; }"""

def block_rows(html, bid):
    h, rows = parse(RX[bid].search(html)[2].decode()); return {r[h.index("sleeper_id")]: r[h.index("value")] for r in rows}

errs = []
with sync_playwright() as p:
    br = p.chromium.launch(**({"executable_path": os.environ["CHROMIUM"]} if os.environ.get("CHROMIUM") else {}))

    def new_ctx(repo, board, token=False, apply_off=True, viewport=(1440, 1000), touch=False):
        ctx = br.new_context(viewport={"width": viewport[0], "height": viewport[1]}, has_touch=touch, is_mobile=touch)
        ctx.route("https://api.github.com/**", repo.handle)
        ctx.route(re.compile(r"https://(sleepercdn\.com|a\.espncdn\.com|api\.sleeper\.(app|com)|use\.typekit\.net|fonts\.(googleapis|gstatic)\.com)/.*"), lambda r: r.abort())
        ctx.route(re.compile(re.escape(BASE) + r"/(index\.html)?([?#].*)?$"), lambda r: r.fulfill(status=200, content_type="text/html; charset=utf-8", body=repo.read("index.html")))
        def data_file(r):
            body = repo.read("data/" + r.request.url.split("/data/")[1].split("?")[0])
            if body is None: r.fulfill(status=404, content_type="application/json", body=b"{}")
            else: r.fulfill(status=200, content_type="application/json", body=body)
        ctx.route(re.compile(re.escape(BASE) + r"/data/(rank_history\.json|injury_overrides\.json|rank_snapshots/|boards/ppr/).*"), data_file)
        init = "window.__SPM_TEST_HOOKS = true;" + ("window.__SPM_APPLY_OFF = true;" if apply_off else "")
        init += f"try {{ if (!sessionStorage.getItem('__gapInit')) {{ localStorage.setItem('spm_edit_board', '{board}'); localStorage.setItem('spm_rk_board', '{board}'); sessionStorage.setItem('__gapInit', '1'); }} }} catch (e) {{}}"
        if token: init += "try { localStorage.setItem('spm_editor_token', 'test-token'); } catch (e) {}"
        ctx.add_init_script(init)
        return ctx

    def open_page(ctx):
        pg = ctx.new_page(); pg.on("pageerror", lambda e: errs.append(str(e))); pg.add_init_script("window.__SPM_EDITOR_WIDE = true")  # H1: keep the editor open like a signed-in desktop session
        pg.goto(BASE + "/#rankings"); pg.wait_for_selector("#rank-body tr.player"); pg.wait_for_timeout(1800)
        return pg

    def board(pg): return {x["sid"]: x for x in pg.evaluate(BOARD)}
    def toast(pg): return pg.evaluate("() => ((document.getElementById('toast') || {}).textContent || '') + ' ' + (document.getElementById('ed-warn').hidden ? '' : document.getElementById('ed-warn').innerText)")
    def clear_toast(pg): pg.evaluate("() => { const t = document.getElementById('toast'); if (t) { t.textContent = ''; t.hidden = true; } const w = document.getElementById('ed-warn'); w.hidden = true; w.innerHTML = ''; }")
    def unsaved(pg): return pg.evaluate("SPM.edit.unsaved()")
    def others_changed(b0, b1, mover):   # untouched players whose value changed
        return [(b1[k]["name"], b0[k]["value"], b1[k]["value"]) for k in b1 if k in b0 and k != mover and b1[k]["value"] != b0[k]["value"]]
    def rowof(pg, pid): return pg.locator(f'#rank-body tr.player[data-id="{pid}"]')
    def move_to(pg, pid, n):   # the Move to rank popover, overall
        r = rowof(pg, pid); r.evaluate("el => el.scrollIntoView({ block: 'center' })"); pg.wait_for_timeout(80)
        r.locator(".rk-btn").click(); pg.wait_for_timeout(200)
        if pg.evaluate("() => [...document.querySelectorAll('#mv-pop .mv-mode')].find(b => b.getAttribute('aria-checked') === 'true').dataset.mode") != "overall":
            pg.click('#mv-pop .mv-mode[data-mode="overall"]'); pg.wait_for_timeout(120)
        pg.fill("#mv-input", str(n)); pg.wait_for_timeout(150)
        info = pg.evaluate("() => ({ to: (document.getElementById('mv-to') || {}).textContent || '', can: !document.getElementById('mv-apply').disabled })")
        if info["can"]: pg.keyboard.press("Enter")
        else: pg.keyboard.press("Escape")
        pg.wait_for_timeout(500); return info

    NUDGE_MAX_PTS, NUDGE_MAX_N = 3, 3
    def nudges_ok(b0, b1, mover, label, what, exact=()):
        ch = others_changed(b0, b1, mover)
        ok(len(ch) <= NUDGE_MAX_N and all(abs(a - b) <= NUDGE_MAX_PTS for _, a, b in ch) and not any(n in exact for n, _, _ in ch),
           f"{label}: {what}: only nudges of at most {NUDGE_MAX_PTS} points on at most {NUDGE_MAX_N} players ({ch[:4]})")
        return ch
    def tagged(pg):
        return pg.evaluate("() => [...document.querySelectorAll('#rank-body tr.player .nudge-tag')].map(t => t.closest('tr').querySelector('.pl-name').textContent.trim())")

    def gap_scenarios(bid, abc, sf=None, ppr=None, low=False):
        label = LABEL[bid] + (" under 1,000" if low else "")
        sf, ppr = sf or SF_GAP, ppr or PPR_GAP
        repo = Repo(repo_files(sf, ppr))
        ctx = new_ctx(repo, bid); pg = open_page(ctx)
        b0 = board(pg); A, B, C = (b0[s] for s in abc)
        ok(unsaved(pg) == 0 and B["value"] == A["value"] - 1 and C["value"] == A["value"] - 2 and (A["value"] == 796 if low else C["value"] >= 1000),
           f"{label}: one-point gap loaded: {A['name']} {A['value']:,} · {B['name']} {B['value']:,} · {C['name']} {C['value']:,} (#{A['rank']}–#{C['rank']})")
        M = next(x for x in b0.values() if x["rank"] == A["rank"] - 10)

        # 1. Move to rank between A and B, then between B and C: accepted, nearest values nudged, named
        for n, lo, hi in ((A["rank"], A, B), (A["rank"] + 1, B, C)):
            clear_toast(pg); info = move_to(pg, M["id"], n); b1 = board(pg); t = toast(pg)
            ok(info["can"], f"{label}: Move to rank #{n}: Move is on ({info['to'][:100]!r})")
            ok(b1[M["sid"]]["rank"] == n and pg.evaluate(SANE), f"{label}: Move to rank #{n}: {M['name']} lands there, ranks 1..N, values strictly down")
            ok(b1[M["sid"]]["value"] < b1[lo["sid"]]["value"] and b1[M["sid"]]["value"] > b1[hi["sid"]]["value"], f"{label}: #{n}: his value sits between {lo['name']} and {hi['name']}")
            ch = nudges_ok(b0, b1, M["sid"], label, f"Move to rank between {lo['name']} and {hi['name']}")
            ok(len(ch) >= 1 and "Made room" in t and all(c[0] in t for c in ch), f"{label}: #{n}: the toast names every nudge ({t[:160]!r})")
            ok(sorted(tagged(pg)) == sorted(c[0] for c in ch), f"{label}: #{n}: the nudged rows carry the Nudged tag ({tagged(pg)})")
            pg.evaluate(f"SPM.edit.moveOverall({M['id']}, {M['rank']})"); pg.wait_for_timeout(400)
            ok(board(pg) == b0 and unsaved(pg) == 0 and not tagged(pg), f"{label}: #{n} moved back: the published board exactly, nothing unsaved, no tags")

        # 2. a real mouse drag on the All view, down 10 rows: lands between A and B
        idx = M["rank"] - 1
        pg.evaluate(f"document.querySelectorAll('#rank-body tr.player')[{idx}].scrollIntoView({{block: 'center'}})"); pg.wait_for_timeout(150)
        x, y = pg.evaluate(f"(() => {{ const r = document.querySelectorAll('#rank-body tr.player')[{idx}].querySelector('.handle').getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; }})()")
        rh = pg.evaluate(f"document.querySelectorAll('#rank-body tr.player')[{idx}].getBoundingClientRect().height")
        clear_toast(pg); pg.mouse.move(x, y); pg.mouse.down()
        want = re.compile(r"→\s*#" + str(A["rank"]) + r"(\D|$)"); chip = ""; yy = y
        near = False   # slow down near the target so a busy runner's chip can't lag past it (CI once ran on to Out for season)
        for i in range(800):
            yy += rh / (24 if near else 8); pg.mouse.move(x, yy); pg.wait_for_timeout(40 if near else 10)
            chip = pg.evaluate("() => (document.querySelector('.drag-rk') || {}).textContent || ''")
            if want.search(chip): break
            got = re.search(r"→\s*#(\d+)", chip)
            if got and int(got.group(1)) >= A["rank"] - 3: near = True
            if got and int(got.group(1)) > A["rank"]: yy -= rh / 2; pg.mouse.move(x, yy); pg.wait_for_timeout(80); near = True
        pg.mouse.up(); pg.wait_for_timeout(700)
        b1 = board(pg); t = toast(pg)
        ok(b1[M["sid"]]["rank"] == A["rank"] and pg.evaluate(SANE), f"{label}: drag between {A['name']} and {B['name']}: lands at #{A['rank']}, values strictly down ({chip!r})")
        nudges_ok(b0, b1, M["sid"], label, "drag into the gap")
        ok("Made room" in t, f"{label}: drag: the toast says room was made ({t[:140]!r})")
        pg.evaluate("SPM.edit.cancel()"); pg.wait_for_timeout(500)
        ok(board(pg) == b0 and unsaved(pg) == 0, f"{label}: Cancel after the drag: the published board exactly")

        # 3. a typed value in a neighbouring spot: P typed one point above Q, then M between them; P's typed value is never nudged
        P, Q = next((b0[s], nb) for s in b0 for nb in b0.values() if b0[s]["rank"] == A["rank"] - 4 and nb["rank"] == A["rank"] - 3)
        pg.evaluate(f"SPM.edit.applyValue({P['id']}, {Q['value'] + 1})"); pg.wait_for_timeout(400); bt = board(pg)
        ok(bt[P["sid"]]["value"] == Q["value"] + 1 and not others_changed(b0, bt, P["sid"]), f"{label}: {P['name']} typed at {Q['value'] + 1:,}: only he changes")
        pg.evaluate(f"SPM.edit.moveOverall({M['id']}, {Q['rank'] - 1})"); pg.wait_for_timeout(400); b2 = board(pg)
        ok(pg.evaluate(SANE) and b2[M["sid"]]["rank"] == b2[Q["sid"]]["rank"] - 1, f"{label}: {M['name']} placed between typed {P['name']} and {Q['name']}")
        ok(b2[P["sid"]]["value"] == Q["value"] + 1, f"{label}: {P['name']}'s typed value stays exact ({b2[P['sid']]['value']:,})")
        nudges_ok(bt, b2, M["sid"], label, "move next to a typed value", exact=(P["name"],))
        pg.evaluate("SPM.edit.cancel()"); pg.wait_for_timeout(500)
        ok(board(pg) == b0 and unsaved(pg) == 0, f"{label}: Cancel: the published board exactly")

        # 4. Save without a token, reload: same board, same nudges
        move_to(pg, M["id"], A["rank"]); b1 = board(pg)
        pg.click("#eb-save"); pg.wait_for_timeout(900)
        pg.reload(); pg.wait_for_selector("#rank-body tr.player"); pg.wait_for_timeout(1800)
        ok(board(pg) == b1, f"{label}: saved without a token: the same board (nudges included) after a reload")
        pg.evaluate("SPM.edit.cancel()"); pg.wait_for_timeout(300); ctx.close()

        # 5. Publish with a token: the commit carries the mover and the nudges, nothing else
        ctx = new_ctx(repo, bid, token=True); pg = open_page(ctx)
        n0 = len(repo.log()); html0 = repo.read("index.html")
        move_to(pg, M["id"], A["rank"]); b1 = board(pg); ch = others_changed(b0, b1, M["sid"]); clear_toast(pg)
        pg.click("#eb-save")
        pg.wait_for_function("() => /Publish|stopped|refused|Couldn/i.test(document.getElementById('toast').textContent)", timeout=20000); pg.wait_for_timeout(500)
        t = toast(pg); landed = len(repo.log()) > n0
        ok(landed, f"{label}: the publish lands ({t[:140]!r})")
        if landed:
            v0, v1 = block_rows(html0, bid), block_rows(repo.read("index.html"), bid)
            changed = {k for k in v1 if v0.get(k) != v1[k]}
            ok(changed == {M["sid"]} | {k for k in b1 if k != M["sid"] and b0[k]["value"] != b1[k]["value"]}, f"{label}: the commit changes exactly the mover and the {len(ch)} nudged values")
        ctx.close()

    gap_scenarios("sf-tep", SF_ABC)
    gap_scenarios("ppr", PPR_ABC)
    gap_scenarios("sf-tep", SF_LOWABC, SF_LOW, PPR_GAP, low=True)
    gap_scenarios("ppr", PPR_LOWABC, SF_GAP, PPR_LOW, low=True)

    # 6. apply to both formats: an AM SF PPR TE+ move whose mirror on AM PPR lands in a one-point gap there
    #    (on the consistent pair of tests/fixtures/board-consistent, so only this move tells the boards apart)
    W12 = os.path.join(ROOT, "tests", "fixtures", "sf-tier-follow-w12")
    SF12, PPR12 = (open(os.path.join(ROOT, "tests", "fixtures", f), encoding="utf-8").read().strip() for f in ("board-consistent/sf.csv", "sf-tier-follow-w12/ppr.csv"))
    sf_h, sf_rows = parse(SF12); sf_by = {r[sf_h.index("sleeper_id")]: r for r in sf_rows}
    found = None
    for pos in ("WR", "RB"):
        try: ppr2, y, z = make_pos_gap(PPR12, pos)
        except RuntimeError: continue
        if y in sf_by and z in sf_by: found = (pos, ppr2, y, z); break
    ok(found is not None, "Apply to both formats: a same-position pair on both boards for the mirror gap")
    if found:
        pos, ppr2, y, z = found
        files = {"index.html": page_html(SF12, ppr2), "data/rank_history.json": rd("data/rank_history.json"), "data/injury_overrides.json": rd("data/injury_overrides.json"),
                 "data/boards/ppr/rank_history.json": rd("data/boards/ppr/rank_history.json"),
                 "data/board_overrides.json": json.dumps({"version": 1, "note": "test", "overrides": []}).encode()}
        for d in ("data/rank_snapshots", "data/boards/ppr/rank_snapshots"):
            for f in os.listdir(os.path.join(ROOT, d)): files[f"{d}/{f}"] = rd(f"{d}/{f}")
        repo = Repo(files)
        ctx = new_ctx(repo, "sf-tep", token=True, apply_off=False); pg = open_page(ctx)
        sf0 = board(pg); Y = sf0[y]
        ph, prow = parse(ppr2); pk = {r[ph.index("sleeper_id")]: r for r in prow}
        cand = sorted((x for x in sf0.values() if x["pos"] == pos and x["posNum"] > Y["posNum"] + 2 and x["sid"] in pk and x["sid"] != z
                       and int(pk[x["sid"]][ph.index("pos_rank")]) > int(pk[z][ph.index("pos_rank")]) + 2 and int(pk[x["sid"]][ph.index("tier")]) < 90 and x["value"] > 0),
                      key=lambda x: x["posNum"])
        X = cand[0]
        pg.evaluate(f"SPM.edit.movePlayer({X['id']}, {Y['posNum'] + 1})"); pg.wait_for_timeout(500)
        n0 = len(repo.log()); ppr_before = block_rows(repo.read("index.html"), "ppr")
        pg.evaluate("() => document.getElementById('eb-save').click()")
        pg.wait_for_function("() => document.getElementById('apply-dialog').open || /Publish|stopped|Couldn/i.test(document.getElementById('toast').textContent)", timeout=30000)
        pg.wait_for_timeout(400)
        is_open = pg.evaluate("() => document.getElementById('apply-dialog').open")
        ok(is_open, f"Apply to both formats: moving {X['name']} behind {Y['name']} at {pos} asks first")
        if is_open:
            st = pg.evaluate("() => ({ both: !document.getElementById('apply-both').disabled, txt: document.getElementById('apply-dialog').innerText })")
            ok(st["both"] and "can't take this move" not in st["txt"], "Apply to both formats: Both formats stays available though AM PPR has a one-point gap there")
            if os.environ.get("SHOTS"): pg.screenshot(path=os.path.join(os.environ["SHOTS"], "apply-both-nudge.png"))
            if st["both"]:
                pg.click("#apply-both"); pg.wait_for_timeout(200)
                pg.locator("#apply-dialog button.primary, #apply-go").first.click()
                pg.wait_for_function("() => !document.getElementById('apply-dialog').open", timeout=30000)
                for _ in range(60):   # the commit lands after the dialog closes; under CI load it took over 1.5s
                    if len(repo.log()) > n0: break
                    pg.wait_for_timeout(250)
                ok(len(repo.log()) > n0, "Apply to both formats: one commit lands")
                ppr_after = block_rows(repo.read("index.html"), "ppr")
                ph2, prow2 = parse(RX["ppr"].search(repo.read("index.html"))[2].decode()); nm = {r[ph2.index("sleeper_id")]: r[ph2.index("player")] for r in prow2}
                bad = [(nm[k], ppr_before.get(k), ppr_after[k]) for k in ppr_after if k != X["sid"] and ppr_before.get(k) != ppr_after[k]]
                ok(len(bad) <= NUDGE_MAX_N and all(abs(int(a) - int(b)) <= NUDGE_MAX_PTS for _, a, b in bad), f"Apply to both formats: AM PPR changes only {X['name']} and nudges of a few points ({bad})")
                ok(all(n in st["txt"] for n, _, _ in bad), f"Apply to both formats: the preview named every nudged AM PPR player ({[n for n, _, _ in bad]})")
        ctx.close()

    # 7. phone width, both themes: a move into the gap, the toast and the Nudged tag fit the screen
    for theme in ("light", "dark"):
        repo = Repo(repo_files(SF_GAP, PPR_GAP))
        ctx = new_ctx(repo, "sf-tep", viewport=(390, 844))
        ctx.add_init_script(f"try {{ localStorage.setItem('spm_theme', '{theme}'); sessionStorage.setItem('spm_edit_reveal', '1'); }} catch (e) {{}}")
        pg = open_page(ctx); b0 = board(pg); A = b0[SF_ABC[0]]; M = next(x for x in b0.values() if x["rank"] == A["rank"] - 10)
        clear_toast(pg); pg.evaluate(f"SPM.edit.moveOverall({M['id']}, {A['rank']})"); pg.wait_for_timeout(500)
        ok(board(pg)[M["sid"]]["rank"] == A["rank"], f"Phone {theme}: the move into the gap goes through")
        geo = pg.evaluate("() => ({ w: innerWidth, sx: document.documentElement.scrollWidth })")
        ok(geo["sx"] <= geo["w"] + 1, f"Phone {theme}: no sideways scroll after a move into the gap ({geo})")
        if os.environ.get("SHOTS"):
            pg.evaluate(f"document.querySelector('#rank-body tr.player[data-id=\"{A['id']}\"]').scrollIntoView({{block: 'center'}})"); pg.wait_for_timeout(200)
            pg.screenshot(path=os.path.join(os.environ["SHOTS"], f"gap-phone-{theme}.png"))
        ctx.close()
    if os.environ.get("SHOTS"):
        for theme in ("light", "dark"):
            repo = Repo(repo_files(SF_GAP, PPR_GAP)); ctx = new_ctx(repo, "sf-tep")
            ctx.add_init_script(f"try {{ localStorage.setItem('spm_theme', '{theme}'); }} catch (e) {{}}")
            pg = open_page(ctx); b0 = board(pg); A = b0[SF_ABC[0]]; M = next(x for x in b0.values() if x["rank"] == A["rank"] - 10)
            pg.evaluate(f"SPM.edit.moveOverall({M['id']}, {A['rank']})"); pg.wait_for_timeout(500)
            pg.evaluate(f"document.querySelector('#rank-body tr.player[data-id=\"{A['id']}\"]').scrollIntoView({{block: 'center'}})"); pg.wait_for_timeout(200)
            pg.screenshot(path=os.path.join(os.environ["SHOTS"], f"gap-desktop-{theme}.png")); ctx.close()

    # 8. a position move into a one-point gap at the position, above and under 1,000, both boards
    def pos_room(bid, text, floor, below, label):
        for pos in ("WR", "RB", "TE", "QB"):
            try: t2, y, z = make_pos_gap(text, pos, floor, below)
            except RuntimeError: continue
            break
        else:
            ok(False, f"{label}: a same-position pair for the position gap"); return
        sf, ppr = (t2, PPR_TEXT) if bid == "sf-tep" else (SF_TEXT, t2)
        repo = Repo(repo_files(sf, ppr)); ctx = new_ctx(repo, bid); pg = open_page(ctx)
        b0 = board(pg); Y, Z = b0[y], b0[z]
        X = next((x for x in sorted(b0.values(), key=lambda x: x["posNum"] or 0) if x["pos"] == Y["pos"] and x["posNum"] and x["posNum"] > Z["posNum"] + 3 and int(x["tier"]) < 90 and x["value"] > 0), None)
        r = pg.evaluate(f"(() => {{ const r = SPM.edit.movePlayer({X['id']}, {Y['posNum'] + 1}); return r && r.ok; }})()"); pg.wait_for_timeout(500)
        b1 = board(pg)
        ok(r is not False and b1[X["sid"]]["posNum"] == Y["posNum"] + 1 and pg.evaluate(SANE), f"{label}: {X['name']} moves between {Y['name']} {Y['value']:,} and {Z['name']} {Z['value']:,}")
        nudges_ok(b0, b1, X["sid"], label, "position move into the gap")
        pg.evaluate("SPM.edit.cancel()"); pg.wait_for_timeout(500)
        ok(board(pg) == b0 and unsaved(pg) == 0, f"{label}: Cancel gives back the published board")
        ctx.close()
    pos_room("sf-tep", SF_TEXT, 1000, None, "AM SF PPR TE+ position gap")
    pos_room("sf-tep", SF_TEXT, 100, 1000, "AM SF PPR TE+ position gap under 1,000")
    pos_room("ppr", PPR_TEXT, 1000, None, "AM PPR position gap")
    pos_room("ppr", PPR_TEXT, 100, 1000, "AM PPR position gap under 1,000")

    # 9. Out for season: moved out of it on either board, he loses the tag and is valued where he lands
    def out_back(bid, label):
        repo = Repo(repo_files(SF_TEXT, PPR_TEXT)); ctx = new_ctx(repo, bid); pg = open_page(ctx)
        b0 = board(pg); outs = [x for x in b0.values() if x["tier"] == "99"]
        ok(len(outs) >= 2, f"{label}: Out for season players on the board ({[o['name'] for o in outs]})")
        O = outs[0]
        target = max(2, sum(1 for x in b0.values() if x["pos"] == O["pos"] and x["tier"] != "99") // 2)
        pg.evaluate(f"SPM.edit.movePlayer({O['id']}, {target})"); pg.wait_for_timeout(500); b1 = board(pg); me = b1[O["sid"]]
        nb = sorted((x for x in b1.values() if x["pos"] == O["pos"]), key=lambda x: x["posNum"])
        i = next(k for k, x in enumerate(nb) if x["sid"] == O["sid"])
        ok(me["posNum"] == target and int(me["tier"]) < 90 and me["tier"] in (nb[i - 1]["tier"], nb[i + 1]["tier"]),
           f"{label}: {O['name']} moved to {O['pos']}{target}: out of Out for season, tier {me['tier']} from his neighbours")
        ok(nb[i - 1]["value"] > me["value"] > nb[i + 1]["value"] and me["value"] > 0 and pg.evaluate(SANE), f"{label}: {O['name']} valued {me['value']:,} between his neighbours")
        nudges_ok(b0, b1, O["sid"], label, "move out of Out for season")
        pg.click("#eb-save"); pg.wait_for_timeout(900)
        pg.reload(); pg.wait_for_selector("#rank-body tr.player"); pg.wait_for_timeout(1800)
        ok(board(pg) == b1, f"{label}: saved and reloaded: {O['name']} stays out of Out for season with the same value")
        ctx.close(); ctx = new_ctx(Repo(repo_files(SF_TEXT, PPR_TEXT)), bid); pg = open_page(ctx)
        pg.evaluate(f"SPM.edit.movePlayer({O['id']}, {target})"); pg.wait_for_timeout(400)
        pg.evaluate("SPM.edit.cancel()"); pg.wait_for_timeout(500)
        ok(board(pg) == b0 and unsaved(pg) == 0, f"{label}: Cancel puts him back in Out for season at 0")
        O2 = outs[1]; clear_toast(pg)
        info = move_to(pg, O2["id"], 60); b2 = board(pg); me2 = b2[O2["sid"]]
        ok(info["can"] and me2["rank"] == 60 and int(me2["tier"]) < 90 and me2["value"] > 0 and pg.evaluate(SANE),
           f"{label}: Move to rank #60 for {O2['name']}: Move is on, he leaves Out for season (tier {me2['tier']}, {me2['value']:,})")
        nudges_ok(b0, b2, O2["sid"], label, "Move to rank out of Out for season")
        if os.environ.get("SHOTS"):
            pg.evaluate(f"document.querySelector('#rank-body tr.player[data-id=\"{O2['id']}\"]').scrollIntoView({{block: 'center'}})"); pg.wait_for_timeout(200)
            pg.screenshot(path=os.path.join(os.environ["SHOTS"], f"out-back-{bid}.png"))
        pg.evaluate("SPM.edit.cancel()"); pg.wait_for_timeout(500); ctx.close()
    out_back("sf-tep", "AM SF PPR TE+ Out for season")
    out_back("ppr", "AM PPR Out for season")

    br.close()

ok(not errs, f"No page errors ({errs[:2]})")
srv.shutdown()
print(f"\n{len(failures)} failed, {len(pending)} pending")
sys.exit(1 if failures else 0)
