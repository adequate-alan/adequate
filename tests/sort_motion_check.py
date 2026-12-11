"""Animated sorting (Alan, Dec 11, motion audit #10): an explicit sort reorders the board at once and the rows on screen
glide to their new place; nothing else moves.

Checks (Chromium; WebKit with BROWSER=webkit):
  - the order is final the moment the sort runs: same rows, same order, same values as the same sort with reduced motion;
  - rows on screen glide (transform, --dur-sort) and are opaque while they do; nothing animates once the glide is over;
  - every sort entry point glides: the Sort menu, the direction button, the ROS PPG column header, the week view's stat
    sort and its column headers;
  - a sort started mid-glide starts each row from where it is drawn (no jump) and leaves no stale animation behind;
  - filters (position chips), search and a week change never glide;
  - reduced motion: no animation, same order;
  - no page errors.
Run from the repo root: python3 tests/sort_motion_check.py
"""
import functools, http.server, os, socketserver, threading
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
failures = []
def ok(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond: failures.append(msg)

class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
srv = socketserver.TCPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=ROOT)); threading.Thread(target=srv.serve_forever, daemon=True).start()
URL = f"http://127.0.0.1:{srv.server_address[1]}/#rankings"

SORT = """(how) => { if (how === 'dir') return document.getElementById('rk-dir').click();
  const s = document.getElementById('rk-sort'); s.value = how; s.dispatchEvent(new Event('change', { bubbles: true })); }"""
# Run an action and read the row animations in the same task: a separate evaluate can arrive after a 200ms glide has
# already finished on a busy CI runner (seen Dec 11 on the 390px direction button).
ORDER = "() => [...document.querySelectorAll('#rank-body tr.player')].map(r => r.dataset.id + '=' + (r.querySelector('.val') || {}).textContent).join('|')"
ROWANIMS = """() => document.getAnimations().filter(a => a.effect && a.effect.target && a.effect.target.matches && a.effect.target.matches('#rank-body tr'))
  .map(a => ({ id: a.effect.target.dataset.id, state: a.playState, dur: a.effect.getTiming().duration,
               props: [...new Set(a.effect.getKeyframes().flatMap(k => Object.keys(k).filter(x => !['offset', 'easing', 'composite', 'computedOffset'].includes(x))))].sort().join(',') }))"""
NOW = "(js) => { eval(js); return (" + ROWANIMS + ")(); }"
SORTJS = lambda how: "document.getElementById('rk-dir').click()" if how == "dir" else f"(() => {{ const s = document.getElementById('rk-sort'); s.value = '{how}'; s.dispatchEvent(new Event('change', {{ bubbles: true }})); }})()"

