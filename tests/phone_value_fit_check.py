#!/usr/bin/env python3
"""A five-digit value never touches the position badge on phones (Alan, Dec 22: on his iPhone the editor drew Jahmyr
Gibbs's 10,000 over his green RB1 badge; four-digit values fit).

The number had min-width: 0 inside an auto grid track, so the Value column was sized by its header, not by its widest
value, and "10,000" spilled left over the badge. The same row geometry pushed the board sideways once a move added the
Revalued tag. Measured on the drawn text (a Range over the digits), not on the boxes, for both boards, both themes,
the normal board and the editor, at 320, 360, 375, 390 and 430px:
  - every row: at least 8px between the badge and the digits, and the digits end inside the board
  - the worst case (a synthetic row with WR120 and 10,000, and the longest name on the board) keeps the same 8px
  - all values share one right edge, all badges one left edge; nothing is cut off and nothing scrolls sideways
  - the number, badge and name keep their font sizes; the value button is still 30px tall and as wide as before
    (60px or more), never over the badge; the handle, arrows and Move to rank stay clear of each other
  - after a move: the Revalued tag sits under the value and the board still doesn't scroll sideways
  - an open value field fits its cell; Escape leaves every rank and value as it was
  - the floating copy of a dragged row keeps the gap too; letting go with Escape changes nothing
The boards are the frozen test board and the current AM PPR block, each with a synthetic 10,000 at #1; no league, nothing is published. SHOTS=dir saves images.

Run: python3 tests/phone_value_fit_check.py   (CHROMIUM=/path/to/chromium if needed)
"""
import functools, http.server, os, re, socketserver, sys, threading
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
srv = socketserver.ThreadingTCPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=ROOT))
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = f"http://127.0.0.1:{srv.server_address[1]}"
sys.path.insert(0, os.path.join(ROOT, "tests"))
import fixture_board as FB

GAP = 8
failures = []
def ok(cond, msg, detail=""):
    print(("PASS " if cond else "FAIL ") + msg + ("" if cond or detail == "" else f"  [{detail}]"), flush=True)
    if not cond: failures.append(msg)

# the first ranked player of each board carries 10,000 whatever the published boards say
def page_html():
    src = FB.html().decode("utf-8")
    def top(m):
        lines = m.group(2).split("\n"); cols = lines[0].split(","); r, v = cols.index("rank"), cols.index("value")
        for i, l in enumerate(lines[1:], 1):
            c = l.split(",")
            if '"' not in l and c[r] == "1": c[v] = "10000"; lines[i] = ",".join(c); break
        else: raise RuntimeError("no #1 row found")
        return m.group(1) + "\n".join(lines) + m.group(3)
    src, n = re.subn(r"(const RANKINGS_CSV(?:_PPR)? = `\n)([\s\S]*?)(\n`;)", top, src)
    if n != 2: raise RuntimeError(f"expected 2 rankings blocks, found {n}")
    return src.encode("utf-8")
HTML = page_html()

READ = """scope => {
  const text = e => { const r = document.createRange(); r.selectNodeContents(e); return r.getBoundingClientRect(); };
  const box = document.querySelector('#panel-rankings .table-scroll'), B = box.getBoundingClientRect(), R = n => Math.round(n * 10) / 10;
  const rows = [...document.querySelectorAll(scope + ' tr.player')].map(tr => {
    const pos = tr.querySelector('.pos-col .pos'), num = tr.querySelector('.val .num, .val .num-btn'), name = tr.querySelector('.pl-name'); if (!pos || !num) return null;
    const p = pos.getBoundingClientRect(), t = text(num), n = num.getBoundingClientRect(), a = text(name), cell = name.closest('td').getBoundingClientRect(), q = s => { const e = tr.querySelector(s); return e && e.getBoundingClientRect(); };
    const h = q('.handle'), ar = q('.arrow'), rk = q('.rk-btn');
    return { who: name.textContent + ' ' + pos.textContent + ' ' + num.textContent, gap: R(t.left - p.right), right: R(t.right), pl: R(p.left), inside: t.right <= B.right - 2 && t.left >= B.left,
      badgeFits: pos.scrollWidth <= pos.clientWidth, name: R(p.left - a.right), nameIn: a.left >= cell.left - .5 && a.right <= cell.right + .5, btn: num.tagName === 'BUTTON' ? [R(n.width), R(n.height), R(n.left - p.right)] : null,
      tools: !h || !ar || !rk ? null : h.right <= ar.left + .5 && ar.right <= rk.left + .5 && ar.width >= 16 && ar.height >= 14 && h.width >= 16 && h.height >= 28,
      font: [num, pos, name].map(e => parseFloat(getComputedStyle(e).fontSize)).map(R).join('/') }; }).filter(Boolean);
  return { n: rows.length, five: rows.filter(r => / 10,000$/.test(r.who)).length, min: rows.reduce((a, b) => (b.gap < a.gap ? b : a)), out: rows.filter(r => !r.inside || !r.badgeFits).map(r => r.who).slice(0, 3),
    rights: Math.max(...rows.map(r => r.right)) - Math.min(...rows.map(r => r.right)), lefts: Math.max(...rows.map(r => r.pl)) - Math.min(...rows.map(r => r.pl)),
    names: rows.filter(r => r.name < 0 || !r.nameIn).map(r => r.who).slice(0, 3), fonts: [...new Set(rows.map(r => r.font))], btn: rows[0].btn && [Math.min(...rows.map(r => r.btn[0])), Math.min(...rows.map(r => r.btn[1])), Math.min(...rows.map(r => r.btn[2]))],
    tools: rows.every(r => r.tools !== false), side: [box.scrollWidth - box.clientWidth, document.documentElement.scrollWidth - innerWidth] }; }"""
