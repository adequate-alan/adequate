#!/usr/bin/env python3
"""Player drawer charts: labels never sit on a point, a bar, an axis label or each other (Alan, Jan 2, 2027).

Presentation only. Labels are placed by measurement (txW / txBox / boxFree in index.html): a label is drawn where its
box is clear, and left to the header, the legend and the week's own card when no clear spot exists.

  A  the weekly chart has no "Season avg" text inside the plot; the dashed average line, the header (Avg · High · Low)
     and the chart's accessible name keep the figure; the Fantasy Performance chart keeps its Avg legend;
  B  nothing is lost: every week keeps its point or its BYE / OUT mark, its hit area and its full detail (opponent and
     home / away included); a printed high / low label always equals the header's figure;
  C  real geometry, at the chart's actual width: no two labels overlap, no label overlaps a point, a bar or an injury
     badge, no label leaves its chart. QB / RB / WR / TE players, every chart of Overview, Fantasy Performance (every
     view) and Ranking History, at 320 / 390 / 430 / 768 / 1440 / 1920, themes alternating;
  D  the cases reported on 43fa42f stay fixed whenever those players are on the board (low label on the week axis,
     consecutive OUT / BYE, a value label on the next bar, opponent labels running together).
Current board and stats, synthetic league harness, frozen clock; web fonts blocked, so the fallback font is measured
(the page measures again when the web font arrives). Chromium only: this is not a Safari or iPhone check.
Run: python3 tests/chart_label_fit_check.py   (CHROMIUM=/path/to/chromium if needed)
"""
import os, re
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
src = open(os.path.join(ROOT, "tests", "league_hub_check.py")).read()
exec(src.split("failures = []")[0])   # serve(), freeze(), FRIDAY

failures = []
def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok or detail == "" else f"  [{detail}]"))
    if not ok: failures.append(name)

PORT = serve()
BLOCK = re.compile(r"https://(sleepercdn\.com|a\.espncdn\.com|fonts\.(googleapis|gstatic)\.com|use\.typekit\.net|p\.typekit\.net|api\.github\.com|api\.sleeper\.app)/.*")
NAMED = ["Josh Allen", "Joe Burrow", "Sean Tucker", "Jahmyr Gibbs", "Brock Bowers", "Juwan Johnson"]   # the reported cases
RUNS = [(320, "dark", 1), (390, "light", 1), (430, "dark", 1), (768, "light", 1), (1440, "dark", 1), (1920, "light", 1),
        (320, "light", 0), (390, "dark", 0), (1440, "light", 0)]   # last three: today's clock (the season as it stands: more played weeks, more BYE / OUT runs), weekly chart only

PICK = """names => { const rows = [...document.querySelectorAll('#rank-body tr.player')], out = new Set();
  for (const pos of ['QB', 'RB', 'WR', 'TE']) { const r = rows.filter(r => (r.querySelector('.pos-col .pos') || {}).textContent.trim().startsWith(pos)); for (const i of [0, 9]) if (r[i]) out.add(rows.indexOf(r[i])); }
  rows.forEach((r, i) => { const n = r.querySelector('.pl-name'); if (n && names.includes(n.textContent.trim())) out.add(i); });
  return [...out]; }"""

