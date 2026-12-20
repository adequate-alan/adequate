#!/usr/bin/env python3
"""The ten motion patterns (Alan, Dec 18, 2026; DESIGN.md "Ten motion patterns"). For each, the state is final at once and
the motion is presentation only:

  1  theme wipe: a toggle click reveals the new theme from the toggle (theme-wipe), another tab's change crossfades,
     reduced motion switches at once, rapid clicks end on the saved theme with the classes cleared;
  2  odometer: a changed trade total rolls in digit columns over the figure, aria-hidden, the figure's text final;
  3  verdict decode: only when a trade first gets a verdict; the heading's text is the verdict at once, the copy is
     aria-hidden, names and digits never scramble, it ends by itself, a later verdict change doesn't decode;
  4  drag lift (existing behaviour): the grabbed copy floats with a shadow over a faded placeholder, the grab point stays
     under the pointer, the board is unchanged until the drop, Escape cancels;
  5  portrait fan-out: Power Rankings stars spread on hover / focus / open without moving anything around them;
  6  toast stack: an earlier message steps back into the stack and its Undo still works; hovering opens the stack;
  7  swipe Remove (touch): a left swipe reveals Remove without removing; a tap on it removes; vertical drags scroll;
  8  checkmark draw: covered with the real refresh states in tests/refresh_feedback_check.py;
  9  offer depth: the Trade Finder idea whose Details opened comes forward, the rest recede, nothing is removed;
  10 remove collapse: × removes at once (sides, totals) while an inert copy fades and the gap closes; Undo restores.
Reduced motion: none of the movement runs. Both themes, 1440 / 390 / 320. Synthetic league only.

Run: python3 tests/motion_patterns_check.py   (CHROMIUM=/path/to/chromium if needed)
"""
import os, re, json
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
src = open(os.path.join(ROOT, "tests", "league_hub_check.py")).read()
exec(src.split("failures = []")[0])   # sleeper(), serve(), L1

failures = []
def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok or detail == "" else f"  [{detail}]"))
    if not ok: failures.append(name)

PORT = serve()
BLOCK = re.compile(r"https://(sleepercdn\.com|a\.espncdn\.com|fonts\.(googleapis|gstatic)\.com|use\.typekit\.net|p\.typekit\.net|api\.github\.com)/.*")

def page(br, width, theme, reduced=False, touch=False, hash_="trade", league=False):
    ctx = br.new_context(viewport={"width": width, "height": 900}, reduced_motion="reduce" if reduced else "no-preference",
                         **({"has_touch": True, "is_mobile": True} if touch else {}))
    pg = ctx.new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.route("https://api.sleeper.app/**", sleeper); pg.route(BLOCK, lambda r: r.abort())
    pg.add_init_script("window.__SPM_EDITOR_WIDE = true; if (!sessionStorage.getItem('t')) { sessionStorage.setItem('t', '1'); localStorage.clear(); localStorage.setItem('spm_theme', '%s'); }" % theme)
    pg.goto(f"http://127.0.0.1:{PORT}/#{hash_}"); pg.wait_for_selector("#rank-body tr.player", state="attached"); pg.wait_for_timeout(1500)
    if league:
        pg.evaluate("() => { const b = document.createElement('button'); b.dataset.act = 'account'; document.getElementById('league-menu').append(b); b.click(); b.remove(); }")
        pg.wait_for_timeout(400); pg.fill("#sd-username", "tester"); pg.press("#sd-username", "Enter")
        pg.wait_for_selector("#sd-leagues [data-league='L1']"); pg.wait_for_timeout(200)
        pg.click("#sd-leagues [data-league='L1']"); pg.wait_for_function("() => !document.querySelector('dialog[open]')"); pg.wait_for_timeout(1500)
    return ctx, pg, errs

def add(pg, side, name, wait=300):
    pg.fill(f"#search-{side}", name); pg.wait_for_timeout(350); pg.locator(f"#results-{side} button").first.click(); pg.wait_for_timeout(wait)
