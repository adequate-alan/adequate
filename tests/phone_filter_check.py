"""Phone toolbar check: Week, Sort and Show fold behind "Sort & filter" on phones (Alan, Dec 8, UI/UX audit H3).

Run from the repo root:  CHROMIUM=/path/to/chromium python3 tests/phone_filter_check.py

On phones the Rankings toolbar stacked the view switch, the format note, the position chips, Week, Sort, and Search with
Show: the first player started about 440px down. The position chips and the search stay visible; Week, Sort and Show
open from one "Sort & filter" button beside the chips, and a line under it always says what is in effect. The controls
are the same ones shown in place, so nothing is duplicated and folding changes no setting.
Synthetic leagues only (the mock leagues of tests/league_hub_check.py). Checks: closed by default with the first player
higher up; the button opens and closes the same controls (pointer and keyboard, aria-expanded); the summary follows the
sort, the direction, the week and the Show filter, and marks what isn't the default; a setting made while open still
applies when closed; the Picks tab; wider screens never see the button; sampled widths 320 to 1440px, no sideways
overflow; both themes; no page errors. SHOTS=dir saves screenshots.
"""
import os, re, sys, json
HERE = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(HERE, "league_hub_check.py"), encoding="utf-8").read()
exec(src.split("failures = []")[0])   # make_league, LEAGUES, L1, L2, sleeper(), serve()

