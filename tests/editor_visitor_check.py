"""Visitor editor check (Alan, Dec 8, UI/UX audit H1).

Run from the repo root:  CHROMIUM=/path/to/chromium python3 tests/editor_visitor_check.py

Every desktop visitor used to get the rankings editor (the bar with Save and Cancel, the drag and arrow column, value
buttons), though only Alan can publish. Now, at every width, it shows for a signed-in editor straight away (a saved
token), with ?debug, while the browser holds unsaved or saved edits, or after "Edit rankings", which says the edits are
the visitor's own copy. Checks: a visitor's board at 1440 / 1024 / 390 has no editor chrome and no sideways overflow;
the action in the rail and under the board, with its note; opening it gives the full editor marked "Your copy"; Close
editor puts it away and is offered only while nothing is changed; an edit keeps it across a reload without the click;
Cancel changes then lets it close; a saved token opens it at once on a fresh page; the other board and the production
sorts never offer it; below 1280px a quiet link by the controls (in the summary line on phones, costing no height);
opening and closing keep the board, position, search, league and the row on screen; sign-in and sign-out keep local
edits, a token without write access is refused and nothing is written without GitHub's permission; both themes; no page errors. SHOTS=dir saves screenshots.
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
    errs = []; GH = {"push": True, "writes": []}
    def page(w=1440, h=900, theme="dark", mobile=False, store=None, query=""):
        ctx = br.new_context(viewport={"width": w, "height": h}, device_scale_factor=1, **({"has_touch": True, "is_mobile": True} if mobile else {}))
        pg = ctx.new_page()
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.route("https://api.sleeper.app/**", sleeper)
        def gh(r):
            if r.request.method != "GET": GH["writes"].append(r.request.method + " " + r.request.url.split("api.github.com")[1]); return r.fulfill(status=403, content_type="application/json", body=json.dumps({"message": "Resource not accessible by personal access token"}))
            r.fulfill(status=200, content_type="application/json", body=json.dumps({"login": "tester", "permissions": {"push": GH["push"]}}))
        pg.route("https://api.github.com/**", gh)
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
        top = pg.evaluate("""() => { const vis = e => !!e && e.getClientRects().length > 0, a = document.querySelector('#ed-top [data-ed-reveal]'), b = document.querySelector('#rk-sum [data-ed-reveal]'), e = vis(a) ? a : vis(b) ? b : null;
          if (!e) return null; const r = e.getBoundingClientRect(), t = document.querySelector('#rank-body tr.player').getBoundingClientRect(); return { where: e.closest('[id]').id, y: Math.round(r.bottom), board: Math.round(t.top), text: e.textContent, inView: r.bottom < innerHeight }; }""")
        if w < 1280: ok(top and top["text"] == "Edit rankings" and top["y"] <= top["board"] and top["inView"] and top["where"] == ("rk-sum" if w <= 560 else "ed-top"), f"{w}px: a quiet Edit rankings sits by the controls, above the board, without scrolling ({top})")
        else: ok(top is None, f"{w}px: no extra link by the controls where the rail already offers it")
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

    # ---- phones and tablets: the link by the controls opens it; the board loses no height to it ----
    pg = page(w=390, h=844, mobile=True)
    y0 = pg.evaluate("() => Math.round(document.querySelector('#rank-body tr.player').getBoundingClientRect().top)")
    pg.evaluate("() => { document.querySelector('#rk-sum .rk-sum-ed').remove(); }")
    y1 = pg.evaluate("() => Math.round(document.querySelector('#rank-body tr.player').getBoundingClientRect().top)")
    ok(y0 == y1, f"390px: the link shares the summary line, so the first row is no lower with it ({y0} vs {y1})")
    pg.context.close()
    pg = page(w=390, h=844, mobile=True)
    pg.tap("#rk-sum [data-ed-reveal]"); pg.wait_for_timeout(500); s = pg.evaluate(STATE)
    ok(s["bar"] and s["editing"] and s["close"], "390px: tapping it opens the editor, with Close editor")
    pg.context.close()
    pg = page(w=768, theme="light"); pg.click("#ed-top [data-ed-reveal]"); pg.wait_for_timeout(500)
    ok(pg.evaluate(STATE)["bar"] and not pg.evaluate("() => document.getElementById('ed-top').getClientRects().length > 0"), "768px: the link by the controls opens the editor and goes away")
    pg.context.close()

    # ---- opening and closing keeps the board, filters, search, scroll position and league ----
    pg = page()
    pg.evaluate("() => { const b = document.createElement('button'); b.dataset.act = 'account'; document.getElementById('league-menu').append(b); b.click(); b.remove(); }")
    pg.wait_for_timeout(400); pg.fill("#sd-username", "tester"); pg.press("#sd-username", "Enter"); pg.wait_for_timeout(900)
    pg.locator("#sd-leagues [data-league='L1']").click(); pg.wait_for_timeout(3000)
    pg.evaluate("() => document.getElementById('tab-rankings').click()"); pg.wait_for_timeout(600)
    pg.click("#pos-chips button:has-text('WR')"); pg.wait_for_timeout(400)
    pg.fill("#rank-search", "a"); pg.wait_for_timeout(500)
    pg.evaluate("() => window.scrollTo(0, 900)"); pg.wait_for_timeout(300)
    KEEP = """() => { const top = (parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--mast-h')) || 0) + 8, r = [...document.querySelectorAll('#rank-body tr.player')].find(tr => tr.getBoundingClientRect().bottom > top);
      return { board: document.getElementById('rk-board').value, pos: (document.querySelector('#pos-chips [aria-pressed="true"], #pos-chips .active') || {}).textContent, q: document.getElementById("rank-search").value,
        league: document.getElementById('league-chip').textContent.replace(/\s+/g, ' ').trim(), view: (document.querySelector('.vt-btn[aria-pressed="true"]') || {}).textContent, tab: location.hash,
        rows: document.querySelectorAll('#rank-body tr.player').length, row: r && r.dataset.id, rowTop: r && Math.round(r.getBoundingClientRect().top), y: Math.round(scrollY) }; }"""
    k0 = pg.evaluate(KEEP)
    ok(k0["y"] > 300 and k0["row"] and "WR" in (k0["pos"] or "") and k0["q"] == "a", f"set up: a league, WR, a search and a scrolled board ({k0})")
    pg.click("#rk-rail [data-ed-reveal]"); pg.wait_for_timeout(600); k1 = pg.evaluate(KEEP)
    same = lambda a, b: all(a[k] == b[k] for k in ("board", "pos", "q", "league", "view", "tab", "rows", "row")) and abs(a["rowTop"] - b["rowTop"]) <= 2
    ok(pg.evaluate(STATE)["bar"] and same(k0, k1), f"opening the editor keeps the board, position, search, league, view and the row at the top of the screen ({k1})")
    pg.locator("#eb-close").scroll_into_view_if_needed(); pg.wait_for_timeout(200); kb = pg.evaluate(KEEP)   # Close editor is in the bar above the board
    pg.click("#eb-close"); pg.wait_for_timeout(600); k2 = pg.evaluate(KEEP)
    ok(not pg.evaluate(STATE)["bar"] and all(k0[k] == k2[k] for k in ("board", "pos", "q", "league", "view", "tab", "rows")) and (kb["y"] == 0 and k2["y"] == 0 or (kb["row"] == k2["row"] and abs(kb["rowTop"] - k2["rowTop"]) <= 2)), f"closing it keeps them too, and the page doesn't jump ({kb['y']} → {k2['y']})")
    pg.context.close()

    # ---- sign-in, sign-out and GitHub's permission: local edits survive, and only GitHub write access publishes ----
    pg = page(); pg.click("#rk-rail [data-ed-reveal]"); pg.wait_for_timeout(400)
    pg.locator("#rank-body tr.player").nth(1).locator("button[data-move='up'], .mv-up, [aria-label*='up' i]").first.click(); pg.wait_for_timeout(400)
    pg.click("#eb-save"); pg.wait_for_timeout(900)
    edits = lambda: pg.evaluate("() => localStorage.getItem('spm_local_edits')")
    e0 = edits(); moved = pg.evaluate(STATE)["first"]
    ok(e0 and len(e0) > 2 and not GH["writes"], "a visitor's saved edit lives in this browser only: nothing was sent to GitHub")
    pg.click("#eb-publish"); pg.wait_for_timeout(500)
    ok(pg.evaluate("() => document.getElementById('signin-dialog').open") and not GH["writes"], "Publish without a token asks for a GitHub token and writes nothing")
    GH["push"] = False
    pg.fill("#signin-token", "ghp_no_write"); pg.click("#signin-submit"); pg.wait_for_timeout(900)
    msg = pg.evaluate("() => document.getElementById('signin-error').textContent")
    ok("can't edit" in msg and not GH["writes"] and edits() == e0 and pg.evaluate("() => !localStorage.getItem('spm_editor_token') && !sessionStorage.getItem('spm_editor_token')"), f"a token without write access is refused, no write is attempted, the edit is kept ({msg!r})")
    GH["push"] = True
    pg.fill("#signin-token", "ghp_writer"); pg.click("#signin-submit"); pg.wait_for_timeout(2500)
    s = pg.evaluate(STATE)
    ok(pg.evaluate("() => !document.getElementById('eb-signout').hidden") and s["bar"] and not s["close"] and edits() == e0 and s["first"] == moved, f"signing in keeps the editor and the local edit ({s['who']!r})")
    ok(all(w.startswith(("POST", "PUT", "PATCH")) for w in GH["writes"]) and edits() == e0, f"the publish it then tries is GitHub's to accept or refuse (here refused, 403): the edit stays in this browser ({len(GH['writes'])} write request(s))")
    pg.evaluate("() => document.querySelectorAll('dialog[open]').forEach(d => d.close())")
    pg.evaluate("() => document.getElementById('eb-signout').click()"); pg.wait_for_timeout(600); s = pg.evaluate(STATE)
    ok(s["bar"] and edits() == e0 and s["first"] == moved and s["who"] == "Your copy · this browser only" and pg.evaluate("() => document.getElementById('eb-signout').hidden"), f"signing out keeps the local edit and the editor over it ({s['who']!r})")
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
