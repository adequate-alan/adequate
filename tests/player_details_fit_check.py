#!/usr/bin/env python3
"""Nothing in the player details is drawn over something else or pushed out of reach (Alan, Dec 29).

A table cell gives a max-width: 100% image no room of its own, so the Schedule tab drew the opponent's logo under the
Matchup tag and the Game Log ran the opponent into the result. The other suites measure boxes against the panel's edge;
this one measures what is painted, text against text and logos, inside it. A QB, RB, WR and TE, every section, at 320,
375, 414, 768, 1024, 1280, 1440 and 1920px:
  - no text or team logo is drawn over another one, and table cells in a row keep at least 4px between their contents
  - the panel never scrolls sideways (a hidden screen-reader table counts), and the Schedule shows every column unscrolled
  - keyboard focus on a section tab shows a whole ring, and no label moves when it appears
  - Compare: the hint above the search field stays clear of the field's focus ring
  - the scoring line under the name wraps between rules, never inside one ("TE Premium" / "+"), at its own size and
    squeezed down to 90px, with the text size unchanged; no Overview figure ends in an ellipsis; a 39-character player name stays clear of the close button
Frozen clock and stats, no league, no outside service (fonts fall back to Arial). SHOTS=dir saves images.

Run: python3 tests/player_details_fit_check.py   (CHROMIUM=/path/to/chromium if needed)
"""
import os, re, sys, json
HERE = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(HERE, "league_hub_check.py"), encoding="utf-8").read()
exec(src.split("failures = []")[0])   # serve(), FRIDAY, STATS_FIX

WIDTHS = (320, 375, 414, 768, 1024, 1280, 1440, 1920)
SECTIONS = ("overview", "log", "schedule", "value", "stats", "perf", "history", "depth", "practice")
failures = []
def ok(cond, msg, detail=""):
    print(("PASS " if cond else "FAIL ") + msg + ("" if cond or detail == "" else f"  [{detail}]"), flush=True)
    if not cond: failures.append(msg)

# what is painted: each line of text (its glyph height, not its line box) and each team logo, cut to the boxes that clip it
PAINTED = """() => { const root = document.getElementById('player-modal'), it = [], out = [];
  const clip = e => { let l = 0, r = innerWidth; for (let q = e.parentElement; q && q !== document.body; q = q.parentElement) if (getComputedStyle(q).overflowX !== 'visible') { const b = q.getBoundingClientRect(); l = Math.max(l, b.left); r = Math.min(r, b.right); } return [l, r]; };
  const add = (e, what, b, trim) => { const [l, r] = clip(e), q = { e, what, l: Math.max(b.left, l), r: Math.min(b.right, r), t: b.top + trim, b: b.bottom - trim }; if (q.r - q.l > 2) it.push(q); };
  for (const e of root.querySelectorAll('*')) { if (e.closest('.sr-only, svg, .face') || !e.checkVisibility({ opacityProperty: true, visibilityProperty: true })) continue;
    if (e.matches('img.tlogo')) { add(e, 'logo', e.getBoundingClientRect(), 0); continue; }
    const fs = parseFloat(getComputedStyle(e).fontSize); if (!fs) continue;
    for (const n of e.childNodes) if (n.nodeType === 3 && n.textContent.trim()) { const r = document.createRange(); r.selectNodeContents(n); for (const b of r.getClientRects()) add(e, n.textContent.trim().slice(0, 24), b, (b.height - fs * .75) / 2); } }
  it.sort((a, b) => a.t - b.t);
  for (let i = 0; i < it.length; i++) for (let j = i + 1; j < it.length && it[j].t < it[i].b; j++) { const a = it[i], b = it[j]; if (a.e === b.e) continue;
    const x = Math.min(a.r, b.r) - Math.max(a.l, b.l), y = Math.min(a.b, b.b) - Math.max(a.t, b.t), A = a.e.closest('td, th'), B = b.e.closest('td, th'), cells = A && B && A !== B && A.parentElement === B.parentElement;
    if (y > 2 && x > (cells ? -4 : 1)) out.push(a.what + ' | ' + b.what + ' ' + Math.round(x)); }
  return { n: it.length, out: out.slice(0, 3), many: out.length }; }"""
SIDE = """() => { const m = document.getElementById('player-modal'), s = m.querySelector('.sc-card .table-scroll');
  return [m, ...m.querySelectorAll('.pm-panel, .pm-body')].map(e => e.scrollWidth - e.clientWidth).concat(s ? s.scrollWidth - s.clientWidth : 0, document.documentElement.scrollWidth - innerWidth); }"""
