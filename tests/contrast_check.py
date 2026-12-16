"""Contrast check (Alan, Dec 8, UI/UX audit H12 and M16).

Run from the repo root:  CHROMIUM=/path/to/chromium python3 tests/contrast_check.py

The audit measured five text colors under WCAG AA (4.5:1), each from opacity or a color-mix applied to an already muted
or tinted color: the drawer's Favorable / Tough matchup grade, the injury star, the Power Rankings method note and its
Best / Weakest labels, and the Rosters slot chips. Measured here on the rendered pages (a synthetic league, both themes):
the text color with every ancestor's opacity, composited over the backgrounds behind it. M16: a free agent who is Out
for season carries the neutral owner color, not the green that reads as an opportunity; other free agents keep it.
"""
import os, sys, re, json
HERE = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(HERE, "league_hub_check.py"), encoding="utf-8").read()
exec(src.split("failures = []")[0])   # sleeper(), serve()

failures = []
def ok(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond: failures.append(msg)

port = serve()
SCAN = r"""(sels) => { const cv = document.createElement('canvas'); cv.width = cv.height = 1; const cx = cv.getContext('2d', { willReadFrequently: true });
  const rgba = c => { cx.clearRect(0, 0, 1, 1); cx.fillStyle = '#000'; cx.fillStyle = c; cx.fillRect(0, 0, 1, 1); const d = cx.getImageData(0, 0, 1, 1).data; return [d[0], d[1], d[2], d[3] / 255]; };
  const over = (f, b) => [0, 1, 2].map(i => f[i] * f[3] + b[i] * (1 - f[3])).concat([1]);
  const lum = c => { const f = v => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); }; return 0.2126 * f(c[0]) + 0.7152 * f(c[1]) + 0.0722 * f(c[2]); };
  const bgOf = el => { const chain = []; for (let e = el; e; e = e.parentElement) chain.push(e); let b = rgba(getComputedStyle(document.body).backgroundColor); if (b[3] < 1) b = over(b, [255, 255, 255, 1]);
    for (const e of chain.reverse()) { const c = rgba(getComputedStyle(e).backgroundColor); if (c[3] > 0) b = over(c, b); } return b; };
  const out = {};
  for (const s of sels) { const seen = new Map();
    for (const el of document.querySelectorAll(s)) { if (!el.getClientRects().length || !el.textContent.trim()) continue;
      let f = rgba(getComputedStyle(el).color), op = 1; for (let e = el; e; e = e.parentElement) op *= parseFloat(getComputedStyle(e).opacity);
      const b = bgOf(el); f[3] *= op; const c = over(f, b), L1 = lum(c), L2 = lum(b), r = (Math.max(L1, L2) + 0.05) / (Math.min(L1, L2) + 0.05);
      const t = el.textContent.trim().slice(0, 14); if (!seen.has(t) || seen.get(t) > r) seen.set(t, Math.round(r * 100) / 100); }
    out[s] = [...seen].sort((a, b) => a[1] - b[1]).slice(0, 8); }
  return out; }"""
SELS = [".ro-sl", ".pr-pos-label", ".lg-toolbar .method-note", ".inj-star", ".tw-card.good .tw-grade", ".tw-card.tough .tw-grade", ".own-tag.fa", ".own-tag.fa.out"]
NEED = {".ro-sl": ("rosters",), ".pr-pos-label": ("power",), ".lg-toolbar .method-note": ("power",), ".inj-star": (), ".tw-card.good .tw-grade": ("drawer",), ".tw-card.tough .tw-grade": ("drawer",)}
with sync_playwright() as p:
    br = p.chromium.launch(**({"executable_path": os.environ["CHROMIUM"]} if os.environ.get("CHROMIUM") else {})); errs = []
    for theme in ("dark", "light"):
        ctx = br.new_context(viewport={"width": 1440, "height": 1000})
        pg = ctx.new_page(); pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.route("https://api.sleeper.app/**", sleeper)
        pg.route(re.compile(r"https://(sleepercdn\.com|a\.espncdn\.com|fonts\.(googleapis|gstatic)\.com)/.*"), lambda r: r.abort())
        pg.add_init_script(f"if (!sessionStorage.getItem('t')) {{ sessionStorage.setItem('t', '1'); localStorage.clear(); localStorage.setItem('spm_theme', '{theme}'); }}")
        pg.goto(f"http://127.0.0.1:{port}/#rankings"); pg.wait_for_selector("#rank-body tr.player"); pg.wait_for_timeout(1500)
        pg.evaluate("() => { const b = document.createElement('button'); b.dataset.act = 'account'; document.getElementById('league-menu').append(b); b.click(); b.remove(); }")
        pg.wait_for_timeout(400); pg.fill("#sd-username", "tester"); pg.press("#sd-username", "Enter"); pg.wait_for_timeout(900)
        pg.locator("#sd-leagues [data-league='L1']").click(); pg.wait_for_timeout(3500)
        res = {}
        def add(tag):
            for k, v in pg.evaluate(SCAN, SELS).items():
                if v: res.setdefault(k, {})[tag] = v
        pg.evaluate("() => document.getElementById('tab-rankings').click()"); pg.wait_for_timeout(800); add("rankings")
        pg.evaluate("() => document.getElementById('tab-league').click()"); pg.wait_for_timeout(800)
        for sub in ("power", "rosters", "waivers", "fa"):
            b = pg.query_selector(f'[data-lsub="{sub}"]')
            if b: b.click(); pg.wait_for_timeout(2500); add(sub)
        pg.evaluate("() => document.getElementById('tab-rankings').click()"); pg.wait_for_timeout(500)
        # every third row of the top 40, then on down the board until both matchup grades were seen: which players have a
        # Favorable or Tough matchup depends on this week's board order and schedule (Week 15: none of the sampled 14 was Favorable)
        want = [s for s, w in NEED.items() if "drawer" in w]
        for n, i in enumerate(list(range(0, 40, 3)) + [j for j in range(1, 120) if j >= 40 or j % 3]):
            if n >= 14 and all("drawer" in res.get(s, {}) for s in want): break
            pg.evaluate("i => document.querySelectorAll('#rank-body tr.player .pl-name')[i].click()", i); pg.wait_for_timeout(700); add("drawer")
            pg.keyboard.press("Escape"); pg.wait_for_timeout(200)
        for sel, where in NEED.items():
            got = res.get(sel, {})
            for w in where: ok(w in got, f"{theme}: {sel} was found on {w}")
            low = [(w, t, r) for w, v in got.items() for t, r in v if r < 4.5]
            ok(not low, f"{theme}: {sel} is at least 4.5:1 everywhere it shows ({min((r for v in got.values() for _, r in v), default=None)} lowest{', low: ' + str(low[:3]) if low else ''})")
        # M16: Out for season free agents are neutral, the others keep the green
        pg.evaluate("() => document.getElementById('tab-rankings').click()"); pg.wait_for_timeout(600)
        fa = pg.evaluate("""() => { const col = e => getComputedStyle(e).color, rows = [...document.querySelectorAll('#rank-body tr.player')].map(tr => ({ tag: tr.querySelector('.own-tag.fa'), out: !!tr.closest('tbody').querySelector('tr') && /out for season/i.test((tr.querySelector('.tier-tag, .pos-col') || tr).textContent) })).filter(x => x.tag);
          const probe = document.createElement('span'); probe.style.color = 'var(--text-muted)'; document.body.append(probe); const muted = col(probe); probe.remove();
          return { muted, out: rows.filter(x => x.tag.classList.contains('out')).map(x => col(x.tag)), other: rows.filter(x => !x.tag.classList.contains('out')).map(x => col(x.tag)), marked: rows.filter(x => x.out && !x.tag.classList.contains('out')).length }; }""")
        ok(all(c == fa["muted"] for c in fa["out"]), f"{theme}: free agents who are Out for season carry the neutral owner color ({len(fa['out'])} rows)")
        ok(len(fa["other"]) > 0 and all(c != fa["muted"] for c in fa["other"]) and fa["marked"] == 0, f"{theme}: other free agents keep the green tag ({len(fa['other'])} rows)")
        ctx.close()
    ok(not errs, f"no page errors {errs[:3]}")
    br.close()

print(f"\n{len(failures)} check(s) failed." if failures else "\nAll contrast checks passed.")
sys.exit(1 if failures else 0)