# the widest badge, the widest value and the longest name of the board in one row (row 3): never on a real board, so set in the page
WORST = """() => { const rows = [...document.querySelectorAll('#rank-body tr.player')], tr = rows[2];
  tr.querySelector('.pos-col .pos').textContent = 'WR120'; tr.querySelector('.val .num, .val .num-btn').textContent = '10,000';
  const n = tr.querySelector('.pl-name'); n.textContent = 'Marquez Valdes-Scantling Montgomery III'; }"""
BOARD = "() => JSON.stringify(SPM.edit.board().map(p => [p.id, p.rank, p.posNum, String(p.tier), p.value]).sort((a, b) => a[0] - b[0]))"

def verdict(tag, s, edit):
    ok(s["n"] > 100 and s["five"] >= 1, f"{tag}: the board shows a five-digit value", str(s["n"]))
    ok(s["min"]["gap"] >= GAP, f"{tag}: at least {GAP}px between every badge and value", f"{s['min']['gap']}px: {s['min']['who']}")
    ok(not s["out"] and not s["names"], f"{tag}: no value, badge or name is cut off or runs into the next column", f"{s['out']} {s['names']}")
    ok(s["rights"] <= 0.6 and s["lefts"] <= 0.6, f"{tag}: values share a right edge and badges a left edge", f"{s['rights']} {s['lefts']}")
    ok(s["side"][0] <= 0 and s["side"][1] <= 0, f"{tag}: nothing scrolls sideways", str(s["side"]))
    ok(s["fonts"] == ["16.3/11.2/14.4"], f"{tag}: value, badge and name font sizes are unchanged", str(s["fonts"]))
    if edit:
        ok(s["btn"][0] >= 60 and s["btn"][1] >= 30 and s["btn"][2] >= 0, f"{tag}: the value button keeps its size and never covers the badge", str(s["btn"]))
        ok(s["tools"], f"{tag}: handle, arrows and Move to rank keep their size and don't overlap")