LABELS = """() => [...document.querySelectorAll('#player-modal .pp-tabs .chip-btn')].map(e => { const r = document.createRange(); r.selectNodeContents(e); return Math.round(r.getBoundingClientRect().left * 2) / 2; })"""
RING = """() => { const e = document.activeElement, c = getComputedStyle(e), o = parseFloat(c.outlineOffset) + parseFloat(c.outlineWidth), b = e.getBoundingClientRect(), q = e.closest('.pp-tabs').getBoundingClientRect();
  return { on: e.matches(':focus-visible') && c.outlineStyle !== 'none', whole: b.left - o >= q.left - .5 && b.right + o <= q.right + .5 && b.top - o >= q.top - .5 && b.bottom + o <= q.bottom + .5 }; }"""
HINT = """() => { const h = document.querySelector('.pm-pick-hint'), i = document.getElementById('pm-pick'); if (!h || !i) return null; const c = getComputedStyle(i);
  return i.getBoundingClientRect().top - Math.max(0, parseFloat(c.outlineOffset)) - parseFloat(c.outlineWidth) - h.getBoundingClientRect().bottom; }"""
# the scoring line: one piece per rule; squeezed step by step, a rule never splits and the text never shrinks
RULES = """() => { const p = document.querySelector('#player-modal .pm-scoring'), sp = [...p.querySelectorAll('span')], box = p.parentElement.getBoundingClientRect();
  const split = () => sp.filter(s => s.getClientRects().length > 1).map(s => s.textContent);
  const r = { text: p.textContent, parts: sp.map(s => s.textContent), fs: getComputedStyle(p).fontSize, split: split(), out: sp.filter(s => s.getBoundingClientRect().right > box.right + .5).length, squeezed: [] };
  for (let w = 300; w >= 90; w -= 15) { p.style.maxWidth = w + 'px'; if (split().length) r.squeezed.push(w); } p.style.maxWidth = ''; return r; }"""
LONG = """() => { const n = document.getElementById('pm-name'), t = n.textContent; n.textContent = 'Marquez Valdes-Scantling Montgomery III';
  const r = document.createRange(); r.selectNodeContents(n); const x = document.querySelector('#player-modal .pm-close, #player-modal [data-close], #player-modal button[aria-label^=Close]').getBoundingClientRect();
  const hit = [...r.getClientRects()].some(b => b.right > x.left && b.left < x.right && b.bottom > x.top && b.top < x.bottom), m = document.getElementById('player-modal');
  const o = { hit, side: m.scrollWidth - m.clientWidth, lines: new Set([...r.getClientRects()].map(b => Math.round(b.top))).size }; n.textContent = t; return o; }"""
# Overview figures: none cut off, also with three starred game scores in Recent production
CUT = """() => { const v = [...document.querySelectorAll('#player-modal .ov-val')].filter(e => e.checkVisibility()), c = () => v.filter(e => e.scrollWidth > e.clientWidth + 1 || e.getBoundingClientRect().right > e.parentElement.getBoundingClientRect().right + .5).map(e => e.textContent);
  const a = c(), t = v.find(e => / · /.test(e.textContent)); let b = []; if (t) { const k = t.textContent; t.textContent = '42.5* · 35.4* · 26.2*'; b = c(); t.textContent = k; } return { n: v.length, cut: a.concat(b) }; }"""
PICK = """pos => { const tr = [...document.querySelectorAll('#rank-body tr.player')].find(t => t.querySelector('.pos-col .pos')?.classList.contains(pos)); const a = [...tr.querySelectorAll('[data-player]')]; (a.find(e => e.querySelector('.pl-name')) || a[0]).click(); }"""

