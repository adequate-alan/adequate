"""Player drawer check (Alan, Oct 5): on desktop/tablet a player opens in a right-side drawer beside the Rankings
board (no backdrop, page stays scrollable and clickable, another player swaps in place, Escape closes, the board's
scroll position never moves); on phones it stays a full-screen modal sheet.

Run from the repo root:  python3 tests/drawer_check.py   (CHROMIUM=/path/to/chromium if needed)
"""
import functools, http.server, os, re, socketserver, sys, threading
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
h = functools.partial(Quiet, directory=ROOT)
srv = socketserver.TCPServer(("127.0.0.1", 0), h); threading.Thread(target=srv.serve_forever, daemon=True).start()
URL = f"http://127.0.0.1:{srv.server_address[1]}/#rankings"
failures = []
def ok(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond: failures.append(msg)

STATE = """() => { const m = document.getElementById('player-modal'), r = m.getBoundingClientRect();
  return { open: m.open, drawer: m.classList.contains('drawer'), modal: m.matches(':modal'), x: r.left, w: r.width, h: r.height,
    y: scrollY, name: (document.getElementById('pm-name') || {}).textContent, back: (document.querySelector('.pm-back') || {}).textContent || '',
    cur: [...document.querySelectorAll('#rank-body tr.pp-current .pl-name')].map(e => e.textContent), locked: document.documentElement.classList.contains('modal-open') }; }"""
CLICK = "i => document.querySelectorAll('#rank-body [data-player]')[i].click()"
NAME = "i => document.querySelectorAll('#rank-body [data-player]')[i].closest('tr').querySelector('.pl-name').textContent"
with sync_playwright() as p:
    kw = {"executable_path": os.environ["CHROMIUM"]} if os.environ.get("CHROMIUM") else {}
    br = p.chromium.launch(**kw); errs = []
    for vw in (1440, 900):
        pg = br.new_page(viewport={"width": vw, "height": 900}); pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.route(re.compile(r"https://(sleepercdn\.com|a\.espncdn\.com|api\.sleeper\.app|api\.github\.com)/.*"), lambda r: r.abort())
        pg.goto(URL); pg.wait_for_timeout(3500)
        pg.evaluate("window.scrollTo(0, 600)"); pg.wait_for_timeout(200)
        first = pg.evaluate(NAME, 20); pg.evaluate(CLICK, 20); pg.wait_for_timeout(1500)
        s = pg.evaluate(STATE)
        ok(s["open"] and s["drawer"] and not s["modal"] and not s["locked"], f"{vw}px: opens as a non-modal drawer, page not scroll-locked")
        top = pg.evaluate("Math.round(document.getElementById('player-modal').getBoundingClientRect().top)")   # from 1280px it starts under the header (H11)
        ok(440 <= s["w"] <= 520 and abs(s["x"] + s["w"] - vw) < 2 and s["h"] + top >= 899 and (top > 0) == (vw >= 1280), f"{vw}px: drawer {s['w']:.0f}px wide, to the bottom of the window, on the right edge")
        # from 1280px the board narrows beside the drawer (H11): the row keeps its place on screen, which can take a few px of scroll
        rowY = "n => Math.round([...document.querySelectorAll('#rank-body tr.player')].find(r => r.querySelector('.pl-name').textContent === n).getBoundingClientRect().top)"
        y0 = s["y"]; r0 = pg.evaluate(rowY, first)
        ok((s["y"] == 600 or vw >= 1280) and s["name"] == first and s["cur"] == [first], f"{vw}px: board scroll kept (600 -> {s['y']}), {first} highlighted on the board")
        second = pg.evaluate(NAME, 24); pg.evaluate(CLICK, 24); pg.wait_for_timeout(600)
        s = pg.evaluate(STATE)
        ok(s["open"] and s["name"] == second and first in s["back"] and s["y"] == y0 and pg.evaluate(rowY, first) == r0 and s["cur"] == [second], f"{vw}px: clicking {second} on the board swaps the drawer in place (back to {first})")
        pg.mouse.move(100, 500); pg.mouse.wheel(0, 500); pg.wait_for_timeout(400)
        ok(pg.evaluate("scrollY") > y0 and pg.evaluate(STATE)["open"], f"{vw}px: the board still scrolls with the drawer open")
        if vw == 1440:
            # Weekly points chart (Alan, Oct 5): week + opponent labels, summary, avg line, BYE/OUT instead of 0.0,
            # projected weeks drawn differently from finals
            pg.click("[data-pp-tab=overview]"); pg.wait_for_timeout(600)
            wk = pg.evaluate("""() => { const c = document.querySelector('#player-body .wk-chart'); if (!c) return null;
              const tips = [...c.querySelectorAll('.hit')].map(h => h.dataset.tip);
              return { tips, xs: [...c.querySelectorAll('.wk-x')].map(t => t.textContent), opp: c.querySelectorAll('.wk-opp').length,
                sum: document.querySelector('#player-body .wk-sum').textContent, avg: !!c.querySelector('line.ref') && !c.querySelector('.ref-label') && !/Season avg/.test(c.textContent),
                fin: c.querySelectorAll('.wk-pt:not(.proj):not(.live)').length, proj: c.querySelectorAll('.wk-pt.proj').length,
                marks: [...c.querySelectorAll('.wk-mark')].map(t => t.textContent) }; }""")
            ok(wk and wk["xs"] and wk["xs"][0] == "W1" and wk["opp"] > 0 and len(wk["tips"]) == len(wk["xs"]), f"Weekly points: one column per week with W# and opponent ({wk and wk['xs']})")
            ok(wk and all(k in wk["sum"] for k in ("Avg", "High", "Low")) and wk["avg"], f"Weekly points: summary '{wk and wk['sum']}' and the dashed season-average line, no in-plot text (Jan 2, 2027)")
            ok(wk and wk["fin"] > 0 and all(("pts" in t) or ("Proj" in t) or ("Bye" in t) or ("OUT" in t) or ("pending" in t) or ("Live" in t) or ("No projection" in t) for t in wk["tips"]), "Weekly points: every week's tooltip says points, projection, Live, Bye or OUT")
            ok(wk and not any(" 0.0 pts" in t and "OUT" in t for t in wk["tips"]) and all(m in ("BYE", "OUT", "—") for m in wk["marks"]), f"Weekly points: missed weeks show BYE/OUT, never 0.0 ({wk and wk['marks']})")
        pg.keyboard.press("Escape"); pg.wait_for_timeout(300)
        s = pg.evaluate(STATE)
        ok(not s["open"] and s["cur"] == [], f"{vw}px: Escape closes the drawer and clears the highlight")
        pg.close()
    # Compare (Alan, Oct 5): temporary board Compare mode + position-aware table
    pg = br.new_page(viewport={"width": 1440, "height": 1000}); pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.route(re.compile(r"https://(sleepercdn\.com|a\.espncdn\.com|api\.sleeper\.app|api\.github\.com)/.*"), lambda r: r.abort())
    pg.goto(URL); pg.wait_for_timeout(3500)
    pg.click("[data-pos=RB]"); pg.wait_for_timeout(400)
    ok(pg.locator("#rank-body .cmp-pick").count() == 0, "Compare: no pick controls during normal browsing")
    pg.evaluate("document.querySelectorAll('#rank-body [data-player]')[0].click()"); pg.wait_for_timeout(1500)
    a_name = pg.inner_text("#pm-name")
    pg.evaluate("window.scrollTo(0, 400)"); pg.wait_for_timeout(200)
    pg.click("[data-pm-compare]"); pg.wait_for_timeout(400)
    ok(pg.is_visible("#cmp-banner") and a_name in pg.inner_text("#cmp-banner") and pg.locator("#rank-body .cmp-pick").count() > 5 and pg.evaluate("scrollY") == 400,
       f"Compare: mode shows a banner for {a_name} and pick circles, scroll kept")
    ok(pg.locator("#pm-pick").count() == 1, "Compare: the drawer's search is still there")
    pg.keyboard.press("Escape"); pg.wait_for_timeout(300)
    ok(not pg.is_visible("#cmp-banner") and pg.evaluate("document.getElementById('player-modal').open") and pg.locator("#rank-body .cmp-pick").count() == 0,
       "Compare: Escape leaves Compare mode first, the drawer stays open")
    pg.click("[data-pm-compare]"); pg.wait_for_timeout(400)
    b_name = pg.locator("#rank-body tr.cmp-row .pl-name").nth(2).inner_text()
    pg.locator("#rank-body tr.cmp-row .pl-name").nth(2).click(); pg.wait_for_timeout(800)
    secs = pg.evaluate("[...document.querySelectorAll('.cmp-sec-h')].map(r => r.textContent)")
    labels = pg.evaluate("[...document.querySelectorAll('.cmp-table th')].map(r => r.textContent)")
    ok(pg.inner_text("#pm-name") == a_name and b_name.split()[-1].upper() in pg.locator(".cmp-head").nth(1).inner_text().upper() and not pg.is_visible("#cmp-banner"),
       f"Compare: clicking {b_name} on the board makes him Player B and opens Compare")
    ok(secs[:2] == ["Value & Production", "Efficiency"] and "Target share" in labels and "Rush attempts / game" in labels and "Snap share" in labels and "Targets" not in labels,
       f"Compare: RB vs RB uses RB usage rows ({secs})")
    pg.click("[data-cmp-lens=usage]"); pg.wait_for_timeout(300)
    ok(pg.evaluate("document.querySelector('.cmp-sec-h').textContent") == "Usage & Role", "Compare: the Usage lens leads with Usage & Role")
    pg.click("[data-pm-swap]"); pg.wait_for_timeout(300)
    ok(pg.inner_text("#pm-name") != a_name and pg.evaluate("document.querySelector('[data-cmp-lens][aria-pressed=true]').dataset.cmpLens") == "usage", "Compare: Swap reverses the players and keeps the lens")
    pg.click("[data-pm-compare]"); pg.wait_for_timeout(300)
    pg.fill("#pm-pick", "Puka"); pg.wait_for_timeout(400)
    pg.click("[data-pm-pick]"); pg.wait_for_timeout(600)
    labels = pg.evaluate("[...document.querySelectorAll('.cmp-table th')].map(r => r.textContent)")
    ok("Opportunities / game" in labels and "Rush attempts / game" not in labels and "Different positions" in pg.inner_text(".cmp"),
       "Compare: RB vs WR (picked by search) falls back to shared metrics")
    ok(pg.locator(".cmp-table td.cmp-win").count() >= 1 and pg.locator(".cmp-sum p").count() >= 1, "Compare: subtle row leaders and a data-based summary")
    pg.close()
    # Injury context (Alan, Oct 5): a game he left early with an injury keeps counting in PPG but is marked everywhere
    pg = br.new_page(viewport={"width": 1440, "height": 1000}); pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.route(re.compile(r"https://(sleepercdn\.com|a\.espncdn\.com|api\.sleeper\.app|api\.github\.com)/.*"), lambda r: r.abort())
    pg.goto(URL); pg.wait_for_timeout(3500)
    hit = pg.evaluate("""async () => { const d = await (await fetch('data/stats/2026.json')).json();
      const board = new Set([...document.querySelectorAll('#rank-body .pl-name')].map(e => e.textContent.trim()));
      for (const [sid, rows] of Object.entries(d.short || {})) { const pl = d.players[sid];
        if (pl && board.has(pl.n) && pl.g.length >= 3) return { name: pl.n, week: rows[0][0], games: pl.g.length }; }
      return null; }""")
    if not hit:
        ok(True, "Injury context: no injury-shortened game for a ranked player in this season's file yet (skipped)")
    else:
        pg.fill("#rank-search", hit["name"]); pg.wait_for_timeout(400)
        pg.evaluate("document.querySelector('#rank-body [data-player]').click()"); pg.wait_for_timeout(1500)
        head = pg.inner_text(".pm-key") + " " + pg.inner_text(".pm-prodrk[aria-label]")   # AM rank + value and ROS PPG in the key figures (Oct 12); PPG, games and the injury note in the FPTS / PPG line under them
        cells = pg.inner_text(".ov-grid"); summ = pg.inner_text(".wk-sum")
        tips = pg.evaluate("[...document.querySelectorAll('.wk-chart .hit')].map(h => h.dataset.tip)")
        ok("injury-shortened" in head and "injury-shortened" in summ and f"{hit['games']} G" in head,
           f"Injury context: {hit['name']} keeps {hit['games']} games in PPG and says one was injury-shortened")
        ok(any(f"Week {hit['week']} " in t and "Left early" in t for t in tips) and pg.locator(".wk-chart .wk-inj").count() >= 1,
           f"Injury context: Weekly Points marks Week {hit['week']} (marker + 'Left early — injury' tooltip)")
        pg.click("[data-pp-tab=log]"); pg.wait_for_timeout(400)
        ok(pg.locator(".gl-table .inj-tag").count() >= 1 and "injury-shortened" in pg.inner_text(".gl-table tfoot"), "Injury context: Game Log tags the game and the footer counts it")
    pg.close()
    # Section row (Alan, Dec 8, audit H11; replaces the Nov 14 scrolling row and its wheel / drag / chevron checks): the
    # drawer shows four leading sections and More at every width, nothing is hidden past an edge, and from 1280px the
    # Rankings board sits beside the drawer instead of under it.
    BAR = """() => { const b = document.querySelector('#player-body .pp-tabs'), m = document.getElementById('player-modal').getBoundingClientRect();
      const sheet = document.querySelector('#player-body .pp-sheet'), scrim = document.querySelector('#player-body .pp-sheet-scrim'), more = b.querySelector('[data-pp-more]');
      const sr = sheet.getBoundingClientRect(), mr = more.getBoundingClientRect(), f = document.activeElement, on = b.querySelector('[aria-selected=true]');
      return { row: [...b.querySelectorAll('[role=tab]')].map(t => t.textContent.trim()), menu: [...sheet.querySelectorAll('[data-pp-tab]')].map(t => t.textContent.trim()),
        over: b.scrollWidth - b.clientWidth, inside: [...b.querySelectorAll('button')].every(x => { const r = x.getBoundingClientRect(); return r.left >= m.left && r.right <= m.right + 0.5; }),
        wrap: !!document.querySelector('#player-body .pp-tabwrap, #player-body .pp-tabnav'), tab: on ? on.dataset.ppTab : '', open: !sheet.hidden,
        sheetIn: sr.left >= m.left && sr.right <= m.right + 0.5 && sr.top >= mr.bottom && sr.bottom <= innerHeight, scrimBg: getComputedStyle(scrim).backgroundColor,
        more: more.textContent.trim(), morePressed: more.getAttribute('aria-pressed'), moreLabel: more.getAttribute('aria-label'), moreExp: more.getAttribute('aria-expanded'),
        current: [...sheet.querySelectorAll('[aria-current=true]')].map(t => t.textContent.trim()), focus: f.dataset.ppTab || f.id || '', focusMore: f === more,
        name: document.getElementById('pm-name').textContent, drawer: document.getElementById('player-modal').open, page: Math.round(scrollY) }; }"""
    SIDE = """() => { const m = document.getElementById('player-modal').getBoundingClientRect(), main = document.querySelector('main.wrap').getBoundingClientRect();
      const mast = document.querySelector('.masthead').getBoundingClientRect(), rail = document.getElementById('rk-rail'), open = document.getElementById('player-modal').open;
      const rows = [...document.querySelectorAll('#rank-body tr.player')], vis = rows.find(r => r.getBoundingClientRect().top > mast.bottom + 60), val = vis.querySelector('td:last-child').getBoundingClientRect();
      const hit = (a, b) => a.left < b.right - 1 && a.right > b.left + 1 && a.top < b.bottom - 1 && a.bottom > b.top + 1;
      const covered = !open ? [] : [...document.querySelectorAll('a[href], button, input, select, [tabindex]')].filter(e => !e.closest('#player-modal') && e.tabIndex >= 0 && !e.disabled && e.getClientRects().length
        && getComputedStyle(e).visibility === 'visible' && hit(e.getBoundingClientRect(), m)).map(e => e.id || e.className || e.tagName);
      return { side: document.body.classList.contains('pp-side'), mainR: Math.round(main.right), mainW: Math.round(main.width), drawerL: Math.round(m.left), drawerT: Math.round(m.top), drawerW: Math.round(m.width),
        mastB: Math.round(mast.bottom), valR: Math.round(val.right), rail: rail ? getComputedStyle(rail).display : 'none', sw: document.documentElement.scrollWidth, iw: innerWidth,
        covered, row: vis.querySelector('.pl-name').textContent, rowY: Math.round(vis.getBoundingClientRect().top), cols: vis.querySelectorAll('td').length,
        trans: getComputedStyle(document.querySelector('main.wrap')).transitionDuration }; }"""
    ALL = ["Overview", "Game Log", "Schedule", "Stats", "Fantasy Performance", "Ranking History", "Trade Value", "Depth Chart", "Practice Report", "Compare"]
    LEAD = ["Overview", "Game Log", "Schedule", "Trade Value"]
    for vw, theme in ((1440, "dark"), (1280, "light"), (1024, "light"), (900, "dark")):
        pg = br.new_page(viewport={"width": vw, "height": 900}); pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.route(re.compile(r"https://(sleepercdn\.com|a\.espncdn\.com|api\.sleeper\.app|api\.github\.com)/.*"), lambda r: r.abort())
        pg.add_init_script(f"try {{ localStorage.setItem('spm_theme', '{theme}'); }} catch (e) {{}}")
        pg.goto(URL); pg.wait_for_timeout(3500)
        pg.evaluate("window.scrollTo(0, 500)"); pg.wait_for_timeout(200)
        T = f"Tabs {vw}px {theme}: "
        before = pg.evaluate(SIDE)
        pg.evaluate(CLICK, 12); pg.wait_for_timeout(1500)
        s = pg.evaluate(BAR); d = pg.evaluate(SIDE)
        ok(s["row"] == LEAD and s["more"] == "More" and sorted(s["row"] + s["menu"]) == sorted(ALL), T + f"four leading sections and More, the other six in its menu ({s['row']} + {len(s['menu'])})")
        ok(s["over"] <= 1 and s["inside"] and not s["wrap"], T + f"the row fits the {d['drawerW']}px drawer: nothing to scroll, no chevrons")
        ok(s["tab"] == "overview" and s["morePressed"] == "false" and not s["open"], T + "Overview is selected, More is closed and not marked")
        if vw >= 1280:
            ok(d["side"] and d["mainR"] <= d["drawerL"] and d["valR"] <= d["drawerL"] and d["sw"] <= d["iw"], T + f"the board sits beside the drawer (board ends at {d['mainR']}, drawer starts at {d['drawerL']}), Value column in view, no sideways scroll")
            ok(d["rail"] == "none" and d["covered"] == [], T + f"the summary rail is hidden and no control that takes keyboard focus is under the drawer ({d['covered'][:3]})")
            ok(d["drawerT"] == d["mastB"], T + f"the drawer starts under the header ({d['drawerT']}px), so the league chip stays clear")
            ok(d["cols"] == before["cols"] and d["row"] == before["row"] and abs(d["rowY"] - before["rowY"]) <= 1, T + f"the same row stays where it was ({before['row']}: {before['rowY']} -> {d['rowY']}px), with every column")
            ok(d["trans"] in ("0s", ""), T + "the board changes width at once, no animation")
        else:
            ok(not d["side"] and d["mainW"] == before["mainW"] and d["drawerT"] == 0, T + "under 1280px the board keeps its width and the drawer lies over it, as before")
        # More opens a menu inside the drawer, with no scrim over the board; Escape closes only the menu
        pg.click("#player-body [data-pp-more]"); pg.wait_for_timeout(350)
        a = pg.evaluate(BAR)
        ok(a["open"] and a["moreExp"] == "true" and a["sheetIn"] and a["scrimBg"] in ("rgba(0, 0, 0, 0)", "transparent"), T + "More opens a menu under the button, inside the drawer, with no scrim")
        ok(a["focus"] == "stats", T + f"the menu takes the focus on its first section ({a['focus']})")
        pg.keyboard.press("ArrowDown"); pg.keyboard.press("ArrowDown"); pg.wait_for_timeout(100)
        ok(pg.evaluate(BAR)["focus"] == "history", T + "arrow keys walk the menu")
        pg.keyboard.press("Escape"); pg.wait_for_timeout(300)
        a = pg.evaluate(BAR)
        ok(not a["open"] and a["drawer"] and a["focusMore"] and a["tab"] == "overview", T + "Escape closes the menu only: the drawer stays, the focus returns to More, nothing was selected")
        # Overview to Practice Report is two clicks, and More says which section is open
        pg.click("#player-body [data-pp-more]"); pg.wait_for_timeout(300); pg.click("#player-body .pp-sheet [data-pp-tab=practice]"); pg.wait_for_timeout(500)
        c = pg.evaluate(BAR)
        ok(c["tab"] == "" and not c["open"] and c["morePressed"] == "true" and "Practice" in c["more"] and "Practice Report" in c["moreLabel"], T + f"Practice Report is two clicks away and More names it ('{c['more']}', {c['moreLabel']})")
        ok(c["over"] <= 1 and c["inside"] and c["focusMore"], T + "the row still fits with the section's name on More, and the focus is on it")
        ok(pg.evaluate("(() => { const p = document.getElementById('pp-panel'), l = document.getElementById(p.getAttribute('aria-labelledby')); return !!l && l.id === 'pp-tab-more' && p.textContent.trim().length > 20; })()"), T + "the section's panel is shown and labelled by More")
        pg.click("#player-body [data-pp-more]"); pg.wait_for_timeout(300)
        c2 = pg.evaluate(BAR)
        ok(c2["current"] == ["Practice Report"] and c2["focus"] == "practice", T + "reopened, the menu marks Practice Report as the open section and starts there")
        pg.keyboard.press("Escape"); pg.wait_for_timeout(250)
        # another player from the board keeps the section
        other = pg.evaluate(NAME, 14); pg.evaluate(CLICK, 14); pg.wait_for_timeout(700)
        e = pg.evaluate(BAR)
        ok(e["name"] == other and "Practice" in e["more"] and e["morePressed"] == "true", T + f"switching to {other} keeps Practice Report open")
        pg.click("#player-body [data-pp-tab=value]"); pg.wait_for_timeout(500)
        g = pg.evaluate(BAR)
        ok(g["tab"] == "value" and g["more"] == "More" and g["morePressed"] == "false", T + "Trade Value is one click, and More goes back to plain More")
        # keyboard: arrows move across the leading sections, Enter selects
        pg.focus("#player-body [role=tab][aria-selected=true]")
        pg.keyboard.press("Home"); pg.wait_for_timeout(100); k0 = pg.evaluate(BAR)["focus"]
        pg.keyboard.press("ArrowRight"); pg.keyboard.press("Enter"); pg.wait_for_timeout(500); k = pg.evaluate(BAR)
        ok(k0 == "pp-tab-overview" or k0 == "overview", T + f"Home focuses Overview ({k0})")
        ok(k["tab"] == "log" and k["focus"] == "log", T + f"arrow then Enter selects Game Log and keeps the focus on it ({k['tab']}, {k['focus']})")
        # the board still scrolls under the pointer, and closing gives it its width back at once
        pg.mouse.move(100, 500); pg.wait_for_timeout(300); y = pg.evaluate("scrollY"); pg.mouse.wheel(0, 400); pg.wait_for_timeout(400)
        ok(pg.evaluate("scrollY") > y, T + "the board still scrolls under the pointer")
        mid = pg.evaluate(SIDE)
        pg.keyboard.press("Escape")
        z = pg.evaluate(SIDE)
        ok(not z["side"] and z["mainW"] == before["mainW"] and z["row"] == mid["row"] and abs(z["rowY"] - mid["rowY"]) <= 1, T + f"closing restores the board at once ({z['mainW']}px wide, {z['row']} stays at {z['rowY']}px)")
        if vw >= 1280:
            pg.evaluate(CLICK, 12); pg.wait_for_timeout(700); pg.click("#tab-trade"); pg.wait_for_timeout(500)
            ok(not pg.evaluate("document.body.classList.contains('pp-side')"), T + "leaving Rankings with the drawer open gives the page its full width back")
        pg.close()
    # touch (tablet drawer): the same row, a tap opens the menu and picks a section
    ctx = br.new_context(viewport={"width": 820, "height": 1100}, has_touch=True); pg = ctx.new_page(); pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.route(re.compile(r"https://(sleepercdn\.com|a\.espncdn\.com|api\.sleeper\.app|api\.github\.com)/.*"), lambda r: r.abort())
    pg.goto(URL); pg.wait_for_timeout(3500)
    pg.evaluate(CLICK, 5); pg.wait_for_timeout(1500)
    t = pg.evaluate(BAR)
    ok(t["row"] == LEAD and t["over"] <= 1 and t["inside"], "Tabs touch 820px: the four sections and More fit without scrolling")
    pg.tap("#player-body [data-pp-more]"); pg.wait_for_timeout(300); pg.tap("#player-body .pp-sheet [data-pp-tab=practice]"); pg.wait_for_timeout(500)
    t = pg.evaluate(BAR)
    ok("Practice" in t["more"] and t["morePressed"] == "true" and not t["open"], "Tabs touch 820px: two taps open Practice Report")
    ctx.close()
    pg = br.new_page(viewport={"width": 390, "height": 844}); pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.route(re.compile(r"https://(sleepercdn\.com|a\.espncdn\.com|api\.sleeper\.app|api\.github\.com)/.*"), lambda r: r.abort())
    pg.goto(URL); pg.wait_for_timeout(3500)
    pg.evaluate(CLICK, 3); pg.wait_for_timeout(1200)
    s = pg.evaluate(STATE)
    ok(s["open"] and not s["drawer"] and s["modal"] and s["w"] == 390, "Phone: full-screen modal sheet")
    ph = pg.evaluate("""() => { const b = document.querySelector('#player-body'); return { wrap: !!b.querySelector('.pp-tabwrap'),
      row: [...b.querySelectorAll('.pp-tabs-phone [data-pp-tab]')].map(e => e.textContent.trim()), more: !!b.querySelector('[data-pp-more]'),
      sheet: [...b.querySelectorAll('.pp-sheet [data-pp-tab]')].map(e => e.textContent.trim()), over: b.querySelector('.pp-tabs').scrollWidth - b.querySelector('.pp-tabs').clientWidth }; }""")
    ok(not ph["wrap"] and ph["more"] and ph["row"] + ph["sheet"] == ALL and ph["over"] <= 1, f"Phone: three sections and More in a row that needs no scrolling, the other seven in the sheet ({ph['row']} + {len(ph['sheet'])})")
    pg.click("[data-pp-more]"); pg.wait_for_timeout(300); pg.click(".pp-sheet [data-pp-tab=practice]"); pg.wait_for_timeout(500)
    ok(pg.evaluate("(document.querySelector('#player-body .pr-wrap, #player-body .pm-body') || {}).id !== undefined") and "Practice" in pg.inner_text("#pp-tab-more"), "Phone: Overview to Practice Report is two taps (More, then the section)")
    pg.keyboard.press("Escape"); pg.wait_for_timeout(300)
    ok(not pg.evaluate(STATE)["open"], "Phone: Escape closes the sheet")
    ok(not errs, f"No page errors {errs[:3]}")
    br.close()
print(f"{len(failures)} check(s) failed." if failures else "All drawer checks passed.")
sys.exit(1 if failures else 0)
