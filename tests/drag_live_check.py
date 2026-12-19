#!/usr/bin/env python3
"""Live drag reordering (Alan, Dec 19: "like rearranging songs in a Spotify playlist; you should know exactly how the
rankings will look before you release the player"). Real drags on the Rankings board, editor open.

  - dragging down: the rows he crosses step up one place (by his row's height), dragging up: they step down one;
    his own row is the empty slot, drawn exactly where he will land; the rows in between already show the numbers
    they will have; the floating copy follows the pointer and the chip names the landing rank;
  - back over his start: nothing is shifted and every number is its own again;
  - the rows ease (WAAPI, fill forwards, about --dur-sort); with reduced motion they jump straight to their places;
  - Escape: rows, slot and copy glide back, then nothing is left (no transform, animation, copy or slot) and the board
    is exactly as before; release: he lands where the chip and the slot said, ranks 1..N, nothing left moving;
  - position tab: over a tier header, the slot opens right under that header (first in the tier);
  - phone (390, touch, ?debug editor) and desktop (1440), dark and light; no page errors.

Run: python3 tests/drag_live_check.py   (CHROMIUM=/path/to/chromium if needed)
"""
import functools, http.server, os, re, socketserver, threading, time
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
srv = socketserver.TCPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=ROOT))
threading.Thread(target=srv.serve_forever, daemon=True).start()
PORT = srv.server_address[1]
failures = []
def ok(cond, msg, detail=""):
    print(("PASS " if cond else "FAIL ") + msg + ("" if cond or not detail else f"  [{detail}]"))
    if not cond: failures.append(msg)

ROWS = "() => [...document.querySelectorAll('#rank-body tr.player')].map(r => ({ id: r.dataset.id, rk: ((r.querySelector('td.rk .rk-btn') || r.querySelector('td.rk')).firstChild || {}).nodeValue }))"
# every player row: id, number shown, its drawn offset (transform), whether it is animating, its layout top
STATE = """() => { const m = t => { const v = getComputedStyle(t).transform; return v === 'none' ? 0 : new DOMMatrixReadOnly(v).m42; };
  return [...document.getElementById('rank-body').querySelectorAll('tr.player')].map(r => ({ id: r.dataset.id, rk: ((r.querySelector('td.rk .rk-btn') || r.querySelector('td.rk')).firstChild || {}).nodeValue,
    dy: Math.round(m(r)), anim: r.getAnimations().length, slot: r.classList.contains('drag-origin'), h: Math.round(r.getBoundingClientRect().height),
    top: Math.round(r.getBoundingClientRect().top), bot: Math.round(r.getBoundingClientRect().bottom) })); }"""
LEFT = "() => document.querySelectorAll('.drag-float, .drag-shield, tr.drag-origin').length + [...document.querySelectorAll('#rank-body tr')].filter(r => r.getAnimations().length || r.style.transform).length"
def chip(pg): return pg.evaluate("() => (document.querySelector('.drag-rk') || {}).textContent || null")