READ = """() => { const out = [];
  const R = e => e.getBoundingClientRect(), hit = (a, b, pad) => a.left < b.right - pad && b.left < a.right - pad && a.top < b.bottom - pad && b.top < a.bottom - pad;
  document.querySelectorAll('#player-body svg.chart, #player-body .rh-chart svg').forEach(svg => {
    const kind = svg.classList.contains('wk-chart') ? 'weekly' : svg.classList.contains('pf-chart') ? 'bars' : svg.closest('.rh-chart') ? 'history' : 'line';
    const texts = [...svg.querySelectorAll('text')].filter(t => t.textContent.trim() && R(t).width > 0), lab = t => t.getAttribute('class') + ':' + t.textContent;
    const marks = [...svg.querySelectorAll('circle.wk-pt, circle.rh-pt, circle.pt, path.bar, .wk-inj')], bad = [];
    for (let i = 0; i < texts.length; i++) for (let j = i + 1; j < texts.length; j++) if (hit(R(texts[i]), R(texts[j]), 1)) bad.push(lab(texts[i]) + ' x ' + lab(texts[j]));
    for (const t of texts) for (const m of marks) if (hit(R(t), R(m), 1.5)) bad.push(lab(t) + ' x ' + (m.getAttribute('class') || m.tagName));
    const box = R(svg.closest('.chart-box, .rh-chart') || svg);
    for (const t of texts) { const a = R(t); if (a.left < box.left - 1 || a.right > box.right + 1) bad.push(lab(t) + ' outside its chart'); }
    const hits = [...svg.querySelectorAll('.hit')], head = kind === 'weekly' ? document.querySelector('#player-body .wk-sum') : null;
    const legend = kind === 'bars' && svg.parentElement.querySelector('.pf-legend');
    out.push({ kind, bad, w: Math.round(R(svg).width),
      seasonAvg: texts.some(t => /season avg/i.test(t.textContent)) || !!svg.querySelector('.ref-label'),
      ref: !!svg.querySelector('line.ref:not(.dot)'), aria: svg.getAttribute('aria-label') || '',
      head: head ? [...head.querySelectorAll(':scope > b')].map(b => b.textContent) : null, headText: head ? head.textContent : '',
      legend: legend ? legend.textContent : null,
      hits: hits.length, tips: hits.filter(h => (h.dataset.tip || '').length > 8).length,
      weeks: svg.querySelectorAll('circle.wk-pt').length + svg.querySelectorAll('.wk-mark').length,
      slots: svg.querySelectorAll('path.bar').length + svg.querySelectorAll('.pf-mark').length,
      awayTips: hits.filter(h => / @ [A-Z]{2,3}\\b/.test(h.dataset.tip || '')).length, away: hits.length,
      vals: [...svg.querySelectorAll('.wk-val')].map(t => t.textContent.replace('*', '')),
      upright: svg.querySelectorAll('.wk-mark[transform], .pf-mark[transform]').length,
      marks: [...svg.querySelectorAll('.wk-mark, .pf-mark')].map(t => t.textContent), opps: svg.querySelectorAll('.pf-opp').length });
  });
  return out; }"""

