"""Connect feedback check (Alan, Dec 8, UI/UX audit A9: loading feedback while connecting a league).

Run from the repo root:  CHROMIUM=/path/to/chromium python3 tests/connect_feedback_check.py

Picking a league gave no sign on the row that it was working, and the first connection left the person on Rankings.
Now the picked row reads "Loading rosters…" with a spinner for as long as Sleeper takes (a real state, no added delay),
the other rows are inert, and the dialog closes when the league is in. After the FIRST connection, made from Rankings,
My Team opens; a league connected from a league tab's own Connect panel, or added or switched later, stays where it is.
A failure puts the row back with the reason, and nothing is connected. A synthetic league with Sleeper's roster answer
held back. Both themes, 1440 and 390; reduced motion; no page errors.
"""
import os, re, sys, json, threading
HERE = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(HERE, "league_hub_check.py"), encoding="utf-8").read()
exec(src.split("failures = []")[0])   # sleeper(), serve()

failures = []
def ok(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond: failures.append(msg)

port = serve()
with sync_playwright() as p:
    br = p.chromium.launch(**({"executable_path": os.environ["CHROMIUM"]} if os.environ.get("CHROMIUM") else {}))
    errs = []
    def page(theme="dark", w=1440, hash="#rankings", reduce=False):
        mobile = w <= 560
        ctx = br.new_context(viewport={"width": w, "height": 900}, reduced_motion="reduce" if reduce else "no-preference", **({"has_touch": True, "is_mobile": True} if mobile else {}))
        pg = ctx.new_page(); pg.on("pageerror", lambda e: errs.append(str(e)))
        st = {"hold": [], "fail": False, "holding": False}
        def sl(route):
            path = route.request.url.split("/v1", 1)[-1].split("?")[0]
            if path.endswith("/rosters"):
                if st["fail"]: return route.fulfill(status=500, content_type="application/json", body="{}")
                if st["holding"]: st["hold"].append(route); return
            return sleeper(route)
        pg.route("https://api.sleeper.app/**", sl)
        pg.route(re.compile(r"https://(sleepercdn\.com|a\.espncdn\.com|fonts\.(googleapis|gstatic)\.com)/.*"), lambda r: r.abort())
        pg.add_init_script(f"if (!sessionStorage.getItem('t')) {{ sessionStorage.setItem('t', '1'); localStorage.clear(); localStorage.setItem('spm_theme', '{theme}'); }}")
        pg.goto(f"http://127.0.0.1:{port}/{hash}"); pg.wait_for_selector("#rank-body tr.player", state="attached"); pg.wait_for_timeout(1500)
        return pg, st
    def release(st):
        st["holding"] = False
        for r in st["hold"]: sleeper(r)
        st["hold"].clear()
    def to_picker(pg):
        pg.evaluate("() => { const b = document.createElement('button'); b.dataset.act = 'account'; document.getElementById('league-menu').append(b); b.click(); b.remove(); }")
        pg.wait_for_timeout(400); pg.fill("#sd-username", "tester"); pg.press("#sd-username", "Enter"); pg.wait_for_selector("#sd-leagues [data-league='L1']"); pg.wait_for_timeout(200)
    ROW = """id => { const b = document.querySelector(`#sd-leagues [data-league="${id}"]`), busy = b && b.querySelector('.lo-busy'), stt = b && b.querySelector('.lo-status'), sp = busy && busy.querySelector('.fb-spin');
      return { open: document.getElementById('sleeper-dialog') ? document.getElementById('sleeper-dialog').open : !!document.querySelector('dialog[open]'), busy: busy ? busy.textContent.trim() : '', role: busy ? busy.getAttribute('role') : '', aria: b ? b.getAttribute('aria-busy') : null,
        status: stt && !stt.hidden ? stt.textContent.trim() : '', others: [...document.querySelectorAll('#sd-leagues button')].filter(x => x !== b).map(x => x.disabled), self: b ? b.disabled : null,
        spin: sp ? getComputedStyle(sp).animationName : '', err: document.getElementById('sd-error2').textContent, fits: busy ? busy.getBoundingClientRect().right <= b.getBoundingClientRect().right + 0.5 && b.scrollWidth <= b.clientWidth + 1 : true }; }"""
    tab = lambda pg: pg.evaluate("() => (document.querySelector('.tabs [aria-selected=\"true\"]') || {}).id")
    DLG = "() => !!document.querySelector('dialog[open]')"

    for theme, w in (("dark", 1440), ("light", 390)):
        tag = f"{theme} {w}px"
        pg, st = page(theme, w); to_picker(pg)
        s0 = pg.evaluate(ROW, "L1")
        ok(s0["status"] and not s0["busy"] and s0["aria"] is None, f"{tag}: before a pick the rows show their status ({s0['status']!r})")
        st["holding"] = True
        pg.click("#sd-leagues [data-league='L1']"); pg.wait_for_timeout(700); s = pg.evaluate(ROW, "L1")
        ok(s["busy"] == "Loading rosters…" and s["role"] == "status" and s["aria"] == "true" and not s["status"] and pg.evaluate(DLG), f"{tag}: the picked row reads Loading rosters… while Sleeper answers, and the dialog stays ({s['busy']!r})")
        ok(s["others"] and all(s["others"]) and s["self"] and s["spin"] == "fb-spin" and s["fits"], f"{tag}: the other rows are inert, the spinner turns, nothing overflows the row ({s['others']}, {s['spin']})")
        if os.environ.get("SHOTS"): os.makedirs(os.environ["SHOTS"], exist_ok=True); pg.screenshot(path=os.path.join(os.environ["SHOTS"], f"connect_loading_{w}_{theme}.png"))
        pg.wait_for_timeout(1500)
        ok(pg.evaluate(DLG) and pg.evaluate(ROW, "L1")["busy"] == "Loading rosters…" and tab(pg) == "tab-rankings", f"{tag}: it lasts as long as the load does: still loading, still on Rankings")
        release(st); pg.wait_for_function("() => !document.querySelector('dialog[open]')", timeout=15000); pg.wait_for_timeout(800)
        ok(tab(pg) == "tab-myteam" and pg.evaluate("() => location.hash") == "#myteam" and not pg.evaluate("() => document.getElementById('panel-myteam').hidden"), f"{tag}: the first connection closes the dialog and opens My Team ({tab(pg)})")
        ok(pg.evaluate("() => Math.round(scrollY)") == 0, f"{tag}: at the top of the page")
        # a second league later: stays where it is
        pg.evaluate("() => document.getElementById('tab-league').click()"); pg.wait_for_timeout(600)
        to_picker(pg); pg.click("#sd-leagues [data-league='L2']"); pg.wait_for_function("() => !document.querySelector('dialog[open]')", timeout=15000); pg.wait_for_timeout(600)
        ok(tab(pg) == "tab-league", f"{tag}: connecting another league later stays on the tab you were on ({tab(pg)})")
        pg.context.close()

    # from a league tab's own Connect panel: stay on that tab
    pg, st = page("dark", 1440, "#finder")
    ok(tab(pg) == "tab-finder", "set up: on the Trade Finder's Connect panel with no league")
    to_picker(pg); pg.click("#sd-leagues [data-league='L1']"); pg.wait_for_function("() => !document.querySelector('dialog[open]')", timeout=15000); pg.wait_for_timeout(800)
    ok(tab(pg) == "tab-finder" and not pg.evaluate("() => document.getElementById('panel-finder').hidden"), f"a first connection made from the Trade Finder stays on the Trade Finder ({tab(pg)})")
    pg.context.close()

    # a failure: the row comes back with the reason; nothing connected; a retry works
    pg, st = page("dark", 1440); to_picker(pg)
    st["fail"] = True
    pg.click("#sd-leagues [data-league='L1']"); pg.wait_for_function("() => document.getElementById('sd-error2').textContent.length > 0", timeout=15000); pg.wait_for_timeout(300)
    s = pg.evaluate(ROW, "L1")
    ok(not s["busy"] and s["aria"] is None and s["status"] and s["err"] and not any(s["others"]) and not s["self"] and pg.evaluate(DLG), f"a failed load puts the row back, says why and leaves the list usable ({s['err']!r})")
    ok(tab(pg) == "tab-rankings" and not pg.evaluate("() => !!localStorage.getItem('spm_sleeper') && !!JSON.parse(localStorage.getItem('spm_sleeper')).activeId"), "and nothing is connected: still on Rankings with no league")
    st["fail"] = False
    pg.click("#sd-leagues [data-league='L1']"); pg.wait_for_function("() => !document.querySelector('dialog[open]')", timeout=15000); pg.wait_for_timeout(700)
    ok(tab(pg) == "tab-myteam", "trying again connects and opens My Team")
    pg.context.close()

    # reduced motion: the state still shows, nothing spins
    pg, st = page("dark", 1440, reduce=True); to_picker(pg); st["holding"] = True
    pg.click("#sd-leagues [data-league='L1']"); pg.wait_for_timeout(600); s = pg.evaluate(ROW, "L1")
    ok(s["busy"] == "Loading rosters…" and s["spin"] in ("none", ""), f"reduced motion: Loading rosters… without a spinning icon ({s['spin']!r})")
    release(st); pg.wait_for_function("() => !document.querySelector('dialog[open]')", timeout=15000)
    pg.context.close()

    ok(not errs, f"no page errors {errs[:3]}")
    br.close()

print(f"\n{len(failures)} check(s) failed." if failures else "\nAll connect feedback checks passed.")
sys.exit(1 if failures else 0)
