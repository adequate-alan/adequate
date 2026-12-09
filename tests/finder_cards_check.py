#!/usr/bin/env python3
"""Trade Finder: compact idea cards and the folded filter line (audit H9, Alan Dec 8).

With a league and a player picked, the filters fold into one line that names every active filter, with Edit filters
and (when something differs from the defaults) Reset. A "Shop my players" idea is one header line (partner, size,
verdict, the reading that decides) and one line per player (photo, name, NFL team, position rank, value); nothing is
cut off. Details opens the full reading in place: both value readings in words, both lineup changes, the reason, the
reasoning and the raw and adjusted totals. An open card stays open through other cards, a sort change, Show more and
a tab switch, and the page doesn't jump. Synthetic league only.

Run: python3 tests/finder_cards_check.py
"""
import os, re, sys, pathlib
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
src = (ROOT / "tests" / "league_hub_check.py").read_text()
exec(src.split("failures = []")[0])   # sleeper(), serve(), L1

failures = []
def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok or detail == "" else f"  [{detail}]"))
    if not ok: failures.append(name)

def setsel(pg, id_, v):
    pg.evaluate("([id, v]) => { const s = document.getElementById(id); s.value = v; s.dispatchEvent(new Event('change', { bubbles: true })); }", [id_, v]); pg.wait_for_timeout(900)

STATE = """() => { const sum = document.getElementById('tf-sum'), ctl = document.getElementById('tf-controls');
  return { folded: ctl.hidden && !sum.hidden, items: [...sum.querySelectorAll('.tf-sum-i')].map(e => e.textContent), on: [...sum.querySelectorAll('.tf-sum-i.on')].map(e => e.textContent),
    reset: !!sum.querySelector('[data-tf-reset]'), edit: !!sum.querySelector('[data-tf-edit]'), hide: !document.getElementById('tf-hide').hidden,
    over: document.documentElement.scrollWidth - innerWidth }; }"""
CARDS = """() => [...document.querySelectorAll('#tf-body .tf-card.tf-cc')].map(c => { const vis = e => { const r = e.getBoundingClientRect(); return r.width > 2 && r.height > 2; }, cr = c.getBoundingClientRect();
  const inside = e => { const r = e.getBoundingClientRect(); return r.left >= cr.left - 1 && r.right <= cr.right + 1; };
  const rows = [...c.querySelectorAll('.tf-cpl')], b = c.querySelector('[data-tf-full]'), big = c.querySelector('.tf-verdict-big'), dec = c.querySelector('.tf-diff .tf-dec, .tf-diff'), team = c.querySelector('.tf-team b');
  return { key: b.dataset.tfKey, open: c.classList.contains('open'), exp: b.getAttribute('aria-expanded'), btn: b.textContent.trim(), h: Math.round(cr.height), full: !!c.querySelector('.tf-full'),
    rows: rows.length, faces: rows.filter(r => r.querySelector('.face') && vis(r.querySelector('.face'))).length, pos: rows.filter(r => /^(QB|RB|WR|TE)\\d+$/.test(r.querySelector('.tf-pr').textContent.trim())).length,
    vals: rows.filter(r => /^[\\d,]+$/.test(r.querySelector('.tf-v').textContent.trim()) && inside(r.querySelector('.tf-v'))).length,
    cut: rows.filter(r => { const n = r.querySelector('.tf-name'); return n.scrollWidth > n.clientWidth + 1 || !inside(n); }).length,
    teamCut: team.scrollWidth > team.clientWidth + 1, verdict: big.textContent.trim(), verdictOk: vis(big) && inside(big) && big.scrollWidth <= big.clientWidth + 1,
    dec: dec.textContent.trim(), decOk: vis(dec) && inside(dec), size: c.querySelector('.tf-size').textContent.trim(),
    read: (c.querySelector('.tf-read') || {}).textContent || '', why: !!c.querySelector('.tf-full .tf-why'), li: c.querySelectorAll('.tf-full li').length, nums: c.querySelectorAll('.tf-full .tf-nums dd').length,
    all: c.querySelector('.tf-diff').textContent }; })"""

