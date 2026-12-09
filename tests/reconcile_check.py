"""Reconciling saved edits with a newer live board (Alan, Dec 9: "a self-conflict … you shouldn't have to discard and
manually recreate an entire editing session just because you published another update yourself").

The publish guard is unchanged: a publish never writes over a newer live change. What changed is what happens when it
stops one: the saved edits are compared three ways (the board they were made on, the live board, the edits) and shown.
Edits on players the live site didn't change carry over; players changed in both places are picked one by one; the
result is laid on top of the live board as saved browser edits, checked, and published with the ordinary Publish.

Runs the page's real editor and publish code on the frozen test board (tests/fixtures/board/) against the in-memory
GitHub repository in tests/gh_mock.py. Two browsers: OLD holds saved, unpublished edits; NEW publishes in between.

Run from the repo root:  CHROMIUM=/path/to/chromium python3 tests/reconcile_check.py      (SHOTS=dir saves screenshots)

 1. Successive publishes that don't overlap still publish in one go, both kept (no dialog).
 2. Successive publishes whose rank ranges overlap (no player edited in both): the publish stops, nothing is written,
    the dialog shows the edit carrying over with nothing to choose; Update my edits puts it on the live board; the
    next Publish lands, with both publishes' moves in the result.
 3. The same player edited in both: base, live and mine are shown, nothing is preselected, Update is off until a
    choice; Keep live keeps the live value and the unrelated edit; the live value is never overwritten.
 4. …and Use mine publishes mine, with the unrelated edit.
 5. Cancel changes nothing: edits, their base and GitHub are as they were.
 6. After a reload the old session still shows its edits on the board they were made on, and Publish reconciles them.
 7. A pipeline-only change on the live site (a team) is not "a newer board": no dialog, the edit publishes.
 8. rebasePlan / rebaseBuild (pure): a kept mover follows a stable neighbour, a tier changed in both is a conflict,
    an edit already live is settled, and with every conflict left as live the result is the live board.
 9. The dialog fits a phone and both themes (no sideways scroll, targets big enough).
"""
import csv, functools, http.server, io, json, os, re, socketserver, sys, threading
from playwright.sync_api import sync_playwright
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gh_mock import Repo
import fixture_board as FB

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHOTS = os.environ.get("SHOTS")
CSV_RE = FB.CSV_RE
TOKEN = "ghp_SECRETtesttoken0123456789abcdef"
def rd(p): return open(os.path.join(ROOT, p), "rb").read()

failures = []
def ok(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond: failures.append(msg)

class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
srv = socketserver.TCPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=ROOT))
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = f"http://127.0.0.1:{srv.server_address[1]}"

def new_repo():
    return Repo({"index.html": FB.html(), "data/injury_overrides.json": rd("data/injury_overrides.json"), **FB.files()})
def board(repo):
    rows = list(csv.DictReader(io.StringIO(CSV_RE.search(repo.read("index.html"))[2].decode())))
    return {r["player"]: r for r in rows}, sorted(rows, key=lambda r: int(r["rank"]))
def valid(repo):
    _, rows = board(repo)
    ranks = [int(r["rank"]) for r in rows]; vals = [int(r["value"]) for r in rows]
    return ranks == list(range(1, len(rows) + 1)) and all(b < a or b == 0 for a, b in zip(vals, vals[1:]))
def set_cell(repo, name, col, value, msg="outside commit"):
    html = repo.read("index.html"); m = CSV_RE.search(html); rows = list(csv.reader(io.StringIO(m[2].decode()))); h = rows[0]
    for r in rows[1:]:
        if r[h.index("player")] == name: r[h.index(col)] = value
    out = io.StringIO(); csv.writer(out, lineterminator="\n").writerows(rows)
    repo.commit_file("index.html", html[:m.start(2)] + out.getvalue().rstrip("\n").encode() + html[m.end(2):], msg)

