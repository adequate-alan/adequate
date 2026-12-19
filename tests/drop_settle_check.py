#!/usr/bin/env python3
"""Editor drop settle (Alan, Dec 11, motion audit #11 "drag feedback"): when a dragged row is let go, it glides from
where the floating copy was into its slot and the rows it passed close up (sortMotion, --dur-sort, transform only),
instead of snapping. Real mouse drags on the Rankings board, editor open.

  - right after the release the dropped row is drawn near where it was let go, not already in its slot, and it is
    already the right row in the right DOM place with its new number (order and numbers are final at once);
  - the rows he passed have already stepped aside while dragging (live reordering, Dec 19), his slot open where he
    lands; the commit's redraw continues the glide (no jump back to the slot mid-settle);
  - afterwards no transform or animation is left, ranks run 1..N and he is where the chip said;
  - Escape still cancels with nothing moving; reduced motion: lands in place, no animation.

Run: python3 tests/drop_settle_check.py
"""
import functools, http.server, os, re, socketserver, threading, time
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
srv = socketserver.TCPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=ROOT))
threading.Thread(target=srv.serve_forever, daemon=True).start()
URL = f"http://127.0.0.1:{srv.server_address[1]}/#rankings"
failures = []
def ok(cond, msg, detail=""):
    print(("PASS " if cond else "FAIL ") + msg + ("" if cond or not detail else f"  [{detail}]"))
    if not cond: failures.append(msg)

ROWS = "() => [...document.querySelectorAll('#rank-body tr.player')].map(r => ({ id: r.dataset.id, rk: ((r.querySelector('td.rk .rk-btn') || r.querySelector('td.rk')).firstChild || {}).nodeValue }))"
# from the pointerup on: every frame, where the dropped row is drawn vs its slot (transform included), for 400ms
PROBE = """(did) => { window.__tr = []; document.addEventListener('pointerup', () => { const t0 = performance.now();
  const f = () => { const r = [...document.querySelectorAll('#rank-body tr.player')].find(x => x.dataset.id === did);
    if (r) { const b = r.getBoundingClientRect(), a = r.getAnimations().length; const m = getComputedStyle(r).transform;
      window.__tr.push({ t: Math.round(performance.now() - t0), top: Math.round(b.top), anims: a, moving: m !== 'none', others: [...document.querySelectorAll('#rank-body tr.player')].filter(x => x !== r && x.getAnimations().length).length }); }
    if (performance.now() - t0 < 450) requestAnimationFrame(f); };
  requestAnimationFrame(f); }, { capture: true, once: true }); }"""