failures = []
def ok(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond: failures.append(msg)

STATE = """() => { const vis = e => !!e && !e.hidden && getComputedStyle(e).display !== 'none' && e.getClientRects().length > 0;
  const top = e => (vis(e) ? Math.round(e.getBoundingClientRect().top + scrollY) : null), $ = id => document.getElementById(id);
  const row = document.querySelector('#rank-body tr.player'), sum = $('rk-sum');
  return { btn: vis($('rk-more')), open: $('rk-more').getAttribute('aria-expanded'), sum: vis(sum) ? (() => { const c = (sum.querySelector('.rk-sum-t') || sum).cloneNode(true), p = c.querySelector('.rk-sum-pub'); if (p) { if (p.previousSibling && p.previousSibling.nodeType === 3) p.previousSibling.textContent = p.previousSibling.textContent.replace(/ · $/, ''); p.remove(); } return c.textContent; })() : null,
    pub: (sum.querySelector('.rk-sum-pub') || {}).textContent || null, strong: [...sum.querySelectorAll('b')].map(b => b.textContent),
    week: vis($('rk-week-lab')), sort: vis($('rk-sort-lab')), show: vis($('owner-filter-wrap')), search: vis($('rank-search')), chips: vis($('pos-chips')),
    rowTop: row ? top(row) : null, chipsTop: top($('pos-chips')), searchTop: top($('rank-search')), btnTop: top($('rk-more')), btnH: vis($('rk-more')) ? $('rk-more').offsetHeight : 0,
    rows: document.querySelectorAll('#rank-body tr.player').length, head: $('rk-head-row').textContent.replace(/\\s+/g, ' ').trim(),
    doc: document.documentElement.scrollWidth - innerWidth }; }"""
FIT = """() => {
  const b = document.getElementById('rk-more').getBoundingClientRect();
  const chips = [...document.querySelectorAll('#pos-chips button')].map(e => e.getBoundingClientRect());
  return chips.length > 0 && chips.every(c => Math.abs(c.top - b.top) <= 4 && c.right <= b.left && c.left >= 0)
    && b.right <= innerWidth && b.height >= 40;
}"""

SEL = "([id, v]) => { const s = document.getElementById(id); s.value = v; s.dispatchEvent(new Event('change')); }"

port = serve()
with sync_playwright() as p:
    br = p.chromium.launch(**({"executable_path": os.environ["CHROMIUM"]} if os.environ.get("CHROMIUM") else {}))
    errs = []
    def page(w, h=844, theme="dark", league=False, mobile=True):
        ctx = br.new_context(viewport={"width": w, "height": h}, device_scale_factor=1, **({"has_touch": True, "is_mobile": True} if mobile else {}))
        pg = ctx.new_page()
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.clock.install()
        pg.route("https://api.sleeper.app/**", sleeper)
        pg.route(re.compile(r"https://(sleepercdn\.com|a\.espncdn\.com|fonts\.(googleapis|gstatic)\.com)/.*"), lambda r: r.abort())
        pg.add_init_script(f"if (!sessionStorage.getItem('t')) {{ sessionStorage.setItem('t', '1'); localStorage.clear(); localStorage.setItem('spm_theme', '{theme}'); }}")
        pg.goto(f"http://127.0.0.1:{port}/#rankings"); pg.wait_for_selector("#rank-body tr.player"); pg.wait_for_timeout(1500)
        if league:
            pg.evaluate("() => { const b = document.createElement('button'); b.dataset.act = 'account'; document.getElementById('league-menu').append(b); b.click(); b.remove(); }")
            pg.wait_for_timeout(400)
            pg.fill("#sd-username", "tester"); pg.press("#sd-username", "Enter"); pg.wait_for_timeout(800)
            pg.locator("#sd-leagues [data-league='L1']").click(); pg.wait_for_timeout(1800)
            pg.evaluate("() => document.getElementById('tab-rankings').click()"); pg.wait_for_timeout(600)
        return pg
    def sel(pg, id_, v): pg.evaluate(SEL, [id_, v]); pg.wait_for_timeout(350)
    def shot(pg, name):
        if os.environ.get("SHOTS"): os.makedirs(os.environ["SHOTS"], exist_ok=True); pg.screenshot(path=os.path.join(os.environ["SHOTS"], name + ".png"))

    # ---- phone, no league ----
    for w in (430, 414, 320):   # the Board picker keeps its own row, so the button is beside the chips at every phone width (Alan, Dec 8: it wrapped under them at 430px)
        pg = page(w); s = pg.evaluate(STATE)
        ok(s["btn"] and abs(s["btnTop"] - s["chipsTop"]) <= 4, f"{w}px without a league: the button sits on the chips row ({s['btnTop']} / {s['chipsTop']})")
        if w == 430: shot(pg, "phone_closed_430_dark")
        pg.context.close()
    pg = page(390)
    s = pg.evaluate(STATE)
    ok(s["btn"] and s["open"] == "false" and not s["week"] and not s["sort"] and s["chips"] and s["search"], f"390px: Week and Sort are folded, the chips, the button and the search show ({s})")
    ok(s["sum"] == "Full season · AM Rank" and not s["strong"], f"the line under the chips says what is in effect ({s['sum']!r})")
    ok(abs(s["btnTop"] - s["chipsTop"]) <= 4 and s["btnH"] >= 40, f"the button sits on the chips row and is at least 40px tall ({s['btnTop']} / {s['chipsTop']}, {s['btnH']}px)")
    ok(s["rowTop"] - s["chipsTop"] <= 150, f"the first player starts within 150px of the chips ({s['rowTop'] - s['chipsTop']}px)")
    closed_top, n0, head0 = s["rowTop"], s["rows"], s["head"]
    shot(pg, "phone_closed_390_dark")
    pg.tap("#rk-more"); pg.wait_for_timeout(250)
    s = pg.evaluate(STATE)
    ok(s["open"] == "true" and s["week"] and s["sort"] and s["rowTop"] > closed_top + 30, f"a tap opens Week and Sort in place ({s['rowTop']} vs {closed_top})")
    ok(pg.evaluate("() => { const b = document.getElementById('rk-more'), w = document.getElementById('rk-sort-wrap'); return !!(b.compareDocumentPosition(w) & Node.DOCUMENT_POSITION_FOLLOWING) && b.getAttribute('aria-controls').split(' ').every(id => document.getElementById(id)); }"),
       "the controls come after the button in the page order, and aria-controls names them")
    shot(pg, "phone_open_390_dark")
    sel(pg, "rk-sort", "ppg")
    s = pg.evaluate(STATE)
    ok(s["sum"] == "Full season · Season PPG" and s["strong"] == ["Season PPG"] and "PPG" in s["head"], f"choosing a sort updates the line and marks it as not the default ({s['sum']!r}, {s['strong']})")
    pg.tap("#rk-more"); pg.wait_for_timeout(250)
    s = pg.evaluate(STATE)
    ok(s["open"] == "false" and not s["sort"] and "PPG" in s["head"] and s["sum"] == "Full season · Season PPG", "closing keeps the chosen sort applied and still named")
    pg.focus("#rk-more"); pg.keyboard.press("Enter"); pg.wait_for_timeout(250)
    ok(pg.evaluate(STATE)["open"] == "true", "the keyboard opens it too")
    pg.click("#rk-dir"); pg.wait_for_timeout(300)
    ok(pg.evaluate(STATE)["sum"] == "Full season · Season PPG, low to high", "a flipped direction is named")
    pg.click("#rk-dir"); pg.wait_for_timeout(300)
    sel(pg, "rk-sort", "recent")
    ok(re.fullmatch(r"Full season · Last \d+ PPG", pg.evaluate(STATE)["sum"] or ""), f"Recent PPG names its game count ({pg.evaluate(STATE)['sum']!r})")
    sel(pg, "rk-sort", "spam")
    s = pg.evaluate(STATE)
    ok(s["sum"] == "Full season · AM Rank" and not s["strong"] and s["head"] == head0 and s["rows"] == n0, "back on AM Rank the line and the board are as they started")
    wk = pg.evaluate("() => [...document.getElementById('rk-week').options].map(o => o.value).find(v => v && v !== '0')")
    if wk:
        sel(pg, "rk-week", wk)
        s = pg.evaluate(STATE)
        ok(s["sum"].startswith(f"Week {wk} · ") and f"Week {wk}" in s["strong"][0], f"a Week view is named and marked ({s['sum']!r})")
        sel(pg, "rk-week", "")
    pg.keyboard.press("Escape")
    pg.tap("#rk-more"); pg.wait_for_timeout(200)
    if pg.query_selector('#pos-chips button[data-pos="PICK"]'):
        pg.tap('#pos-chips button[data-pos="PICK"]'); pg.wait_for_timeout(300)
        s = pg.evaluate(STATE)
        ok(not s["btn"] and s["sum"] is None, "the Picks tab has nothing to fold: no button, no line")
        pg.tap('#pos-chips button[data-pos="ALL"]'); pg.wait_for_timeout(300)
    pg.reload(); pg.wait_for_selector("#rank-body tr.player"); pg.wait_for_timeout(1200)
    ok(pg.evaluate(STATE)["open"] == "false", "a reload opens folded")
    pg.context.close()

    # ---- phone, league: Show folds too ----
    pg = page(390, theme="light", league=True)
    s = pg.evaluate(STATE)
    ok(s["btn"] and not s["show"] and not s["week"] and s["sum"] == "Full season · AM Rank · All players", f"with a league Show is folded too and named in the line ({s['sum']!r})")
    ok(s["pub"] and s["pub"].startswith("Updated "), f"with a league the line ends with the board's Updated date (header line hidden; tests/last_updated_check.py checks the date) ({s['pub']!r})")
    shot(pg, "phone_closed_league_390_light")
    pg.tap("#rk-more"); pg.wait_for_timeout(250)
    ok(pg.evaluate(STATE)["show"], "opening shows the Show filter")
    sel(pg, "owner-filter", "mine")
    s = pg.evaluate(STATE)
    ok(s["strong"] and s["sum"].endswith(s["strong"][-1]) and s["sum"] != "Full season · AM Rank · All players" and 0 < s["rows"] < 60, f"filtering to my team is named and marked ({s['sum']!r}, {s['rows']} rows)")
    pg.tap("#rk-more"); pg.wait_for_timeout(250)
    s2 = pg.evaluate(STATE)
    ok(not s2["show"] and s2["rows"] == s["rows"] and s2["sum"] == s["sum"], "folded, the filter still applies and the line still says so")
    shot(pg, "phone_filtered_league_390_light")
    pg.context.close()

    # ---- a long line, the narrowest phone: nothing in effect is cut off; the button counts what changed; opening and closing keeps every choice ----
    FULL = """() => { const $ = id => document.getElementById(id), sum = $('rk-sum'), b = $('rk-more'), n = b.querySelector('.rk-more-n'), r = b.getBoundingClientRect(), sr = sum.getBoundingClientRect();
      const lh = parseFloat(getComputedStyle(sum).lineHeight) || 14, hit = (x, y) => { const e = document.elementFromPoint(x, y); return !!e && (e === b || b.contains(e)); };
      return { cut: sum.scrollWidth > sum.clientWidth + 1 || getComputedStyle(sum).textOverflow === 'ellipsis' || getComputedStyle(sum).whiteSpace === 'nowrap', lines: Math.round(sr.height / lh),
        inside: [...sum.querySelectorAll('b')].every(x => { const q = x.getBoundingClientRect(); return q.left >= 0 && q.right <= innerWidth + 0.5 && q.height > 0; }), right: Math.round(sr.right), vw: innerWidth,
        badge: n && !n.hidden ? n.textContent : null, aria: b.getAttribute('aria-label'), h: Math.round(r.height), 
        vals: { week: $('rk-week').value, sort: $('rk-sort').value, wsort: ($('rk-wsort') || {}).value, dir: $('rk-dir').textContent, show: $('owner-filter').value, q: $('rank-search').value,
          pos: document.querySelector('#pos-chips [aria-pressed=true]').dataset.pos } }; }"""
    for w in (320, 360, 390):
        pg = page(w, theme="dark", league=True)
        f = pg.evaluate(FULL)
        ok(f["badge"] is None and f["aria"] == "Sort & filter" and f["h"] >= 40 and pg.evaluate("() => document.getElementById('rk-more').offsetWidth") >= (64 if w <= 350 else 88), f"{w}px: the button is a comfortable touch target ({f['h']}px tall) and shows no count at the defaults")
        pg.tap("#rk-more"); pg.wait_for_timeout(250)
        sel(pg, "rk-sort", "ppg"); pg.click("#rk-dir"); pg.wait_for_timeout(300); sel(pg, "owner-filter", "mine")
        pg.tap('#pos-chips button[data-pos="RB"]'); pg.wait_for_timeout(300); pg.fill("#rank-search", "a"); pg.wait_for_timeout(350)
        before = pg.evaluate(FULL); s_open = pg.evaluate(STATE)
        pg.tap("#rk-more"); pg.wait_for_timeout(250)
        f = pg.evaluate(FULL); s = pg.evaluate(STATE)
        ok(s["open"] == "false" and not f["cut"] and f["inside"] and f["right"] <= f["vw"] and s["doc"] <= 0 and len(s["strong"]) == 2,
           f"{w}px: a long line is shown in full on {f['lines']} line(s), nothing cut off ({s['sum']!r})")
        ok(pg.evaluate(FIT), f"{w}px: with the active-count badge, all chips and the button fit without overlap")
        ok(f["badge"] == "2" and f["aria"] == "Sort & filter, 2 changed from the default", f"{w}px: folded, the button itself counts the choices that aren't the default ({f['badge']!r}, {f['aria']!r})")
        ok(f["vals"] == before["vals"] and s["rows"] == s_open["rows"] and s["sum"] == s_open["sum"], f"{w}px: closing keeps the sort, direction, Show, position and search ({f['vals']})")
        pg.tap("#rk-more"); pg.wait_for_timeout(250)
        f2 = pg.evaluate(FULL); s2 = pg.evaluate(STATE)
        ok(s2["open"] == "true" and f2["vals"] == before["vals"] and s2["rows"] == s_open["rows"], f"{w}px: opening again shows the same choices, nothing reset")
        shot(pg, f"phone_long_{w}_dark")
        pg.context.close()

    # ---- sampled widths ----
    for w in (320, 360, 375, 414, 560):
        pg = page(w, theme="dark" if w % 40 else "light")
        s = pg.evaluate(STATE)
        ok(s["btn"] and not s["week"] and s["doc"] <= 0 and s["sum"] == "Full season · AM Rank", f"{w}px: folded, no sideways overflow ({s['btnTop']} / {s['chipsTop']}, doc {s['doc']})")
        ok(pg.evaluate(FIT) and pg.evaluate("() => document.getElementById('rk-more').getAttribute('aria-label')") == "Sort & filter", f"{w}px: the button stays on the chips' row, named Sort & filter ({s['btnTop']} / {s['chipsTop']})")
        pg.tap("#rk-more"); pg.wait_for_timeout(200)
        ok(pg.evaluate(STATE)["doc"] <= 0 and pg.evaluate(STATE)["week"], f"{w}px: open, no sideways overflow")
        pg.context.close()
    for w in (561, 768, 1440):
        pg = page(w, h=900, mobile=False)
        s = pg.evaluate(STATE)
        ok(not s["btn"] and s["sum"] is None and s["week"] and s["sort"] and s["doc"] <= 0, f"{w}px: no button or line, Week and Sort always show")
        pg.context.close()

    ok(not errs, f"no page errors{': ' + '; '.join(errs[:3]) if errs else ''}")
    br.close()

print(f"\n{len(failures)} check(s) failed." if failures else "\nAll phone toolbar checks passed.")
sys.exit(1 if failures else 0)
