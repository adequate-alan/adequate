#!/usr/bin/env python3
"""Trade calculator meter: the split eases to each new reading (Alan, Dec 11: "when calculating trades the meter shld be
gradual as u lockin players not instant").

  - first lock-in: the bar grows from the middle as the sides fade in, over --dur-meter (no jump to the split);
  - every change (add, remove, swap) eases from the position drawn on screen, and a change mid-move retargets from there;
  - it always lands exactly on the package-adjusted split the labels show (res.a / (res.a + res.b)), one-sided trades at the edge;
  - totals, labels, the meter's accessible label and the verdict are final in the same frame as the click;
  - clearing is instant (empty track at once); reduced motion: every change is instant.
Both themes, 1440 and 390 (touch). Synthetic league only.

Run: python3 tests/meter_glide_check.py
"""
import os, re, pathlib
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
src = (ROOT / "tests" / "league_hub_check.py").read_text()
exec(src.split("failures = []")[0])   # sleeper(), serve(), L1

failures = []
def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok or detail == "" else f"  [{detail}]"))
    if not ok: failures.append(name)

# Runs `js` (a click), then records the meter every frame for `ms`. `then` (optional) runs after `at` ms, mid-move.
ACT = """async ([js, ms, then, at]) => {
  const a = document.getElementById('meter-a'), m = document.getElementById('meter');
  const st = () => { const cs = getComputedStyle(a), mx = cs.transform; return { sx: mx === 'none' ? 1 : parseFloat(mx.split('(')[1]), op: +cs.opacity }; };
  const glide = () => { const g = a.getAnimations().find(x => x.effect && x.effect.getKeyframes().some(k => k.transform));
    if (!g) return null; const k = g.effect.getKeyframes(); return { state: g.playState, dur: g.effect.getComputedTiming().duration, from: parseFloat(String(k[0].transform).split('(')[1]), to: parseFloat(String(k[k.length - 1].transform).split('(')[1]) }; };
  const now = () => ({ aria: m.getAttribute('aria-label'), tA: document.getElementById('total-A').textContent, tB: document.getElementById('total-B').textContent,
                       title: document.getElementById('verdict-title').textContent, idle: m.classList.contains('idle') });
  const before = st(); eval(js); const sync = now(); const g0 = glide(); const out = []; let mid = null; const t0 = performance.now();
  await new Promise(res => { const f = () => { const t = performance.now() - t0;
    if (then && !mid && t >= at) { const s0 = st(); eval(then); mid = { t, before: s0, sync: now(), glide: glide() }; requestAnimationFrame(() => { mid.after = st(); f2(); }); return; }
    out.push({ t, ...st() }); if (t < ms) requestAnimationFrame(f); else res(); }; const f2 = () => { out.push({ t: performance.now() - t0, ...st() }); if (performance.now() - t0 < ms) requestAnimationFrame(f2); else res(); }; requestAnimationFrame(f); });
  const end = now(), v = id => { const e = document.querySelector('#' + id + ' .ml-v'); return e ? parseFloat(e.textContent.replace(/[^0-9.]/g, '')) : null; };
  const A = v('score-A'), B = v('score-B');
  return { before, sync, g0, end, out, mid, target: A == null ? null : (A + B > 0 ? A / (A + B) : .5) };
}"""
def act(pg, js, ms=700, then=None, at=0): return pg.evaluate(ACT, [js, ms, then, at])
def search(pg, side, name):
    pg.fill(f"#search-{side}", name); pg.wait_for_timeout(350); pg.wait_for_selector(f"#results-{side} button")
CLICK = lambda side: f"document.querySelector('#results-{side} button').click()"
REMOVE = "document.querySelector('#roster-A button.remove').click()"
at_t = lambda r, t: min(r["out"], key=lambda o: abs(o["t"] - t))