seen = {"weekly": 0, "bars": 0, "history": 0, "line": 0}; total_bad = []; A = {"avg": 0, "ref": 0, "head": 0, "legend": 0, "aria": 0}; B = {"hits": 0, "tips": 0, "vals": 0}
players = set(); named_seen = set(); facts = {"upright": 0, "omitted": 0, "oppThinned": 0}
with sync_playwright() as pw:
    br = pw.chromium.launch(**({"executable_path": os.environ["CHROMIUM"]} if os.environ.get("CHROMIUM") else {}))
    for width, theme, frozen in ([] if os.environ.get("ONLY") == "D" else RUNS):
        touch = width < 700
        ctx = br.new_context(viewport={"width": width, "height": 900}, **({"has_touch": True, "is_mobile": True} if touch else {}))
        pg = ctx.new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e))); pg.route(BLOCK, lambda r: r.abort())
        pg.add_init_script(f"try {{ localStorage.setItem('spm_theme', '{theme}'); }} catch (e) {{}}")
        if frozen: freeze(pg, FRIDAY)
        pg.goto(f"http://127.0.0.1:{PORT}/#rankings"); pg.wait_for_selector("#rank-body tr.player", state="attached"); pg.wait_for_timeout(1200)
        bad_here = []; charts_here = 0; tag = "" if frozen else ", today's clock"
        for idx in pg.evaluate(PICK, NAMED):
            name = pg.evaluate("i => { const n = document.querySelectorAll('#rank-body tr.player .pl-name')[i]; n.click(); return n.textContent.trim(); }", idx)
            players.add(name); pg.wait_for_timeout(450)
            if name in NAMED: named_seen.add(name)
            for tab in (["overview", "perf", "history"] if frozen else ["overview"]):
                if not pg.evaluate("t => { const b = document.querySelector(`#player-body [data-pp-tab=${t}]`); if (b) b.click(); return !!b; }", tab): continue
                pg.wait_for_timeout(200)
                views = (pg.evaluate("[...document.querySelectorAll('#player-body [data-pp-perf]')].map(b => b.dataset.ppPerf)") if tab == "perf" else None) or [None]
                for v in views:
                    if v: pg.evaluate("v => document.querySelector(`#player-body [data-pp-perf='${v}']`).click()", v); pg.wait_for_timeout(150)
                    for c in pg.evaluate(READ):
                        seen[c["kind"]] += 1; charts_here += 1
                        for b in c["bad"]: bad_here.append(f"{name} {tab}/{v} ({c['w']}px): {b}")
                        facts["upright"] += c["upright"]
                        if c["kind"] == "weekly":
                            A["avg"] += c["seasonAvg"]; A["ref"] += not c["ref"]; A["aria"] += not re.search(r"average [\d.]+, high [\d.-]+, low [\d.-]+", c["aria"])
                            A["head"] += not (c["head"] and len(c["head"]) == 3 and re.search(r"Avg .*High .*Low ", c["headText"]))
                            B["hits"] += c["hits"] != c["weeks"]; B["tips"] += c["tips"] != c["hits"]
                            B["vals"] += any(x not in (c["head"] or [])[1:] for x in c["vals"]); facts["omitted"] += 2 - len(c["vals"])
                        if c["kind"] == "bars":
                            A["avg"] += c["seasonAvg"]; A["ref"] += not c["ref"]; A["legend"] += not (c["legend"] and c["legend"].startswith("Avg "))
                            B["hits"] += c["hits"] != c["slots"]; B["tips"] += c["tips"] != c["hits"]
                            if 0 < c["opps"] < c["hits"]: facts["oppThinned"] += 1
            pg.keyboard.press("Escape"); pg.wait_for_timeout(150)
        check(f"[C {width} {theme}{tag}] no label overlaps another label, a point, a bar or a badge, or leaves its chart ({charts_here} charts)", not bad_here and charts_here > (20 if frozen else 5), "; ".join(bad_here[:6]) + f" ({len(bad_here)})")
        check(f"[C {width} {theme}{tag}] no page errors", not errs, str(errs[:2]))
        total_bad += bad_here; ctx.close()

    if os.environ.get("ONLY") != "D":
        check("[A] no 'Season avg' text inside any chart", A["avg"] == 0, str(A))
        check("[A] every weekly and Performance chart keeps its dashed average line", A["ref"] == 0, str(A))
        check("[A] the weekly chart header keeps Avg · High · Low and the accessible name keeps all three", A["head"] == 0 and A["aria"] == 0, str(A))
        check("[A] the Performance chart keeps its Avg legend", A["legend"] == 0, str(A))
        check("[B] every week keeps its point, bar or BYE / OUT mark and its own hit area", B["hits"] == 0, str(B))
        check("[B] every week keeps its full detail card", B["tips"] == 0, str(B))
        check("[B] a printed high / low label equals the header's figure", B["vals"] == 0, str(B))
        check("[C] all four chart kinds and all four positions were read", seen["weekly"] >= 40 and seen["bars"] >= 100 and seen["history"] >= 40 and len(players) >= 8, f"{seen} {len(players)} players")
        print(f"INFO  {sum(seen.values())} charts of {len(players)} players; upright BYE/OUT marks {facts['upright']}, high/low labels left to the header {facts['omitted']}, charts with a thinned opponent row {facts['oppThinned']}; reported players on the board: {sorted(named_seen)}")

    # D: the reported cases, read one by one where the player is on the board
    ctx = br.new_context(viewport={"width": 320, "height": 900}, has_touch=True, is_mobile=True); pg = ctx.new_page(); pg.route(BLOCK, lambda r: r.abort()); freeze(pg, FRIDAY)
    pg.goto(f"http://127.0.0.1:{PORT}/#rankings"); pg.wait_for_selector("#rank-body tr.player", state="attached"); pg.wait_for_timeout(1200)
    def open_(name):
        ok = pg.evaluate("n => { const e = [...document.querySelectorAll('#rank-body tr.player .pl-name')].find(x => x.textContent.trim() === n); if (e) e.click(); return !!e; }", name)
        pg.wait_for_timeout(700)
        if ok:
            try: pg.wait_for_selector("#player-body svg.wk-chart", state="attached", timeout=4000)
            except Exception: print(f"INFO  {name} has no weekly chart in this data: case skipped"); pg.keyboard.press("Escape"); pg.wait_for_timeout(150); return False
        return ok
    for name in ["Josh Allen", "Sean Tucker"]:
        if not open_(name): continue
        st = pg.evaluate("""() => { const svg = document.querySelector('#player-body svg.wk-chart'), R = e => e.getBoundingClientRect();
          const ax = Math.min(...[...svg.querySelectorAll('.wk-x')].map(t => R(t).top)), vals = [...svg.querySelectorAll('.wk-val')];
          return { low: Math.max(0, ...vals.map(t => R(t).bottom)) , ax, n: vals.length, head: document.querySelector('#player-body .wk-sum').textContent,
            lowTip: [...svg.querySelectorAll('.hit')].some(h => h.dataset.tip.includes(' ' + document.querySelectorAll('#player-body .wk-sum > b')[2].textContent + ' pts')) }; }""")
        check(f"[D 320] {name}: no value label reaches the week axis; the low stays in the header and in its week's card", st["low"] <= st["ax"] and st["lowTip"] and "Low" in st["head"], str(st))
        pg.keyboard.press("Escape"); pg.wait_for_timeout(150)
    if open_("Brock Bowers"):
        st = pg.evaluate("""() => { const svg = document.querySelector('#player-body svg.wk-chart'), R = e => e.getBoundingClientRect(), m = [...svg.querySelectorAll('.wk-mark')];
          let touch = 0; for (let i = 0; i < m.length; i++) for (let j = i + 1; j < m.length; j++) { const a = R(m[i]), b = R(m[j]); if (a.left < b.right && b.left < a.right && a.top < b.bottom && b.top < a.bottom) touch++; }
          return { n: m.length, touch, text: m.map(t => t.textContent), tips: m.length && [...svg.querySelectorAll('.hit')].filter(h => /Bye week|OUT · /.test(h.dataset.tip)).length }; }""")
        check("[D 320] Brock Bowers: OUT / BYE marks never touch, keep their words and their week cards", st["touch"] == 0 and all(t in ("BYE", "OUT", "—") for t in st["text"]) and st["tips"] >= sum(t != "—" for t in st["text"]), str(st))
        pg.keyboard.press("Escape"); pg.wait_for_timeout(150)
    ctx.close()
    for width in (320, 1440):
        ctx = br.new_context(viewport={"width": width, "height": 900}, **({"has_touch": True, "is_mobile": True} if width < 700 else {})); pg = ctx.new_page(); pg.route(BLOCK, lambda r: r.abort()); freeze(pg, FRIDAY)
        pg.goto(f"http://127.0.0.1:{PORT}/#rankings"); pg.wait_for_selector("#rank-body tr.player", state="attached"); pg.wait_for_timeout(1200)
        for name in ["Joe Burrow", "Jahmyr Gibbs"]:
            if not open_(name): continue
            pg.evaluate("document.querySelector('#player-body [data-pp-tab=perf]').click()"); pg.wait_for_timeout(300)
            worst = {"gap": 99, "opps": 0, "away": 0}
            for v in pg.evaluate("[...document.querySelectorAll('#player-body [data-pp-perf]')].map(b => b.dataset.ppPerf)") or [None]:
                if v: pg.evaluate("v => document.querySelector(`#player-body [data-pp-perf='${v}']`).click()", v); pg.wait_for_timeout(250)
                st = pg.evaluate("""() => { const svg = document.querySelector('#player-body svg.pf-chart'), R = e => e.getBoundingClientRect();
                  const o = [...svg.querySelectorAll('.pf-opp')].map(R).sort((a, b) => a.left - b.left); let gap = 99; for (let i = 1; i < o.length; i++) gap = Math.min(gap, o[i].left - o[i - 1].right);
                  let val = 0; for (const t of svg.querySelectorAll('.pf-val')) for (const b of svg.querySelectorAll('path.bar')) { const a = R(t), c = R(b); if (a.left < c.right - 1 && c.left < a.right - 1 && a.top < c.bottom - 1 && c.top < a.bottom - 1) val++; }
                  return { gap, val, opps: o.length, away: [...svg.querySelectorAll('.hit')].filter(h => / @ [A-Z]{2,3}/.test(h.dataset.tip)).length }; }""")
                worst = {"gap": min(worst["gap"], st["gap"]), "opps": worst["opps"] + st["opps"], "away": worst["away"] + st["away"], "val": worst.get("val", 0) + st["val"]}
            check(f"[D {width}] {name}: opponent labels keep a gap, no value label on a bar, away games still say so in their cards", worst["gap"] >= 1 and worst.get("val", 0) == 0 and worst["away"] > 0, str(worst))
            pg.keyboard.press("Escape"); pg.wait_for_timeout(150)
        ctx.close()
    br.close()

print("\n" + ("All chart label checks passed." if not failures else f"{len(failures)} FAILED:\n  " + "\n  ".join(failures)))
raise SystemExit(1 if failures else 0)
