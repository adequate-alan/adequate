#!/usr/bin/env python3
"""The shared UI rules from the 18-point audit stay true (Dec 22; DESIGN.md "Layout", "Shapes" and "Motion").

Synthetic league with 40-character team and manager names; nothing real, nothing published. Measured on the page:
  - phones (320 to 430px): the board, week, Market edge and stat views fit the board's width, and no page scrolls sideways
  - player drawer: the Trade Value tables show all four columns; a long practice status wraps inside its card
  - long names never push a control or a number out of its card, and the full name is one tap away; the team logo stays
    beside a wrapped name
  - with a simulated on-screen keyboard (a fake visualViewport, not an iPhone), the field and the main button of each
    dialog and of Move to rank stay visible; pinch zoom is allowed and switches the adjustment off; fields are 16px and named
  - trade meter: side A and side B differ by at least 3:1 without color, in both themes
  - League settings: groups of at most five, every setting still there; Disconnect and Discard sit apart
  - press: tabs dim without moving, close buttons scale; nothing under reduced motion
  - dialogs and the drawer share one corner and one shadow

Run: python3 tests/ui_consistency_check.py   (CHROMIUM=/path/to/chromium if needed; PART=a, b or c runs one part)
"""
import os, re, sys, json
HERE = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(HERE, "league_hub_check.py"), encoding="utf-8").read()
exec(src.split("failures = []")[0])   # make_league, LEAGUES, sleeper(), serve(), FRIDAY, STATS_FIX

failures = []
def ok(cond, msg, detail=""):
    print(("PASS " if cond else "FAIL ") + msg + ("" if cond or detail == "" else f"  [{detail}]"), flush=True)
    if not cond: failures.append(msg)
PART = os.environ.get("PART", "abc")
TEAM = "The Extraordinarily Long Named Team {:02d}XX"
for L in LEAGUES.values():
    for i, u in enumerate(L["users"]):
        u["metadata"]["team_name"] = TEAM.format(i + 1); u["display_name"] = f"managerwithaverylongsleeperdisplayname{i + 1:02d}"
L1["league"]["name"] = "The Extraordinarily Long Named League 01"

port = serve(); URL = f"http://127.0.0.1:{port}"
PIC = '<svg xmlns="http://www.w3.org/2000/svg" width="100" height="100"><circle cx="50" cy="50" r="40" fill="#789"/></svg>'
FAKE_VV = """(() => { const v = new EventTarget(); Object.assign(v, { height: 0, offsetTop: 0, offsetLeft: 0, scale: 1, kb: 0 });
  Object.defineProperty(v, 'height', { get: () => innerHeight - v.kb }); Object.defineProperty(v, 'width', { get: () => innerWidth });
  Object.defineProperty(window, 'visualViewport', { get: () => v }); window.__vv = v; })()"""
SIDE = "() => document.documentElement.scrollWidth - innerWidth"

