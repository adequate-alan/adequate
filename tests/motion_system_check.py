#!/usr/bin/env python3
"""The restrained motion system pass (Alan, Jan 2, 2027; DESIGN.md "Motion system pass"). Presentation only: every check
reads the final state in the same task as the action, and none of it depends on an animation finishing.

  A  hover is for pointers that hover: every :hover rule sits under @media (hover: hover) and (pointer: fine); no
     transition: all; the short timings are tokens (--dur-hover / --dur-ctl / --dur-state); the loading ring stands
     still under reduced motion;
  B  player drawer: opens in the same task, focus inside it, at full opacity from the first frame, reduced motion has no
     entrance, a rapid open / close / open ends open on the last player and the board takes a click right after close;
  C  rapid section switches end on the last one: one panel shown, ARIA matching, nothing left running on a hidden panel;
  D  charts: every point reachable by keyboard (one tab stop per chart, arrows / Home / End), the card shows that
     point's detail, the week being read is emphasised without moving or resizing anything, the weekly axis never
     prints overlapping week labels at 390 / 320 while every week keeps its point and detail, the Ranking History
     metric switch is final at once (opacity-only entrance, none under reduced motion);
  E  trade calculator outcomes are exact and symmetric (Gibbs for Josh Allen, swapped, cleared with Undo);
  F  Trade Finder cards at 768 (two columns) and 390 / 430 / 1440 / 1920: a long verdict wraps inside its card, the
     page never scrolls sideways, both themes;
  G  the Rankings arrow-key hint ends when Rankings is left and never takes an Undo message with it;
  H  a chart point read by keyboard keeps focus, its card and aria-describedby through a resize, a late resize, a
     scroll from the new layout and a font-load redraw (each fired on purpose, twice); Escape order unchanged; a card closed with Escape stays closed through
     a fresh resize, scroll or font load until focus moves to another point.
Synthetic league only, frozen clock. Run: python3 tests/motion_system_check.py   (CHROMIUM=/path/to/chromium if needed)
"""
import os, re, json
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
src = open(os.path.join(ROOT, "tests", "league_hub_check.py")).read()
exec(src.split("failures = []")[0])   # sleeper(), serve(), L1, freeze(), FRIDAY

failures = []
def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok or detail == "" else f"  [{detail}]"))
    if not ok: failures.append(name)

PORT = serve()
BLOCK = re.compile(r"https://(sleepercdn\.com|a\.espncdn\.com|fonts\.(googleapis|gstatic)\.com|use\.typekit\.net|p\.typekit\.net|api\.github\.com)/.*")
LONG = "Split: you get more value, they get the better package"

def page(br, width, theme="dark", reduced=False, touch=False, league=False, hash_="rankings"):
    ctx = br.new_context(viewport={"width": width, "height": 900}, reduced_motion="reduce" if reduced else "no-preference",
                         **({"has_touch": True, "is_mobile": True} if touch else {}))
    pg = ctx.new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.route("https://api.sleeper.app/**", sleeper); pg.route(BLOCK, lambda r: r.abort()); freeze(pg, FRIDAY)
    pg.add_init_script("if (!sessionStorage.getItem('t')) { sessionStorage.setItem('t', '1'); localStorage.clear(); localStorage.setItem('spm_theme', '%s'); }" % theme)
    pg.goto(f"http://127.0.0.1:{PORT}/#{hash_}"); pg.wait_for_selector("#rank-body tr.player", state="attached"); pg.wait_for_timeout(1200)
    if league:
        pg.evaluate("() => { const b = document.createElement('button'); b.dataset.act = 'account'; document.getElementById('league-menu').append(b); b.click(); b.remove(); }")
        pg.wait_for_timeout(400); pg.fill("#sd-username", "tester"); pg.press("#sd-username", "Enter")
        pg.wait_for_selector("#sd-leagues [data-league='L1']"); pg.wait_for_timeout(200)
        pg.click("#sd-leagues [data-league='L1']"); pg.wait_for_function("() => !document.querySelector('dialog[open]')"); pg.wait_for_timeout(1500)
    return ctx, pg, errs

CSSOM = """() => { const bad = [], all = [], mixed = [];
  const walk = (rules, gated) => { for (const r of rules) {
    if (r.type === CSSRule.MEDIA_RULE || r.type === CSSRule.SUPPORTS_RULE || (window.CSSContainerRule && r instanceof CSSContainerRule)) {
      const t = r.conditionText || (r.media && r.media.mediaText) || ''; walk(r.cssRules, gated || (/hover:\\s*hover/.test(t) && /pointer:\\s*fine/.test(t))); continue; }
    if (r.type !== CSSRule.STYLE_RULE) continue;
    if (r.selectorText.includes(':hover') && !gated) bad.push(r.selectorText.slice(0, 80));
    if (gated) for (const m of r.selectorText.matchAll(/:(?:is|where)[(]([^()]*)[)]/g)) { const parts = m[1].split(','); if (parts.some(x => x.includes(':hover')) && parts.some(x => !x.includes(':hover'))) mixed.push(r.selectorText.slice(0, 80)); }
    const tp = r.style.transitionProperty; if (tp && tp.split(',').some(x => x.trim() === 'all') && r.style.transitionDuration !== '0s' && r.style.transition !== 'none') all.push(r.selectorText.slice(0, 80));
  } };
  for (const sh of document.styleSheets) { try { walk(sh.cssRules, false); } catch (e) {} }
  const cs = getComputedStyle(document.documentElement), tok = n => cs.getPropertyValue(n).trim();
  return { bad, all, mixed, tokens: [tok('--dur-hover'), tok('--dur-ctl'), tok('--dur-state')] }; }"""

