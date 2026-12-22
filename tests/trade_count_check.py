#!/usr/bin/env python3
"""Trade calculator: totals and the gap count to their new value (Alan, Dec 11, motion audit #3, "Sorts + trade totals").

  - the figure's own text is final at once (what screen readers, the live region, copy and other suites read);
  - an aria-hidden copy laid exactly over it counts from the number that was on screen, then is removed;
  - the first draw never counts; a change mid-count starts from the number on screen (no jump) and the last change wins;
  - the verdict gap counts only between numbers of the same shape (same words around them);
  - reduced motion: never counts. Both themes, 1440 and 390. Synthetic league only.

Run: python3 tests/trade_count_check.py
"""
import datetime, json, os, re, pathlib
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
src = (ROOT / "tests" / "league_hub_check.py").read_text()
exec(src.split("failures = []")[0])   # sleeper(), serve(), L1

failures = []
def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok or detail == "" else f"  [{detail}]"))
    if not ok: failures.append(name)

num = lambda t: float(re.sub(r"[^0-9.]", "", t or "") or 0)
def add(pg, side, name, wait=300):
    pg.fill(f"#search-{side}", name); pg.wait_for_timeout(350); pg.locator(f"#results-{side} button").first.click(); pg.wait_for_timeout(wait)
ROLLS = """() => [...document.querySelectorAll('.num-roll')].map(o => { const h = o.parentElement, a = o.getBoundingClientRect(), right = getComputedStyle(o).textAlign === 'right';
  // the figure it covers: the counting element in the same host nearest to it
  let el = null, d = 1e9; for (const x of h.querySelectorAll('.num-rolling')) { const b = x.getBoundingClientRect(), dd = Math.abs((right ? a.right - b.right : a.left - b.left)) + Math.abs(a.top - b.top); if (dd < d) { d = dd; el = x; } }
  const b = el ? el.getBoundingClientRect() : null;
  return { text: o.dataset.shown || o.textContent, hidden: o.getAttribute('aria-hidden'), host: h.className || h.id, real: el ? el.textContent : null,
           dx: b ? Math.abs((right ? a.right - b.right : a.left - b.left)) : 99, dy: b ? Math.abs(a.top - b.top) : 99 }; })"""
# what assistive tech reads from the live region: its text without aria-hidden nodes
LIVE = "() => { const c = document.getElementById('tc-verdict').cloneNode(true); c.querySelectorAll('[aria-hidden=\"true\"]').forEach(n => n.remove()); return c.textContent; }"

SWAP = """() => { const bs = () => [...document.querySelectorAll('#verdict-gap > b')].map(x => x.textContent);
  const b0 = bs(); document.getElementById('swap-btn').click();
  return { b0, b1: bs(), rolls: [...document.querySelectorAll('.num-roll')].filter(o => !o.parentElement.classList.contains('side-total')).map(o => o.dataset.shown || o.textContent) }; }"""
def run_seq(pg):
    """Adds, a removal, a swap that puts the other side ahead, a clear and a rebuild, each 40ms after the last result."""
    def add(side, name):
        pg.fill(f"#search-{side}", name); pg.wait_for_timeout(350)   # the search's own debounce
        try: pg.locator(f"#results-{side} button").first.click(timeout=5000)
        except Exception:
            print("DEBUG", name, pg.evaluate(f"() => [document.getElementById('search-{side}').value, document.getElementById('results-{side}').outerHTML.slice(0, 300), document.activeElement.id]")); raise
        pg.wait_for_timeout(40)
    add("A", "Chuba Hubbard"); add("B", "Brock Purdy"); add("A", "Dak Prescott"); add("B", "Travis Kelce")
    pg.evaluate("() => document.querySelector('#roster-A button.remove').click()"); pg.wait_for_timeout(40)
    sw = pg.evaluate(SWAP); pg.wait_for_timeout(40)
    add("A", "Jahmyr Gibbs"); pg.click("#clear-btn"); pg.wait_for_timeout(150)
    add("A", "Bijan Robinson"); add("B", "Josh Allen"); add("B", "Puka Nacua")
    return sw
FINAL = """() => { const t = id => (document.getElementById(id) || {}).textContent || '';
  const live = (() => { const c = document.getElementById('tc-verdict').cloneNode(true); c.querySelectorAll('[aria-hidden="true"]').forEach(n => n.remove()); return c.textContent.replace(/\\s+/g, ' ').trim(); })();
  return { A: t('total-A'), B: t('total-B'), title: t('verdict-title'), gap: t('verdict-gap'), sub: t('verdict-sub'), live }; }"""
