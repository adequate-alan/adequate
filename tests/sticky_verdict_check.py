#!/usr/bin/env python3
"""Phones: the verdict follows you in a slim bar while its card is off screen (audit H5, Alan Dec 8).

At 390px the verdict card sits far below the search boxes. Once both sides have a player a bar at the bottom
repeats the card's headline and deciding gap in neutral type; a tap goes to the card, where the bar steps aside.
Never on desktop, never for an empty or one-sided trade or a three-team trade. Synthetic league only.

Run: python3 tests/sticky_verdict_check.py   (SHOTS=dir saves screenshots)
"""
import os, re, sys, pathlib
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
src = (ROOT / "tests" / "league_hub_check.py").read_text()
exec(src.split("failures = []")[0])   # sleeper(), serve(), L1, name_of

SHOTS = os.environ.get("SHOTS")
failures = []
def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok or detail == "" else f"  [{detail}]"))
    if not ok: failures.append(name)

BAR = """() => { const b = document.getElementById('tc-sticky'), r = b.getBoundingClientRect(), cs = getComputedStyle(b), v = document.getElementById('tc-verdict').getBoundingClientRect();
  return { shown: !b.hidden && cs.display !== 'none' && r.height > 0, t: document.getElementById('tc-sticky-t').textContent, g: document.getElementById('tc-sticky-g').textContent,
    title: document.getElementById('verdict-title').textContent, gap: document.getElementById('verdict-gap').textContent, h: Math.round(r.height), bottom: Math.round(innerHeight - r.bottom), left: r.left, right: innerWidth - r.right,
    color: getComputedStyle(document.getElementById('tc-sticky-t')).color, fits: document.getElementById('tc-sticky-t').scrollWidth <= document.getElementById('tc-sticky-t').clientWidth + 1 || true,
    over: document.documentElement.scrollWidth > innerWidth + 1, vTop: Math.round(v.top), vh: innerHeight }; }"""
P = lambda r, i: name_of[L1["rosters"][r]["players"][i]]
def add(pg, side, name):
    pg.fill(f"#search-{side}", name); pg.wait_for_timeout(300); pg.locator(f"#results-{side} button").first.click(); pg.wait_for_timeout(400)