with sync_playwright() as p:
    BR = os.environ.get("BROWSER", "chromium")
    br = p.chromium.launch(**({"executable_path": os.environ["CHROMIUM"]} if os.environ.get("CHROMIUM") else {})) if BR == "chromium" else getattr(p, BR).launch()
    print(f"NOTE {br.browser_type.name} {br.version}")
    for theme, reduced in (("dark", False), ("light", False), ("dark", True)):
        tag = f"1440 {theme}{' reduced motion' if reduced else ''}"
        ctx = br.new_context(viewport={"width": 1440, "height": 900}, reduced_motion="reduce" if reduced else "no-preference")
        pg = ctx.new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.add_init_script("window.__SPM_EDITOR_WIDE = true")
        pg.add_init_script(f"if (!sessionStorage.getItem('t')) {{ sessionStorage.setItem('t', '1'); localStorage.clear(); localStorage.setItem('spm_theme', '{theme}'); }}")
        pg.route(re.compile(r"https://(sleepercdn\.com|a\.espncdn\.com|api\.sleeper\.(app|com)|api\.github\.com|fonts\..*|use\.typekit\.net|p\.typekit\.net)/.*"), lambda r: r.abort())
        pg.route(re.compile(r".*/data/market/flock_(sf|ppr)\.json(\?.*)?$"), lambda r: r.abort())
        pg.goto(URL); pg.wait_for_selector("#rank-body tr.player .handle"); pg.wait_for_timeout(2500)
        def grab(idx):
            pg.evaluate(f"document.querySelectorAll('#rank-body tr.player')[{idx}].scrollIntoView({{block: 'center'}})"); pg.wait_for_timeout(200)
            x, y = pg.evaluate(f"(() => {{ const r = document.querySelectorAll('#rank-body tr.player')[{idx}].querySelector('.handle').getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; }})()")
            pg.mouse.move(x, y); pg.mouse.down(); return x, y
        def move(x, y, dy, n):
            for i in range(n): y += dy / n; pg.mouse.move(x, y); time.sleep(0.012)
            return y
        def chip(): return pg.evaluate("() => (document.querySelector('.drag-rk') || {}).textContent || null")

        for label, start, dy in (("down 4 rows, let go between rows", 30, 59 * 4 + 20), ("up 3 rows", 40, -59 * 3 - 20)):
            x, y = grab(start); y = move(x, y, 6, 2); y = move(x, y, dy, 16); pg.wait_for_timeout(120)
            c = chip(); target = int(c.split("#")[-1]); did = pg.evaluate("document.querySelector('.drag-float tr.player').dataset.id")
            ftop = pg.evaluate("() => Math.round(document.querySelector('.drag-float').getBoundingClientRect().top)")
            pg.evaluate(PROBE, did)
            # live reordering (Dec 19): before the release the rows he passed have already stepped aside, and his slot is open there
            live = pg.evaluate("""(did) => { const rs = [...document.querySelectorAll('#rank-body tr.player')];
              const o = rs.find(x => x.dataset.id === did), m = t => new DOMMatrixReadOnly(getComputedStyle(t).transform === 'none' ? undefined : getComputedStyle(t).transform).m42;
              return { moved: rs.filter(x => x !== o && Math.abs(m(x)) >= 1).length, slot: Math.round(m(o)) }; }""", did)
            pg.mouse.up(); pg.wait_for_timeout(900)
            tr = pg.evaluate("window.__tr"); rows = pg.evaluate(ROWS)
            i = next(k for k, r in enumerate(rows) if r["id"] == did)
            slot = tr[-1]["top"] if tr else None
            ok(i + 1 == target and rows[i]["rk"] == str(target) and all(r["rk"] == str(k + 1) for k, r in enumerate(rows)), f"[{tag}] {label}: lands where the chip said (#{target}), ranks 1..N", c)
            if reduced:
                ok(tr and not any(f["anims"] or f["moving"] or f["others"] for f in tr), f"[{tag}] {label}: reduced motion: lands in place, nothing glides", str(tr[:3]))
                ok(tr and abs(tr[0]["top"] - slot) <= 1, f"[{tag}] {label}: reduced motion: first frame in the slot", str((tr[:2], slot)))
            else:
                ok(tr and abs(tr[0]["top"] - ftop) < abs(slot - ftop) and abs(tr[0]["top"] - ftop) <= 12, f"[{tag}] {label}: the first frame draws him where he was let go, not in the slot", str((ftop, slot, tr[:3])))
                ok(live["moved"] >= 3 and abs(live["slot"]) >= 59 * 3 - 2, f"[{tag}] {label}: before the release the rows he passed have stepped aside and his slot is open where he lands", str(live))
                d = [abs(f["top"] - slot) for f in tr]
                ok(all(d[k + 1] <= d[k] + 2 for k in range(len(d) - 1)), f"[{tag}] {label}: he approaches the slot every frame, no jump back through the commit", str([(f['t'], f['top']) for f in tr[:16]]))
                settle = next((f["t"] for f in tr if not f["anims"] and abs(f["top"] - slot) <= 1), None)
                ok(settle is not None and settle <= 320, f"Settle time (advisory: machine speed) [{tag}] {label}: settled within the sort duration ({settle}ms)", str(settle))
            left = pg.evaluate("() => [...document.querySelectorAll('#rank-body tr')].filter(r => r.getAnimations().length || r.style.transform).length")
            ok(left == 0, f"[{tag}] {label}: nothing left moving afterwards", str(left))
        before = pg.evaluate(ROWS)
        x, y = grab(30); y = move(x, y, 6, 2); y = move(x, y, 59 * 3, 10); pg.wait_for_timeout(100)
        pg.keyboard.press("Escape"); pg.mouse.up(); pg.wait_for_timeout(300)
        n = pg.evaluate("() => [...document.querySelectorAll('#rank-body tr')].filter(r => r.getAnimations().length).length")
        ok(pg.evaluate(ROWS) == before and n == 0, f"[{tag}] Escape cancels: board unchanged, nothing glides", str(n))
        ok(not errs, f"[{tag}] no page errors", str(errs[:2]))
        ctx.close()
    br.close()
print(f"\n{'All drop settle checks passed.' if not failures else str(len(failures)) + ' drop settle check(s) failed.'}")
raise SystemExit(1 if failures else 0)
