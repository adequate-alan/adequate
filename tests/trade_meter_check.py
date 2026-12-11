#!/usr/bin/env python3
"""Trade calculator: the value meter (audit M14, Alan Dec 8).

Side A is the brand red and side B a neutral grey whatever the verdict; an empty trade shows an empty track; each end
says who receives and how much; the middle names the reading the bar shows, with raw beside each value only when raw
and package-adjusted differ. The bar's split, the verdict headline, the gap line and the scaleX transition are what
they were. Both themes, 1440 and 390, 2-team and 3-team. Synthetic league only.

Run: python3 tests/trade_meter_check.py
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

R = """() => { const g = id => document.getElementById(id), cs = (e, p) => getComputedStyle(e, p || null), num = t => Number(String(t || '').replace(/[^0-9.]/g, ''));
  const A = g('score-A'), B = g('score-B'), m = g('meter'), ma = g('meter-a'), mb = m.querySelector('.mb'), v = e => (e.querySelector('.ml-v') || {}).textContent || '', raw = e => (e.querySelector('.ml-raw') || {}).textContent || '';
  const lum = c => { const [r, gg, b] = c.match(/[\\d.]+/g).map(Number).map(x => { x /= 255; return x <= 0.03928 ? x / 12.92 : Math.pow((x + 0.055) / 1.055, 2.4); }); return 0.2126 * r + 0.7152 * gg + 0.0722 * b; };
  const ratio = (a, b) => { const x = lum(a), y = lum(b); return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05); };
  const sat = c => { const [r, gg, b] = c.match(/[\\d.]+/g).map(Number); return Math.max(r, gg, b) - Math.min(r, gg, b); };
  return { title: g('verdict-title').textContent.trim(), tcolor: cs(g('verdict-title')).color, heading: cs(document.querySelector('.verdict h2')).color, gap: g('verdict-gap').hidden ? '' : g('verdict-gap').innerText,
    kA: A.querySelector('.ml-k').textContent.trim(), kB: B.querySelector('.ml-k').textContent.trim(), vA: v(A), vB: v(B), rawA: raw(A), rawB: raw(B), mid: g('meter-read').hidden ? '' : g('meter-read').textContent,
    tA: g('total-A').textContent.trim(), tB: g('total-B').textContent.trim(), idle: m.classList.contains('idle'), opA: cs(ma).opacity, opB: cs(mb).opacity, sx: ma.style.transform, trans: cs(ma).transitionProperty + ' ' + cs(ma).transitionDuration, durm: cs(document.documentElement).getPropertyValue('--dur-meter'),
    ca: cs(ma).backgroundColor, cb: cs(mb).backgroundColor, track: cs(m).backgroundColor, satA: sat(cs(ma).backgroundColor), satB: sat(cs(mb).backgroundColor), abRatio: ratio(cs(ma).backgroundColor, cs(mb).backgroundColor), bTrack: ratio(cs(mb).backgroundColor, cs(m).backgroundColor),
    keyA: cs(A.querySelector('.ml-k'), '::before').backgroundColor, keyB: cs(B.querySelector('.ml-k'), '::before').backgroundColor, aria: m.getAttribute('aria-label'), wrapHidden: g('meter-wrap').hidden,
    fitA: A.getBoundingClientRect().right <= B.getBoundingClientRect().left + 1 || A.getBoundingClientRect().bottom <= B.getBoundingClientRect().top + 1, over: document.documentElement.scrollWidth - innerWidth,
    midFs: parseFloat(cs(g('meter-read')).fontSize) }; }"""
num = lambda t: float(re.sub(r"[^0-9.]", "", t) or 0)
def add(pg, side, name):
    pg.fill(f"#search-{side}", name); pg.wait_for_timeout(350); pg.locator(f"#results-{side} button").first.click(); pg.wait_for_timeout(300)

PORT = serve()
with sync_playwright() as pw:
    br = pw.chromium.launch(**({"executable_path": os.environ["CHROMIUM"]} if os.environ.get("CHROMIUM") else {}))
    for width, theme in ((1440, "dark"), (1440, "light"), (390, "dark"), (390, "light")):
        tag = f"{width} {theme}"
        ctx = br.new_context(viewport={"width": width, "height": 900}, **({"has_touch": True, "is_mobile": True} if width < 600 else {}))
        pg = ctx.new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.route("https://api.sleeper.app/**", sleeper)
        pg.route(re.compile(r"https://(sleepercdn\.com|a\.espncdn\.com|fonts\.(googleapis|gstatic)\.com)/.*"), lambda r: r.abort())
        pg.add_init_script("if (!sessionStorage.getItem('t')) { sessionStorage.setItem('t', '1'); localStorage.clear(); localStorage.setItem('spm_theme', '%s'); }" % theme)
        pg.goto(f"http://127.0.0.1:{PORT}/#trade"); pg.wait_for_selector("#rank-body tr.player", state="attached"); pg.wait_for_timeout(1500)

        # --- empty
        e = pg.evaluate(R)
        check(f"[{tag}] empty trade: an empty track, no numbers, no reading named", e["idle"] and e["opA"] == "0" and e["opB"] == "0" and not e["vA"] and not e["vB"] and not e["mid"], str((e["opA"], e["opB"], e["vA"], e["mid"])))
        check(f"[{tag}] empty trade: each end still says who receives", e["kA"].lower() == "you get" and e["kB"].lower() == "they get", str((e["kA"], e["kB"])))
        head0 = e["heading"]

        # --- one-sided
        add(pg, "A", "Chuba Hubbard"); o = pg.evaluate(R)
        check(f"[{tag}] one-sided: the bar is all side A, the other end reads 0", not o["idle"] and o["sx"] == "scaleX(1)" and num(o["vA"]) > 0 and num(o["vB"]) == 0 and o["title"] == "One-sided so far", str((o["sx"], o["vA"], o["vB"], o["title"])))

        # --- colours: fixed by side, never by verdict
        add(pg, "B", "Dak Prescott"); ev = pg.evaluate(R)
        check(f"[{tag}] side A is red, side B is a neutral grey, and they are easy to tell apart", ev["satA"] > 80 and ev["satB"] < 25 and ev["ca"] != ev["cb"], str((ev["ca"], ev["cb"])))
        check(f"[{tag}] the grey stands off the empty track", ev["bTrack"] >= 1.5, str(round(ev["bTrack"], 2)))
        check(f"[{tag}] each label's colour key matches its side of the bar", ev["keyA"] == ev["ca"] and ev["keyB"] == ev["cb"], str((ev["keyA"], ev["keyB"])))
        check(f"[{tag}] close trade: the split is the values shown", abs(num(ev["vA"]) / (num(ev["vA"]) + num(ev["vB"])) - float(re.search(r"[\d.]+", ev["sx"]).group(0))) < 0.002, str((ev["vA"], ev["vB"], ev["sx"])))
        check(f"[{tag}] same reading both ways: each value once, the middle says total value", not ev["rawA"] and not ev["rawB"] and ev["mid"] == "Bar shows total value" and num(ev["vA"]) == num(ev["tA"]) and num(ev["vB"]) == num(ev["tB"]), str((ev["rawA"], ev["mid"], ev["vA"], ev["tA"])))
        check(f"[{tag}] the bar still eases (the meterTo glide over --dur-meter; motion itself: meter_glide_check)", ev["durm"].strip() == "320ms", ev["durm"])
        check(f"[{tag}] the meter has a text alternative", "You get" in (ev["aria"] or "") and "They get" in ev["aria"], str(ev["aria"]))
        check(f"[{tag}] the labels don't collide", ev["fitA"] and ev["over"] <= 0, str(ev["over"]))

        # --- lopsided each way: colours and headline colour don't follow the winner
        pg.click("#clear-btn"); pg.wait_for_timeout(300)
        add(pg, "A", "Brock Purdy"); add(pg, "B", "Jahmyr Gibbs"); l1 = pg.evaluate(R)
        pg.click("#swap-btn"); pg.wait_for_timeout(500); l2 = pg.evaluate(R)
        check(f"[{tag}] lopsided: side colours are the same whoever is ahead", l1["ca"] == l2["ca"] == ev["ca"] and l1["cb"] == l2["cb"] == ev["cb"] and num(l1["vA"]) < num(l1["vB"]) and num(l2["vA"]) > num(l2["vB"]), str((l1["vA"], l1["vB"], l2["vA"], l2["vB"])))
        check(f"[{tag}] the verdict headline keeps the heading colour either way", l1["tcolor"] == l2["tcolor"] == head0, str((l1["tcolor"], l2["tcolor"], head0)))
        check(f"[{tag}] the verdict wording is unchanged", "robbed" in l1["title"] or "steal" in l1["title"].lower() or "edge" in l1["title"].lower() or "value" in l1["title"].lower(), l1["title"])

        # --- readings disagree: both shown, the bar's reading named
        pg.click("#clear-btn"); pg.wait_for_timeout(300)
        add(pg, "A", "Jaxon Smith-Njigba"); add(pg, "B", "Dak Prescott"); add(pg, "B", "DJ Moore"); d = pg.evaluate(R)
        check(f"[{tag}] uneven package: the middle says the bar shows package-adjusted value", d["mid"] == "Bar shows package-adjusted value", d["mid"])
        check(f"[{tag}] raw sits beside each value and equals the side totals", num(d["rawA"]) == num(d["tA"]) and num(d["rawB"]) == num(d["tB"]) and d["rawA"].startswith("raw") and num(d["vB"]) != num(d["rawB"]), str((d["rawA"], d["tA"], d["rawB"], d["tB"], d["vB"])))
        check(f"[{tag}] the bar's split is the package-adjusted values", abs(num(d["vA"]) / (num(d["vA"]) + num(d["vB"])) - float(re.search(r"[\d.]+", d["sx"]).group(0))) < 0.002)
        check(f"[{tag}] the gap line still gives both readings in words", "Raw asset value" in d["gap"] and "Package-adjusted" in d["gap"], d["gap"][:120])
        check(f"[{tag}] the small labels are at least 9.5px", d["midFs"] >= 9.5, str(d["midFs"]))

        # --- 3-team: no meter, as before
        pg.click("#add-third"); pg.wait_for_timeout(500); t = pg.evaluate(R)
        check(f"[{tag}] 3-team trades show no meter", t["wrapHidden"])
        pg.click("#remove-third"); pg.wait_for_timeout(400)
        check(f"[{tag}] back to two teams the meter returns", not pg.evaluate(R)["wrapHidden"])
        check(f"[{tag}] no page errors", not errs, "; ".join(errs[:2]))
        ctx.close()
    br.close()

print(f"\n{len(failures)} failure(s)")
sys.exit(1 if failures else 0)
