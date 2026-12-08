"""Visitor editor check (Alan, Dec 8, UI/UX audit H1).

Run from the repo root:  CHROMIUM=/path/to/chromium python3 tests/editor_visitor_check.py

Every desktop visitor used to get the rankings editor (the bar with Save and Cancel, the drag and arrow column, value
buttons), though only Alan can publish. Now, at every width, it shows for a signed-in editor straight away (a saved
token), with ?debug, while the browser holds unsaved or saved edits, or after "Edit rankings", which says the edits are
the visitor's own copy. Checks: a visitor's board at 1440 / 1024 / 390 has no editor chrome and no sideways overflow;
the action in the rail and under the board, with its note; opening it gives the full editor marked "Your copy"; Close
editor puts it away and is offered only while nothing is changed; an edit keeps it across a reload without the click;
Cancel changes then lets it close; a saved token opens it at once on a fresh page; the other board and the production
sorts never offer it; both themes; no page errors. SHOTS=dir saves screenshots.
"""
import os, re, sys, json
HERE = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(HERE, "league_hub_check.py"), encoding="utf-8").read()
exec(src.split("failures = []")[0])   # sleeper(), serve()

failures = []
def ok(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond: failures.append(msg)

STATE = """() => { const vis = e => !!e && !e.hidden && e.getClientRects().length > 0, $ = id => document.getElementById(id);
  return { bar: vis($('editor-bar')), editing: document.body.classList.contains('editing'), handles: document.querySelectorAll('#rank-body .edit-col').length,
    numBtns: document.querySelectorAll('#rank-body .num-btn').length, under: vis($('ed-reveal')), underNote: vis($('ed-reveal')) ? $('ed-reveal-wrap').textContent.replace(/\\s+/g, ' ').trim() : '',
    rail: vis(document.querySelector('#rk-rail [data-ed-reveal]')), railNote: (document.querySelector('#rk-rail .rr-edit') || { textContent: '' }).textContent.replace(/\\s+/g, ' ').trim(),
    who: $('eb-who').textContent, close: vis($('eb-close')), count: $('eb-count').textContent, rows: document.querySelectorAll('#rank-body tr.player').length,
    doc: document.documentElement.scrollWidth - innerWidth, first: [...document.querySelectorAll('#rank-body tr.player .pl-name')].slice(0, 3).map(e => e.textContent.trim()) }; }"""

port = serve()
with sync_playwright() as p:
    br = p.chromium.launch(**({"executable_path": os.environ["CHROMIUM"]} if os.environ.get("CHROMIUM") else {}))
    errs = []
    def page(w=1440, h=900, theme="dark", mobile=False, store=None, query=""):
        ctx = br.new_context(viewport={"width": w, "height": h}, device_scale_factor=1, **({"has_touch": True, "is_mobile": True} if mobile else {}))
        pg = ctx.new_page()
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.route("https://api.sleeper.app/**", sleeper)
        pg.route("https://api.github.com/**", lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps({"login": "tester", "permissions": {"push": True}})))
        pg.route(re.compile(r"https://(sleepercdn\.com|a\.espncdn\.com|fonts\.(googleapis|gstatic)\.com)/.*"), lambda r: r.abort())
        pg.add_init_script(f"if (!sessionStorage.getItem('t')) {{ sessionStorage.setItem('t', '1'); localStorage.clear(); localStorage.setItem('spm_theme', '{theme}'); const s = {json.dumps(store or {})}; for (const k in s) localStorage.setItem(k, s[k]); }}")
        pg.goto(f"http://127.0.0.1:{port}/{query}#rankings"); pg.wait_for_selector("#rank-body tr.player"); pg.wait_for_timeout(1500)
        return pg
    def shot(pg, name):
        if os.environ.get("SHOTS"): os.makedirs(os.environ["SHOTS"], exist_ok=True); pg.screenshot(path=os.path.join(os.environ["SHOTS"], name + ".png"))

    # ---- a visitor: the board alone, at every width ----
    for w, theme, mobile in [(1440, "dark", False), (1440, "light", False), (1024, "dark", False), (768, "light", False), (390, "dark", True)]:
        pg = page(w=w, theme=theme, mobile=mobile); s = pg.evaluate(STATE)
        ok(not s["bar"] and not s["editing"] and s["handles"] == 0 and s["numBtns"] == 0 and s["rows"] > 150 and s["doc"] <= 0, f"{w}px {theme}: a visitor sees the board alone, no editor bar, handles or value buttons ({ {k: s[k] for k in ('bar', 'editing', 'handles', 'numBtns', 'doc')} })")
        ok(s["under"] and "Your own copy" in s["underNote"] and "never the published rankings" in s["underNote"], f"{w}px: Edit rankings sits under the board and says what it does ({s['underNote']!r})")
        if w >= 1280: ok(s["rail"] and "Only the values in this browser change" in s["railNote"], f"{w}px: the rail offers it too, where a desktop visitor sees it ({s['railNote']!r})")
        shot(pg, f"visitor_{w}_{theme}")
        if w != 1440 or theme != "dark": pg.context.close()
        else: desk = pg
    pg = desk
    plain = pg.evaluate(STATE)

    # ---- opening and closing it ----
    pg.click("#rk-rail [data-ed-reveal]"); pg.wait_for_timeout(500); s = pg.evaluate(STATE)
    ok(s["bar"] and s["editing"] and s["handles"] > 150 and s["numBtns"] > 150 and not s["rail"] and not s["under"], f"Edit rankings opens the whole editor ({ {k: s[k] for k in ('bar', 'editing', 'handles', 'numBtns')} })")
    ok(s["who"] == "Your copy · this browser only" and s["close"] and s["count"] == "All saved" and s["first"] == plain["first"], f"the bar says whose board it is and offers Close editor; nothing moved ({s['who']!r})")
    shot(pg, "editor_open_1440_dark")
    pg.click("#eb-close"); pg.wait_for_timeout(400); s = pg.evaluate(STATE)
    ok(not s["bar"] and not s["editing"] and s["handles"] == 0 and s["rail"] and s["first"] == plain["first"], "Close editor puts it away and changes nothing")
    pg.reload(); pg.wait_for_selector("#rank-body tr.player"); pg.wait_for_timeout(1200)
    ok(not pg.evaluate(STATE)["bar"], "closed stays closed across a reload")
    pg.locator("#ed-reveal").scroll_into_view_if_needed(); pg.click("#ed-reveal"); pg.wait_for_timeout(500)
    ok(pg.evaluate(STATE)["bar"], "the action under the board opens it too")
    pg.reload(); pg.wait_for_selector("#rank-body tr.player"); pg.wait_for_timeout(1200)
    ok(pg.evaluate(STATE)["bar"], "once opened it stays open in this tab across a reload")

    # ---- an edit keeps it; Close is offered only while nothing is changed ----
    pg.evaluate("() => window.scrollTo(0, 0)")
    pg.locator("#rank-body tr.player").nth(1).locator("button[data-move='up'], .mv-up, [aria-label*='up' i]").first.click(); pg.wait_for_timeout(500)
    s = pg.evaluate(STATE)
    ok(s["count"].endswith("unsaved") and not s["close"] and s["first"][0] == plain["first"][1], f"a move is an unsaved change and Close editor is gone until it is saved or cancelled ({s['count']!r}, {s['first']})")
    pg.click("#eb-cancel"); pg.wait_for_timeout(500); s = pg.evaluate(STATE)
    ok(s["count"] == "All saved" and s["close"] and s["first"] == plain["first"], "Cancel changes restores the board and Close editor comes back")
    pg.context.close()

    # saved edits from an earlier visit: the editor is there without the click (they'd be invisible otherwise)
    pg = page(); pg.click("#rk-rail [data-ed-reveal]"); pg.wait_for_timeout(400)
    pg.locator("#rank-body tr.player").nth(1).locator("button[data-move='up'], .mv-up, [aria-label*='up' i]").first.click(); pg.wait_for_timeout(400)
    pg.click("#eb-save"); pg.wait_for_timeout(900)
    pg.evaluate("() => sessionStorage.removeItem('spm_edit_reveal')")
    pg.reload(); pg.wait_for_selector("#rank-body tr.player"); pg.wait_for_timeout(1200); s = pg.evaluate(STATE)
    ok(s["bar"] and not s["close"] and s["first"][0] == plain["first"][1], f"edits saved in this browser bring the editor back on their own, and it can't be closed over them ({s['first']})")
    pg.context.close()

    # ---- the owner keeps it immediately; ?debug too ----
    pg = page(store={"spm_editor_token": "ghp_test"}); s = pg.evaluate(STATE)
    tok = pg.evaluate("() => Object.keys(localStorage).filter(k => /token/i.test(k))")
    ok(s["bar"] and s["editing"] and not s["close"] and not s["rail"], f"a signed-in editor has the editor at once, with no Close editor ({ {k: s[k] for k in ('bar', 'editing', 'close', 'who')} }, keys {tok})")
    pg.context.close()
    pg = page(query="?debug"); s = pg.evaluate(STATE)
    ok(s["bar"] and s["editing"], "?debug opens it, as before")
    pg.context.close()

    # ---- views that aren't the editable board never offer it ----
    pg = page()
    pg.evaluate("() => { const s = document.getElementById('rk-sort'); s.value = 'ppg'; s.dispatchEvent(new Event('change', { bubbles: true })); }"); pg.wait_for_timeout(900)
    s = pg.evaluate(STATE)
    ok(not s["under"] and not s["rail"] and not s["bar"], "a production sort has no editor and doesn't offer one")
    pg.context.close()

    ok(not errs, f"no page errors {errs[:3]}")
    br.close()

print(f"\n{len(failures)} check(s) failed." if failures else "\nAll visitor editor checks passed.")
sys.exit(1 if failures else 0)