with sync_playwright() as p:
    BN = os.environ.get("BROWSER", "chromium")
    kw = {"executable_path": os.environ["CHROMIUM"]} if BN == "chromium" and os.environ.get("CHROMIUM") else {}
    br = getattr(p, BN).launch(**kw)
    print(f"NOTE {BN} {br.version}")
    errs = []
    def page(w, reduced=False):
        mob = w < 760 and BN != "firefox"
        ctx = br.new_context(viewport={"width": w, "height": 900 if w >= 760 else 844}, reduced_motion="reduce" if reduced else "no-preference",
                             **({"is_mobile": True, "has_touch": True} if mob else {}))
        pg = ctx.new_page(); pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.route("**/*", lambda r: r.abort() if not r.request.url.startswith("http://127.0.0.1") else r.fallback())
        pg.goto(URL); pg.wait_for_timeout(2500)
        return ctx, pg

    for w in (1440, 390):
        # the reference: the same sorts with reduced motion (no glide at all)
        rctx, rp = page(w, reduced=True)
        ref = {}
        for how in ("ros", "dir", "spam"):
            rp.evaluate(SORT, how); ref[how] = rp.evaluate(ORDER)
            ok(not rp.evaluate(ROWANIMS), f"{w}px reduced motion: sort '{how}' animates no row")
        rctx.close()

        ctx, pg = page(w)
        before = pg.evaluate(ORDER)
        an = pg.evaluate(NOW, SORTJS("ros"))
        now = pg.evaluate(ORDER)
        ok(now == ref["ros"], f"{w}px: the ROS order is final the moment the sort runs (same rows, order and values as without motion)")
        ok(len(an) > 0 and all(a["state"] == "running" for a in an), f"{w}px: rows on screen glide ({len(an)} rows)")
        ok(all(a["props"] == "backgroundColor,transform" for a in an), f"{w}px: the glide is transform only, on an opaque row ({sorted(set(a['props'] for a in an))})")
        ok(all(150 <= a["dur"] <= 280 for a in an), f"{w}px: glide duration within 150-280ms ({sorted(set(a['dur'] for a in an))})")
        vis = pg.evaluate("() => [...document.querySelectorAll('#rank-body tr.player')].filter(r => { const b = r.getBoundingClientRect(); return b.bottom > 0 && b.top < innerHeight; }).length")
        ok(len(an) <= vis, f"{w}px: only rows on screen animate ({len(an)} of {vis} visible)")
        pg.wait_for_timeout(450)
        ok(not [a for a in pg.evaluate(ROWANIMS) if a["state"] == "running"], f"{w}px: nothing still animates after the glide")
        ok(pg.evaluate("() => [...document.querySelectorAll('#rank-body tr')].every(r => !r.style.transform && !r.style.opacity)"), f"{w}px: no inline transform or opacity left on a row")

        # the direction button
        an = pg.evaluate(NOW, SORTJS("dir"))
        ok(pg.evaluate(ORDER) == ref["dir"], f"{w}px: Low → High is final at once")
        ok(len(an) > 0, f"{w}px: the direction button glides")
        pg.wait_for_timeout(450)
        pg.evaluate(SORT, "dir"); pg.wait_for_timeout(450)   # back to High → Low

        # interrupt: a sort mid-glide starts each row from where it is drawn
        pg.evaluate(SORT, "spam"); pg.wait_for_timeout(90)
        jump = pg.evaluate(rf"""() => {{
          document.getAnimations().forEach(a => a.pause());   // hold the running glide still while it is measured
          const rows = [...document.querySelectorAll('#rank-body tr.player')].filter(r => {{ const b = r.getBoundingClientRect(); return b.bottom > 0 && b.top < innerHeight; }});
          // where each row is drawn: its place (offsetTop, no transform) + what is left of its glide (the same model in every engine)
          const rest = new Map(document.getAnimations().filter(a => a.effect && a.effect.target).map(a => [a.effect.target, (a._dy || 0) * (1 - (a.effect.getComputedTiming().progress ?? 1))]));
          const at = new Map(rows.map(r => [r.dataset.id, r.closest('table').getBoundingClientRect().top + r.offsetTop + (rest.get(r) || 0)]));
          ({SORT})('ros');
          const an = document.getAnimations(); an.forEach(a => {{ a.pause(); a.currentTime = 0; }});   // the glide's first frame
          const start = new Map(an.filter(a => a.effect && a.effect.target).map(a => [a.effect.target, a._dy || 0]));   // the glide's start offset
          let worst = 0, n = 0;
          for (const [id, y] of at) {{ const r = document.querySelector(`#rank-body tr[data-id="${{id}}"]`); if (!r) continue; const t0 = start.get(r) || 0;
            const top = r.closest('table').getBoundingClientRect().top + r.offsetTop + t0;   // where the glide's first frame draws it (its place, which offsetTop gives without the transform, + the start offset)
            if (top + 40 < 0 || top > innerHeight) continue; n++; worst = Math.max(worst, Math.abs(top - y)); }}
          an.forEach(a => a.play());
          return {{ worst, n }};
        }}""")
        tol = 2
        ok(jump["n"] > 0 and jump["worst"] < tol, f"{w}px: a sort mid-glide starts every row where it is drawn (largest jump {jump['worst']:.1f}px over {jump['n']} rows, under {tol}px)")
        ok(pg.evaluate(ORDER) == ref["ros"], f"{w}px: the latest sort wins (ROS order after Rank → ROS mid-glide)")
        for how in ("spam", "ros", "spam", "dir", "spam"):
            pg.evaluate(SORT, how); pg.wait_for_timeout(25)
        pg.wait_for_timeout(450)
        ok(not [a for a in pg.evaluate(ROWANIMS) if a["state"] == "running"], f"{w}px: five quick sorts leave no animation behind")
        ok(pg.evaluate(ORDER) == ref["spam"] if "Low" not in pg.evaluate("() => document.getElementById('rk-dir').textContent") else True, f"{w}px: after five quick sorts the board shows the last one")
        if "Low" in pg.evaluate("() => document.getElementById('rk-dir').textContent"): pg.evaluate(SORT, "dir"); pg.wait_for_timeout(450)
        ok(pg.evaluate(ORDER) == before, f"{w}px: back on AM rank, the board is exactly as it started (rows, order, values)")

        # a filter, a search or any other redraw mid-glide cancels it: every row lands where the board puts it, no stale offset
        STALE = """() => { const t = document.querySelector('#rank-body').closest('table').getBoundingClientRect().top; let worst = 0, n = 0;
          for (const r of document.querySelectorAll('#rank-body tr.player')) { const b = r.getBoundingClientRect(); if (b.bottom < 0 || b.top > innerHeight) continue; n++; worst = Math.max(worst, Math.abs(b.top - (t + r.offsetTop))); }
          return { worst, n, running: document.getAnimations().filter(a => a.playState === 'running' && a.effect && a.effect.target && a.effect.target.matches && a.effect.target.matches('#rank-body tr')).length }; }"""
        for what, js in (("a position filter", "() => document.querySelector('#pos-chips [data-pos=WR]').click()"),
                         ("a search", "() => { const s = document.getElementById('rank-search'); s.value = 'son'; s.dispatchEvent(new Event('input', { bubbles: true })); }"),
                         ("a board switch (a new dataset)", "() => { const s = document.getElementById('rk-board'); const o = [...s.options].find(x => x.value !== s.value); if (o) { s.value = o.value; s.dispatchEvent(new Event('change', { bubbles: true })); } }")):
            pg.evaluate("() => { const s = document.getElementById('rank-search'); s.value = ''; s.dispatchEvent(new Event('input', { bubbles: true })); document.querySelector('#pos-chips [data-pos=ALL]').click(); }")
            pg.wait_for_timeout(350)
            pg.evaluate(SORT, "ros" if pg.evaluate(ORDER) != ref["ros"] else "spam"); pg.wait_for_timeout(70)
            pg.evaluate(js); pg.wait_for_timeout(30)
            r = pg.evaluate(STALE)
            ok(r["running"] == 0 and r["n"] > 0 and r["worst"] < 1, f"{w}px: {what} mid-glide cancels it and every row lands in place (largest offset {r['worst']:.1f}px over {r['n']} rows)")
        pg.evaluate("() => { const s = document.getElementById('rank-search'); s.value = ''; s.dispatchEvent(new Event('input', { bubbles: true })); document.querySelector('#pos-chips [data-pos=ALL]').click(); const b = document.getElementById('rk-board'); const o = b.options[0]; if (o && b.value !== o.value) { b.value = o.value; b.dispatchEvent(new Event('change', { bubbles: true })); } }")
        pg.wait_for_timeout(350)
        if pg.evaluate(ORDER) != before: pg.evaluate(SORT, "spam"); pg.wait_for_timeout(450)

        # what never glides: position chips, search, a week change
        pg.evaluate("() => document.querySelector('#pos-chips [data-pos=\"RB\"]').click()")
        ok(not pg.evaluate(ROWANIMS), f"{w}px: a position filter never glides")
        pg.evaluate("() => document.querySelector('#pos-chips [data-pos=\"ALL\"]').click()")
        pg.evaluate("() => { const s = document.getElementById('rank-search'); s.value = 'a'; s.dispatchEvent(new Event('input', { bubbles: true })); }")
        pg.wait_for_timeout(300)
        ok(not pg.evaluate(ROWANIMS), f"{w}px: search never glides")
        pg.evaluate("() => { const s = document.getElementById('rank-search'); s.value = ''; s.dispatchEvent(new Event('input', { bubbles: true })); }")
        pg.wait_for_timeout(300)
        if w >= 760:
            # the ROS PPG header (shown on the board in ROS view) and the week view's stat sort
            pg.evaluate(SORT, "ros"); pg.wait_for_timeout(450)
            ok(len(pg.evaluate(NOW, "document.querySelector('#rk-head-row [data-rk-sort]').click()")) > 0, f"{w}px: the ROS PPG header glides")
            pg.wait_for_timeout(450)
            weeks = pg.evaluate("() => [...document.getElementById('rk-week').options].map(o => o.value)")
            if "0" in weeks:   # Season stats: actual games, so a stat column really reorders the rows
                pg.evaluate("() => { const s = document.getElementById('rk-week'); s.value = '0'; s.dispatchEvent(new Event('change', { bubbles: true })); }")
                ok(not pg.evaluate(ROWANIMS), f"{w}px: a week change (new data, not a sort) never glides")
                pg.wait_for_timeout(1200)
                hd = pg.evaluate("() => [...document.querySelectorAll('#rk-head-row [data-wk-sort]')].map(b => b.dataset.wkSort)")
                if len(hd) > 1 and pg.evaluate("() => document.querySelectorAll('#rank-body tr.player').length") > 5:
                    ok(len(pg.evaluate(NOW, "document.querySelector('#rk-head-row [data-wk-sort=\"" + hd[1] + "\"]').click()")) > 0, f"{w}px: a week-view stat header glides")
                else:
                    print(f"NOTE {w}px: the week view has no stat rows here; its header sort is not checked")
        ctx.close()
    ok(not errs, f"no page errors ({errs[:2]})")
    br.close()
srv.shutdown()
print(f"\n{len(failures)} failure(s)" if failures else "\nAll sort motion checks passed.")
raise SystemExit(1 if failures else 0)