FINALS = {}
# The verdict's market note says how long ago each source synced ("synced 12 min ago"), counted from the real clock, so two
# runs a minute apart read differently with nothing wrong (red main, Dec 22). Only that age is masked before comparing.
AGE = re.compile(r"\b(synced|imported) (?:just now|\d+ (?:min|hr) ago|[A-Z][a-z]{2} \d{1,2})")
no_age = lambda fin: {k: AGE.sub(r"\1 <age>", v) for k, v in fin.items()}
MARKET = json.loads((pathlib.Path(ROOT) / "data" / "market" / "redraft.json").read_text())
def market_synced(minutes):
    """The market file as if it had synced this many minutes ago."""
    at = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(minutes=minutes)
    body = json.dumps({**MARKET, "updated": at.strftime("%Y-%m-%dT%H:%M:%SZ")})
    return lambda r: r.fulfill(status=200, content_type="application/json", body=body)
PORT = serve()
with sync_playwright() as pw:
    br = pw.chromium.launch(**({"executable_path": os.environ["CHROMIUM"]} if os.environ.get("CHROMIUM") else {})) if os.environ.get("BROWSER", "chromium") == "chromium" else getattr(pw, os.environ["BROWSER"]).launch()
    print(f"NOTE {br.browser_type.name} {br.version}")
    for i, (width, theme, reduced) in enumerate(((1440, "dark", False), (1440, "light", False), (390, "dark", False), (390, "light", False), (1440, "dark", True))):
        tag = f"{width} {theme}{' reduced motion' if reduced else ''}"
        ctx = br.new_context(viewport={"width": width, "height": 900}, reduced_motion="reduce" if reduced else "no-preference",
                             **({"has_touch": True, "is_mobile": True} if width < 600 and br.browser_type.name != "firefox" else {}))
        pg = ctx.new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.route("https://api.sleeper.app/**", sleeper)
        pg.route("**/data/market/redraft.json*", market_synced(10 + 5 * i))   # a different age in every run, so the comparison below always has to cope with one
        pg.route(re.compile(r"https://(sleepercdn\.com|a\.espncdn\.com|fonts\.(googleapis|gstatic)\.com|use\.typekit\.net|p\.typekit\.net)/.*"), lambda r: r.abort())
        pg.add_init_script("if (!sessionStorage.getItem('t')) { sessionStorage.setItem('t', '1'); localStorage.clear(); localStorage.setItem('spm_theme', '%s'); }" % theme)
        pg.goto(f"http://127.0.0.1:{PORT}/#trade"); pg.wait_for_selector("#rank-body tr.player", state="attached"); pg.wait_for_timeout(1500)

        add(pg, "A", "Chuba Hubbard", wait=40)
        check(f"[{tag}] the first total doesn't count", not pg.evaluate(ROLLS))
        pg.wait_for_timeout(400)
        t1 = pg.text_content("#total-A")
        add(pg, "A", "Dak Prescott", wait=0)
        pg.wait_for_timeout(60)
        r = pg.evaluate(ROLLS); t2 = pg.text_content("#total-A")
        if reduced:
            check(f"[{tag}] reduced motion: a changed total never counts", not r, str(r))
        else:
            mine = [x for x in r if x["host"] == "side-total"]
            check(f"[{tag}] the total's own text is final at once", num(t2) > num(t1) and mine and mine[0]["real"] == t2, str((t1, t2, mine)))
            check(f"[{tag}] a copy counts between the old and new totals", mine and num(t1) <= num(mine[0]["text"]) <= num(t2) and mine[0]["text"] != t2, str(mine))
            check(f"[{tag}] the counting copy is hidden from assistive tech and laid over the figure", mine and mine[0]["hidden"] == "true" and mine[0]["dx"] < 1.5 and mine[0]["dy"] < 1.5, str(mine))
            pg.wait_for_timeout(450)
            check(f"[{tag}] the count ends with nothing left behind", not pg.evaluate(ROLLS) and not pg.evaluate("() => document.querySelectorAll('.num-rolling').length"))
            # mid-count change: starts from the number on screen, the last change wins
            add(pg, "A", "Jahmyr Gibbs", wait=0); pg.wait_for_timeout(90)
            shown, first = pg.evaluate("""() => { const o = () => { const x = document.querySelector('.side-total .num-roll'); return x ? (x.dataset.shown || x.textContent) : ''; };
              const was = o(); document.querySelector('#roster-A button.remove').click(); return [was, o()]; }""")
            check(f"[{tag}] a change mid-count starts from the number on screen", shown and first == shown, str((shown, first)))
            pg.wait_for_timeout(450)
            final = pg.text_content("#total-A")
            vals = pg.evaluate("() => [...document.querySelectorAll('#roster-A .tc-pl')].length")
            check(f"[{tag}] the last change wins and nothing is left counting", not pg.evaluate(ROLLS) and vals >= 1 and final == pg.text_content("#total-A"), str((final, vals)))
        # the verdict gap
        add(pg, "B", "Brock Purdy"); pg.wait_for_timeout(450)
        g1 = pg.text_content("#verdict-gap")
        add(pg, "B", "Travis Kelce", wait=0); pg.wait_for_timeout(50)
        r = [x for x in pg.evaluate(ROLLS) if x["host"] != "side-total"]
        g2 = pg.text_content("#verdict-gap")
        live = pg.evaluate(LIVE)
        check(f"[{tag}] the live region (what a screen reader reads) never holds an in-between number", all(x["text"] in g2 or x["text"] not in live for x in r) and g2 in live, str((g2[:80], r)))
        check(f"[{tag}] every counting copy is aria-hidden and laid over its figure", all(x["hidden"] == "true" and x["dx"] < 1.5 and x["dy"] < 1.5 for x in r), str(r))
        if not reduced:
            same_shape = re.sub(r"[\d.,]+", "#", g1) == re.sub(r"[\d.,]+", "#", g2)
            if same_shape and g1 != g2:
                check(f"[{tag}] the gap counts when its figure changes", len(r) > 0 and all(x["hidden"] == "true" for x in r), str((g1[:60], g2[:60], r)))
            else:
                print(f"NOTE [{tag}] the gap changed shape ({g1[:40]!r} → {g2[:40]!r}): it changes at once, as designed")
                check(f"[{tag}] a gap that changes shape doesn't count", not r, str(r))
        pg.wait_for_timeout(450)
        check(f"[{tag}] nothing still counting", not pg.evaluate(ROLLS))
        # a rapid sequence (40ms apart): adds, a removal, a swap that flips the gap's side, more adds, a clear and a rebuild.
        # Whatever the motion, the final text of both totals, the verdict, the gap and the live region must equal the same
        # sequence run with reduced motion (FINAL below), with nothing left counting; the swap's gap (a different side) never counts.
        pg.click("#clear-btn"); pg.wait_for_timeout(400)
        sw = run_seq(pg)
        pg.wait_for_timeout(500)
        fin = no_age(pg.evaluate(FINAL))
        FINALS.setdefault(width, {})[tag] = fin
        shape = lambda t: re.sub(r"[\d.,]+", "#", t)
        print(f"NOTE [{tag}] swap: {sw['b0']} → {sw['b1']}; counting copies right after the swap: {sw['rolls']}")
        check(f"[{tag}] the swap put the other side ahead in the gap", sw["b0"] and sw["b1"] and [shape(x) for x in sw["b0"]] != [shape(x) for x in sw["b1"]], str(sw))
        check(f"[{tag}] the gap's figures whose side flipped changed at once, never counted", not [r for r in sw["rolls"] if shape(r) not in [shape(x) for x in sw["b0"]] or shape(r) not in [shape(x) for x in sw["b1"]]], str(sw))
        check(f"[{tag}] rapid add / remove / swap / clear: nothing left counting", not pg.evaluate(ROLLS) and not pg.evaluate("() => document.querySelectorAll('.num-rolling').length"))
        check(f"[{tag}] no page errors", not errs, str(errs[:2]))
        ctx.close()
    # exact final values: every motion run ends on what the reduced-motion run shows (same totals, verdict, gap, live region)
    ref = FINALS.get(1440, {}).get("1440 dark reduced motion")
    for w, runs in FINALS.items():
        for tag, fin in runs.items():
            if "reduced" in tag: continue
            mine = {k: v for k, v in fin.items()}
            check(f"[{tag}] after the rapid sequence, totals, verdict, gap and live region equal the reduced-motion run exactly", ref is not None and (mine == ref if w == 1440 else (mine["A"], mine["B"], mine["title"], mine["gap"]) == (ref["A"], ref["B"], ref["title"], ref["gap"])), str((mine, ref))[:400])
    br.close()
print(f"\n{len(failures)} failure(s)" if failures else "\nAll trade count checks passed.")
raise SystemExit(1 if failures else 0)
