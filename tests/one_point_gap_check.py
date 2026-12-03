"""Moves into a one-point gap (Alan, Dec 2): the editor never silently changes an unrelated player's value.

Week 13 (PR #152): on AM SF PPR TE+ Tyler Shough 1,664, Colston Loveland 1,663 and Jordyn Tyson 1,662 sit one point
apart. A drag that dropped another player between two of them was accepted with no notice: the mover took the upper
neighbour's value less a point and the players below stepped down a point each (Loveland 1,663 → 1,662, Tyson 1,662 →
1,661), although nobody had edited them; the pre-publish check then refused the Save ("2 players nobody edited would
change value"). Moving drag_repeat_check to the frozen board hid that; it didn't fix it.

Alan: "The editor should handle an impossible insertion gracefully, explain the problem and never silently change an
unrelated player's value." Approved values are never nudged to make room (project rule), so this suite builds the
one-point gaps itself, deterministically, on frozen boards: AM SF PPR TE+ = the frozen test board
(tests/fixtures/board/), AM PPR = the Nov 10 board (tests/fixtures/auto-step/ppr.csv). On each, three overall neighbours
A, B, C worth 1,000+ (so a step can never pass the publish check's whole-point tail allowance) are set one point apart,
and a player M from ten spots above is moved between them.

Run from the repo root:  CHROMIUM=/path/to/chromium python3 tests/one_point_gap_check.py

On each board:
1. Move to rank (the popover, as a person uses it) between A and B, and between B and C.
2. A real mouse drag between A and B on the All view.
3. A value typed in a neighbouring spot: P typed one point above Q (it fits), then M moved between them.
4. Undo (M moved back), Cancel, Save without a token and a reload, Publish with a token (in-memory GitHub,
   tests/gh_mock.py): whatever the editor does, no commit ever changes the value of a player nobody edited, and a
   refused publish keeps the edits.
Then the apply-to-both-formats prompt: a positional move on AM SF PPR TE+ whose mirror on AM PPR would land in a
one-point gap there: "Both formats" is switched off with the reason, or its plan changes no unrelated AM PPR value.

Checks marked PENDING describe the behavior Alan asked for (refuse or explain, never a silent step of an unrelated
value). They report PENDING, not FAIL, until the editor fix lands (STRICT=1 makes them fail); the fix PR drops the
flag. Everything else (ranks 1..N, values strictly down, undo, Cancel, no bad commit, no page errors) is blocking now.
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
        pg = ctx.new_page(); pg.on("pageerror", lambda e: errs.append(str(e)))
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

    def gap_scenarios(bid, abc, sf=None, ppr=None, low=False):
        label = LABEL[bid] + (" under 1,000" if low else "")
        sf, ppr = sf or SF_GAP, ppr or PPR_GAP
        repo = Repo(repo_files(sf, ppr))
        ctx = new_ctx(repo, bid); pg = open_page(ctx)
        b0 = board(pg); A, B, C = (b0[s] for s in abc)
        ok(pg.evaluate("() => SPM.edit.board().length") > 200 and unsaved(pg) == 0 and B["value"] == A["value"] - 1 and C["value"] == A["value"] - 2 and (A["value"] == 796 if low else C["value"] >= 1000),
           f"{label}: one-point gap loaded: {A['name']} {A['value']:,} · {B['name']} {B['value']:,} · {C['name']} {C['value']:,} (#{A['rank']}–#{C['rank']}), nothing unsaved")
        M = next(x for x in b0.values() if x["rank"] == A["rank"] - 10)
        pub = {k: v["value"] for k, v in b0.items()}

        # 1. Move to rank between A and B, then between B and C
        for n, lo, hi in ((A["rank"], A, B), (A["rank"] + 1, B, C)):
            clear_toast(pg); info = move_to(pg, M["id"], n); b1 = board(pg); t = toast(pg)
            stepped = others_changed(b0, b1, M["sid"]); moved = b1[M["sid"]]["rank"] != M["rank"]
            ok(pg.evaluate(SANE), f"{label}: Move to rank #{n} ({hi['name']}'s gap): ranks 1..N and values strictly down")
            ok(not stepped, f"{label}: Move to rank between {lo['name']} and {hi['name']}: no other player's value changes (changed: {stepped[:3]})")
            ok(not info["can"] and lo["name"] in info["to"] and hi["name"] in info["to"] and "Nearest rank with room" in info["to"],
               f"{label}: Move to rank #{n}: Move is off and the popover names {lo['name']} and {hi['name']} and the nearest rank with room ({info['to'][:160]!r})")
            explained = (hi["name"] in t or hi["name"] in info["to"]) and re.search(r"whole[- ]number|no room|one point", t + " " + info["to"], re.I)
            ok(bool(explained), f"{label}: Move to rank between {lo['name']} and {hi['name']}: the editor says there's no whole number between them (toast {t[:120]!r}, preview {info['to'][:120]!r})")
            if moved:   # undo: moved back where he was, the published board exactly
                pg.evaluate(f"SPM.edit.moveOverall({M['id']}, {M['rank']})"); pg.wait_for_timeout(400)
            ok(board(pg) == b0 and unsaved(pg) == 0, f"{label}: after #{n}{' and moving him back' if moved else ''}: the published board exactly, nothing unsaved")

        # 2. a real mouse drag on the All view, down 10 rows: lands between A and B
        idx = M["rank"] - 1
        pg.evaluate(f"document.querySelectorAll('#rank-body tr.player')[{idx}].scrollIntoView({{block: 'center'}})"); pg.wait_for_timeout(150)
        x, y = pg.evaluate(f"(() => {{ const r = document.querySelectorAll('#rank-body tr.player')[{idx}].querySelector('.handle').getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; }})()")
        rh = pg.evaluate(f"document.querySelectorAll('#rank-body tr.player')[{idx}].getBoundingClientRect().height")
        clear_toast(pg); pg.mouse.move(x, y); pg.mouse.down()
        want = re.compile(r"→\s*#" + str(A["rank"]) + r"(\D|$)"); chip = ""; yy = y
        for i in range(400):   # step down until the chip names A's spot (tier bands make row heights uneven)
            yy += rh / 8; pg.mouse.move(x, yy); pg.wait_for_timeout(10)
            chip = pg.evaluate("() => (document.querySelector('.drag-rk') || {}).textContent || ''")
            if want.search(chip): break
        pg.mouse.up(); pg.wait_for_timeout(700)
        b1 = board(pg); t = toast(pg); stepped = others_changed(b0, b1, M["sid"]); landed = b1[M["sid"]]["rank"]
        ok(f"#{A['rank']}" in chip, f"{label}: the drag chip shows the drop between {A['name']} and {B['name']} ({chip!r})")
        ok(pg.evaluate(SANE), f"{label}: drag into the gap: ranks 1..N and values strictly down")
        ok(not stepped, f"{label}: drag between {A['name']} and {B['name']}: no other player's value changes (changed: {stepped[:3]})")
        ok(bool(re.search(r"whole[- ]number|no room|one point", t, re.I)) and B["name"] in t, f"{label}: drag into the gap: the notice explains it ({t[:140]!r})")
        ok(landed == M["rank"] and unsaved(pg) == 0 and A["name"] in t and f"{A['value']:,}" in t and f"{B['value']:,}" in t and "No changes have been made" in t and re.search(r"Nearest rank with room: #\d+", t),
           f"{label}: drag refused: he stays at #{M['rank']}, nothing unsaved, the notice names {A['name']} {A['value']:,} / {B['name']} {B['value']:,} and the nearest rank with room")
        near = re.search(r"Nearest rank with room: #(\d+)", t)
        if near and pg.locator('#ed-warn [data-ed="room-move"]').count():
            pg.click('#ed-warn [data-ed="room-move"]'); pg.wait_for_timeout(500); bn = board(pg)
            ok(bn[M["sid"]]["rank"] == int(near[1]) and not others_changed(b0, bn, M["sid"]) and pg.evaluate(SANE),
               f"{label}: the notice's Move to #{near[1]} lands him there and changes no other value")
            pg.evaluate("SPM.edit.cancel()"); pg.wait_for_timeout(500)
        if landed != M["rank"]: pg.evaluate("SPM.edit.cancel()"); pg.wait_for_timeout(500)
        ok(board(pg) == b0 and unsaved(pg) == 0, f"{label}: after the drag{' and Cancel' if landed != M['rank'] else ''}: the published board exactly, nothing unsaved")

        # 3. a typed value in a neighbouring spot: P typed one point above Q (fits), then M between them
        P, Q = next((b0[s], nb) for s in b0 for nb in b0.values() if b0[s]["rank"] == A["rank"] - 4 and nb["rank"] == A["rank"] - 3)
        clear_toast(pg); pg.evaluate(f"SPM.edit.applyValue({P['id']}, {Q['value'] + 1})"); pg.wait_for_timeout(400)
        bt = board(pg)
        ok(bt[P["sid"]]["value"] == Q["value"] + 1 and not others_changed(b0, bt, P["sid"]), f"{label}: {P['name']} typed at {Q['value'] + 1:,}, one point above {Q['name']}: only he changes")
        clear_toast(pg); pg.evaluate(f"SPM.edit.moveOverall({M['id']}, {Q['rank'] - 1})"); pg.wait_for_timeout(400)
        b2 = board(pg); t = toast(pg); between = b2[M["sid"]]["rank"] == b2[Q["sid"]]["rank"] - 1
        untouched = [x for x in others_changed(bt, b2, M["sid"]) if x[0] != P["name"]]
        ok(pg.evaluate(SANE), f"{label}: a move next to a typed value: ranks 1..N and values strictly down")
        ok(not untouched, f"{label}: {M['name']} moved between typed {P['name']} and {Q['name']}: no unedited player's value changes (changed: {untouched[:3]})")
        ok(not between and unsaved(pg) == 1 and Q["name"] in t, f"{label}: the move next to typed {P['name']} is refused; his typed edit is the only unsaved change ({t[:140]!r})")
        ok(b2[P["sid"]]["value"] == Q["value"] + 1 or P["name"] in t, f"{label}: {P['name']}'s typed value stays exact or the notice names him ({t[:140]!r})")
        pg.evaluate("SPM.edit.cancel()"); pg.wait_for_timeout(500)
        ok(board(pg) == b0 and unsaved(pg) == 0, f"{label}: Cancel: the published board exactly, nothing unsaved")

        # 4. Save without a token, reload; then Publish with a token: no commit changes an unedited value
        clear_toast(pg); move_to(pg, M["id"], A["rank"]); b1 = board(pg)
        if unsaved(pg):
            pg.click("#eb-save"); pg.wait_for_timeout(900)
            pg.reload(); pg.wait_for_selector("#rank-body tr.player"); pg.wait_for_timeout(1800)
            ok(board(pg) == b1, f"{label}: saved in this browser without a token: the same board after a reload")
            pg.evaluate("SPM.edit.cancel()"); pg.wait_for_timeout(300)
        else:
            ok(True, f"{label}: nothing to save after a refused move")
        ctx.close()

        ctx = new_ctx(repo, bid, token=True); pg = open_page(ctx)
        n0 = len(repo.log()); html0 = repo.read("index.html")
        move_to(pg, M["id"], A["rank"]); b1 = board(pg); edited = unsaved(pg)
        clear_toast(pg)
        if edited:
            pg.click("#eb-save")
            pg.wait_for_function("() => /Publish|Already live|Nothing to publish|Saved|stopped|refused|Couldn/i.test(document.getElementById('toast').textContent)", timeout=20000)
            pg.wait_for_timeout(500)
        t = toast(pg); html1 = repo.read("index.html")
        landed = len(repo.log()) > n0
        if landed:
            v0, v1 = block_rows(html0, bid), block_rows(html1, bid)
            bad = [k for k in v1 if k != M["sid"] and v0.get(k) != v1[k]]
            ok(not bad, f"{label}: the published commit changes no unedited player's value ({len(bad)} did)")
        else:
            ok(html1 == html0, f"{label}: nothing was committed: index.html on GitHub unchanged ({t[:140]!r})")
            if edited:
                ok(unsaved(pg) > 0 or board(pg) == b1, f"{label}: the refused publish keeps the edits in this browser")
        ok(not (edited and not landed), f"{label}: the editor never hands Save a board the publish check will refuse ({t[:140]!r})")
        ctx.close()

    gap_scenarios("sf-tep", SF_ABC)
    gap_scenarios("ppr", PPR_ABC)
    gap_scenarios("sf-tep", SF_LOWABC, SF_LOW, PPR_GAP, low=True)
    gap_scenarios("ppr", PPR_LOWABC, SF_GAP, PPR_LOW, low=True)

    # 5. apply to both formats: an AM SF PPR TE+ move whose mirror on AM PPR would land in a one-point gap there
    sf_h, sf_rows = parse(SF_TEXT); sf_by = {r[sf_h.index("sleeper_id")]: r for r in sf_rows}
    found = None
    for pos in ("WR", "RB"):
        try: ppr2, y, z = make_pos_gap(PPR_TEXT, pos)
        except RuntimeError: continue
        if y in sf_by and z in sf_by: found = (pos, ppr2, y, z); break
    ok(found is not None, "Apply to both formats: a same-position pair on both boards for the mirror gap")
    if found:
        pos, ppr2, y, z = found
        repo = Repo(repo_files(SF_TEXT, ppr2))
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
            st = pg.evaluate("() => ({ both: !document.getElementById('apply-both').disabled && !document.getElementById('apply-both').closest('[aria-disabled=\"true\"]'), txt: document.getElementById('apply-dialog').innerText })")
            if not st["both"]:
                why = re.sub(r"\s+", " ", st["txt"]); i = why.find("Both formats")
                print("INFO prompt: " + why[i:i + 400])
                ok(bool(re.search(r"can't take this move", why)), "Apply to both formats: Both formats is off and the prompt says AM PPR can't take the move")
                ok(bool(re.search(r"whole[- ]number|one point", why, re.I)), "Apply to both formats: the reason says there's no whole number between the neighbours on AM PPR")
            else:
                pg.click("#apply-both"); pg.wait_for_timeout(200)
                go = pg.locator("#apply-dialog button.primary, #apply-go").first
                if go.count(): go.click()
                pg.wait_for_function("() => !document.getElementById('apply-dialog').open", timeout=30000); pg.wait_for_timeout(1500)
                if len(repo.log()) > n0:
                    ppr_after = block_rows(repo.read("index.html"), "ppr")
                    bad = [k for k in ppr_after if k != X["sid"] and ppr_before.get(k) != ppr_after[k]]
                    ok(not bad, f"Apply to both formats: the commit changes no unedited AM PPR value ({len(bad)} did)")
                else:
                    ok(True, "Apply to both formats: nothing committed")
        ctx.close()

    # 6. phone width, both themes: the editor's notice for a refused move fits the screen
    for theme in ("light", "dark"):
        repo = Repo(repo_files(SF_GAP, PPR_GAP))
        ctx = new_ctx(repo, "sf-tep", viewport=(390, 844))
        ctx.add_init_script(f"try {{ localStorage.setItem('spm_theme', '{theme}'); localStorage.setItem('spm_edit_reveal', '1'); sessionStorage.setItem('spm_edit_reveal', '1'); }} catch (e) {{}}")
        pg = open_page(ctx); b0 = board(pg); A = b0[SF_ABC[0]]; M = next(x for x in b0.values() if x["rank"] == A["rank"] - 10)
        clear_toast(pg); pg.evaluate(f"SPM.edit.moveOverall({M['id']}, {A['rank']})"); pg.wait_for_timeout(500)
        geo = pg.evaluate("() => { const t = document.getElementById('ed-warn'), r = t.getBoundingClientRect(); return { vis: !t.hidden && r.width > 0, l: r.left, r: r.right, w: innerWidth, sx: document.documentElement.scrollWidth }; }")
        ok(geo["sx"] <= geo["w"] + 1, f"Phone {theme}: no sideways scroll after a move into the gap")
        ok(not geo["vis"] or (geo["l"] >= 0 and geo["r"] <= geo["w"] + 1), f"Phone {theme}: the notice fits the screen ({geo})")
        if os.environ.get("SHOTS"): pg.screenshot(path=os.path.join(os.environ["SHOTS"], f"gap-phone-{theme}.png"))
        ctx.close()

    # 7. the notice's Move to #N on a phone (tap): a position-rank move and a tier move into a one-point gap at the
    #    position, under 1,000 and above, both boards
    def pos_room(bid, text, floor, below, label):
        for pos in ("WR", "RB", "TE", "QB"):
            try: t2, y, z = make_pos_gap(text, pos, floor, below)
            except RuntimeError: continue
            break
        else:
            ok(False, f"{label}: a same-position pair for the position gap"); return
        sf, ppr = (t2, PPR_TEXT) if bid == "sf-tep" else (SF_TEXT, t2)
        repo = Repo(repo_files(sf, ppr))
        ctx = new_ctx(repo, bid, viewport=(390, 844), touch=True)
        ctx.add_init_script("try { localStorage.setItem('spm_edit_reveal', '1'); sessionStorage.setItem('spm_edit_reveal', '1'); } catch (e) {}")
        pg = open_page(ctx); b0 = board(pg); Y, Z = b0[y], b0[z]
        X = next((x for x in sorted(b0.values(), key=lambda x: x["posNum"] or 0) if x["pos"] == Y["pos"] and x["posNum"] and x["posNum"] > Z["posNum"] + 3 and int(x["tier"]) < 90 and x["value"] > 0), None)
        for kind in ("position", "tier"):
            tier = Y["tier"] if kind == "tier" and Y["tier"] != X["tier"] else (Y["tier"] if kind == "tier" else None)
            arg = f", '{tier}'" if tier is not None else ""
            clear_toast(pg); r = pg.evaluate(f"(() => {{ const r = SPM.edit.movePlayer({X['id']}, {Y['posNum'] + 1}{arg}); return r && r.ok; }})()"); pg.wait_for_timeout(500)
            b1 = board(pg); t = toast(pg)
            ok(r is False and b1 == b0 and unsaved(pg) == 0 and Y["name"] in t and Z["name"] in t and f"{Y['value']:,}" in t and f"{Z['value']:,}" in t,
               f"{label}: {kind} move of {X['name']} between {Y['name']} {Y['value']:,} and {Z['name']} {Z['value']:,} ({Y['pos']}{Y['posNum']}/{Z['posNum']}) is refused and named")
            near = re.search(r"Nearest rank with room: ([A-Z]+)(\d+)", t); btn = pg.locator('#ed-warn [data-ed="room-move"]')
            ok(bool(near) and btn.count() == 1, f"{label}: {kind} move: the notice offers Move to the nearest {Y['pos']} rank with room ({t[-90:]!r})")
            if not (near and btn.count()): continue
            box = btn.bounding_box(); ok(box and box["x"] >= 0 and box["x"] + box["width"] <= 391 and box["height"] >= 32, f"{label}: {kind} move: Move to {near[1]}{near[2]} is on screen and tappable ({box})")
            btn.tap(); pg.wait_for_timeout(600); bn = board(pg); n = int(near[2])
            ok(bn[X["sid"]]["posNum"] == n and not others_changed(b0, bn, X["sid"]) and pg.evaluate(SANE),
               f"{label}: {kind} move: the tap lands {X['name']} at {Y['pos']}{n} and changes no other value")
            pg.evaluate("SPM.edit.cancel()"); pg.wait_for_timeout(500)
            pg.evaluate(f"SPM.edit.movePlayer({X['id']}, {n}{arg})"); pg.wait_for_timeout(500); bo = board(pg)
            ok(bo == bn, f"{label}: {kind} move: Move to {Y['pos']}{n} is exactly the move made there directly{' into Tier ' + tier if tier else ''}")
            pg.evaluate("SPM.edit.cancel()"); pg.wait_for_timeout(500)
            ok(board(pg) == b0 and unsaved(pg) == 0, f"{label}: {kind} move: Cancel gives back the published board")
        ok(pg.evaluate("() => document.documentElement.scrollWidth") <= 391, f"{label}: no sideways scroll on the phone")
        ctx.close()
    pos_room("sf-tep", SF_TEXT, 1000, None, "Phone, AM SF PPR TE+ position gap")
    pos_room("sf-tep", SF_TEXT, 100, 1000, "Phone, AM SF PPR TE+ position gap under 1,000")
    pos_room("ppr", PPR_TEXT, 1000, None, "Phone, AM PPR position gap")
    pos_room("ppr", PPR_TEXT, 100, 1000, "Phone, AM PPR position gap under 1,000")

    br.close()

ok(not errs, f"No page errors ({errs[:2]})")
srv.shutdown()
print(f"\n{len(failures)} failed, {len(pending)} pending")
sys.exit(1 if failures else 0)