with sync_playwright() as p:
    br = p.chromium.launch(**({"executable_path": os.environ["CHROMIUM"]} if os.environ.get("CHROMIUM") else {}))
    errs = []

    def open_page(repo, token=True, size=(1440, 1000), theme=None):
        ctx = br.new_context(viewport={"width": size[0], "height": size[1]})
        pg = ctx.new_page(); pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.add_init_script("window.__SPM_EDITOR_WIDE = true; window.__SPM_APPLY_OFF = true;")
        if theme: pg.add_init_script(f"try {{ localStorage.setItem('spm_theme', '{theme}'); }} catch (e) {{}}")
        if token: pg.add_init_script(f"try {{ if (!sessionStorage.getItem('t0')) {{ localStorage.setItem('spm_editor_token', '{TOKEN}'); sessionStorage.setItem('t0', '1'); }} }} catch (e) {{}}")
        pg.route("https://api.github.com/**", repo.handle)
        pg.route(re.compile(r"https://(sleepercdn\.com|a\.espncdn\.com|api\.sleeper\.(app|com)|use\.typekit\.net|fonts\.(googleapis|gstatic)\.com)/.*"), lambda r: r.abort())
        pg.route(re.compile(re.escape(BASE) + r"/(index\.html)?([?#].*)?$"), lambda r: r.fulfill(status=200, content_type="text/html; charset=utf-8", body=repo.read("index.html")))
        def data_file(r):
            body = repo.read("data/" + r.request.url.split("/data/")[1].split("?")[0])
            r.fulfill(status=200 if body else 404, content_type="application/json", body=body or b"{}")
        pg.route(re.compile(re.escape(BASE) + r"/data/(rank_history\.json|injury_overrides\.json|rank_snapshots/[^/?]+\.json).*"), data_file)
        load(pg, first=True)
        return pg
    def load(pg, first=False):
        if first: pg.goto(BASE + "/?edit=1#rankings")
        else: pg.reload()
        pg.wait_for_selector("#rank-body tr.player"); pg.wait_for_timeout(1200)
        if not pg.is_visible("#editor-bar"):
            pg.evaluate("() => { const b = document.getElementById('ed-reveal') || document.querySelector('#ed-reveal-wrap button, #ed-top button'); if (b) b.click(); }"); pg.wait_for_timeout(300)
        pg.click("#pos-chips button:has-text('All')"); pg.wait_for_timeout(300)

    def names(pg): return pg.evaluate("() => [...document.querySelectorAll('#rank-body tr.player')].map(r => r.querySelector('.pl-name').textContent.trim())")
    def vals(pg): return pg.evaluate("() => [...document.querySelectorAll('#rank-body tr.player')].map(r => +r.querySelector('.val .num, .val .num-btn').textContent.replace(/[^0-9]/g, ''))")
    def arrow(pg, name, d, n=1):
        for _ in range(n):
            pg.locator("#rank-body tr.player", has_text=name).first.locator(f'.arrow[data-dir="{d}"]').click(force=True); pg.wait_for_timeout(300)
    def type_value(pg, name, v):
        pg.locator("#rank-body tr.player", has_text=name).first.locator(".num-btn").click(); pg.wait_for_timeout(200)
        pg.fill(".val-input", str(v)); pg.press(".val-input", "Enter"); pg.wait_for_timeout(500)
    def clear_toast(pg): pg.evaluate("() => { const t = document.getElementById('toast'); t.textContent = ''; t.hidden = true; }")
    def wait_msg(pg, rx="Publish|Already live|Nothing to publish|Saved|Couldn't save|Your edits|Nothing was"):
        pg.wait_for_function("(rx) => new RegExp(rx).test(document.getElementById('toast').textContent)", arg=rx, timeout=30000)
        pg.wait_for_timeout(300); return pg.inner_text("#toast")
    def save(pg): clear_toast(pg); pg.click("#eb-save"); return wait_msg(pg)
    def sign_in(pg):   # the old session gets its token only now: Publish asks for it and carries on
        clear_toast(pg); pg.click("#eb-publish"); pg.wait_for_selector("#signin-dialog[open]")
        pg.fill("#signin-token", TOKEN); pg.click("#signin-submit")
    def publish(pg): clear_toast(pg); pg.click("#eb-publish"); return wait_msg(pg)
    def dialog(pg): pg.wait_for_selector("#rebase-dialog[open]", timeout=30000); pg.wait_for_timeout(200)
    def local(pg): return pg.evaluate("() => [localStorage.getItem('spm_local_edits'), localStorage.getItem('spm_local_base')]")
    def run_case(n, fn):
        try: fn()
        except Exception as e:
            ok(False, f"Scenario {n} crashed: {type(e).__name__}: {str(e).splitlines()[0][:160]}")
        for c in br.contexts:
            try: c.close()
            except Exception: pass

    def spread(pg, i):   # a row at or after i whose value has two free whole numbers under the player ahead
        v = vals(pg)
        return next(k for k in range(i, len(v) - 1) if v[k - 1] - v[k] >= 4 and v[k] - v[k + 1] >= 2)

    # 1. no overlap: one go, both kept
    def case_1():
        repo = new_repo(); old = open_page(repo, token=False); n = names(old)
        x, z = n[39], n[69]
        arrow(old, x, -1, 2); ok("Saved in this browser" in save(old), "1 setup: the old session's move is saved in the browser only")
        new = open_page(repo); arrow(new, z, -1, 2); ok("Published and confirmed" in save(new), "1 setup: a later publish from another session")
        head = repo.head; sign_in(old); msg = wait_msg(old)
        by, _ = board(repo)
        ok("Published and confirmed" in msg and not old.is_visible("#rebase-dialog") and repo.head != head and by[x]["rank"] == "38" and by[z]["rank"] == "68" and valid(repo),
           f"1 no overlap: published in one go with both moves kept ({x} #{by[x]['rank']}, {z} #{by[z]['rank']})")
    run_case(1, case_1)

    # 2. overlapping rank ranges, no player edited in both
    def overlap_setup(reload=False):
        repo = new_repo(); old = open_page(repo, token=False); n = names(old)
        x, z = n[39], n[41]   # old: #40 → #37; new: #42 → #39 (the players at #39 / #40 shift in both)
        arrow(old, x, -1, 3); ok("Saved in this browser" in save(old), "setup: the old session moves #40 to #37, saved in the browser only")
        new = open_page(repo); arrow(new, z, -1, 3); ok("Published and confirmed" in save(new), "setup: a later publish moves #42 to #39")
        new.context.close()
        return repo, old, x, z, n
    def case_2():
        repo, old, x, z, n = overlap_setup()
        head = repo.head; before = local(old); sign_in(old); dialog(old)
        txt = old.inner_text("#rebase-dialog")
        ok(repo.head == head and local(old) == before, "2 the publish stopped: nothing written to GitHub, the browser's edits untouched")
        ok("Nothing was published" in txt and x in old.inner_text("#rebase-box") and "Carried over" in txt and old.locator("#rebase-box [data-rb]").count() == 0 and old.is_enabled("#rebase-confirm"),
           f"2 the dialog shows {x} carrying over with nothing to choose")
        if SHOTS: old.screenshot(path=os.path.join(SHOTS, "carry-over-desktop-dark.png"))
        clear_toast(old); old.click("#rebase-confirm"); msg = wait_msg(old, "Your edits")
        now = names(old)
        ok("on top of the live rankings" in msg and repo.head == head and now.index(x) == 36 and now.index(z) == 39 and len(set(now)) == len(n),
           f"2 Update my edits: {x} #{now.index(x) + 1} on top of the live board ({z} #{now.index(z) + 1}), still nothing written")
        v = vals(old); ok(all(b < a or b == 0 for a, b in zip(v, v[1:])), "2 values run strictly down the reconciled board")
        msg = publish(old); by, rows = board(repo)
        ok("Published and confirmed" in msg and by[x]["rank"] == "37" and by[z]["rank"] == "40" and valid(repo) and [r["player"] for r in rows] == names(old),
           f"2 the next Publish lands with both publishes' moves ({x} #{by[x]['rank']}, {z} #{by[z]['rank']})")
        ok(local(old) == [None, None], "2 nothing is left unpublished in the browser")
    run_case(2, case_2)

    # 3 / 4 / 5. the same player in both
    def same_setup():
        repo = new_repo(); old = open_page(repo, token=False); n = names(old); i = spread(old, 70); pl = n[i]; v = vals(old)[i]; q = n[29]
        type_value(old, pl, v + 1); arrow(old, q, -1, 1); ok("Saved in this browser" in save(old), f"setup: the old session types {pl} {v} → {v + 1} and moves {q} up one")
        new = open_page(repo); type_value(new, pl, v + 2); ok("Published and confirmed" in save(new), f"setup: a later publish sets {pl} to {v + 2}")
        new.context.close()
        return repo, old, pl, v, q
    def case_3():
        repo, old, pl, v, q = same_setup(); head = repo.head
        sign_in(old); dialog(old); item = old.locator("#rebase-box .rb-item")
        t = item.first.inner_text().replace(",", "").lower()
        ok(item.count() == 1 and pl.lower() in t and all(str(x) in t for x in (v, v + 1, v + 2)) and all(w in t for w in ("before", "live now", "yours")),
           f"3 one conflict: {pl} with the value before ({v}), live ({v + 2}) and mine ({v + 1})")
        ok(q in old.inner_text("#rebase-box table") and old.locator("#rebase-box [aria-checked='true']").count() == 0 and not old.is_enabled("#rebase-confirm"),
           f"3 {q}'s move carries over; nothing is preselected and Update is off until a choice")
        if SHOTS: old.screenshot(path=os.path.join(SHOTS, "conflict-desktop-dark.png"))
        old.click("#rebase-box [data-rb='live']")
        ok(old.is_enabled("#rebase-confirm") and old.locator("#rebase-box [data-rb='live'][aria-checked='true']").count() == 1, "3 Keep live chosen: Update is offered")
        if SHOTS: old.screenshot(path=os.path.join(SHOTS, "conflict-picked-desktop-dark.png"))
        clear_toast(old); old.click("#rebase-confirm"); msg = wait_msg(old, "Your edits")
        ok("1 left as live" in msg and repo.head == head, f"3 the edits are updated in the browser, nothing written ({msg[:90]!r})")
        msg = publish(old); by, _ = board(repo)
        ok("Published and confirmed" in msg and by[pl]["value"] == str(v + 2) and by[q]["rank"] == "29" and valid(repo),
           f"3 published: {pl} keeps the live {v + 2} (never overwritten) and {q} is #29")
    run_case(3, case_3)
    def case_4():
        repo, old, pl, v, q = same_setup()
        sign_in(old); dialog(old); old.click("#rebase-box [data-rb='mine']"); clear_toast(old); old.click("#rebase-confirm"); wait_msg(old, "Your edits")
        msg = publish(old); by, _ = board(repo)
        ok("Published and confirmed" in msg and by[pl]["value"] == str(v + 1) and by[q]["rank"] == "29" and valid(repo), f"4 Use mine: {pl} is published at {v + 1}, with {q}'s move")
    run_case(4, case_4)
    def case_5():
        repo, old, pl, v, q = same_setup(); head = repo.head; before = local(old); shown = names(old), vals(old)
        sign_in(old); dialog(old); old.click("#rebase-box [data-rb='mine']"); clear_toast(old); old.click("#rebase-cancel"); msg = wait_msg(old, "Nothing was")
        ok(repo.head == head and local(old) == before and (names(old), vals(old)) == shown and not old.is_visible("#rebase-dialog"), "5 Cancel: GitHub, the saved edits and the board on screen are as they were")
        clear_toast(old); old.click("#eb-publish"); dialog(old)
        ok(old.locator("#rebase-box [aria-checked='true']").count() == 0, "5 Publish again asks again, with nothing chosen")
    run_case(5, case_5)

    # 6. after a reload
    def case_6():
        repo, old, x, z, n = overlap_setup(); head = repo.head
        shown = names(old); old.evaluate(f"() => localStorage.setItem('spm_editor_token', '{TOKEN}')"); load(old)
        ok(names(old) == shown and names(old).index(x) == 36, f"6 after a reload the old session still shows its edits on the board they were made on ({x} #37)")
        clear_toast(old); old.click("#eb-publish"); dialog(old)
        ok(repo.head == head and x in old.inner_text("#rebase-box"), "6 Publish stops and reconciles, nothing written")
        clear_toast(old); old.click("#rebase-confirm"); wait_msg(old, "Your edits"); msg = publish(old); by, _ = board(repo)
        ok("Published and confirmed" in msg and by[x]["rank"] == "37" and by[z]["rank"] == "40" and valid(repo), "6 published with both moves")
        load(old); now = names(old)
        ok(now.index(x) == 36 and now.index(z) == 39 and local(old) == [None, None], "6 a reload after that shows the published board, no edits left")
    run_case(6, case_6)

    # 7. a pipeline-only change is not a newer board
    def case_7():
        repo = new_repo(); old = open_page(repo, token=False); n = names(old); x = n[39]
        arrow(old, x, -1, 2); save(old)
        set_cell(repo, n[38], "team", "ZZZ", "Team sync"); set_cell(repo, n[100], "team", "YYY", "Team sync")
        old.evaluate(f"() => localStorage.setItem('spm_editor_token', '{TOKEN}')"); load(old)
        msg = publish(old); by, _ = board(repo)
        ok("Published and confirmed" in msg and not old.is_visible("#rebase-dialog") and by[x]["rank"] == "38" and by[n[38]]["team"] == "ZZZ" and by[n[100]]["team"] == "YYY",
           "7 a team change on the live site: no dialog, the move publishes and the teams are kept")
    run_case(7, case_7)

    # 8. the pure functions
    def case_8():
        repo = new_repo(); pg = open_page(repo, token=False)
        r = pg.evaluate("""async () => {
          const csv = SPM.extractRankings(await (await fetch('/index.html')).text()).csv;
          const T = t => { const rows = t.split('\\n').map(l => l.split(',')); return { h: rows[0], rows: rows.slice(1) }; };
          const J = x => [x.h, ...x.rows].map(r => r.join(',')).join('\\n');
          const base = T(csv), c = n => base.h.indexOf(n), plain = base.rows.every(r => r.length === base.h.length);
          const byRank = x => x.rows.slice().sort((a, b) => a[c('rank')] - b[c('rank')]);
          const renum = (x, order) => { const n = {}; order.forEach((r, i) => { n[r[c('pos')]] = (n[r[c('pos')]] || 0) + 1; r[c('rank')] = String(i + 1); r[c('pos_rank')] = String(n[r[c('pos')]]); }); return x; };
          const move = (x, from, to) => { const o = byRank(x), [m] = o.splice(from - 1, 1); o.splice(to - 1, 0, m); renum(x, o); return m; };
          const key = r => (r[c('player')] + '|' + r[c('pos')]).toLowerCase();
          // mine: #50 → #45 (touched). live: the player who was #44 (the one mine follows) goes to #10, and #60 → #55
          const mine = T(csv), live = T(csv);
          const a = move(mine, 50, 45), ka = key(a), ahead = byRank(T(csv))[43], stable = byRank(T(csv))[42];
          move(live, 44, 10); move(live, 60, 55);
          const touch = new Map([[ka, { v: Number(a[c('value')]), pv: 1, edit: false }]]);
          const p1 = SPM.rebasePlan(csv, J(mine), J(live), touch), b1 = SPM.rebaseBuild(p1, new Set());
          const o1 = byRank(T(b1.csv)).map(key), ia = o1.indexOf(ka);
          // a tier changed in both
          // (the last player of his position's tier goes into the tier below, so no tier is split)
          const mine2 = T(csv), live2 = T(csv), o2 = byRank(mine2), nextAt = i => o2.slice(i + 1).find(r => r[c('pos')] === o2[i][c('pos')]);
          const pl = o2.find((r, i) => i >= 60 && nextAt(i) && Number(nextAt(i)[c('tier')]) === Number(r[c('tier')]) + 1), kp = key(pl), lp = live2.rows.find(r => key(r) === kp);
          pl[c('tier')] = String(Number(pl[c('tier')]) + 1); lp[c('value')] = String(Number(lp[c('value')]) - 1);
          const t2 = new Map([[kp, { v: 1, pv: 1, edit: false }]]);
          const p2 = SPM.rebasePlan(csv, J(mine2), J(live2), t2), keepLive = SPM.rebaseBuild(p2, new Set()), useMine = SPM.rebaseBuild(p2, new Set([kp]));
          // an edit that is already live
          const p3 = SPM.rebasePlan(csv, J(mine2), J(mine2), t2);
          return { plain, auto1: p1.auto.map(x => x.key), conf1: p1.conflicts.length, behind: o1[ia - 1] === key(stable), notWithMover: o1.indexOf(key(ahead)) === 9,
            ranks: byRank(T(b1.csv)).every((r, i) => Number(r[c('rank')]) === i + 1), ka,
            conf2: p2.conflicts.map(x => x.key), kp, liveIsLive: keepLive.csv === J(live2), mineTier: T(useMine.csv).rows.find(r => key(r) === kp)[c('tier')] === pl[c('tier')],
            same3: p3.same.length, conf3: p3.conflicts.length };
        }""")
        ok(r["plain"], "8 setup: the fixture block has no quoted fields (the test's plain CSV handling holds)")
        ok(r["auto1"] == [r["ka"]] and r["conf1"] == 0 and r["ranks"], "8 a move the live site didn't touch carries over; ranks run 1–N")
        ok(r["behind"] and r["notWithMover"], "8 the player he followed moved on the live site: he goes behind the nearest player the live site left alone, not across the board")
        ok(r["conf2"] == [r["kp"]] and r["liveIsLive"] and r["mineTier"], "8 a tier edited here and a value changed live is a conflict: left as live gives exactly the live board, mine keeps my tier")
        ok(r["same3"] == 1 and r["conf3"] == 0, "8 an edit that is already exactly what is live is settled, not a conflict")
    run_case(8, case_8)

    # 9. phone and themes
    def case_9():
        for size, theme, tag in (((390, 844), "dark", "phone-dark"), ((390, 844), "light", "phone-light"), ((1440, 1000), "light", "desktop-light")):
            repo = new_repo(); old = open_page(repo, token=False, theme=theme); n = names(old); i = spread(old, 70); pl = n[i]; v = vals(old)[i]
            type_value(old, pl, v + 1); arrow(old, n[29], -1, 1); save(old)
            set_cell(repo, pl, "value", str(v + 2), "Rankings edit by @tester (1 player)")
            old.set_viewport_size({"width": size[0], "height": size[1]}); old.wait_for_timeout(300)
            old.evaluate(f"() => localStorage.setItem('spm_editor_token', '{TOKEN}')"); load(old)
            clear_toast(old); old.evaluate("() => document.getElementById('eb-publish').click()"); dialog(old)
            m = old.evaluate("""() => { const d = document.getElementById('rebase-dialog'), b = document.getElementById('rebase-box'), r = d.getBoundingClientRect();
                const phone = innerWidth <= 560, small = [...d.querySelectorAll('button')].filter(x => x.offsetParent && x.getBoundingClientRect().height < (phone && x.dataset.rb ? 40 : 32)).map(x => x.textContent);
                return { fits: r.left >= 0 && r.right <= innerWidth + 0.5 && r.bottom <= innerHeight + 0.5, side: b.scrollWidth > b.clientWidth + 1 || document.documentElement.scrollWidth > innerWidth + 1, small }; }""")
            ok(m["fits"] and not m["side"] and not m["small"], f"9 {tag}: the dialog fits the screen, no sideways scroll, targets big enough ({m})")
            if SHOTS: old.screenshot(path=os.path.join(SHOTS, f"conflict-{tag}.png"))
            old.click("#rebase-box [data-rb='mine']")
            if SHOTS: old.screenshot(path=os.path.join(SHOTS, f"conflict-picked-{tag}.png"))
            old.context.close()
    run_case(9, case_9)

    ok(not errs, f"No page errors ({errs[:2]})")
    br.close()

srv.shutdown()
print("\nALL RECONCILE CHECKS PASSED" if not failures else f"\n{len(failures)} FAILED:\n  " + "\n  ".join(failures))
sys.exit(1 if failures else 0)