PORT = serve()
with sync_playwright() as pw:
    br = pw.chromium.launch(**({"executable_path": os.environ["CHROMIUM"]} if os.environ.get("CHROMIUM") else {})) if os.environ.get("BROWSER", "chromium") == "chromium" else getattr(pw, os.environ["BROWSER"]).launch()
    print(f"NOTE {br.browser_type.name} {br.version}")
    for width, theme, reduced in ((1440, "dark", False), (1440, "light", False), (390, "dark", False), (390, "light", False), (1440, "dark", True), (390, "dark", True)):
        tag = f"{width} {theme}{' reduced motion' if reduced else ''}"
        ctx = br.new_context(viewport={"width": width, "height": 900}, reduced_motion="reduce" if reduced else "no-preference",
                             **({"has_touch": True, "is_mobile": True} if width < 600 and br.browser_type.name != "firefox" else {}))
        pg = ctx.new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.route("https://api.sleeper.app/**", sleeper)
        pg.route(re.compile(r"https://(sleepercdn\.com|a\.espncdn\.com|fonts\.(googleapis|gstatic)\.com|use\.typekit\.net|p\.typekit\.net)/.*"), lambda r: r.abort())
        pg.add_init_script("if (!sessionStorage.getItem('t')) { sessionStorage.setItem('t', '1'); localStorage.clear(); localStorage.setItem('spm_theme', '%s'); }" % theme)
        pg.goto(f"http://127.0.0.1:{PORT}/#trade"); pg.wait_for_selector("#rank-body tr.player", state="attached"); pg.wait_for_timeout(1500)
        check(f"[{tag}] no trade: empty track", pg.evaluate("() => document.getElementById('meter').classList.contains('idle') && getComputedStyle(document.getElementById('meter-a')).opacity === '0'"))

        def landed(name, r, edge=None):
            e = r["out"][-1]
            check(f"[{tag}] {name}: lands on the package-adjusted split the labels show", r["target"] is not None and abs(e["sx"] - r["target"]) < .004 and e["op"] == 1, f"{e} vs {r['target']}")
            if edge is not None: check(f"[{tag}] {name}: a one-sided trade fills the bar", abs(e["sx"] - edge) < .001, str(e))
            sync = r["mid"]["sync"] if r.get("mid") else r["sync"]   # after a quick second change, its own frame
            check(f"[{tag}] {name}: totals, labels, accessible label and verdict are final in the click's own frame", sync == r["end"], f"{sync} vs {r['end']}")
        def glides(name, r, frm, first=False):
            tgt, half = r["target"], at_t(r, 120)
            if reduced:
                f0 = r["out"][0]
                check(f"[{tag}] {name}: reduced motion: the split is drawn at once", abs(f0["sx"] - tgt) < .004 and f0["op"] == 1, f"{f0} vs {tgt}")
                return
            span, g = tgt - frm, r["g0"]
            check(f"[{tag}] {name}: a glide starts from where the bar was drawn and ends on the split", g is not None and abs(g["from"] - frm) < .004 and abs(g["to"] - tgt) < .004, f"{g} vs {frm} → {tgt}")
            check(f"[{tag}] {name}: it takes about 450ms (Dec 12: 320ms read as a snap on iPhone)", g is not None and 420 <= g["dur"] <= 480, str(g))
            check(f"[{tag}] {name}: it waits, held at its start, until the redrawn calculator has been painted", g is not None and g["state"] == "paused", str(g))
            early = at_t(r, 60)
            p = (early["sx"] - frm) / span if abs(span) > .002 else None
            check(f"[{tag}] {name}: gradual, not a jump (about 60ms in, well short of the split)", p is not None and 0 <= p < .5, f"progress {p} at {early}")
            later = at_t(r, 260); q = (later["sx"] - frm) / span if abs(span) > .002 else None
            check(f"[{tag}] {name}: still visibly on its way about 260ms in", q is not None and .1 < q < .95, f"progress {q} at {later}")
            mono = all((b["sx"] - a["sx"]) * span >= -1e-4 for a, b in zip(r["out"], r["out"][1:]))
            check(f"[{tag}] {name}: moves one way, no overshoot", mono and all(min(frm, tgt) - .002 <= o["sx"] <= max(frm, tgt) + .002 for o in r["out"]))
            if first: check(f"[{tag}] {name}: the sides fade in with it", 0 < half["op"] < 1, str(half))

        search(pg, "A", "Chuba Hubbard"); r = act(pg, CLICK("A"))
        glides("first lock-in (one side)", r, .5, first=True); landed("first lock-in (one side)", r, edge=1)
        search(pg, "B", "Brock Purdy"); r = act(pg, CLICK("B"))
        glides("adding the other side", r, 1); landed("adding the other side", r)
        prev = r["out"][-1]["sx"]
        search(pg, "A", "Dak Prescott"); r = act(pg, CLICK("A"))
        glides("another add", r, prev); landed("another add", r)
        prev = r["out"][-1]["sx"]
        # quick change: add, then remove 110ms later while the bar is still moving
        search(pg, "B", "Travis Kelce"); r = act(pg, CLICK("B"), ms=820, then=REMOVE, at=150)
        m = r["mid"]
        if reduced:
            check(f"[{tag}] quick add then remove: instant both times", abs(m["after"]["sx"] - r["out"][-1]["sx"]) < .004, str(m))
        else:
            g = m["glide"]
            check(f"[{tag}] quick add then remove: the second change starts from where the bar is drawn (no jump)", g is not None and abs(g["from"] - m["before"]["sx"]) < .006, f"{m['before']} → glide {g}")
        landed("quick add then remove", r)
        prev = r["out"][-1]["sx"]
        r = act(pg, "document.getElementById('swap-btn').click()")
        if abs(r["target"] - prev) > .003: glides("swap", r, prev)
        landed("swap", r)
        r = act(pg, "document.getElementById('clear-btn').click()", ms=200)
        f0 = r["out"][0]
        check(f"[{tag}] clear: empty track at once", r["end"]["idle"] and f0["op"] == 0 and abs(f0["sx"] - .5) < .001, str(f0))
        search(pg, "B", "Josh Allen"); r = act(pg, CLICK("B"))
        glides("first lock-in after a clear (other side)", r, .5, first=True); landed("first lock-in after a clear (other side)", r, edge=0)
        check(f"[{tag}] no page errors", not errs, str(errs[:2]))
        ctx.close()
    br.close()

print(f"\n{'All meter glide checks passed.' if not failures else str(len(failures)) + ' meter glide check(s) failed.'}")
raise SystemExit(1 if failures else 0)
