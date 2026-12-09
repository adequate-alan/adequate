#!/usr/bin/env python3
"""A failed Sleeper lookup hands the field back ready to retype (audit A5, Alan Dec 8).

After "No Sleeper account named ...": the message stays as it was, focus is back in the field with the text
selected, the field is marked (aria-invalid, brick border) until it is edited, and it shakes once (never with
reduced motion). A network failure refocuses and selects without marking the name as wrong.

Run: python3 tests/lookup_retry_check.py   (SHOTS=dir saves screenshots)
"""
import os, re, sys, json, pathlib, functools, http.server, socketserver, threading
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
SHOTS = os.environ.get("SHOTS")
failures = []
def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok or detail == "" else f"  [{detail}]"))
    if not ok: failures.append(name)

h = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(ROOT)); h.log_message = lambda *a: None
srv = socketserver.TCPServer(("127.0.0.1", 0), h); threading.Thread(target=srv.serve_forever, daemon=True).start()
PORT = srv.server_address[1]

F = """() => { const i = document.getElementById('sd-username'), cs = getComputedStyle(i);
  return { focus: document.activeElement === i, sel: i.value.slice(i.selectionStart, i.selectionEnd), val: i.value, invalid: i.getAttribute('aria-invalid'), border: cs.borderTopColor,
    anims: i.getAnimations().length, err: document.getElementById('sd-error').textContent, desc: i.getAttribute('aria-describedby') }; }"""

with sync_playwright() as pw:
    br = pw.chromium.launch(**({"executable_path": os.environ["CHROMIUM"]} if os.environ.get("CHROMIUM") else {}))
    for theme, width, reduce in (("dark", 1440, False), ("light", 390, False), ("dark", 1440, True)):
        tag = f"{theme} {width}" + (" reduced-motion" if reduce else "")
        ctx = br.new_context(viewport={"width": width, "height": 900}, reduced_motion="reduce" if reduce else "no-preference", **({"has_touch": True, "is_mobile": True} if width < 600 else {}))
        pg = ctx.new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
        st = {"down": False}
        def sleeper(route):
            path = route.request.url.split("/v1", 1)[-1].split("?")[0]
            if st["down"]: return route.abort()
            if path == "/user/tester": body = {"user_id": "u1", "username": "tester", "display_name": "tester"}
            elif path.startswith("/user/") and path.count("/") == 2: body = None
            elif path == "/state/nfl": body = {"season": "2026", "league_season": "2026", "week": 7, "season_type": "regular"}
            else: body = []
            route.fulfill(status=200, content_type="application/json", body=json.dumps(body))
        pg.route("https://api.sleeper.app/**", sleeper)
        pg.route(re.compile(r"https://(sleepercdn\.com|a\.espncdn\.com|fonts\.(googleapis|gstatic)\.com|use\.typekit\.net)/.*"), lambda r: r.abort())
        pg.add_init_script(f"if (!sessionStorage.getItem('t')) {{ sessionStorage.setItem('t', '1'); localStorage.clear(); localStorage.setItem('spm_theme', '{theme}'); }}")
        pg.goto(f"http://127.0.0.1:{PORT}/#rankings"); pg.wait_for_selector("#rank-body tr.player", state="attached"); pg.wait_for_timeout(1200)
        pg.evaluate("() => { const b = document.createElement('button'); b.dataset.act = 'account'; document.getElementById('league-menu').append(b); b.click(); b.remove(); }")
        pg.wait_for_timeout(400)
        base = pg.evaluate(F)
        check(f"[{tag}] the field starts unmarked and describes itself by the message line", base["invalid"] is None and base["desc"] == "sd-error", str(base))

        pg.fill("#sd-username", "nobody"); pg.keyboard.press("Enter")
        pg.wait_for_function("() => /No Sleeper account/.test(document.getElementById('sd-error').textContent)")
        s = pg.evaluate(F)
        check(f"[{tag}] the message is unchanged", "No Sleeper account named" in s["err"] and "nobody" in s["err"] and "Check the spelling" in s["err"], s["err"])
        check(f"[{tag}] focus is back in the field with the text selected", s["focus"] and s["sel"] == "nobody", str(s))
        check(f"[{tag}] the field is marked invalid with a different border", s["invalid"] == "true" and s["border"] != base["border"], f"{base['border']} -> {s['border']}")
        check(f"[{tag}] one short shake" + (" is skipped with reduced motion" if reduce else ""), (s["anims"] == 0) if reduce else (s["anims"] >= 1), str(s["anims"]))
        if SHOTS and not reduce: pg.wait_for_timeout(350); pg.screenshot(path=f"{SHOTS}/failed_{width}_{theme}.png")
        pg.wait_for_timeout(400)
        check(f"[{tag}] the shake has ended within 400ms", pg.evaluate(F)["anims"] == 0)

        pg.keyboard.type("t")
        s2 = pg.evaluate(F)
        check(f"[{tag}] typing replaces the selected text and clears the mark", s2["val"] == "t" and s2["invalid"] is None, str(s2))

        # the same typo again: visibly handled again
        pg.fill("#sd-username", "nobody"); pg.keyboard.press("Enter")
        pg.wait_for_function("() => document.getElementById('sd-username').getAttribute('aria-invalid') === 'true'")
        s3 = pg.evaluate(F)
        check(f"[{tag}] retrying the same typo marks and selects again", s3["focus"] and s3["sel"] == "nobody")

        # Sleeper unreachable: refocus and select, but the name isn't called wrong
        st["down"] = True
        pg.fill("#sd-username", "tester"); pg.keyboard.press("Enter")
        pg.wait_for_function("() => /reach Sleeper/.test(document.getElementById('sd-error').textContent)")
        s4 = pg.evaluate(F)
        check(f"[{tag}] a network failure refocuses and selects without marking the name", s4["focus"] and s4["sel"] == "tester" and s4["invalid"] is None, str(s4))
        st["down"] = False

        # empty submit
        pg.fill("#sd-username", ""); pg.keyboard.press("Enter"); pg.wait_for_timeout(150)
        s5 = pg.evaluate(F)
        check(f"[{tag}] an empty name is marked and keeps focus", s5["focus"] and s5["invalid"] == "true" and "Enter your Sleeper username" in s5["err"], str(s5))

        # a good name moves on, and nothing steals focus back to the hidden field
        pg.fill("#sd-username", "tester"); pg.keyboard.press("Enter")
        pg.wait_for_function("() => !document.getElementById('sd-step-leagues').hidden"); pg.wait_for_timeout(200)
        s6 = pg.evaluate(F)
        check(f"[{tag}] a good name goes to the league list, unmarked", s6["invalid"] is None and not s6["focus"], str(s6))
        check(f"[{tag}] no page errors", not errs, "; ".join(errs[:2]))
        ctx.close()
    br.close()
srv.shutdown()
if failures:
    print(f"\n{len(failures)} failure(s):"); [print("  " + f) for f in failures]; sys.exit(1)
print("\nAll lookup retry checks passed.")