rows = lambda pg, s: pg.evaluate(f"() => [...document.querySelectorAll('#roster-{s} li.tc-pl .tc-pl-name')].map(x => x.textContent)")
DEC = """() => { const o = document.querySelector('.vd-dec'), h = document.getElementById('verdict-title'); if (!o) return null;
  const t = h.textContent, cells = [...o.children];
  return { hidden: o.getAttribute('aria-hidden'), title: t, scr: cells.filter(c => c.classList.contains('vd-x')).map(c => c.textContent),
           kept: cells.filter(c => !c.classList.contains('vd-x')).map(c => c.textContent).join(''), real: t.replace(/\\s+/g, '') }; }"""

def touch_swipe(pg, cdp, x, y, dx, dy, steps=8):
    cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": x, "y": y}]})
    for i in range(1, steps + 1):
        cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [{"x": x + dx * i / steps, "y": y + dy * i / steps}]}); pg.wait_for_timeout(16)
    cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []}); pg.wait_for_timeout(260)

with sync_playwright() as pw:
    br = pw.chromium.launch(**({"executable_path": os.environ["CHROMIUM"]} if os.environ.get("CHROMIUM") else {}))
    print(f"NOTE {br.browser_type.name} {br.version}")

    # ---------- 1 theme wipe ----------
    for width, theme in ((1440, "dark"), (390, "light")):
        tag = f"theme {width} {theme}"
        ctx, pg, errs = page(br, width, theme, hash_="rankings")
        pg.click("#theme-toggle"); pg.wait_for_timeout(60)
        cls = pg.evaluate("document.documentElement.className")
        check(f"[{tag}] a toggle click wipes from the toggle", "theme-wipe" in cls and "theme-vt" in cls, cls)
        want = "light" if theme == "dark" else "dark"
        # The View Transition applies the theme in its update callback, one frame after the old snapshot is taken;
        # under CI load that frame can come later than the 60ms above. "At once" means the theme flips when the wipe
        # starts, not when it ends: wait for the flip (bounded by the wipe's own 480ms) and require the wipe still on.
        flip = pg.evaluate("""want => new Promise(res => { const t0 = performance.now(), r = document.documentElement;
          (function f() { const ok = r.getAttribute('data-theme') === want;
            if (ok || performance.now() - t0 > 480) res({ ok, wipe: r.classList.contains('theme-wipe') }); else requestAnimationFrame(f); })(); })""", want)
        check(f"[{tag}] the theme itself is switched at once", flip["ok"] and flip["wipe"], flip)
        pg.wait_for_timeout(700)
        check(f"[{tag}] the wipe ends clean and the theme is saved", not re.search(r"theme-(wipe|vt|switching)", pg.evaluate("document.documentElement.className")) and pg.evaluate("localStorage.getItem('spm_theme')") == want)
        pg.evaluate("() => window.dispatchEvent(new StorageEvent('storage', { key: 'spm_theme', newValue: '%s' }))" % theme); pg.wait_for_timeout(40)
        cls = pg.evaluate("document.documentElement.className")
        check(f"[{tag}] another tab's switch crossfades (no wipe)", "theme-vt" in cls and "theme-wipe" not in cls, cls)
        pg.wait_for_timeout(500)
        pg.evaluate("() => { for (let i = 0; i < 5; i++) document.getElementById('theme-toggle').click(); }"); pg.wait_for_timeout(900)
        check(f"[{tag}] rapid clicks: the last one wins, classes cleared", pg.evaluate("document.documentElement.getAttribute('data-theme')") == want == pg.evaluate("localStorage.getItem('spm_theme')")
              and not re.search(r"theme-(wipe|vt|switching)", pg.evaluate("document.documentElement.className")))
        check(f"[{tag}] no page errors", not errs, str(errs[:2])); ctx.close()
    ctx, pg, errs = page(br, 1440, "dark", reduced=True, hash_="rankings")
    pg.click("#theme-toggle"); pg.wait_for_timeout(30)
    check("[theme reduced motion] switches at once, no View Transition", pg.evaluate("document.documentElement.getAttribute('data-theme')") == "light" and "theme-vt" not in pg.evaluate("document.documentElement.className"))
    ctx.close()

    # ---------- 2, 3, 6, 10 trade calculator ----------
    for width, theme, reduced in ((1440, "dark", False), (390, "light", False), (320, "dark", False), (1440, "light", True)):
        tag = f"trade {width} {theme}{' reduced' if reduced else ''}"
        ctx, pg, errs = page(br, width, theme, reduced=reduced)
        add(pg, "A", "Chuba Hubbard")
        check(f"[{tag}] one side only: no decode", pg.evaluate(DEC) is None)
        add(pg, "B", "Brock Purdy", wait=40)
        d = pg.evaluate(DEC)
        if reduced: check(f"[{tag}] reduced motion: the verdict never decodes", d is None, str(d))
        else:
            check(f"[{tag}] the first verdict decodes over the heading, aria-hidden", d and d["hidden"] == "true" and len(d["scr"]) > 0, str(d))
            check(f"[{tag}] the heading's own text is the verdict at once", d and d["title"] not in ("One-sided so far", "Build a trade") and len(d["title"]) > 3, str(d))
            check(f"[{tag}] digits and signs never scramble", d and not any(re.search(r"\d", c) for c in d["scr"]) and all(ch in d["real"] for ch in d["kept"]), str(d))
        pg.wait_for_timeout(600)
        check(f"[{tag}] the decode ends by itself", pg.evaluate(DEC) is None and not pg.evaluate("document.querySelector('.vd-decoding')"))
        t0 = pg.text_content("#total-A")
        add(pg, "A", "Dak Prescott", wait=60)
        check(f"[{tag}] a verdict that changes while editing doesn't decode", pg.evaluate(DEC) is None)
        col = pg.evaluate("() => { const o = document.querySelector('.side-total .num-roll'); return o ? { cols: o.querySelectorAll('.nr-c').length, hidden: o.getAttribute('aria-hidden'), w: o.getBoundingClientRect().width } : null; }")
        real = pg.text_content("#total-A")
        if reduced: check(f"[{tag}] reduced motion: totals never roll", col is None, str(col))
        else: check(f"[{tag}] the changed total rolls in digit columns, aria-hidden, over a final figure", col and col["cols"] >= 1 and col["hidden"] == "true" and real != t0, str((col, t0, real)))
        pg.wait_for_timeout(500)
        check(f"[{tag}] nothing left rolling", not pg.evaluate("document.querySelector('.num-roll, .num-rolling')"))
        # 10 remove collapse + 6 toast stack
        before = rows(pg, "A"); tA = pg.text_content("#total-A")
        pg.locator("#roster-A li.tc-pl").first.locator("button.remove").click(); pg.wait_for_timeout(30)
        after = rows(pg, "A"); g = pg.evaluate("() => { const g = document.querySelector('.tc-ghost'); return g ? { hidden: g.getAttribute('aria-hidden'), inert: g.inert, ids: g.querySelectorAll('[id], [data-id]').length } : null; }")
        check(f"[{tag}] × removes him at once (rows, total)", len(after) == len(before) - 1 and pg.text_content("#total-A") != tA, str((before, after)))
        if reduced: check(f"[{tag}] reduced motion: no collapse copy", g is None, str(g))
        else: check(f"[{tag}] an inert, aria-hidden copy fades where he was", g and g["hidden"] == "true" and g["inert"] and g["ids"] == 0, str(g))
        check(f"[{tag}] the toast offers Undo", "Removed" in pg.text_content("#toast") and pg.locator("#toast .toast-act").count() == 1)
        pg.wait_for_timeout(400)
        check(f"[{tag}] the collapse copy is gone after it closes", not pg.evaluate("document.querySelector('.tc-ghost')"))
        first = before[0]
        pg.locator("#roster-B li.tc-pl").first.locator("button.remove").click(); pg.wait_for_timeout(300)
        st = pg.evaluate("() => ({ olds: [...document.querySelectorAll('.toast-old')].map(o => ({ t: o.textContent, act: !!o.querySelector('.toast-act') })), front: document.getElementById('toast').textContent })")
        check(f"[{tag}] a second message: the first steps back into the stack with its Undo", len(st["olds"]) == 1 and first in st["olds"][0]["t"] and st["olds"][0]["act"] and "Removed" in st["front"], str(st))
        if not reduced:
            pg.hover("#toast"); pg.wait_for_timeout(300)
            geo = pg.evaluate("() => { const o = document.querySelector('.toast-old').getBoundingClientRect(), f = document.getElementById('toast').getBoundingClientRect(); return { gap: f.top - o.bottom, open: document.documentElement.classList.contains('toast-open') }; }")
            check(f"[{tag}] hovering opens the stack: the earlier message stands above, readable", geo["open"] and geo["gap"] >= 2, str(geo))
            pg.mouse.move(5, 5); pg.wait_for_timeout(300)
            check(f"[{tag}] moving away closes it", not pg.evaluate("document.documentElement.classList.contains('toast-open')"))
        # the earlier Undo still works (and still refuses to overwrite a newer trade)
        pg.evaluate("() => document.querySelector('.toast-old .toast-act').click()"); pg.wait_for_timeout(200)
        check(f"[{tag}] the earlier Undo still answers (the trade changed since, so it says so)", "changed since" in pg.text_content("#toast") and first not in rows(pg, "A"), pg.text_content("#toast"))
        # undo mid-collapse restores the right entry
        pg.wait_for_timeout(300); b0 = rows(pg, "A")
        pg.locator("#roster-A li.tc-pl").first.locator("button.remove").click(); pg.wait_for_timeout(40)
        pg.locator("#toast .toast-act").click(); pg.wait_for_timeout(60)
        check(f"[{tag}] Undo mid-collapse puts him back in his place and ends the collapse", rows(pg, "A") == b0 and not pg.evaluate("document.querySelector('.tc-ghost')"), str((b0, rows(pg, "A"))))
        # regression (CI, Dec 18): a toast hidden and emptied from outside the manager, then replaced, must never take
        # the #toast live region with it when its own timer runs out
        pg.wait_for_timeout(8500); add(pg, "A", "Chuba Hubbard"); add(pg, "B", "Brock Purdy")
        pg.evaluate("() => { const t = document.getElementById('toast'); t.textContent = ''; t.hidden = true; }")
        pg.evaluate("() => document.querySelector('.roster li.tc-pl button.remove').dispatchEvent(new MouseEvent('click', { bubbles: true, detail: 1 }))"); pg.wait_for_timeout(400)
        pg.evaluate("() => { const t = document.getElementById('toast'); t.textContent = ''; t.hidden = true; }")
        pg.evaluate("() => document.querySelector('.roster li.tc-pl button.remove').dispatchEvent(new MouseEvent('click', { bubbles: true, detail: 1 }))"); pg.wait_for_timeout(8600)
        check(f"[{tag}] the #toast live region survives an outside reset and later timers", pg.evaluate("!!document.getElementById('toast')"))
        check(f"[{tag}] no sideways page scroll", pg.evaluate("document.documentElement.scrollWidth - innerWidth") <= 0)
        check(f"[{tag}] no page errors", not errs, str(errs[:2])); ctx.close()

    # ---------- 7 swipe to reveal Remove (touch) ----------
    for width, theme in ((390, "dark"), (320, "light")):
        tag = f"swipe {width} {theme}"
        ctx, pg, errs = page(br, width, theme, touch=True)
        add(pg, "A", "Chuba Hubbard"); add(pg, "A", "Dak Prescott"); add(pg, "B", "Brock Purdy")
        cdp = ctx.new_cdp_session(pg)
        li = pg.locator("#roster-A li.tc-pl").first; li.scroll_into_view_if_needed(); pg.wait_for_timeout(200)
        bb = li.bounding_box(); x, y = bb["x"] + bb["width"] * .6, bb["y"] + bb["height"] / 2
        n0 = rows(pg, "A")
        touch_swipe(pg, cdp, x, y, 0, -120)
        check(f"[{tag}] a vertical drag doesn't open the row", pg.locator("#roster-A li.tc-sw-on").count() == 0 and rows(pg, "A") == n0)
        bb = li.bounding_box(); x, y = bb["x"] + bb["width"] * .6, bb["y"] + bb["height"] / 2
        touch_swipe(pg, cdp, x, y, 70, 0)
        check(f"[{tag}] a swipe right does nothing (back gesture)", pg.locator("#roster-A li.tc-sw-on").count() == 0)
        touch_swipe(pg, cdp, x, y, -30, 0)
        check(f"[{tag}] a short swipe left snaps closed", pg.locator("#roster-A li.tc-sw-on").count() == 0 and rows(pg, "A") == n0)
        touch_swipe(pg, cdp, x, y, -80, 0)
        o = pg.evaluate("() => { const l = document.querySelector('#roster-A li.tc-sw-on'); if (!l) return null; const a = l.querySelector('.tc-sw-act').getBoundingClientRect(), r = l.getBoundingClientRect(); return { sw: l.style.getPropertyValue('--sw'), inside: a.right <= r.right + 1 && a.left >= r.left, w: a.width, h: a.height, aria: l.querySelector('.tc-sw-act').getAttribute('aria-hidden') }; }")
        check(f"[{tag}] a swipe past half snaps open and reveals Remove, nothing removed yet", o and o["sw"] == "-84px" and o["inside"] and rows(pg, "A") == n0, str(o))
        check(f"[{tag}] the revealed action is a fair touch target, hidden from assistive tech (× stays)", o and o["w"] >= 44 and o["h"] >= 32 and o["aria"] == "true" and pg.locator("#roster-A li.tc-pl button.remove").count() == len(n0), str(o))
        pg.locator("#roster-A li.tc-sw-on .tc-sw-act").tap(); pg.wait_for_timeout(250)
        check(f"[{tag}] a tap on Remove removes him (with Undo)", len(rows(pg, "A")) == len(n0) - 1 and "Removed" in pg.text_content("#toast"), str(rows(pg, "A")))
        check(f"[{tag}] focus isn't moved to the toast on touch", pg.evaluate("document.activeElement.className") != "toast-act")
        check(f"[{tag}] no page errors", not errs, str(errs[:2])); ctx.close()

    # ---------- 5 fan-out, 9 offer depth (league) ----------
    for width, theme, reduced in ((1100, "dark", False), (390, "light", False), (1100, "light", True)):
        tag = f"league {width} {theme}{' reduced' if reduced else ''}"
        ctx, pg, errs = page(br, width, theme, reduced=reduced, hash_="rankings", league=True)
        pg.click("#tab-league"); pg.wait_for_timeout(600); pg.click("[data-lsub=power]"); pg.wait_for_timeout(800)
        FAN = """() => { const r = document.querySelector('.pr-row'), f = [...r.querySelectorAll('.pr-star-faces .face')].map(x => x.getBoundingClientRect()); const n = r.querySelector('.pr-star-names').getBoundingClientRect(), s = r.querySelector('.pr-stars').getBoundingClientRect();
          return { n: f.length, gaps: f.slice(1).map((b, i) => Math.round(b.left - f[i].right)), right: Math.round(f.length ? f[f.length - 1].right : 0), box: [Math.round(s.left), Math.round(s.width)], vis: f.length && f[0].width > 0 }; }"""
        if pg.evaluate("!!document.querySelector('.pr-row .pr-star-faces .face') && document.querySelector('.pr-row .pr-star-faces .face').getBoundingClientRect().width > 0"):
            a = pg.evaluate(FAN)
            check(f"[{tag}] at rest the portraits overlap", a["n"] < 2 or all(g < 0 for g in a["gaps"]), str(a))
            if width > 600: pg.hover(".pr-row")
            else: pg.locator(".pr-row").first.click()
            pg.wait_for_timeout(300); b = pg.evaluate(FAN)
            check(f"[{tag}] {'hover' if width > 600 else 'opening the team'} spreads them to readable spacing", b["n"] < 2 or all(g >= 2 for g in b["gaps"]), str(b))
            check(f"[{tag}] nothing around them moves (their room was already reserved)", a["box"] == b["box"] and a["right"] == b["right"], str((a, b)))
            if width > 600:
                pg.mouse.move(2, 2); pg.wait_for_timeout(300)
                check(f"[{tag}] they close up again when the pointer leaves", pg.evaluate(FAN)["gaps"] == a["gaps"])
                pg.focus(".pr-row"); pg.keyboard.press("Shift+Tab"); pg.keyboard.press("Tab"); pg.wait_for_timeout(300)
                check(f"[{tag}] keyboard focus spreads them too", all(g >= 2 for g in pg.evaluate(FAN)["gaps"]) or pg.evaluate(FAN)["n"] < 2)
        else: print(f"NOTE [{tag}] portraits hidden at this width (names shown instead)")
        # offer depth
        pg.goto(f"http://127.0.0.1:{PORT}/#finder"); pg.wait_for_selector("#tf-body .tf-card"); pg.wait_for_timeout(1200)
        pg.evaluate("() => { const t = document.getElementById('toast'); if (t) t.hidden = true; }")
        n = pg.locator("#tf-body .tf-list > .tf-card").count()
        btns = pg.locator("#tf-body [data-tf-full]")
        if btns.count() >= 2:
            pg.evaluate("() => { window.__tfA = 0; const o = Element.prototype.animate; Element.prototype.animate = function (k, t) { if (this.classList && this.classList.contains('tf-card')) window.__tfA++; return o.call(this, k, t); }; }")   # counted when started: a slow box can finish a 180ms ease before a poll
            btns.nth(1).click(); pg.wait_for_timeout(40)
            s = pg.evaluate("() => { const c = [...document.querySelectorAll('#tf-body .tf-list > .tf-card')]; return { front: c.filter(x => x.classList.contains('tf-front')).length, back: c.filter(x => x.classList.contains('tf-back')).length, n: c.length, anim: window.__tfA > 0, openFront: c.findIndex(x => x.classList.contains('tf-front')) === 1 && c[1].classList.contains('open') }; }")
            check(f"[{tag}] the opened idea comes forward, the rest recede, all stay listed", s["front"] == 1 and s["back"] == s["n"] - 1 and s["n"] == n and s["openFront"], str(s))
            check(f"[{tag}] {'reduced motion: no easing' if reduced else 'only the depth change eases'}", s["anim"] == (not reduced), str(s))
            check(f"[{tag}] focus stays on the Details button", pg.evaluate("document.activeElement.matches('[data-tf-full]')"))
            pg.wait_for_timeout(300)
            pg.locator("#tf-body [data-tf-full]").nth(1).click(); pg.wait_for_timeout(300)
            check(f"[{tag}] hiding its Details brings the list back level", pg.locator("#tf-body .tf-card.tf-front, #tf-body .tf-card.tf-back").count() == 0)
        else: check(f"[{tag}] Trade Finder has ideas to compare", False, str(n))
        check(f"[{tag}] no page errors", not errs, str(errs[:2])); ctx.close()

    # ---------- 4 drag lift (editor) ----------
    for reduced in (False, True):
        tag = f"drag 1440{' reduced' if reduced else ''}"
        ctx, pg, errs = page(br, 1440, "dark", reduced=reduced, hash_="rankings")
        pg.wait_for_selector("#rank-body tr.player .handle")
        ids0 = pg.evaluate("() => [...document.querySelectorAll('#rank-body tr.player')].slice(0, 12).map(r => r.dataset.id)")
        h = pg.locator("#rank-body tr.player").nth(3).locator(".handle"); h.scroll_into_view_if_needed(); bb = h.bounding_box()
        x, y = bb["x"] + bb["width"] / 2, bb["y"] + bb["height"] / 2
        pg.mouse.move(x, y); pg.mouse.down(); pg.mouse.move(x, y + 12); pg.mouse.move(x, y + 30); pg.wait_for_timeout(200)
        f = pg.evaluate("() => { const f = document.querySelector('.drag-float'); return f ? { shadow: getComputedStyle(f).boxShadow, scale: getComputedStyle(f).scale, origin: !!document.querySelector('#rank-body tr.drag-origin') } : null; }")
        check(f"[{tag}] the grabbed copy floats with a shadow over a faded placeholder, unscaled (the grab point stays put)", f and f["shadow"] not in ("", "none") and f["scale"] in ("none", "1") and f["origin"], str(f))
        check(f"[{tag}] nothing on the board moved yet", pg.evaluate("() => [...document.querySelectorAll('#rank-body tr.player')].slice(0, 12).map(r => r.dataset.id)") == ids0)
        pg.keyboard.press("Escape"); pg.mouse.up(); pg.wait_for_timeout(300)
        check(f"[{tag}] Escape cancels: same order, no copy left", pg.evaluate("() => [...document.querySelectorAll('#rank-body tr.player')].slice(0, 12).map(r => r.dataset.id)") == ids0 and not pg.evaluate("document.querySelector('.drag-float')"))
        check(f"[{tag}] no page errors", not errs, str(errs[:2])); ctx.close()
    br.close()

print("\n" + (f"{len(failures)} motion pattern check(s) FAILED" if failures else "All motion pattern checks passed."))
raise SystemExit(1 if failures else 0)