if __name__ == "__main__":
    URL = f"http://127.0.0.1:{serve()}"; SHOTS = os.environ.get("SHOTS")
    with sync_playwright() as p:
        br = p.chromium.launch(**({"executable_path": os.environ["CHROMIUM"]} if os.environ.get("CHROMIUM") else {})); errs = []
        for w in WIDTHS:
            cx = br.new_context(viewport={"width": w, "height": 900}, is_mobile=w < 700, has_touch=w < 700); pg = cx.new_page(); pg.set_default_timeout(8000)
            pg.clock.install(time=FRIDAY); pg.on("pageerror", lambda e: errs.append(str(e)))
            pg.route(re.compile(r"^https://"), lambda r: r.abort())
            # a logo that fails to load hides itself, so the logos load here
            pg.route(re.compile(r"https://a\.espncdn\.com/.*"), lambda r: r.fulfill(status=200, content_type="image/svg+xml", body='<svg xmlns="http://www.w3.org/2000/svg" width="100" height="100"><circle cx="50" cy="50" r="40"/></svg>'))
            pg.route("**/data/stats/2026.json", lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps(STATS_FIX)))
            pg.add_init_script(f"localStorage.setItem('spm_theme', '{'light' if w in (375, 1024, 1440) else 'dark'}')")
            pg.goto(URL + "/#rankings"); pg.wait_for_selector("#rank-body tr.player", state="attached"); pg.wait_for_timeout(1000)
            over, side, seen = {}, {}, 0
            for pos in ("QB", "RB", "WR", "TE"):
                pg.evaluate(PICK, pos); pg.wait_for_selector("#player-modal [data-pp-tab]", state="attached"); pg.wait_for_timeout(300)
                for s in SECTIONS:
                    pg.evaluate("s => document.querySelector(`#player-modal [data-pp-tab=${s}]`).click()", s); pg.wait_for_timeout(200)
                    r = pg.evaluate(PAINTED); seen += r["n"] > 20
                    if r["many"]: over[f"{pos} {s}"] = r
                    if max(pg.evaluate(SIDE)) > 0: side[f"{pos} {s}"] = pg.evaluate(SIDE)
                    if SHOTS and pos == "WR": os.makedirs(SHOTS, exist_ok=True); pg.screenshot(path=os.path.join(SHOTS, f"{w}-{s}.png"))
            ok(seen == 4 * len(SECTIONS), f"{w}px: every section of a QB, RB, WR and TE was measured", seen)
            ok(not over, f"{w}px: no text or logo is drawn over another", over)
            ok(not side, f"{w}px: the panel never scrolls sideways and the Schedule shows every column", side)
            pg.evaluate("document.querySelector('#player-modal [data-pp-tab=overview]').click()"); pg.wait_for_timeout(300)
            labels = pg.evaluate(LABELS); pg.focus("#pp-tab-overview"); rings = []
            for key in ("ArrowRight", "ArrowLeft"):
                pg.keyboard.press(key); pg.wait_for_timeout(350); rings.append(pg.evaluate(RING))
            moved = pg.evaluate(LABELS); pg.focus("[data-pp-more]"); rings.append(pg.evaluate(RING))
            ok(all(r["on"] and r["whole"] for r in rings), f"{w}px: a focused section tab shows its whole ring", rings)
            ok(labels == moved == pg.evaluate(LABELS), f"{w}px: no tab label moves when the ring appears", [labels, moved])
            cut = pg.evaluate(CUT); ok(cut["n"] >= 4 and not cut["cut"], f"{w}px: no Overview figure is cut off, three starred game scores included", cut)
            rl = pg.evaluate(RULES)
            ok(rl["text"] == " · ".join(rl["parts"]) and "TE Premium +" in rl["parts"] and rl["fs"] == "11.2px", f"{w}px: the scoring line is one piece per rule at its usual size", rl)
            ok(not rl["split"] and not rl["out"] and not rl["squeezed"], f"{w}px: no scoring rule breaks across lines or leaves the panel, even squeezed to 90px", rl)
            ln = pg.evaluate(LONG); ok(not ln["hit"] and ln["side"] <= 0, f"{w}px: a 39-character name stays clear of the close button and the panel doesn't scroll sideways", ln)
            pg.evaluate("document.querySelector('#player-modal [data-pp-tab=compare]').click()"); pg.wait_for_timeout(300)
            if pg.evaluate("!!document.querySelector('.pm-pick-hint')"):
                pg.focus("#pm-pick"); gap = pg.evaluate(HINT); ok(gap is not None and gap >= 2, f"{w}px: the Compare hint clears the field's focus ring", gap)
            else: ok(w < 1024, f"{w}px: the Compare hint is only left out where the board can't be clicked")
            cx.close()
        ok(not errs, "no page errors", errs[:2])
        br.close()
    print(f"\n{len(failures)} check(s) failed." if failures else "\nAll player details fit checks passed.")
    sys.exit(1 if failures else 0)
