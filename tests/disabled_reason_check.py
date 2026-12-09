"""Disabled reason check (Alan, Dec 8, UI/UX audit A1: explain disabled buttons).

Run from the repo root:  CHROMIUM=/path/to/chromium python3 tests/disabled_reason_check.py

Four controls went grey with no reason, and a native disabled button can't be focused or tapped to learn why: Find trades
for this player (drawer, Value tab), Analyze trade on a 4-team trade (Trade History), Add to trade in the drawer, and
Max value difference in the Trade Finder. Now the buttons are aria-disabled (never the disabled attribute): they keep
focus, a click or Enter shows the reason in a line under them (role=status, aria-describedby) and does nothing else; the
greyed Finder field names what controls it. A synthetic league (with one 4-team trade added). Checks: each control, by
click and by keyboard; the action behind it doesn't run; enabled buttons are untouched and still work; the label stays
at 4.5:1 or above in both themes; no page errors.
"""
import os, re, sys, json
HERE = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(HERE, "league_hub_check.py"), encoding="utf-8").read()
exec(src.split("failures = []")[0])   # sleeper(), serve(), LEAGUES

failures = []
def ok(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond: failures.append(msg)

# a four-team trade in League L1 (rosters 3 → 4 → 5 → 6 → 3)
R = LEAGUES["L1"]["rosters"]; ring = [3, 4, 5, 6]
adds = {R[a - 1]["players"][2]: b for a, b in zip(ring, ring[1:] + ring[:1])}
LEAGUES["L1"]["tx"].setdefault(4, []).append({"transaction_id": "L1t4", "type": "trade", "status": "complete", "roster_ids": ring, "leg": 4, "status_updated": NOW - 2 * 86400e3,
    "adds": adds, "drops": {R[a - 1]["players"][2]: a for a in ring}, "draft_picks": [], "waiver_budget": []})

OFF = """sel => { const b = document.querySelector(sel); if (!b) return null; const line = b.getAttribute('aria-describedby') && document.getElementById(b.getAttribute('aria-describedby'));
  return { text: b.textContent.trim(), aria: b.getAttribute('aria-disabled'), native: b.disabled, why: b.dataset.why || '', focusable: b.tabIndex >= 0,
    line: line ? line.textContent : '', role: line ? line.getAttribute('role') : '', shown: !!line && line.getClientRects().length > 0 }; }"""
RATIO = r"""sel => { const el = document.querySelector(sel), cv = document.createElement('canvas'); cv.width = cv.height = 1; const cx = cv.getContext('2d', { willReadFrequently: true });
  const rgba = c => { cx.clearRect(0, 0, 1, 1); cx.fillStyle = '#000'; cx.fillStyle = c; cx.fillRect(0, 0, 1, 1); const d = cx.getImageData(0, 0, 1, 1).data; return [d[0], d[1], d[2], d[3] / 255]; };
  const over = (f, b) => [0, 1, 2].map(i => f[i] * f[3] + b[i] * (1 - f[3])).concat([1]);
  const lum = c => { const f = v => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); }; return 0.2126 * f(c[0]) + 0.7152 * f(c[1]) + 0.0722 * f(c[2]); };
  const chain = []; for (let e = el; e; e = e.parentElement) chain.push(e); let b = [255, 255, 255, 1]; { const c = rgba(getComputedStyle(document.body).backgroundColor); b = over(c, b); }
  for (const e of chain.reverse()) { const c = rgba(getComputedStyle(e).backgroundColor); if (c[3] > 0) b = over(c, b); }
  let f = rgba(getComputedStyle(el).color), op = 1; for (let e = el; e; e = e.parentElement) op *= parseFloat(getComputedStyle(e).opacity); f[3] *= op;
  const c = over(f, b), L1 = lum(c), L2 = lum(b); return Math.round((Math.max(L1, L2) + 0.05) / (Math.min(L1, L2) + 0.05) * 100) / 100; }"""

port = serve()
with sync_playwright() as p:
    br = p.chromium.launch(**({"executable_path": os.environ["CHROMIUM"]} if os.environ.get("CHROMIUM") else {}))
    errs = []
    def page(theme="dark", league=True, w=1440):
        ctx = br.new_context(viewport={"width": w, "height": 1000})
        pg = ctx.new_page(); pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.route("https://api.sleeper.app/**", sleeper)
        pg.route(re.compile(r"https://(sleepercdn\.com|a\.espncdn\.com|fonts\.(googleapis|gstatic)\.com)/.*"), lambda r: r.abort())
        pg.add_init_script(f"if (!sessionStorage.getItem('t')) {{ sessionStorage.setItem('t', '1'); localStorage.clear(); localStorage.setItem('spm_theme', '{theme}'); }}")
        pg.add_init_script("window.__SPM_TF_OPEN = true")   # Trade Finder filters unfolded (H9): this suite drives the controls directly
        pg.goto(f"http://127.0.0.1:{port}/#rankings"); pg.wait_for_selector("#rank-body tr.player"); pg.wait_for_timeout(1500)
        if league:
            pg.evaluate("() => { const b = document.createElement('button'); b.dataset.act = 'account'; document.getElementById('league-menu').append(b); b.click(); b.remove(); }")
            pg.wait_for_timeout(400); pg.fill("#sd-username", "tester"); pg.press("#sd-username", "Enter"); pg.wait_for_timeout(900)
            pg.locator("#sd-leagues [data-league='L1']").click(); pg.wait_for_timeout(3500)
            pg.evaluate("() => document.getElementById('tab-rankings').click()"); pg.wait_for_timeout(600)
        return pg
    drawer = lambda pg, i=0: (pg.evaluate("i => document.querySelectorAll('#rank-body tr.player .pl-name')[i].click()", i), pg.wait_for_timeout(900))
    is_open = lambda pg: pg.evaluate("() => document.getElementById('player-modal').open")

    for theme in ("dark", "light"):
        # ---- no league: the drawer's two Find trades buttons ----
        pg = page(theme, league=False); drawer(pg)
        HEAD = "#player-modal .pm-actions [data-find-trades]"
        s = pg.evaluate(OFF, HEAD)
        ok(s and s["aria"] == "true" and not s["native"] and s["focusable"] and "Connect a league" in s["line"] and s["shown"], f"{theme}: the drawer's Find trades is aria-disabled, focusable, and points to the reason shown beside it ({s})")
        pg.click(HEAD, force=True); pg.wait_for_timeout(300)
        ok(is_open(pg) and pg.evaluate("() => document.getElementById('tab-rankings').getAttribute('aria-selected')") == "true", f"{theme}: clicking it does nothing: the drawer stays, the Trade Finder doesn't open")
        r = pg.evaluate(RATIO, HEAD); ok(r >= 4.5, f"{theme}: its label stays readable ({r}:1)")
        pg.evaluate("() => document.querySelector('#player-modal [data-pp-tab=\"value\"]').click()"); pg.wait_for_timeout(700)
        TV = "#player-modal .tv-find [data-find-trades]"
        s = pg.evaluate(OFF, TV)
        ok(s and s["aria"] == "true" and not s["native"] and s["focusable"] and s["why"] == "Connect a league to find trades." and not s["line"], f"{theme}: Find trades for this player (Value tab) carries its reason and isn't natively disabled ({s})")
        pg.focus(TV); pg.keyboard.press("Enter"); pg.wait_for_timeout(300); s = pg.evaluate(OFF, TV)
        ok(s["line"] == "Connect a league to find trades." and s["role"] == "status" and s["shown"] and is_open(pg), f"{theme}: Enter on it shows the reason in a status line under it and nothing else happens ({s['line']!r})")
        r = pg.evaluate(RATIO, TV); r2 = pg.evaluate(RATIO, "#player-modal .why-line"); ok(r >= 4.5 and r2 >= 4.5, f"{theme}: the label and the reason are at least 4.5:1 ({r}, {r2})")
        if os.environ.get("SHOTS") and theme == "dark": os.makedirs(os.environ["SHOTS"], exist_ok=True); pg.locator("#player-modal").screenshot(path=os.path.join(os.environ["SHOTS"], "value_tab_why.png"))
        # Add to trade: enabled first, then "In trade" with its reason
        ADD = "#player-modal [data-pm-add]"
        s = pg.evaluate(OFF, ADD)
        ok(s["aria"] is None and not s["native"] and s["text"].startswith("Add to trade"), f"{theme}: Add to trade is an ordinary button while he can be added")
        pg.click(ADD); pg.wait_for_timeout(500); s = pg.evaluate(OFF, ADD)
        n1 = pg.evaluate("() => document.querySelectorAll('#panel-trade li.tc-pl').length")
        ok(s["text"] == "In trade" and s["aria"] == "true" and not s["native"] and "already in the trade calculator" in s["why"], f"{theme}: once added it reads In trade and says why it can't be added again ({s['why']!r})")
        # M13: the confirmation is beside the button, inside the drawer, with a way to the calculator; no page toast
        st = pg.evaluate("() => { const a = document.querySelector('#player-modal .pm-added'), t = document.getElementById('toast'), m = document.getElementById('player-modal').getBoundingClientRect(), r = a ? a.getBoundingClientRect() : null; return { txt: a ? a.textContent.replace(/\\s+/g, ' ').trim() : '', role: a && a.getAttribute('role'), toast: !!t && !t.hidden && /added/i.test(t.textContent), inside: !!r && r.left >= m.left && r.right <= m.right + 1 && r.height > 0, link: !!(a && a.querySelector('[data-pm-calc]')) }; }")
        ok(st["txt"].startswith("Added to") and "get" in st["txt"] and st["role"] == "status" and st["link"] and st["inside"] and not st["toast"], f"{theme}: Add to trade confirms in the drawer with Open calculator, no toast under the drawer ({st})")
        pg.click(ADD, force=True); pg.wait_for_timeout(300); s = pg.evaluate(OFF, ADD)
        n2 = pg.evaluate("() => document.querySelectorAll('#panel-trade li.tc-pl').length")
        ok("already in the trade calculator" in s["line"] and n1 == n2 == 1, f"{theme}: clicking it shows the reason and adds nothing ({n1} = {n2})")
        pg.click("#player-modal [data-pm-calc]"); pg.wait_for_timeout(500)
        go = pg.evaluate("() => ({ open: document.getElementById('player-modal').open, tab: document.getElementById('tab-trade').getAttribute('aria-selected'), n: document.querySelectorAll('#panel-trade li.tc-pl').length, focus: document.activeElement && document.activeElement.id })")
        ok(not go["open"] and go["tab"] == "true" and go["n"] == 1 and go["focus"] == "verdict-title", f"{theme}: Open calculator closes the drawer and lands on the calculator with him in the trade ({go})")
        pg.context.close()

    # ---- a league: an owned player's buttons are ordinary; a free agent's Value tab button explains; Trade History; the Finder field ----
    pg = page("dark")
    drawer(pg)
    pg.evaluate("() => document.querySelector('#player-modal [data-pp-tab=\"value\"]').click()"); pg.wait_for_timeout(700)
    s = pg.evaluate(OFF, "#player-modal .tv-find [data-find-trades]")
    ok(s and s["aria"] is None and not s["native"], f"with a league, an owned player's Find trades for this player is an ordinary button ({s})")
    pg.keyboard.press("Escape"); pg.wait_for_timeout(300)
    fa = pg.evaluate("() => { const tr = [...document.querySelectorAll('#rank-body tr.player')].find(tr => tr.querySelector('.own-tag.fa:not(.out)')); if (!tr) return false; tr.querySelector('.pl-name').click(); return true; }")
    pg.wait_for_timeout(900)
    pg.evaluate("() => document.querySelector('#player-modal [data-pp-tab=\"value\"]').click()"); pg.wait_for_timeout(700)
    s = pg.evaluate(OFF, "#player-modal .tv-find [data-find-trades]")
    ok(fa and s and s["aria"] == "true" and "free agent in your league" in s["why"], f"a free agent's button says there is no team to trade with ({s and s['why']!r})")
    pg.keyboard.press("Escape"); pg.wait_for_timeout(300)

    pg.evaluate("() => document.getElementById('tab-league').click()"); pg.wait_for_timeout(700)
    pg.click('[data-lsub="tx"]'); pg.wait_for_timeout(2500)
    older = pg.query_selector("[data-tx-older]")
    if older: older.click(); pg.wait_for_timeout(2500)   # the two-team trade is in an earlier week
    an = pg.evaluate("() => [...document.querySelectorAll('[data-th-analyze]')].map(b => ({ id: b.dataset.thAnalyze, aria: b.getAttribute('aria-disabled'), native: b.disabled, why: b.dataset.why || '' }))")
    four = [a for a in an if a["aria"] == "true"]; two = [a for a in an if a["aria"] is None]
    ok(len(four) == 1 and not four[0]["native"] and "up to three teams" in four[0]["why"] and "has 4" in four[0]["why"] and len(two) >= 1, f"Trade History: the four-team trade's Analyze trade says the calculator takes three teams; the others are ordinary ({an})")
    if four:
        SEL = f'[data-th-analyze="{four[0]["id"]}"]'
        pg.focus(SEL); pg.keyboard.press("Enter"); pg.wait_for_timeout(400); s = pg.evaluate(OFF, SEL)
        ok("up to three teams" in s["line"] and s["shown"] and pg.evaluate("() => document.getElementById('tab-league').getAttribute('aria-selected')") == "true", f"Enter on it shows the reason and stays on Trade History ({s['line']!r})")
        if os.environ.get("SHOTS"): pg.locator(SEL).evaluate("b => b.closest('.th-card, article, li, section').scrollIntoView({ block: 'center' })"); pg.wait_for_timeout(200); pg.screenshot(path=os.path.join(os.environ["SHOTS"], "analyze_why.png"))
    if two:
        pg.click(f'[data-th-analyze="{two[0]["id"]}"]'); pg.wait_for_timeout(900)
        ok(pg.evaluate("() => document.getElementById('tab-trade').getAttribute('aria-selected')") == "true", "an ordinary Analyze trade still opens the calculator")

    pg.evaluate("() => document.getElementById('tab-finder').click()"); pg.wait_for_timeout(1500)
    GAP = "() => { const s = document.getElementById('tf-gap'), w = document.getElementById('tf-gap-why'); return { off: s.disabled, why: w.hidden ? '' : w.textContent, goal: document.getElementById('tf-goal').value, fair: document.getElementById('tf-fair').checked }; }"
    setv = lambda js: (pg.evaluate(js), pg.wait_for_timeout(900))
    setv("() => { const s = document.getElementById('tf-goal'); s.value = 'edge'; s.dispatchEvent(new Event('change', { bubbles: true })); }"); g = pg.evaluate(GAP)
    ok(g["off"] and g["why"] == "Set by the trade goal", f"Trade Finder: with a trade goal, Max value difference says the goal sets it ({g})")
    setv("() => { const s = document.getElementById('tf-goal'); s.value = 'any'; s.dispatchEvent(new Event('change', { bubbles: true })); }"); g = pg.evaluate(GAP)
    ok(not g["off"] and g["why"] == "", f"with goal Any the field is free and the note is gone ({g})")
    setv("() => { const c = document.getElementById('tf-fair'); c.checked = true; c.dispatchEvent(new Event('change', { bubbles: true })); }"); g = pg.evaluate(GAP)
    ok(g["off"] and g["why"] == "Set by Fair trades only", f"with Fair trades only it says so ({g})")
    pg.context.close()

    ok(not errs, f"no page errors {errs[:3]}")
    br.close()

print(f"\n{len(failures)} check(s) failed." if failures else "\nAll disabled reason checks passed.")
sys.exit(1 if failures else 0)