with sync_playwright() as p:
    br = p.chromium.launch(**({"executable_path": os.environ["CHROMIUM"]} if os.environ.get("CHROMIUM") else {}))
    for board in ("sf-tep", "ppr"):
        for theme in ("light", "dark"):
            ctx = br.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True, device_scale_factor=2 if os.environ.get("SHOTS") else 1)
            ctx.route(re.compile(r"^https://"), lambda r: r.abort())   # no outside service; fonts fall back to Arial, the wider case
            FB.route(ctx, BASE)
            ctx.route(re.compile(re.escape(BASE) + r"/(index\.html)?([?#].*)?$"), lambda r: r.fulfill(status=200, content_type="text/html; charset=utf-8", body=HTML))
            ctx.add_init_script("window.__SPM_TEST_HOOKS = true;")   # SPM.edit.board(), read only
            ctx.add_init_script(f"if (!sessionStorage.getItem('t')) {{ sessionStorage.setItem('t', '1'); localStorage.setItem('spm_theme', '{theme}'); "
                                + ("localStorage.setItem('spm_edit_board', 'ppr'); localStorage.setItem('spm_rk_board', 'ppr'); " if board == "ppr" else "") + "}")
            pg = ctx.new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
            pg.goto(BASE + "/#rankings"); pg.wait_for_selector("#rank-body tr.player"); pg.wait_for_timeout(1500)
            for edit in (False, True):
                if edit: pg.locator("[data-ed-reveal]:visible").first.tap(); pg.wait_for_selector("#rank-body .num-btn")   # the phone route: the Edit rankings link
                for w in (320, 360, 375, 390, 430):
                    tag = f"{board} {theme} {w}px {'editor' if edit else 'board'}"
                    pg.set_viewport_size({"width": w, "height": 844}); pg.wait_for_timeout(150)
                    verdict(tag, pg.evaluate(READ, "#rank-body"), edit)
                    if os.environ.get("SHOTS"):
                        os.makedirs(os.environ["SHOTS"], exist_ok=True)
                        pg.evaluate("scrollTo(0, document.querySelector('#rank-body tr.player').getBoundingClientRect().top + scrollY - 200)"); pg.wait_for_timeout(100)
                        pg.screenshot(path=os.path.join(os.environ["SHOTS"], tag.replace(" ", "_") + ".png"))
            kept = pg.evaluate("() => [...document.querySelectorAll('#rank-body tr.player')][2].innerHTML")
            for w in (320, 375, 390, 430):
                pg.set_viewport_size({"width": w, "height": 844}); pg.evaluate(WORST); pg.wait_for_timeout(100)
                s = pg.evaluate(READ, "#rank-body"); tag = f"{board} {theme} {w}px WR120 + 10,000 + a very long name"
                ok(s["five"] >= 2 and s["min"]["gap"] >= GAP and not s["out"] and not s["names"] and max(s["side"]) <= 0, f"{tag}: the gap holds, nothing is cut off, no sideways scroll", str(s))
            pg.evaluate("h => { [...document.querySelectorAll('#rank-body tr.player')][2].innerHTML = h; }", kept)
            # an open value field, then a drag: neither changes anything when dismissed
            for w in (320, 390):
                pg.set_viewport_size({"width": w, "height": 844}); pg.wait_for_timeout(150); before = pg.evaluate(BOARD); tag = f"{board} {theme} {w}px"
                pg.locator("#rank-body .num-btn").first.tap(); pg.wait_for_selector("#rank-body .val-input")
                f = pg.evaluate("() => { const i = document.querySelector('#rank-body .val-input'), r = i.getBoundingClientRect(), p = i.closest('tr').querySelector('.pos').getBoundingClientRect(), b = document.querySelector('#panel-rankings .table-scroll'); return { gap: r.left - p.right, end: b.getBoundingClientRect().right - r.right, cut: i.scrollWidth - i.clientWidth, side: b.scrollWidth - b.clientWidth, v: i.value }; }")
                ok(f["v"] == "10000" and f["gap"] >= 0 and f["end"] >= 4 and f["cut"] <= 0 and f["side"] <= 0, f"{tag}: the open value field shows all five digits and fits its cell", str(f))
                pg.keyboard.press("Escape"); pg.wait_for_selector("#rank-body .val-input", state="detached")
                pg.locator("#rank-body tr.player").first.evaluate("e => e.scrollIntoView({ block: 'center' })"); pg.wait_for_timeout(150)
                h = pg.locator("#rank-body .handle").first.bounding_box(); x, y = h["x"] + h["width"] / 2, h["y"] + h["height"] / 2
                pg.mouse.move(x, y); pg.mouse.down(); pg.mouse.move(x, y + 12, steps=4); pg.mouse.move(x, y + 90, steps=6); pg.wait_for_timeout(250)
                d = pg.evaluate(READ, ".drag-float") if pg.locator(".drag-float tr.player").count() else None
                ok(bool(d) and d["min"]["gap"] >= GAP and not d["names"], f"{tag}: the dragged row's floating copy keeps the gap", str(d))
                if os.environ.get("SHOTS"): pg.screenshot(path=os.path.join(os.environ["SHOTS"], tag.replace(" ", "_") + "_drag.png"))
                pg.keyboard.press("Escape"); pg.mouse.up(); pg.wait_for_timeout(500)
                ok(pg.evaluate(BOARD) == before and pg.locator(".drag-float").count() == 0, f"{tag}: Escape leaves every rank, tier and value as it was")
            # a move: the Revalued tag goes under the value
            pg.locator("#rank-body tr.player").nth(1).locator('.arrow[data-dir="1"]').tap(); pg.wait_for_selector("#rank-body .rv-tag")
            for w in (320, 390):
                pg.set_viewport_size({"width": w, "height": 844}); pg.wait_for_timeout(150); s = pg.evaluate(READ, "#rank-body")
                t = pg.evaluate("() => { const t = document.querySelector('#rank-body .rv-tag'), r = t.getBoundingClientRect(), n = t.closest('td').querySelector('.num-btn').getBoundingClientRect(), p = t.closest('tr').querySelector('.pos').getBoundingClientRect(); return [r.top - n.bottom, r.left - p.right]; }")
                ok(t[0] >= 0 and t[1] >= GAP and s["min"]["gap"] >= GAP and max(s["side"]) <= 0, f"{board} {theme} {w}px after a move: the Revalued tag sits under the value, no sideways scroll", f"{t} {s['min']} {s['side']}")
                if os.environ.get("SHOTS"): pg.screenshot(path=os.path.join(os.environ["SHOTS"], f"{board}_{theme}_{w}px_moved.png"))
            ok(not errs, f"{board} {theme}: no page errors", str(errs[:2]))
            ctx.close()
    br.close()
print(f"\n{len(failures)} failed" if failures else "\nAll phone value checks passed")
sys.exit(1 if failures else 0)