PORT = serve()
with sync_playwright() as pw:
    br = pw.chromium.launch(**({"executable_path": os.environ["CHROMIUM"]} if os.environ.get("CHROMIUM") else {}))
    for width, theme in ((1440, "dark"), (390, "light"), (320, "dark")):
        tag = str(width)
        ctx = br.new_context(viewport={"width": width, "height": 900}, **({"has_touch": True, "is_mobile": True} if width < 600 else {}))
        pg = ctx.new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.route("https://api.sleeper.app/**", sleeper)
        pg.route(re.compile(r"https://(sleepercdn\.com|a\.espncdn\.com|fonts\.(googleapis|gstatic)\.com)/.*"), lambda r: r.abort())
        pg.add_init_script("if (!sessionStorage.getItem('t')) { sessionStorage.setItem('t', '1'); localStorage.clear(); localStorage.setItem('spm_theme', '%s'); }" % theme)
        pg.goto(f"http://127.0.0.1:{PORT}/#finder"); pg.wait_for_selector("#rank-body tr.player", state="attached"); pg.wait_for_timeout(1500)
        s = pg.evaluate(STATE)
        check(f"[{tag}] without a league the filters are not folded", not s["folded"] and not s["hide"], str(s))
        pg.evaluate("() => { const b = document.createElement('button'); b.dataset.act = 'account'; document.getElementById('league-menu').append(b); b.click(); b.remove(); }")
        pg.wait_for_timeout(400); pg.fill("#sd-username", "tester"); pg.press("#sd-username", "Enter")
        pg.wait_for_selector("#sd-leagues [data-league='L1']"); pg.wait_for_timeout(200)
        pg.click("#sd-leagues [data-league='L1']"); pg.wait_for_function("() => !document.querySelector('dialog[open]')"); pg.wait_for_timeout(1500)
        pg.goto(f"http://127.0.0.1:{PORT}/#finder"); pg.wait_for_selector("#tf-body .tf-card"); pg.wait_for_timeout(1200)
        pg.evaluate("() => { const t = document.getElementById('toast'); if (t) t.hidden = true; }")

        # --- the folded filter line
        s = pg.evaluate(STATE); name = pg.evaluate("() => document.getElementById('tf-player').selectedOptions[0].textContent.split(' · ')[0].trim()")
        check(f"[{tag}] with a league and a player the filters fold into one line", s["folded"] and s["edit"], str(s))
        txt = " | ".join(s["items"])
        check(f"[{tag}] the line names mode, player, partner, position, goal, package and gap", all(x in txt for x in ("Shop my players", "Every team", "Any position", "Goal:", "package", "Max gap 10%")) and any(name.split()[-1] in x for x in s["on"]), txt)
        check(f"[{tag}] no Reset while every filter is at its default", not s["reset"])
        check(f"[{tag}] nothing runs off the side of the page", s["over"] <= 0, str(s["over"]))

        # --- compact cards
        cs = pg.evaluate(CARDS)
        check(f"[{tag}] ideas are compact cards", len(cs) >= 3, str(len(cs)))
        check(f"[{tag}] every player keeps photo, position rank and value", all(c["rows"] >= 2 and c["faces"] == c["rows"] and c["pos"] == c["rows"] and c["vals"] == c["rows"] for c in cs), str([(c["rows"], c["faces"], c["pos"], c["vals"]) for c in cs]))
        check(f"[{tag}] no player or team name is cut off", all(c["cut"] == 0 and not c["teamCut"] for c in cs), str([(c["cut"], c["teamCut"]) for c in cs]))
        check(f"[{tag}] verdict and the deciding difference are visible in full", all(c["verdict"] and c["verdictOk"] and c["decOk"] and re.search(r"\d+\.\d%", c["dec"]) for c in cs), str([(c["verdict"], c["verdictOk"], c["dec"], c["decOk"]) for c in cs if not (c["verdictOk"] and c["decOk"])]))
        check(f"[{tag}] closed cards carry both lineup changes for screen readers", all("lineup" in c["all"] and "their lineup" in c["all"] for c in cs))
        check(f"[{tag}] closed cards have a Details button, not expanded", all(c["btn"] == "Details" and c["exp"] == "false" and not c["full"] for c in cs))
        if width == 1440:
            two = [c["h"] for c in cs if c["size"].upper() == "SEND 2 · GET 2" and len(c["verdict"]) < 12]
            check(f"[{tag}] a 2-for-2 idea is at most 190px tall (was 327)", bool(two) and max(two) <= 190, str(two))

        # --- Details opens in place and stays
        y0 = pg.evaluate("() => { const b = document.querySelectorAll('#tf-body .tf-cc')[2]; b.scrollIntoView({ block: 'center' }); return Math.round(b.getBoundingClientRect().top); }")
        pg.locator("#tf-body .tf-cc [data-tf-full]").nth(2).click(); pg.wait_for_timeout(350)
        y1 = pg.evaluate("() => Math.round(document.querySelectorAll('#tf-body .tf-cc')[2].getBoundingClientRect().top)")
        o = pg.evaluate(CARDS); c2 = o[2]
        check(f"[{tag}] Details opens the card in place", c2["open"] and c2["exp"] == "true" and c2["btn"] == "Hide details" and c2["full"], c2["btn"])
        check(f"[{tag}] the card doesn't move on screen when it opens", abs(y1 - y0) <= 2, str((y0, y1)))
        check(f"[{tag}] expanded: the value readings in words and both lineup changes", re.search(r"\d+\.\d%", c2["read"]) is not None and "lineup" in c2["read"] and "their lineup" in c2["read"], c2["read"])
        check(f"[{tag}] expanded: reasoning and the raw and adjusted totals", c2["li"] >= 2 and c2["nums"] == 2, str((c2["li"], c2["nums"])))
        check(f"[{tag}] focus stays on the button", pg.evaluate("() => document.activeElement && document.activeElement.dataset.tfKey") == c2["key"])
        check(f"[{tag}] other cards keep their height", [c["h"] for i, c in enumerate(o) if i != 2] == [c["h"] for i, c in enumerate(cs) if i != 2])
        pg.locator("#tf-body .tf-cc [data-tf-full]").nth(0).click(); pg.wait_for_timeout(350); o = pg.evaluate(CARDS)
        check(f"[{tag}] opening another card leaves the first one open", o[0]["open"] and o[2]["open"] and o[2]["key"] == c2["key"])
        pg.locator("#tf-body .tf-cc [data-tf-full]").nth(0).click(); pg.wait_for_timeout(350)
        opts = pg.evaluate("() => [...document.getElementById('tf-sort').options].map(o => o.value)")
        setsel(pg, "tf-sort", opts[1]); o = pg.evaluate(CARDS)
        check(f"[{tag}] a sort change keeps that trade open, wherever it lands", [c["key"] for c in o if c["open"]] in ([c2["key"]], []) and (c2["key"] not in [c["key"] for c in o] or any(c["open"] and c["key"] == c2["key"] for c in o)), str([c["open"] for c in o]))
        setsel(pg, "tf-sort", opts[0])
        if pg.locator("#tf-body [data-tf-more]").count():
            pg.locator("#tf-body [data-tf-more]").first.click(); pg.wait_for_timeout(600); o = pg.evaluate(CARDS)
            check(f"[{tag}] Show more keeps it open", any(c["open"] and c["key"] == c2["key"] for c in o) and len(o) > len(cs))
        pg.click("#tab-trade"); pg.wait_for_timeout(500); pg.click("#tab-finder"); pg.wait_for_timeout(900); o = pg.evaluate(CARDS); s = pg.evaluate(STATE)
        check(f"[{tag}] leaving the tab and coming back keeps the open card and the folded line", any(c["open"] and c["key"] == c2["key"] for c in o) and s["folded"])

        # --- Edit filters, a changed filter, Reset
        pg.evaluate("scrollTo(0, 0)"); pg.click("#tf-sum .tf-sum-a [data-tf-edit]"); pg.wait_for_timeout(300); s = pg.evaluate(STATE)
        check(f"[{tag}] Edit filters shows the controls and puts focus in them", not s["folded"] and s["hide"] and pg.evaluate("() => document.getElementById('tf-controls').contains(document.activeElement)"))
        pg.click("#tf-hide"); pg.wait_for_timeout(200); pg.click("#tf-sum .tf-sum-i[data-tf-edit='tf-against']"); pg.wait_for_timeout(300)
        check(f"[{tag}] a filter named in the line opens the filters at its own control", not pg.evaluate(STATE)["folded"] and pg.evaluate("() => { const f = document.getElementById('tf-against').closest('.tf-field'); return f.contains(document.activeElement); }"))
        setsel(pg, "tf-gap", "20"); team = pg.evaluate("() => [...document.getElementById('tf-against').options].filter(o => o.value !== 'ANY')[0].value"); setsel(pg, "tf-against", team); setsel(pg, "tf-pos", "WR")
        check(f"[{tag}] the controls stay open while filters change", not pg.evaluate(STATE)["folded"])
        pg.click("#tf-hide"); pg.wait_for_timeout(300); s = pg.evaluate(STATE); txt = " | ".join(s["items"])
        check(f"[{tag}] Hide filters folds them again with the changes named", s["folded"] and "Max gap 20%" in s["on"] and any(x.startswith("With ") for x in s["on"]) and any("WR" in x for x in s["on"]), txt)
        check(f"[{tag}] changed filters offer Reset", s["reset"])
        check(f"[{tag}] the line still fits the page", s["over"] <= 0, str(s["over"]))
        goal = pg.evaluate("() => document.getElementById('tf-goal').value")
        pg.click("#tf-sum [data-tf-reset]"); pg.wait_for_timeout(1200); s = pg.evaluate(STATE); txt = " | ".join(s["items"])
        v = pg.evaluate("() => ({ gap: document.getElementById('tf-gap').value, ag: document.getElementById('tf-against').value, pos: document.getElementById('tf-pos').value, goal: document.getElementById('tf-goal').value, pl: document.getElementById('tf-player').selectedOptions[0].textContent.split(' · ')[0].trim() })")
        check(f"[{tag}] Reset returns partner, position and gap to their defaults", s["folded"] and not s["reset"] and v["gap"] == "10" and v["ag"] == "ANY" and v["pos"] == "ANY" and "Max gap 10%" in txt, str(v))
        check(f"[{tag}] Reset keeps the player and the trade goal", v["pl"] == name and v["goal"] == goal, str(v))
        check(f"[{tag}] ideas are back after Reset", pg.locator("#tf-body .tf-cc").count() >= 3)

        # --- other modes keep their own cards
        pg.click("#tf-sum .tf-sum-a [data-tf-edit]"); pg.wait_for_timeout(200)
        pg.click("#tf-src [data-src='discover']"); pg.wait_for_timeout(1200); s = pg.evaluate(STATE)
        check(f"[{tag}] with no player picked (Discover) the filters are open", not s["folded"], str(s))
        check(f"[{tag}] no page errors", not errs, str(errs[:2]))
        ctx.close()
    br.close()

print(f"\n{len(failures)} failure(s)")
sys.exit(1 if failures else 0)