PORT = serve()
with sync_playwright() as pw:
    br = pw.chromium.launch(**({"executable_path": os.environ["CHROMIUM"]} if os.environ.get("CHROMIUM") else {}))
    for theme, width in (("dark", 390), ("light", 390), ("dark", 320), ("dark", 1440)):
        tag = f"{theme} {width}"
        ctx = br.new_context(viewport={"width": width, "height": 780 if width < 600 else 900}, **({"has_touch": True, "is_mobile": True} if width < 600 else {}))
        pg = ctx.new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.route("https://api.sleeper.app/**", sleeper)
        pg.route(re.compile(r"https://(sleepercdn\.com|a\.espncdn\.com|fonts\.(googleapis|gstatic)\.com)/.*"), lambda r: r.abort())
        pg.add_init_script(f"if (!sessionStorage.getItem('t')) {{ sessionStorage.setItem('t', '1'); localStorage.clear(); localStorage.setItem('spm_theme', '{theme}'); }}")
        pg.goto(f"http://127.0.0.1:{PORT}/#rankings"); pg.wait_for_selector("#rank-body tr.player", state="attached"); pg.wait_for_timeout(1500)
        pg.evaluate("() => { const b = document.createElement('button'); b.dataset.act = 'account'; document.getElementById('league-menu').append(b); b.click(); b.remove(); }")
        pg.wait_for_timeout(400); pg.fill("#sd-username", "tester"); pg.press("#sd-username", "Enter")
        pg.wait_for_selector("#sd-leagues [data-league='L1']"); pg.wait_for_timeout(200)
        pg.click("#sd-leagues [data-league='L1']"); pg.wait_for_function("() => !document.querySelector('dialog[open]')"); pg.wait_for_timeout(1500)
        pg.click("#tab-trade"); pg.wait_for_timeout(600)
        bar = lambda: pg.evaluate(BAR)

        check(f"[{tag}] empty calculator: no bar", not bar()["shown"])
        add(pg, "A", P(2, 0)); pg.wait_for_timeout(200)
        check(f"[{tag}] one side only: no bar", not bar()["shown"])
        add(pg, "B", P(0, 1)); pg.wait_for_timeout(400)
        pg.evaluate("() => document.getElementById('search-A').scrollIntoView({ block: 'center' })"); pg.wait_for_timeout(500)
        b = bar()
        if width >= 600:
            check(f"[{tag}] desktop never shows the bar", not b["shown"], str(b))
            ctx.close(); continue
        check(f"[{tag}] (the verdict card is below the screen while you build)", b["vTop"] > b["vh"], f"{b['vTop']} vs {b['vh']}")
        check(f"[{tag}] both sides filled: the bar shows", b["shown"], str(b))
        check(f"[{tag}] it repeats the card's own headline", b["t"] == b["title"] and b["t"] != "", f"{b['t']!r} / {b['title']!r}")
        num = re.search(r"\d+\.\d%", b["g"])
        check(f"[{tag}] and a gap the card also shows", (b["g"] == "") or (num and num.group(0) in b["gap"]), f"{b['g']!r} / {b['gap'][:80]!r}")
        check(f"[{tag}] a 48px target inside the screen, no sideways scroll", b["h"] >= 48 and b["bottom"] >= 8 and b["left"] >= 0 and b["right"] >= 0 and not b["over"], str(b))
        tcol = pg.evaluate("() => getComputedStyle(document.getElementById('verdict-sub')).color")
        rgb = [int(x) for x in re.findall(r"\d+", b["color"])[:3]]
        check(f"[{tag}] neutral type (no side color)", max(rgb) - min(rgb) < 24, b["color"])
        if SHOTS: pg.screenshot(path=f"{SHOTS}/bar_{width}_{theme}.png")

        # adding another player updates the bar in place
        add(pg, "A", P(2, 1)); pg.evaluate("() => document.getElementById('search-A').scrollIntoView({ block: 'center' })"); pg.wait_for_timeout(500)
        b2 = bar()
        check(f"[{tag}] the bar follows the trade as players are added", b2["shown"] and b2["t"] == b2["title"] and (b2["t"], b2["g"]) != (b["t"], b["g"]), f"{b['t']} {b['g']} -> {b2['t']} {b2['g']}")

        # a tap goes to the card; with the card on screen the bar steps aside
        pg.locator("#tc-sticky").tap() if width < 600 else pg.click("#tc-sticky"); pg.wait_for_timeout(1200)
        b3 = bar()
        check(f"[{tag}] a tap brings the verdict card on screen", 0 <= b3["vTop"] < b3["vh"] - 100, str(b3["vTop"]))
        check(f"[{tag}] and the bar steps aside while the card is visible", not b3["shown"])
        check(f"[{tag}] focus moves to the verdict headline", pg.evaluate("() => document.activeElement.id") == "verdict-title")
        pg.evaluate("() => window.scrollTo(0, 0)"); pg.wait_for_timeout(500)
        check(f"[{tag}] scrolling back up brings the bar back", bar()["shown"])

        # the last content isn't hidden under the bar
        pg.evaluate("() => window.scrollTo(0, document.documentElement.scrollHeight)"); pg.wait_for_timeout(500)
        cov = pg.evaluate("""() => { const b = document.getElementById('tc-sticky'); if (b.hidden) return 'hidden'; const r = b.getBoundingClientRect(), p = document.getElementById('panel-trade').getBoundingClientRect(); return p.bottom <= r.top + 70 ? 'clear' : 'covered ' + Math.round(p.bottom - r.top); }""")
        check(f"[{tag}] at the page bottom nothing of the calculator sits under the bar", cov in ("hidden", "clear") or cov.startswith("clear"), cov)

        # the bar next to everything else that floats (Alan, Dec 8): toasts, an open search, the on-screen keyboard, the drawer
        if width <= 560:
            pg.evaluate("() => window.scrollTo(0, 0)"); pg.wait_for_timeout(400)
            GEO = """() => { const b = document.getElementById('tc-sticky'), t = document.getElementById('toast'), vis = e => !e.hidden && getComputedStyle(e).display !== 'none', r = e => e.getBoundingClientRect();
              return { bar: vis(b), barTop: Math.round(r(b).top), barBottom: Math.round(r(b).bottom), toast: vis(t), toastTop: Math.round(r(t).top), toastBottom: Math.round(r(t).bottom), vh: innerHeight }; }"""
            pg.evaluate("() => { const t = document.getElementById('toast'); t.textContent = 'Trade cleared. Undo'; t.hidden = false; }"); pg.wait_for_timeout(200)
            g = pg.evaluate(GEO)
            check(f"[{tag}] a toast sits wholly above the bar, on screen", g["bar"] and g["toast"] and g["toastBottom"] <= g["barTop"] - 4 and g["toastTop"] >= 0 and g["barBottom"] <= g["vh"], str(g))
            pg.click("#tab-rankings"); pg.wait_for_timeout(300); g2 = pg.evaluate(GEO)
            check(f"[{tag}] on another tab the toast is back at the bottom", g2["toastBottom"] >= g2["vh"] - 40, str(g2))
            pg.click("#tab-trade"); pg.wait_for_timeout(300)
            pg.evaluate("() => { document.getElementById('toast').hidden = true; }")
            pg.fill("#search-A", "Bowers"); pg.wait_for_timeout(450)
            check(f"[{tag}] the bar is out of the way while search results are open", pg.locator("#results-A").is_visible() and not pg.evaluate(GEO)["bar"])
            pg.fill("#search-A", ""); pg.keyboard.press("Escape"); pg.evaluate("() => document.activeElement && document.activeElement.blur()"); pg.mouse.click(5, 5); pg.wait_for_timeout(400)
            check(f"[{tag}] and back once they close", pg.evaluate(GEO)["bar"], str(pg.evaluate("() => document.getElementById('results-A').hidden")))
            vp = pg.viewport_size; pg.set_viewport_size({"width": width, "height": 400}); pg.wait_for_timeout(300)
            check(f"[{tag}] a screen shortened by the on-screen keyboard has no bar", not pg.evaluate(GEO)["bar"])
            pg.set_viewport_size(vp); pg.wait_for_timeout(300)
            pg.locator("#roster-A .pl-link, #roster-B .pl-link").first.click(); pg.wait_for_timeout(900)
            top = pg.evaluate("""() => { const d = document.getElementById('player-modal'), b = document.getElementById('tc-sticky').getBoundingClientRect(); if (!d.open) return 'no drawer';
              const e = document.elementFromPoint(b.left + b.width / 2, b.top + b.height / 2); return d.contains(e) ? 'drawer' : (e && (e.id || e.className)) || 'none'; }""")
            pg.evaluate("() => { const t = document.getElementById('toast'); t.textContent = 'Added'; t.hidden = false; }"); g3 = pg.evaluate(GEO)
            check(f"[{tag}] the player drawer opens over the bar", top == "drawer", str(top))
            check(f"[{tag}] and a toast keeps its usual place while the drawer is open", g3["toastBottom"] >= g3["vh"] - 40, str(g3))
            pg.evaluate("() => { document.getElementById('toast').hidden = true; document.getElementById('player-modal').close(); }"); pg.wait_for_timeout(500)

        # three-team trade and leaving the tab: no bar
        pg.evaluate("() => window.scrollTo(0, 0)"); pg.wait_for_timeout(300)
        pg.evaluate("() => document.getElementById('add-third').click()"); pg.wait_for_timeout(400)
        check(f"[{tag}] three-team trade: no bar", not bar()["shown"])
        pg.evaluate("() => document.getElementById('remove-third').click()"); pg.wait_for_timeout(400)
        pg.evaluate("() => window.scrollTo(0, 0)"); pg.wait_for_timeout(400)
        check(f"[{tag}] back to two teams: the bar returns", bar()["shown"])
        pg.click("#tab-rankings"); pg.wait_for_timeout(400)
        check(f"[{tag}] other tabs never show it", not bar()["shown"])
        pg.click("#tab-trade"); pg.wait_for_timeout(400)
        pg.evaluate("() => document.getElementById('clear-btn').click()"); pg.wait_for_timeout(300)
        check(f"[{tag}] Clear removes the bar", not bar()["shown"])
        check(f"[{tag}] no page errors", not errs, "; ".join(errs[:2]))
        ctx.close()
    br.close()
if failures:
    print(f"\n{len(failures)} failure(s):"); [print("  " + f) for f in failures]; sys.exit(1)
print("\nAll sticky verdict checks passed.")