with sync_playwright() as pw:
    br = pw.chromium.launch(**({"executable_path": os.environ["CHROMIUM"]} if os.environ.get("CHROMIUM") else {}))
    print(f"NOTE {br.browser_type.name} {br.version}")

    # ---------- A: hover gating, tokens ----------
    ctx, pg, errs = page(br, 1440)
    r = pg.evaluate(CSSOM)
    check("[A] every :hover rule is under (hover: hover) and (pointer: fine)", not r["bad"], f"{len(r['bad'])}: {r['bad'][:4]}")
    check("[A] no gated rule hides a non-hover state (.mine, :focus-within) inside :is(…:hover…)", not r["mixed"], str(r["mixed"]))
    check("[A] no rule transitions 'all'", not r["all"], str(r["all"][:4]))
    check("[A] the short timings are tokens", r["tokens"] == ["100ms", "160ms", "180ms"], str(r["tokens"]))
    html = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
    lit = [d for d in re.findall(r"transition:\s*[^;}]*", "".join(re.findall(r"<style[^>]*>(.*?)</style>", html, flags=re.S)))
           if re.search(r"(?<![\w.(-])(?:0?\.\d+s|\d+ms)", d)]
    check("[A] transitions name their duration by token (four older exceptions, none new)", len(lit) <= 4, f"{len(lit)}: {lit[:5]}")
    for pagefile in ("index.html", "legal.html"):
        t = open(os.path.join(ROOT, pagefile), encoding="utf-8").read()
        check(f"[A] {pagefile}: no 'transition: all' in the source", not re.search(r"transition(-property)?:\s*all\b", t))
    ctx.close()
    ctx, pg, errs = page(br, 390, touch=True)
    hov = pg.evaluate("matchMedia('(hover: hover) and (pointer: fine)').matches")
    tab = pg.locator("#tab-trade"); before = tab.evaluate("e => getComputedStyle(e).color"); tab.hover(); pg.wait_for_timeout(250)
    check("[A] touch: a control under the finger takes no hover look", hov is False and tab.evaluate("e => getComputedStyle(e).color") == before, f"fine={hov}")
    ctx.close()
    for theme in ("dark", "light"):   # states that are not hover keep working on a coarse pointer
        ctx, pg, errs = page(br, 390, theme=theme, touch=True, league=True)
        pg.evaluate("location.hash = 'rankings'"); pg.wait_for_timeout(900)
        st = pg.evaluate("""() => { const tag = document.querySelector('#rank-body tr.player.mine .tier-tag'), other = document.querySelector('#rank-body tr.player:not(.mine) .tier-tag');
          const probe = document.createElement('i'); probe.style.color = 'var(--text-secondary)'; document.body.append(probe); const want = getComputedStyle(probe).color; probe.remove();
          return tag ? { mine: getComputedStyle(tag).color, want, other: other ? getComputedStyle(other).color : null } : null; }""")
        if st: check(f"[A touch {theme}] the tier tag on my rows keeps its stronger colour without hover", st["mine"] == st["want"] and (theme == "light" or st["other"] != st["want"]), str(st))   # light: every tier tag already has it
        else: print(f"NOTE [A touch {theme}] no tier tag on a row of mine at this width")
        pg.evaluate("location.hash = 'finder'"); pg.wait_for_timeout(1500)
        st = pg.evaluate("""() => { const c = document.querySelector('#panel-finder .tf-card'); if (!c) return null; c.classList.add('bad-fit');
          const f = c.querySelector('.face, img'), b = c.querySelector('button, a, [tabindex]'); const rest = getComputedStyle(f).opacity; b.focus(); const foc = getComputedStyle(f).opacity; b.blur(); c.classList.remove('bad-fit');
          return { rest, foc }; }""")
        if st: check(f"[A touch {theme}] focus inside a dimmed Trade Finder idea restores its portraits without hover", st["foc"] == "1" and float(st["rest"]) < 1, str(st))
        check(f"[A touch {theme}] no page errors", not errs, str(errs[:2])); ctx.close()

    # ---------- B: player drawer ----------
    for reduced in (False, True):
        tag = "reduced motion" if reduced else "motion"
        ctx, pg, errs = page(br, 1440, reduced=reduced)
        names = pg.evaluate("[...document.querySelectorAll('#rank-body tr.player .pl-name')].slice(0, 3).map(n => n.textContent.trim())")
        st = pg.evaluate("""() => { const n = document.querySelectorAll('#rank-body tr.player .pl-name')[0]; n.focus(); n.click();
          const d = document.getElementById('player-modal'), cs = getComputedStyle(d);
          return { open: d.open, focusIn: d.contains(document.activeElement) || document.activeElement === d, op: +cs.opacity, anim: cs.animationName, dur: cs.animationDuration,
                   name: (d.querySelector('.pm-name, h2') || d).textContent.trim().slice(0, 40) }; }""")
        check(f"[B {tag}] the drawer is open with his name in the same task", st["open"] and names[0].split(" ")[0] in st["name"], str(st))
        check(f"[B {tag}] it is at full opacity from the first frame (focus and data never dimmed)", st["op"] == 1, str(st["op"]))
        if reduced: check("[B reduced motion] no entrance animation", st["anim"] == "none" or st["dur"] in ("0s", "1e-05s"), f"{st['anim']} {st['dur']}")
        else: check("[B motion] the entrance is the drawer slide over --dur-panel", st["anim"] == "pm-slide" and st["dur"] == "0.18s", f"{st['anim']} {st['dur']}")
        pg.wait_for_timeout(60)
        foc = pg.evaluate("() => { const d = document.getElementById('player-modal'); return d.contains(document.activeElement) || document.activeElement === d; }")
        check(f"[B {tag}] focus is inside the drawer", foc)
        # rapid: close, open the 2nd, close, open the 3rd, all inside one task
        st = pg.evaluate("""() => { const d = document.getElementById('player-modal'), ns = document.querySelectorAll('#rank-body tr.player .pl-name');
          d.close(); ns[1].click(); d.close(); ns[2].click();
          return { open: d.open, name: (d.querySelector('.pm-name, h2') || d).textContent.trim().slice(0, 40) }; }""")
        check(f"[B {tag}] rapid open / close / open ends open on the last player", st["open"] and names[2].split(" ")[0] in st["name"], str(st))
        pg.keyboard.press("Escape")
        hitok = pg.evaluate("""() => { const d = document.getElementById('player-modal'); if (d.open) return 'still open';
          const n = document.querySelectorAll('#rank-body tr.player .pl-name')[1], r = n.getBoundingClientRect(), e = document.elementFromPoint(r.left + 4, r.top + r.height / 2);
          return e && e.closest('tr') === n.closest('tr') ? 'ok' : 'covered by ' + (e && e.className); }""")
        check(f"[B {tag}] right after closing, the board takes the click (nothing left over it)", hitok == "ok", hitok)
        check(f"[B {tag}] no page errors", not errs, str(errs[:2])); ctx.close()

    # ---------- C: rapid section switches ----------
    ctx, pg, errs = page(br, 1440, league=True)
    st = pg.evaluate("""() => { for (const k of ['trade', 'league', 'myteam', 'finder', 'rankings', 'league', 'trade']) document.getElementById('tab-' + k).click();
      const shown = [...document.querySelectorAll('main section[role=tabpanel]')].filter(p => !p.hidden).map(p => p.id);
      const sel = [...document.querySelectorAll('.tabs [role=tab][aria-selected=true]')].map(t => t.id);
      const stray = [...document.querySelectorAll('main section[role=tabpanel]')].filter(p => p.hidden && p.getAnimations().some(a => a.playState === 'running')).map(p => p.id);
      return { shown, sel, stray, hash: location.hash }; }""")
    check("[C] seven section clicks in one task end on the last: one panel, matching tab", st["shown"] == ["panel-trade"] and st["sel"] == ["tab-trade"] and st["hash"] == "#trade", str(st))
    check("[C] nothing is left running on a hidden panel", not st["stray"], str(st["stray"]))
    pg.wait_for_timeout(400)
    op = pg.evaluate("getComputedStyle(document.getElementById('panel-trade')).opacity")
    check("[C] the shown panel settles fully opaque", op == "1", op); check("[C] no page errors", not errs, str(errs[:2])); ctx.close()

    # ---------- D: charts ----------
    GEO = "() => [...document.querySelectorAll('#player-body .pf-chart path.bar')].map(p => { const b = p.getBBox(); return [b.x, b.y, b.width, b.height].map(v => Math.round(v * 10) / 10).join(','); }).join('|')"
    ctx, pg, errs = page(br, 1440)
    pg.locator("#rank-body tr.player .pl-name").first.click(); pg.wait_for_timeout(900)
    pg.evaluate("() => document.querySelector('#player-body [data-pp-tab=perf]').click()"); pg.wait_for_timeout(700)
    info = pg.evaluate("""() => [...document.querySelectorAll('#player-body .chart')].map(c => { const h = [...c.querySelectorAll('.hit')];
      return { n: h.length, stops: h.filter(x => x.getAttribute('tabindex') === '0').length, labelled: h.every(x => x.getAttribute('aria-label') === x.dataset.tip && x.getAttribute('role') === 'img'), role: c.getAttribute('role'), name: !!c.getAttribute('aria-label') }; })""")
    check("[D] the performance tab draws a chart with points", bool(info) and all(c["n"] > 0 for c in info), str(info))
    check("[D] each chart is one tab stop; every point is a labelled graphic", all(c["stops"] == 1 and c["labelled"] and c["role"] == "group" and c["name"] for c in info), str(info))
    geo0 = pg.evaluate(GEO)
    pg.evaluate("document.querySelector('#player-body .pf-chart .hit[tabindex=\"0\"]').focus({ focusVisible: true })"); pg.keyboard.press("ArrowLeft"); pg.wait_for_timeout(200)
    st = pg.evaluate("""() => { const a = document.activeElement, all = [...a.closest('svg').querySelectorAll('.hit')], hc = document.getElementById('hc'), sl = a.closest('.sl'), bar = sl && sl.querySelector('.bar');
      const others = [...a.closest('svg').querySelectorAll('.sl .bar')].filter(b => b !== bar).map(b => getComputedStyle(b).opacity);
      return { idx: all.indexOf(a), n: all.length, tip: a.dataset.tip, card: hc && !hc.hidden ? hc.textContent : null, bar: bar ? getComputedStyle(bar).opacity : null, others: [...new Set(others)], stops: all.filter(x => x.getAttribute('tabindex') === '0').length }; }""")
    check("[D] Arrow Left moves to the week before and shows its detail", st["idx"] == st["n"] - 2 and st["card"] is not None and st["tip"] in st["card"], str(st)[:300])
    check("[D] still one tab stop after moving", st["stops"] == 1, str(st["stops"]))
    pg.wait_for_timeout(200)
    st2 = pg.evaluate("""() => { const a = document.activeElement, sl = a.closest('.sl'), bar = sl && sl.querySelector('.bar'); return bar ? getComputedStyle(bar).opacity : 'no bar'; }""")
    check("[D] the week being read is emphasised (its bar at full strength, when he played)", st2 in ("1", "no bar"), st2)
    check("[D] emphasis moves and resizes nothing", pg.evaluate(GEO) == geo0)
    pg.keyboard.press("Home"); pg.wait_for_timeout(150)
    check("[D] Home goes to the first week", pg.evaluate("[...document.activeElement.closest('svg').querySelectorAll('.hit')].indexOf(document.activeElement)") == 0)
    want = pg.evaluate("[...document.activeElement.closest('svg').querySelectorAll('.hit')].indexOf(document.activeElement)")
    pg.keyboard.press("ArrowRight"); pg.wait_for_timeout(200)
    pg.set_viewport_size({"width": 1380, "height": 900}); pg.wait_for_timeout(500)   # the resize redraws every chart
    st = pg.evaluate("""() => { const a = document.activeElement, ok = a && a.matches && a.matches('.hit'); const all = ok ? [...a.closest('svg').querySelectorAll('.hit')] : [];
      return { idx: all.indexOf(a), stops: [...document.querySelectorAll('#player-body .chart')].map(c => c.querySelectorAll('.hit[tabindex="0"]').length) }; }""")
    check("[D] a redraw (resize) keeps focus on the same point, one tab stop per chart", st["idx"] == want + 1 and all(n == 1 for n in st["stops"]), f"{st} want {want + 1}")
    pg.keyboard.press("ArrowLeft"); pg.wait_for_timeout(250)
    check("[D] the card is showing for the focused point", pg.evaluate("() => { const hc = document.getElementById('hc'); return !!hc && !hc.hidden && document.activeElement.getAttribute('aria-describedby') === 'hc'; }"))
    pg.keyboard.press("Escape"); pg.wait_for_timeout(100)
    st = pg.evaluate("() => ({ card: !document.getElementById('hc').hidden, open: document.getElementById('player-modal').open, on: document.activeElement.matches('.hit') })")
    check("[D] the first Escape closes only the card: the drawer stays and the point keeps focus", not st["card"] and st["open"] and st["on"], str(st))
    pg.keyboard.press("Escape"); pg.wait_for_timeout(100)
    check("[D] the next Escape closes the drawer", not pg.evaluate("document.getElementById('player-modal').open"))
    pg.locator("#rank-body tr.player .pl-name").first.click(); pg.wait_for_timeout(700)
    # Ranking History metric switch
    pg.evaluate("() => { const t = document.getElementById('pp-tab-history') || [...document.querySelectorAll('[data-pp-tab]')].find(b => /history/i.test(b.dataset.ppTab)); t && t.click(); }"); pg.wait_for_timeout(700)
    if pg.locator("#player-body [data-rh-metric='value']").count():
        st = pg.evaluate("""() => { const ax = () => [...document.querySelectorAll('#player-body .rh-chart svg > text.rh-ax[text-anchor=start], #player-body .rh-chart svg > text.rh-ax[text-anchor=middle]')].slice(-3).map(t => t.textContent + '@' + t.getAttribute('x')).join('|');
          const dates0 = ax(); document.querySelector("#player-body [data-rh-metric='value']").click();
          const svg = document.querySelector('#player-body .rh-chart svg'), plot = svg.querySelector('.rh-plot'), an = plot.getAnimations();
          return { label: svg.getAttribute('aria-label'), pressed: document.querySelector("#player-body [data-rh-metric='value']").getAttribute('aria-pressed'), same: dates0 === ax(),
                   props: an.flatMap(a => a.effect.getKeyframes().flatMap(k => Object.keys(k).filter(x => !['offset', 'easing', 'composite', 'computedOffset'].includes(x)))), from: an.length ? +getComputedStyle(plot).opacity : 1,
                   pts: svg.querySelectorAll('.rh-hit[data-tip]').length, dots: svg.querySelectorAll('.rh-pt').length }; }""")
        check("[D] Ranking History: the new series, its label and the pressed state are final at once", st["label"] == "AM value over time" and st["pressed"] == "true", str(st))
        check("[D] Ranking History: the time axis doesn't move on a metric switch", st["same"])
        check("[D] Ranking History: the series eases in by opacity only, from a visible start", set(st["props"]) == {"opacity"} and st["from"] >= .35, str(st))
        check("[D] Ranking History: every dot has a card (pointer, tap, keyboard)", st["pts"] == st["dots"] > 0, str(st))
    else: print("NOTE no Ranking History chart for the first player on this board")
    check("[D] no page errors", not errs, str(errs[:2])); ctx.close()
    if True:
        ctx, pg, errs = page(br, 1440, reduced=True)
        pg.locator("#rank-body tr.player .pl-name").first.click(); pg.wait_for_timeout(700)
        pg.evaluate("() => { const t = [...document.querySelectorAll('[data-pp-tab]')].find(b => /history/i.test(b.dataset.ppTab)); t && t.click(); }"); pg.wait_for_timeout(500)
        if pg.locator("#player-body [data-rh-metric='value']").count():
            n = pg.evaluate("""() => { document.querySelector("#player-body [data-rh-metric='value']").click(); return document.querySelector('#player-body .rh-plot').getAnimations().length; }""")
            check("[D reduced motion] the metric switch has no entrance", n == 0, str(n))
        ring = pg.evaluate("""() => { const p = document.createElement('p'); p.className = 'empty-note lg-loading'; p.textContent = 'Loading…'; document.body.append(p); const cs = getComputedStyle(p, '::before'); const r = [cs.animationName, cs.animationDuration, cs.width]; p.remove(); return r; }""")
        check("[A reduced motion] the loading ring is drawn and stands still", ring[2] == "12px" and (ring[0] == "none" or ring[1] in ("0s", "1e-05s")), str(ring))
        ctx.close()
    for width in (390, 320):
        ctx, pg, errs = page(br, width, touch=True)
        pg.locator("#rank-body tr.player .pl-name").first.click(); pg.wait_for_timeout(1000)
        st = pg.evaluate("""() => { const c = document.querySelector('#player-body .wk-chart'); if (!c) return null;
          const xs = [...c.querySelectorAll('text.wk-x')].map(t => t.getBoundingClientRect()), labels = [...c.querySelectorAll('text.wk-x')].map(t => t.textContent);
          let overlap = 0; for (let i = 1; i < xs.length; i++) if (xs[i].left < xs[i - 1].right + 1) overlap++;
          const hits = [...c.querySelectorAll('.hit')];
          return { labels, overlap, hits: hits.length, tips: hits.filter(h => /^Week \\d+/.test(h.dataset.tip)).length, first: hits[0].dataset.tip.match(/^Week \\d+/)[0], last: hits[hits.length - 1].dataset.tip.match(/^Week \\d+/)[0],
                   sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth }; }""")
        if st is None: print(f"NOTE [{width}] no weekly chart on the first player's overview"); ctx.close(); continue
        check(f"[D {width}] the weekly axis labels never touch", st["overlap"] == 0, str(st["labels"]))
        check(f"[D {width}] both ends of the axis are named", st["labels"][0] == "W" + st["first"].split(" ")[1] and st["labels"][-1] == "W" + st["last"].split(" ")[1], str(st["labels"]))
        check(f"[D {width}] every week keeps its point detail", st["hits"] == st["tips"] >= len(st["labels"]), f"{st['hits']} {st['tips']}")
        check(f"[D {width}] no sideways page scroll", st["sw"] <= st["cw"], f"{st['sw']} > {st['cw']}")
        if width == 390:   # a tap reads a week
            pg.locator("#player-body .wk-chart").scroll_into_view_if_needed(); pg.wait_for_timeout(200)
            box = pg.locator("#player-body .wk-chart .hit").nth(2).bounding_box()
            pg.touchscreen.tap(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2); pg.wait_for_timeout(300)
            card = pg.evaluate("() => { const hc = document.getElementById('hc'); return hc && !hc.hidden ? hc.textContent : null; }")
            check("[D 390] a tap on a week shows its detail", card is not None and "Week" in card, str(card)[:80])
            pg.evaluate("document.querySelector('#player-body .wk-chart .hit[tabindex=\"0\"]').focus()"); pg.keyboard.press("ArrowLeft"); pg.wait_for_timeout(250)
            pg.keyboard.press("Escape"); pg.wait_for_timeout(120)
            st2 = pg.evaluate("() => ({ card: !document.getElementById('hc').hidden, open: document.getElementById('player-modal').open, on: document.activeElement.matches('.hit') })")
            check("[D 390] phone sheet: the first Escape closes only the card", not st2["card"] and st2["open"] and st2["on"], str(st2))
            pg.keyboard.press("Escape"); pg.wait_for_timeout(150)
            check("[D 390] phone sheet: the next Escape closes the sheet", not pg.evaluate("document.getElementById('player-modal').open"))
        check(f"[D {width}] no page errors", not errs, str(errs[:2])); ctx.close()

    # ---------- E: trade calculator outcomes ----------
    ctx, pg, errs = page(br, 1440, hash_="trade")
    def add(side, name):
        pg.fill(f"#search-{side}", name); pg.wait_for_timeout(350); pg.locator(f"#results-{side} button").first.click(); pg.wait_for_timeout(300)
    READ = "() => ({ a: document.getElementById('total-A').textContent.trim(), b: document.getElementById('total-B').textContent.trim(), v: document.getElementById('verdict-title').textContent.trim(), na: document.querySelectorAll('#roster-A li.tc-pl').length, nb: document.querySelectorAll('#roster-B li.tc-pl').length })"
    val = lambda n: pg.evaluate("n => { const r = [...document.querySelectorAll('#rank-body tr.player')].find(r => r.querySelector('.pl-name').textContent.trim() === n); const v = r && r.querySelector('.val .num, .val .num-btn'); return v ? v.textContent.trim() : null; }", n)
    g, a = val("Jahmyr Gibbs"), val("Josh Allen")
    add("A", "Jahmyr Gibbs"); add("B", "Josh Allen"); one = pg.evaluate(READ)   # read at once, mid-count
    check("[E] totals are the two board values, final at once", g and a and one["a"] == g and one["b"] == a, f"{one} vs {g} / {a}")
    check("[E] a verdict is shown", len(one["v"]) > 3, one["v"])
    pg.wait_for_timeout(700); settled = pg.evaluate(READ)
    check("[E] nothing changes once the motion has ended", settled == one, f"{one} -> {settled}")
    sw = pg.locator("#tc-swap, [data-tc-swap]").first
    if sw.count() and sw.is_visible():
        sw.click(); two = pg.evaluate(READ)
        check("[E] swapped: the totals change sides and the verdict changes with them, at once", two["a"] == a and two["b"] == g and two["v"] != one["v"], str(two))
    clr = pg.locator("#tc-clear, [data-tc-clear]").first
    if clr.count() and clr.is_visible():
        clr.click(); three = pg.evaluate(READ); toast = pg.evaluate("document.getElementById('toast').textContent")
        check("[E] Clear empties both sides at once and offers Undo", three["na"] == 0 and three["nb"] == 0 and "Undo" in toast, f"{three} {toast}")
    check("[E] no page errors", not errs, str(errs[:2])); ctx.close()

    # ---------- F: Trade Finder cards ----------
    FIT = """long => { const de = document.documentElement, cards = [...document.querySelectorAll('#panel-finder .tf-cc')]; if (!cards.length) return null;
      const v = cards[0].querySelector('.tf-verdict-big'); if (long) v.textContent = long;
      const out = cards.filter(c => { const cr = c.getBoundingClientRect(); return [...c.querySelectorAll('.tf-verdict-big, .tf-team b, .tf-name')].some(e => e.getBoundingClientRect().right > cr.right + .5); }).length;
      const cols = new Set(cards.slice(0, 6).map(c => Math.round(c.getBoundingClientRect().left))).size;
      return { n: cards.length, out, cols, sw: de.scrollWidth, cw: de.clientWidth, fs: getComputedStyle(v).fontSize, clip: getComputedStyle(v).overflow + '/' + getComputedStyle(v).textOverflow, text: v.textContent }; }"""
    for width, theme in ((768, "light"), (768, "dark"), (390, "dark"), (430, "light"), (1440, "dark"), (1920, "light")):
        ctx, pg, errs = page(br, width, theme=theme, league=True, touch=width < 700)
        pg.evaluate("location.hash = 'finder'"); pg.wait_for_timeout(1500)
        for long in (None, LONG):
            tag = f"[F {width} {theme}{' long verdict' if long else ''}]"
            st = pg.evaluate(FIT, long)
            if st is None: check(f"{tag} the Trade Finder lists ideas", False); break
            check(f"{tag} nothing leaves its card and the page doesn't scroll sideways", st["out"] == 0 and st["sw"] <= st["cw"], str(st))
            if long: check(f"{tag} the copy is whole, at its size, not clipped", st["text"] == LONG and st["fs"] == "15.68px" and "ellipsis" not in st["clip"] and "hidden" not in st["clip"], str(st))
        if width == 768: check(f"[F 768 {theme}] the list keeps its two columns", st and st["cols"] == 2, str(st))
        check(f"[F {width} {theme}] no page errors", not errs, str(errs[:2])); ctx.close()

    # ---------- G: the arrow-key hint belongs to Rankings ----------
    ctx, pg, errs = page(br, 1440)
    vis = lambda: pg.evaluate("[...document.querySelectorAll('.toast:not(.toast-ghost)')].filter(t => !t.hidden).map(t => t.textContent)")
    hint = pg.evaluate("document.getElementById('rk-keys').textContent")
    pg.evaluate("document.querySelector('#rank-body tr.player .pl-link').focus()"); pg.keyboard.press("ArrowDown"); pg.wait_for_timeout(300)
    check("[G] the hint shows on Rankings from the keyboard", any(hint in t for t in vis()), str(vis()))
    pg.click("#tab-trade"); now = vis()
    check("[G] leaving Rankings ends the hint at once", not any(hint in t for t in now), str(now))
    pg.wait_for_timeout(300)
    pg.fill("#search-A", "Jahmyr Gibbs"); pg.wait_for_timeout(350); pg.locator("#results-A button").first.click(); pg.wait_for_timeout(300)
    pg.locator("#roster-A li.tc-pl button").last.click(); pg.wait_for_timeout(200)
    check("[G] a removal offers Undo", any("Undo" in t for t in vis()), str(vis()))
    pg.click("#tab-rankings"); pg.wait_for_timeout(150); pg.click("#tab-trade"); pg.wait_for_timeout(150); now = vis()
    check("[G] section switches never take the Undo message", any("Undo" in t for t in now), str(now))
    pg.locator(".toast .toast-act").first.click(); pg.wait_for_timeout(200)
    check("[G] Undo puts the player back", pg.evaluate("document.querySelectorAll('#roster-A li.tc-pl').length") == 1)
    check("[G] no page errors", not errs, str(errs[:2])); ctx.close()

    # H: the keyboard-read chart point keeps its card through a resize and everything a resize sets off (Alan, Jan 2:
    # one run in three lost it, so the next Escape closed the drawer). Each cause is fired on purpose, so every run
    # is the same: a late second resize, a scroll from the new layout, a font-load redraw; each one twice.
    ST = """() => { const a = document.activeElement, hc = document.getElementById('hc'); return { hit: !!(a && a.matches && a.matches('.hit:focus-visible')), tip: a && a.dataset ? a.dataset.tip || '' : '', desc: a && a.getAttribute ? a.getAttribute('aria-describedby') : null, card: !!(hc && !hc.hidden), text: hc ? hc.textContent : '', stops: document.querySelectorAll('#player-body svg.pf-chart .hit[tabindex="0"]').length, n: document.querySelectorAll('#player-body svg.pf-chart .hit').length, open: document.getElementById('player-modal').open }; }"""
    CAUSE = {"plain resize": "",
             "late second resize": "setTimeout(() => window.dispatchEvent(new Event('resize')), 200)",
             "scroll from the new layout": "setTimeout(() => document.dispatchEvent(new Event('scroll')), 200)",
             "scroll before the redraw": "setTimeout(() => document.dispatchEvent(new Event('scroll')), 40)",
             "font-load redraw": "setTimeout(() => document.fonts.dispatchEvent(new Event('loadingdone')), 200)"}
    for cause, js in CAUSE.items():
        for rep in (1, 2):
            ctx, pg, errs = page(br, 1440)
            pg.evaluate("document.querySelectorAll('#rank-body tr.player .pl-name')[0].click()"); pg.wait_for_timeout(500)
            pg.evaluate("document.querySelector('#player-body [data-pp-tab=perf]').click()"); pg.wait_for_timeout(350)
            pg.keyboard.press("Tab"); pg.evaluate("() => [...document.querySelectorAll('#player-body svg.pf-chart .hit')].pop().focus()")
            for k in ("ArrowLeft", "Home", "ArrowRight"): pg.keyboard.press(k)
            n0 = pg.evaluate(ST)["n"]
            pg.set_viewport_size({"width": 1380, "height": 900}); pg.keyboard.press("ArrowLeft")
            if js: pg.evaluate("() => { %s; }" % js)
            pg.wait_for_timeout(750); st = pg.evaluate(ST)
            check(f"[H {cause} #{rep}] the focused week keeps focus, its card and aria-describedby; one tab stop, same points",
                  st["hit"] and st["tip"].startswith("2026 · Week 1 ") and st["desc"] == "hc" and st["card"] and st["text"] == st["tip"] and st["stops"] == 1 and st["n"] == n0, str(st))
            pg.keyboard.press("Escape"); pg.wait_for_timeout(120); e1 = pg.evaluate(ST)
            check(f"[H {cause} #{rep}] first Escape closes the card only", e1["open"] and not e1["card"] and e1["hit"] and e1["desc"] is None, str(e1))
            pg.wait_for_timeout(300); e1b = pg.evaluate(ST)
            check(f"[H {cause} #{rep}] a dismissed card stays dismissed", not e1b["card"] and e1b["open"], str(e1b))
            pg.keyboard.press("Escape"); pg.wait_for_timeout(150)
            check(f"[H {cause} #{rep}] second Escape closes the drawer", not pg.evaluate("document.getElementById('player-modal').open"))
            check(f"[H {cause} #{rep}] no page errors", not errs, str(errs[:2])); ctx.close()
    # a card closed with Escape stays closed through a fresh resize, scroll or font load, until focus moves to another point
    for cause, js in {"fresh resize": None, "font-load redraw": "document.fonts.dispatchEvent(new Event('loadingdone'))", "scroll": "document.dispatchEvent(new Event('scroll'))"}.items():
        ctx, pg, errs = page(br, 1440)
        pg.evaluate("document.querySelectorAll('#rank-body tr.player .pl-name')[0].click()"); pg.wait_for_timeout(500)
        pg.evaluate("document.querySelector('#player-body [data-pp-tab=perf]').click()"); pg.wait_for_timeout(350)
        pg.keyboard.press("Tab"); pg.evaluate("() => [...document.querySelectorAll('#player-body svg.pf-chart .hit')].pop().focus()")
        for k in ("ArrowLeft", "Home", "ArrowRight"): pg.keyboard.press(k)
        pg.set_viewport_size({"width": 1380, "height": 900}); pg.keyboard.press("ArrowLeft"); pg.wait_for_timeout(750)
        a0 = pg.evaluate(ST); pg.keyboard.press("Escape"); pg.wait_for_timeout(150)
        if js: pg.evaluate("() => { %s; }" % js)
        else: pg.set_viewport_size({"width": 1360, "height": 900})
        pg.wait_for_timeout(750); st = pg.evaluate(ST)
        check(f"[H dismissed, then {cause}] the card shown before Escape stays closed; focus, the point and the drawer stay",
              a0["card"] and st["open"] and st["hit"] and st["tip"].startswith("2026 · Week 1 ") and not st["card"] and st["desc"] is None and st["stops"] == 1, str(st))
        pg.set_viewport_size({"width": 1340, "height": 900}); pg.wait_for_timeout(600); st = pg.evaluate(ST)
        check(f"[H dismissed, then {cause}] and through one more resize", st["hit"] and not st["card"] and st["desc"] is None and st["open"], str(st))
        pg.keyboard.press("ArrowRight"); pg.wait_for_timeout(200); st = pg.evaluate(ST)
        check(f"[H dismissed, then {cause}] moving to another point shows that point's card", st["card"] and st["desc"] == "hc" and st["text"] == st["tip"] and st["tip"].startswith("2026 · Week 2 "), str(st))
        pg.keyboard.press("ArrowLeft"); pg.wait_for_timeout(200); st = pg.evaluate(ST)
        check(f"[H dismissed, then {cause}] coming back to the first point shows its card again", st["card"] and st["tip"].startswith("2026 · Week 1 ") and st["text"] == st["tip"], str(st))
        pg.set_viewport_size({"width": 1400, "height": 900}); pg.wait_for_timeout(750); st = pg.evaluate(ST)
        check(f"[H dismissed, then {cause}] and it is kept through a resize as before", st["card"] and st["desc"] == "hc" and st["text"] == st["tip"], str(st))
        pg.keyboard.press("Escape"); pg.wait_for_timeout(120); pg.keyboard.press("Escape"); pg.wait_for_timeout(150)
        check(f"[H dismissed, then {cause}] Escape twice: card, then drawer", not pg.evaluate("document.getElementById('player-modal').open"))
        check(f"[H dismissed, then {cause}] no page errors", not errs, str(errs[:2])); ctx.close()
    # a pointer card is not brought back: hover semantics are unchanged
    ctx, pg, errs = page(br, 1440)
    pg.evaluate("document.querySelectorAll('#rank-body tr.player .pl-name')[0].click()"); pg.wait_for_timeout(500)
    pg.evaluate("document.querySelector('#player-body [data-pp-tab=perf]').click()"); pg.wait_for_timeout(350)
    bx = pg.locator("#player-body svg.pf-chart .hit").nth(2).bounding_box()
    pg.mouse.move(bx["x"] + 2, bx["y"] + 20); pg.mouse.move(bx["x"] + bx["width"] / 2, bx["y"] + 30); pg.wait_for_timeout(500)
    shown = pg.evaluate("!document.getElementById('hc').hidden")
    pg.evaluate("document.dispatchEvent(new Event('scroll'))"); pg.wait_for_timeout(400)
    check("[H] a hovered card still closes on scroll and is not brought back", shown and pg.evaluate("document.getElementById('hc').hidden"), str(shown))
    ctx.close()
    br.close()

print("\n" + ("All motion system checks passed." if not failures else f"{len(failures)} FAILED:\n  " + "\n  ".join(failures)))
raise SystemExit(1 if failures else 0)