with sync_playwright() as p:
    br = p.chromium.launch(**({"executable_path": os.environ["CHROMIUM"]} if os.environ.get("CHROMIUM") else {}))
    errs = []
    def page(w=390, h=844, theme="dark", league=True, vv=False, reduced=False):
        cx = br.new_context(viewport={"width": w, "height": h}, is_mobile=w < 700, has_touch=w < 700, reduced_motion="reduce" if reduced else "no-preference")
        pg = cx.new_page(); pg.set_default_timeout(8000); pg.clock.install(time=FRIDAY)
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.route("**/data/stats/2026.json", lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps(STATS_FIX)))
        pg.route("https://api.sleeper.app/**", sleeper)
        pg.route("https://api.github.com/**", lambda r: r.abort())
        pg.route(re.compile(r"https://(sleepercdn\.com|a\.espncdn\.com)/.*"), lambda r: r.fulfill(status=200, content_type="image/svg+xml", body=PIC))
        pg.route(re.compile(r"https://(fonts\.|use\.typekit|p\.typekit).*"), lambda r: r.abort())
        pg.add_init_script(f"localStorage.setItem('spm_theme', '{theme}')")
        if vv: pg.add_init_script(FAKE_VV)
        pg.goto(URL + "/#rankings"); pg.wait_for_selector("#rank-body tr.player", state="attached"); pg.wait_for_timeout(900)
        if league:
            act(pg, "account"); pg.fill("#sd-username", "tester"); pg.press("#sd-username", "Enter")
            pg.wait_for_selector("#sd-leagues [data-league='L1']"); js(pg, "document.querySelector(\"#sd-leagues [data-league='L1']\").click()", 1500)
            closeall(pg)
        return pg
    def js(pg, s, wait=350): pg.evaluate(s); pg.wait_for_timeout(wait)
    def act(pg, a): js(pg, "() => { const b = document.createElement('button'); b.dataset.act = '%s'; document.getElementById('league-menu').append(b); b.click(); b.remove(); }" % a)
    def tab(pg, t, wait=700): js(pg, f"document.getElementById('tab-{t}').click()", wait)
    def closeall(pg): js(pg, "document.querySelectorAll('dialog[open]').forEach(d => d.close())", 150)
    def sel(pg, i, v): js(pg, "() => { const s = document.getElementById('%s'); s.value = '%s'; s.dispatchEvent(new Event('change', { bubbles: true })); }" % (i, v), 700)

    # ---------- a. phones: every column fits, names stay in their place
    if "a" in PART:
        pg = page(); tab(pg, "rankings")
        FITS = """() => { const b = document.querySelector('#panel-rankings .table-scroll'), R = b.getBoundingClientRect().right;
          return [...document.querySelectorAll('#rank-body td *, #rk-head-row th *')].filter(e => e.getClientRects().length && e.getBoundingClientRect().right > R + .5 && !e.closest('.sr-only')).map(e => e.className + ' ' + Math.round(e.getBoundingClientRect().right - R)).slice(0, 4); }"""
        LOGO = """() => [...document.querySelectorAll('#rank-body tr.player')].filter(tr => { const n = tr.querySelector('.pl-name'), l = tr.querySelector('.pl-tm:not(.nologo)'); if (!n || !l) return false;
          const r = document.createRange(); r.selectNodeContents(n); const q = [...r.getClientRects()].pop(), b = l.getBoundingClientRect(); return b.top >= q.bottom - 3 || b.left < q.right; }).length"""
        for name, change in (("board", None), ("this week", ("rk-week", "4")), ("a finished week", ("rk-week", "3")), ("Market edge", ("rk-sort", "mkbuy")), ("season PPG", ("rk-sort", "ppg"))):
            if name == "Market edge": sel(pg, "rk-week", "")
            if change: sel(pg, *change)
            bad = {}
            for w in (320, 340, 360, 375, 390, 430):
                pg.set_viewport_size({"width": w, "height": 844}); pg.wait_for_timeout(90)
                out, side = pg.evaluate(FITS), pg.evaluate(SIDE)
                if out or side > 0: bad[w] = [out, side]
                if name == "board" and w in (375, 390, 430): ok(pg.evaluate(LOGO) == 0, f"board {w}px: the team logo stays beside every wrapped name")
            ok(not bad, f"{name}: every column fits at 320 to 430px, no sideways scroll", bad)
        sel(pg, "rk-sort", "spam")

        js(pg, "document.querySelectorAll('#rank-body [data-player]')[3].click()", 900)
        for w in (320, 360, 390):
            pg.set_viewport_size({"width": w, "height": 844}); js(pg, "document.querySelector('[data-pp-tab=overview]').click()")
            r = pg.evaluate("""() => { const e = [...document.querySelectorAll('#player-modal .st-badge')].find(x => x.getClientRects().length); if (!e) return null; const t = e.textContent;
              e.textContent = 'On practice report · rest (not injury) · full practice (day not confirmed)'; const b = e.getBoundingClientRect(), q = e.parentElement.getBoundingClientRect(); e.textContent = t; return [b.right <= q.right + .5, e.scrollWidth <= e.clientWidth + 1]; }""")
            ok(r == [True, True], f"drawer {w}px: a long practice status wraps inside its card", r)
            js(pg, "document.querySelector('[data-pp-tab=value]').click()", 500)
            r = pg.evaluate("""() => [...document.querySelectorAll('#player-modal .tv-table')].map(t => { const B = t.closest('.table-scroll, .pm-body').getBoundingClientRect(); return [t.querySelectorAll('thead th').length, [...t.querySelectorAll('th, td, td *')].every(e => !e.getClientRects().length || e.getBoundingClientRect().right <= B.right + .5)]; })""")
            ok(r and all(x == [4, True] for x in r), f"drawer {w}px: Trade Value tables show all four columns", r)
        closeall(pg)

        # nothing with a long name leaves its card, and no number breaks over two lines
        SPILL = """root => { const vis = e => e.getClientRects().length && e.checkVisibility(); const clip = e => { for (let q = e.parentElement; q && q !== document.body; q = q.parentElement) if (/auto|scroll|hidden|clip/.test(getComputedStyle(q).overflowX)) return q.getBoundingClientRect(); return { right: innerWidth }; };
          return [...document.querySelectorAll(root + ' :is(button, b, span, small, h2, h3, td, a)')].filter(e => vis(e) && e.textContent.trim() && !e.closest('.sr-only, svg') && e.getBoundingClientRect().width > 1 && e.getBoundingClientRect().right > Math.max(innerWidth, 0) + .5 && clip(e).right >= innerWidth).map(e => (e.className || e.tagName) + ': ' + e.textContent.slice(0, 24)).slice(0, 4); }"""
        for w in (320, 390):
            pg.set_viewport_size({"width": w, "height": 844}); tab(pg, "league"); js(pg, "document.querySelector('[data-lsub=power]').click()"); js(pg, "document.querySelectorAll('.pr-item .pr-row')[1].click()", 600)
            r = pg.evaluate("""() => { const b = document.querySelector('[data-trade-with]:has(.btn-nm)'); const q = b.getBoundingClientRect(), n = b.querySelector('.btn-nm'); return [q.right <= innerWidth - 8, getComputedStyle(n).textOverflow]; }""")
            ok(r == [True, "ellipsis"], f"Power Rankings {w}px: 'Trade with' keeps inside the card with a 40-character name", r)
            opened = pg.inner_text("#league-body")
            ok(re.search(r"The Extraordinarily Long Named Team \d\dXX", re.sub(r"\s+", " ", opened)), f"Power Rankings {w}px: opening a team shows its full name")
            ok(not pg.evaluate(SPILL, "#league-body") and pg.evaluate(SIDE) <= 0, f"Power Rankings {w}px: nothing leaves the screen", pg.evaluate(SPILL, "#league-body"))
            js(pg, "document.querySelectorAll('.pr-item .pr-row')[1].click()")
            for sub in ("standings", "matchups", "tx", "waivers"):
                js(pg, f"document.querySelector('[data-lsub={sub}]').click()", 700)
                ok(not pg.evaluate(SPILL, "#league-body") and pg.evaluate(SIDE) <= 0, f"League {sub} {w}px: long names push nothing off the screen", pg.evaluate(SPILL, "#league-body"))
                if sub == "tx" and pg.locator("[data-bids]").count():
                    js(pg, "document.querySelector('[data-bids]').click()", 500)
                    r = pg.evaluate("() => { const P = document.querySelector('.bids-panel').getBoundingClientRect(); return [...document.querySelectorAll('.bids-list li > *')].filter(e => e.getBoundingClientRect().right > P.right - 8).length }")
                    ok(r == 0, f"FAAB bids {w}px: names, amounts and results stay inside the dialog", r); closeall(pg)
            tab(pg, "trade")
            js(pg, "() => { const s = document.querySelector('#search-A'); s.value = 'gibbs'; s.dispatchEvent(new Event('input', { bubbles: true })); }", 500); js(pg, "document.querySelector('#results-A button')?.click()", 700)
            r = pg.evaluate("""() => { const t = document.getElementById('total-A'), n = document.createRange(); n.selectNodeContents(t); return [n.getClientRects().length, [...document.querySelectorAll('.side-needs b, .tc-sel, .tc-field .dd-btn')].filter(e => e.getClientRects().length && e.getBoundingClientRect().right > innerWidth - 8).length]; }""")
            ok(r == [1, 0] and not pg.evaluate(SPILL, "#panel-trade"), f"Calculator {w}px: totals stay on one line, manager names and team menus fit", [r, pg.evaluate(SPILL, "#panel-trade")])
            js(pg, "document.querySelector('#panel-trade .remove')?.click()")
        pg.context.close()

    # ---------- b. the on-screen keyboard (simulated)
    if "b" in PART:
        SEEN = """([f, a]) => { const v = window.__vv, inside = e => { if (!e) return null; const r = e.getBoundingClientRect(); return r.top >= v.offsetTop - .5 && r.bottom <= v.offsetTop + v.height + .5; };
          const i = document.querySelector(f), s = getComputedStyle(i); return { field: inside(i), action: inside(document.querySelector(a)), px: parseFloat(s.fontSize), named: !!(i.labels?.length || i.getAttribute('aria-label') || i.getAttribute('aria-labelledby')) }; }"""
        def kb(pg, on): js(pg, "n => 0" if on is None else f"() => {{ __vv.kb = {on}; __vv.dispatchEvent(new Event('resize')); }}", 250)
        def field(pg, name, f, a, w):
            pg.focus(f); kb(pg, 253 if w == 320 else 291); r = pg.evaluate(SEEN, [f, a])
            ok(r["field"] and r["action"], f"{name} {w}px: the field and its button are visible above the keyboard", r)
            ok(r["px"] >= 16 and r["named"], f"{name} {w}px: 16px text and an accessible name", r)
            kb(pg, 0)
        for w, h in ((320, 568), (390, 844)):
            pg = page(w, h, league=False, vv=True)
            if w == 320: ok(not re.search(r"maximum-scale|user-scalable|minimum-scale", pg.get_attribute("meta[name=viewport]", "content")), "pinch zoom is not disabled")
            act(pg, "account"); field(pg, "Sleeper username", "#sd-username", "#sd-find", w)
            if w == 390:
                kb(pg, 291); had = pg.evaluate("document.documentElement.classList.contains('kb')")
                js(pg, "() => { __vv.scale = 1.6; __vv.dispatchEvent(new Event('resize')); }"); z = pg.evaluate("document.documentElement.classList.contains('kb')")
                ok(had and not z, "a pinch-zoomed page is left alone", [had, z]); js(pg, "() => { __vv.scale = 1; }"); kb(pg, 0)
            closeall(pg)
            js(pg, "document.querySelector('#sl-connect').click()"); js(pg, "document.querySelector('#import-dialog [data-src=espn]').click()"); field(pg, "ESPN link", "#im-espn-id", "#im-espn-go", w)
            js(pg, "document.querySelector('#im-espn [data-im-back]').click()"); js(pg, "document.querySelector('#import-dialog [data-src=yahoo]').click()")
            for nm, f in (("League settings page", "#im-settings"), ("Team roster box", "#im-teams textarea"), ("League name", "#im-league-name")): field(pg, nm, f, "#im-paste-go", w)
            closeall(pg)
            js(pg, "document.getElementById('editor-signin').click()"); field(pg, "Editor token", "#signin-token", "#signin-submit", w); closeall(pg)
            pg.evaluate("localStorage.setItem('spm_editor_token', 'test-token')"); pg.reload(); pg.wait_for_selector("#rank-body tr.player", state="attached"); pg.wait_for_timeout(1500)
            if not pg.locator("[data-mv]").count(): js(pg, "document.querySelector('.rk-sum-ed, #ed-top')?.click()", 700)
            js(pg, "() => { const b = document.querySelectorAll('[data-mv]')[7]; b.scrollIntoView({ block: 'end' }); b.click(); }", 400); field(pg, "Move to rank", "#mv-input", "#mv-apply", w)
            pg.context.close()

    # ---------- c. the shared patterns
    if "c" in PART:
        LUM = """() => { const c = document.createElement('canvas').getContext('2d', { willReadFrequently: true }), L = e => { c.fillStyle = getComputedStyle(document.querySelector(e)).backgroundColor; c.fillRect(0, 0, 1, 1); const [r, g, b] = [...c.getImageData(0, 0, 1, 1).data].map(x => (x /= 255) <= .03928 ? x / 12.92 : ((x + .055) / 1.055) ** 2.4); return .2126 * r + .7152 * g + .0722 * b; };
          const a = L('.meter .ma'), b = L('.meter .mb'); return Math.round((Math.max(a, b) + .05) / (Math.min(a, b) + .05) * 100) / 100; }"""
        for th in ("dark", "light"):
            pg = page(1440, 1000, th); tab(pg, "trade")
            for s, q in (("A", "gibbs"), ("B", "chase")):
                pg.fill(f"#search-{s}", q); pg.wait_for_timeout(500); js(pg, f"document.querySelector('#results-{s} button')?.click()", 600)
            c = pg.evaluate(LUM); ok(c >= 3, f"{th}: the trade meter's sides differ by 3:1 in lightness", c)
            ok(pg.locator(".meter-labels .ml-k").count() >= 2 and all(t.strip() for t in pg.locator(".meter-labels .ml-k").all_inner_texts()), f"{th}: both sides of the meter are named in words")
            if th == "light": pg.context.close(); continue
            # press
            tab(pg, "rankings"); box = pg.locator("#tab-league").bounding_box(); PRESSED = "s => { const c = getComputedStyle(document.querySelector(s)); return [parseFloat(c.opacity) < .95, c.transform === 'none' && (c.scale === 'none' || c.scale === '1')]; }"
            pg.mouse.move(box["x"] + 10, box["y"] + 10); pg.mouse.down(); pg.clock.run_for(200); pg.wait_for_timeout(200); r = pg.evaluate(PRESSED, "#tab-league"); pg.mouse.move(2, 2); pg.mouse.up()
            ok(r == [True, True], "a pressed tab dims and does not move", r)
            tab(pg, "rankings"); js(pg, "document.querySelectorAll('#rank-body [data-player]')[3].click()", 700)
            D = "s => { const c = getComputedStyle(document.querySelector(s)); return [c.borderTopLeftRadius, c.boxShadow]; }"
            r = pg.evaluate(D, "#player-modal .pm-panel"); closeall(pg)
            # League settings, destructive actions
            act(pg, "format") if pg.locator("[data-act=format]").count() else js(pg, "document.getElementById('fmt-chip')?.click()")
            pg.context.close()
            pg = page(1440, 1000, league=False); js(pg, "document.getElementById('fmt-chip').click()", 500)
            g = pg.evaluate("() => [...document.querySelectorAll('.fmt-group')].filter(x => x.getClientRects().length).map(x => [x.querySelector('h3').textContent, x.children.length - 1])")
            ok([x[0] for x in g] == ["League", "Starters and bench", "Receiving", "Passing and turnovers"] and all(1 <= x[1] <= 5 for x in g) and sum(x[1] for x in g) == 15, "League settings: four groups of at most five, all 15 settings there", g)
            dlg = pg.evaluate("() => { const c = getComputedStyle(document.querySelector('.fmt-group').closest('dialog')); return [c.borderTopLeftRadius, c.boxShadow]; }")
            ok(dlg[0] == "12px" and dlg[1] != "none", "dialogs use 12px corners and the overlay shadow", dlg); closeall(pg)
            for i in ("signin-dialog", "sleeper-dialog", "import-dialog", "apply-dialog"):
                x = pg.evaluate("i => { const d = document.getElementById(i); d.showModal(); const c = getComputedStyle(d), r = [c.borderTopLeftRadius, c.boxShadow]; d.close(); return r; }", i)
                ok(x == dlg, f"{i} shares the same corners and shadow", x)
            pg.context.close()
        src_html = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
        dis = [m.start() for m in re.finditer(r'data-act="disconnect"', src_html)]
        ok(dis and all("lm-divider" in src_html[max(0, i - 260):i] for i in dis), "Disconnect sits under its own divider in every league menu", len(dis))
        ok(re.search(r"#eb-discard \{[^}]*margin-left: var\(--sp-5\)", src_html), "Discard sits 24px from the ordinary editor buttons")
        pg = page(1440, 1000, league=False, reduced=True); box = pg.locator("#tab-league").bounding_box()
        pg.mouse.move(box["x"] + 10, box["y"] + 10); pg.mouse.down(); pg.wait_for_timeout(200); o = pg.evaluate("getComputedStyle(document.querySelector('#tab-league')).opacity"); pg.mouse.move(2, 2); pg.mouse.up()
        ok(float(o) == 1, "reduced motion: no press effect", o); pg.context.close()

    ok(not errs, "no page errors", errs[:2])
    br.close()
print(f"\n{len(failures)} check(s) failed." if failures else "\nAll UI consistency checks passed.")
sys.exit(1 if failures else 0)