with sync_playwright() as p:
    br = p.chromium.launch(**({"executable_path": os.environ["CHROMIUM"]} if os.environ.get("CHROMIUM") else {}))
    for W, theme, reduced in ((1440, "dark", False), (1440, "light", False), (390, "dark", False), (390, "light", False), (1440, "dark", True)):
        phone = W < 700
        tag = f"{W} {theme}{' reduced' if reduced else ''}"
        ctx = br.new_context(viewport={"width": W, "height": 844 if phone else 900}, has_touch=phone, is_mobile=phone,
                             reduced_motion="reduce" if reduced else "no-preference")
        pg = ctx.new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.add_init_script("window.__SPM_EDITOR_WIDE = true")
        pg.add_init_script(f"if (!sessionStorage.getItem('t')) {{ sessionStorage.setItem('t', '1'); localStorage.clear(); localStorage.setItem('spm_theme', '{theme}'); }}")
        pg.route(re.compile(r"https://(sleepercdn\.com|a\.espncdn\.com|api\.sleeper\.(app|com)|api\.github\.com|fonts\..*|use\.typekit\.net|p\.typekit\.net)/.*"), lambda r: r.abort())
        pg.route(re.compile(r".*/data/market/flock_(sf|ppr)\.json(\?.*)?$"), lambda r: r.abort())
        pg.goto(f"http://127.0.0.1:{PORT}/{'?debug' if phone else ''}#rankings"); pg.wait_for_selector("#rank-body tr.player .handle"); pg.wait_for_timeout(2500)
        cdp = pg.context.new_cdp_session(pg) if phone else None
        pos = {"x": 0, "y": 0}
        def down(x, y):
            pos.update(x=x, y=y)
            if phone: cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": x, "y": y}]})
            else: pg.mouse.move(x, y); pg.mouse.down()
        def to(y):
            pos["y"] = y
            if phone: cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [{"x": pos["x"], "y": y}]})
            else: pg.mouse.move(pos["x"], y)
        def up():
            if phone: cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
            else: pg.mouse.up()
        def move(dy, n):
            y = pos["y"]
            for i in range(n): y += dy / n; to(y); time.sleep(0.012)
        def grab(idx):
            pg.evaluate(f"document.querySelectorAll('#rank-body tr.player')[{idx}].scrollIntoView({{block: 'center'}})"); pg.wait_for_timeout(200)
            x, y, h = pg.evaluate(f"(() => {{ const t = document.querySelectorAll('#rank-body tr.player')[{idx}]; const r = t.querySelector('.handle').getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2, t.getBoundingClientRect().height]; }})()")
            down(x, y); pos["y0"] = y; move(6, 2); return h
        def settle(): pg.wait_for_timeout(450)

        pg.click("#pos-chips button:has-text('All')"); pg.wait_for_timeout(400)
        before = pg.evaluate(ROWS)
        def preview(st, n):
            """the board as drawn (rows sorted by where they are drawn now): numbers run on by one, the empty slot sits
            exactly where #n goes (between the rows showing n-1 and n), and no two rows overlap"""
            win = sorted(st, key=lambda r: r["top"])
            k = next(j for j, r in enumerate(win) if r["slot"])
            lo, hi = max(0, k - 8), min(len(win), k + 9)
            nums = [n if r["slot"] else int(r["rk"]) for r in win[lo:hi]]   # the slot stands for #n
            runs = all(b - a == 1 for a, b in zip(nums, nums[1:]))
            at = (k == 0 or int(win[k - 1]["rk"]) == n - 1) and (k + 1 >= len(win) or int(win[k + 1]["rk"]) == n + 1)
            gaps = [win[j + 1]["top"] - win[j]["bot"] for j in range(lo, hi - 1)]
            return runs and at and all(abs(g) <= 1 for g in gaps), (nums, n, gaps)
        def target(c): return int(c.split("#")[-1]) if c and "→" in c else None
        # -- down about 4 rows: the rows he crosses step up one place and take the numbers above
        i0 = 20; h = grab(i0); me = before[i0]["id"]
        move(h * 4, 16); pg.wait_for_timeout(30)
        early = pg.evaluate(STATE)
        settle(); st = pg.evaluate(STATE); c = chip(pg); tgt = target(c)
        ok(tgt and tgt > i0 + 2, f"[{tag}] down: the chip names where he lands", c)
        crossed = st[i0 + 1:tgt]
        good, det = preview(st, tgt)
        ok(good, f"[{tag}] down: as drawn, the board already reads in its new order with the slot at #{tgt}", str(det))
        ok(all(r["dy"] == -h for r in crossed) and all(r["dy"] == 0 for r in st[tgt:tgt + 4] + st[i0 - 4:i0]),
           f"[{tag}] down: the {len(crossed)} rows he crossed stepped up by his row ({h}px), the rest stayed", str([(r['rk'], r['dy']) for r in st[i0 - 1:tgt + 2]]))
        ok([r["rk"] for r in crossed] == [str(k) for k in range(i0 + 1, tgt)], f"[{tag}] down: they already show their new numbers", str([r["rk"] for r in crossed]))
        o = next(r for r in st if r["id"] == me)
        ok(o["slot"] and o["dy"] > 0, f"[{tag}] down: his own row is the empty slot", str(o))
        if reduced: ok(not any(0 < abs(r["dy"]) < h for r in early[i0 + 1:i0 + 5]), f"[{tag}] reduced motion: rows jump to their places, no easing", str([(r['dy'], r['anim']) for r in early[i0 + 1:i0 + 5]]))
        else: ok(any(0 < abs(r["dy"]) < h for r in early[i0 + 1:i0 + 5]), f"[{tag}] down: the rows ease aside (mid-glide right after the crossing)", str([(r['dy'], r['anim']) for r in early[i0 + 1:i0 + 5]]))
        ok(pg.locator(".drop-line:not([hidden])").count() == 0, f"[{tag}] no insertion line: the slot itself is the preview")
        # -- back over his start: nothing shifted, numbers their own
        move(-(pos["y"] - pos["y0"]), 16); settle(); st = pg.evaluate(STATE); c = chip(pg)
        ok(all(r["dy"] == 0 for r in st) and [r["rk"] for r in st] == [r["rk"] for r in before], f"[{tag}] back at his start: nothing shifted, every number its own (chip '{c}')",
           str([(b['rk'], r['rk'], r['dy']) for b, r in zip(before, st) if r['dy'] or b['rk'] != r['rk']][:6]))
        # -- up about 3 rows: the rows above step down one place
        move(-h * 3, 12); settle(); st = pg.evaluate(STATE); c = chip(pg); tgt = target(c)
        good, det = preview(st, tgt) if tgt else (False, c)
        crossed = st[tgt - 1:i0] if tgt else []
        ok(tgt and tgt < i0 and good and all(r["dy"] == h for r in crossed) and [r["rk"] for r in crossed] == [str(k) for k in range(tgt + 1, i0 + 2)],
           f"[{tag}] up: the rows above stepped down by his row with their new numbers, the slot open at #{tgt}", str(det))
        # -- Escape (desktop) / a cancelled touch (phone): everyone glides back, then nothing is left
        if phone: cdp.send("Input.dispatchTouchEvent", {"type": "touchCancel", "touchPoints": []})
        else: pg.keyboard.press("Escape"); pg.mouse.up()
        pg.wait_for_timeout(40); mid = pg.evaluate(STATE)
        if not reduced: ok(any(r["anim"] for r in mid), f"[{tag}] cancel: the rows glide back (not a jump)")
        settle()
        ok(pg.evaluate(ROWS) == before and pg.evaluate(LEFT) == 0, f"[{tag}] cancel: board exactly as before, nothing left (copy, slot, transforms)", str(pg.evaluate(LEFT)))
        # -- release after a live preview: lands where the chip and the slot said
        h = grab(30); move(h * 3, 12); settle(); c = chip(pg); tgt = int(c.split("#")[-1]); did = before[30]["id"]
        up(); pg.wait_for_timeout(900)
        rows = pg.evaluate(ROWS); i = next(k for k, r in enumerate(rows) if r["id"] == did)
        ok(i + 1 == tgt and tgt > 31 and all(r["rk"] == str(k + 1) for k, r in enumerate(rows)) and pg.evaluate(LEFT) == 0,
           f"[{tag}] release: he lands at #{i + 1} (chip and slot said #{tgt}), ranks 1..N, nothing left moving", str(pg.evaluate(LEFT)))
        # -- position tab: over a tier header the slot opens right under it
        if not phone and not reduced:
            pg.click("#pos-chips button:has-text('WR')"); pg.wait_for_timeout(500)
            info = pg.evaluate("""() => { const rows = [...document.querySelectorAll('#rank-body tr')]; const heads = rows.filter(r => r.classList.contains('tier-edit'));
              const hd = heads[3], pl = [...document.querySelectorAll('#rank-body tr.player')]; const idx = pl.findIndex(r => r.compareDocumentPosition(hd) & Node.DOCUMENT_POSITION_PRECEDING) ;
              return { tier: hd.dataset.tier, idx: Math.min(pl.length - 1, idx + 6) }; }""")
            h = grab(info["idx"])
            hy = pg.evaluate(f"(() => {{ const hd = document.querySelector('#rank-body tr.tier-edit[data-tier=\"{info['tier']}\"]'); const r = hd.getBoundingClientRect(); return r.top + r.height / 2; }})()")
            move(hy - pos["y"], 20); settle()
            g = pg.evaluate(f"""() => {{ const hd = document.querySelector('#rank-body tr.tier-edit[data-tier="{info['tier']}"]'), o = document.querySelector('#rank-body tr.drag-origin');
              let n = hd.nextElementSibling; if (n && n.classList.contains('tier-drop')) n = n.nextElementSibling;
              return {{ head: Math.round(hd.getBoundingClientRect().bottom), slot: Math.round(o.getBoundingClientRect().top), mark: hd.classList.contains('drop-before') }}; }}""")
            ok(g["mark"] and abs(g["slot"] - g["head"]) <= 1, f"[{tag}] WR tab: over the tier {info['tier']} header the slot opens right under it", str(g))
            pg.keyboard.press("Escape"); pg.mouse.up(); settle()
            ok(pg.evaluate(LEFT) == 0, f"[{tag}] WR tab: Escape leaves nothing behind")
            pg.click("#pos-chips button:has-text('All')"); pg.wait_for_timeout(400)
        ok(pg.evaluate("document.documentElement.scrollWidth - innerWidth") <= 0, f"[{tag}] no sideways page scroll")
        ok(not errs, f"[{tag}] no page errors", str(errs[:2]))
        ctx.close()
    br.close()
print(f"\n{'All live drag checks passed.' if not failures else str(len(failures)) + ' live drag check(s) failed.'}")
raise SystemExit(1 if failures else 0)
