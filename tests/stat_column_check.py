"""Stat column check: the Rankings board's selectable stat column (Alan, Dec 12, 2026).

Run from the repo root:  CHROMIUM=/path/to/chromium python3 tests/stat_column_check.py

The column beside the position shows ROS PPG (projected) by default, Season PPG or Season Points (actual) when picked.
Two adjacent controls in its header: the chevron opens the stat menu (display only), the stat's name sorts by that
stat (high to low first, low to high on the next tap, with an arrow and aria-sort). Checks:
  - picking a stat changes that column only: the same rows in the same order with the same ranks, tier bands, values,
    board and Sort setting, whether the board is in AM Rank order or sorted by another stat; no row moves or animates
  - every number is the page's own (ROS PPG: the ROS sort's numbers; Season PPG x games = Season Points; the small
    position rank under a cell is that stat's own rank at his position, or games played when under the minimum)
  - tapping the name sorts (the Sort menu follows), a second tap flips the direction, players without the stat are
    never ranked first in either direction; reduced motion sorts without animating
  - the menu by keyboard (Enter, arrows, Escape returns focus), labels, touch target sizes
  - phones: the column folds into the line under the position and Sort & filter's Column picks it; wider screens hide
    that fallback; iPad widths keep the header control; no sideways scroll; both themes
  - the week view is untouched (no stat column control)
Frozen board, game logs cut at Week 12, frozen clock. SHOTS=dir saves screenshots.
"""
import functools, http.server, json, os, re, socketserver, sys, threading
from playwright.sync_api import sync_playwright
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fixture_board as FB

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NOW = "2026-12-06T19:30:00Z"

def serve():
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a): pass
    srv = socketserver.TCPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=ROOT))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv.server_address[1]

failures = []
def ok(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond: failures.append(msg)

# every visible board row: name, the row number, tier band before it, the value, the stat column (desktop cell or phone line)
READ = """() => { const t = e => (e ? e.textContent.replace(/\\s+/g, ' ').trim() : null); const out = []; let band = null;
  for (const tr of document.querySelectorAll('#rank-body tr')) {
    if (tr.classList.contains('tier')) { band = t(tr.querySelector('.tier-label, .tier-name')); continue; }
    if (!tr.classList.contains('player')) continue;
    const c = tr.querySelector('td.rk-ros, td.prod-col'), sub = tr.querySelector('.rk-sub-ros');
    out.push({ name: t(tr.querySelector('.pl-name')), rk: t(tr.querySelector('td.rk')), band, val: t(tr.querySelector('td.val .num, td.val .num-btn, td.val .num-2')),
      num: c ? t(c.querySelector('b, .pnum, .pnum-x')) || t(c) : null, sub: c ? t(c.querySelector('.rk-r-sub, .psub')) : null, tip: c ? (c.title || (c.querySelector('[title]') || {}).title || '') : '',
      line: sub ? sub.innerText.replace(/\\s+/g, ' ').trim() : null }); }
  return out; }"""
HEAD = """() => { const th = document.querySelector('#rk-head-row th.rk-ros:not([hidden]), #rk-head-row th.rk-stat-th'); if (!th || !th.getClientRects().length) return null;
  const s = th.querySelector('.rk-sh-sort'), c = th.querySelector('.rk-sh-pick'), b = e => { const r = e.getBoundingClientRect(); return [Math.round(r.width), Math.round(r.height)]; };
  return { text: s.textContent.replace(/\\s+/g, ' ').trim(), sortKey: s.dataset.rkSort, aria: th.getAttribute('aria-sort'), arrow: !!s.querySelector('.rk-sdir'), up: !!s.querySelector('.rk-sdir.up'),
    sortLabel: s.getAttribute('aria-label'), pickLabel: c.getAttribute('aria-label'), expanded: c.getAttribute('aria-expanded'), haspopup: c.getAttribute('aria-haspopup'),
    sortBox: b(s), pickBox: b(c), clipped: th.scrollWidth > th.clientWidth + 1, rkHead: document.getElementById('rk-head').textContent.trim() }; }"""
LAY = "() => ({ doc: document.documentElement.scrollWidth - innerWidth, anims: document.getAnimations().filter(a => a.effect && a.effect.target && a.effect.target.matches && a.effect.target.matches('#rank-body > tr')).length })"
f = lambda x: float(x.rstrip("*")) if x and re.fullmatch(r"-?\d+(\.\d+)?\*?", x) else None   # * = includes an injury-shortened game

with sync_playwright() as p:
    kw = {"executable_path": os.environ["CHROMIUM"]} if os.environ.get("CHROMIUM") else {}
    port = serve(); base = f"http://127.0.0.1:{port}"
    br = p.chromium.launch(**kw)
    errs = []
    def page(w=1440, h=1000, theme="dark", mobile=False, store=None, motion="no-preference"):
        ctx = br.new_context(viewport={"width": w, "height": h}, device_scale_factor=1, reduced_motion=motion, **({"has_touch": True, "is_mobile": True} if mobile else {}))
        pg = ctx.new_page()
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.clock.install(time=NOW)
        FB.route(pg, base)
        FB.freeze_stats(pg, 12)
        pg.route("https://api.sleeper.app/**", lambda r: r.fulfill(status=200, content_type="application/json", body="[]"))
        pg.route(re.compile(r"https://(sleepercdn\.com|a\.espncdn\.com|api\.sleeper\.com)/.*"), lambda r: r.abort())
        init = f"localStorage.clear(); localStorage.setItem('spm_theme', '{theme}');"
        for k, v in (store or {}).items(): init += f"localStorage.setItem('{k}', {json.dumps(v)});"
        pg.add_init_script(f"if (!sessionStorage.getItem('t')) {{ sessionStorage.setItem('t', '1'); {init} }}")
        pg.goto(f"{base}/#rankings"); pg.wait_for_selector("#rank-body tr.player"); pg.wait_for_timeout(1500)
        return pg
    def shot(pg, name):
        if os.environ.get("SHOTS"): os.makedirs(os.environ["SHOTS"], exist_ok=True); pg.screenshot(path=os.path.join(os.environ["SHOTS"], name + ".png"))
    def pos(pg, k): pg.click(f'#pos-chips button[data-pos="{k}"]'); pg.wait_for_timeout(400)
    def pick(pg, k):
        pg.click("#rk-head-row .rk-sh-pick"); pg.wait_for_selector("#rk-stat-menu:not([hidden])")
        pg.click(f'#rk-stat-menu [data-rk-stat="{k}"]')
        return pg.evaluate(LAY)   # read at once: a stat pick never animates
    order = lambda rows: [(r["name"], r["rk"], r["band"], r["val"]) for r in rows]

    # ---- iPad-like width, the reported flow: Full season · AM board, AM SF PPR TE+, WR, AM Rank ----
    pg = page(w=1024, h=1366)
    pos(pg, "WR")
    ok(pg.input_value("#rk-week") == "" and pg.input_value("#rk-sort") == "spam" and pg.input_value("#rk-board") == "sf-tep", "starts on Full season · AM board, AM SF PPR TE+, AM Rank")
    h = pg.evaluate(HEAD); base_rows = pg.evaluate(READ)
    ok(h and h["text"].startswith("ROS PPG") and "proj" in h["text"] and not h["arrow"] and h["aria"] is None, f"the column defaults to ROS PPG (projected), not sorted ({h and h['text']!r})")
    ok(h and h["haspopup"] == "menu" and "now ROS PPG" in h["pickLabel"] and h["sortLabel"] == "Sort by ROS PPG, high to low", f"the chevron and the name are labelled for what they do ({h and (h['pickLabel'], h['sortLabel'])})")
    ok(h and h["pickBox"][1] >= 32 and h["pickBox"][0] >= 24 and h["sortBox"][1] >= 32, f"both header targets are at least 32px tall ({h and (h['pickBox'], h['sortBox'])})")
    ok(h and not h["clipped"], "the header fits its column")
    bands = [r["band"] for r in base_rows]
    ok(len(base_rows) > 40 and len(set(bands)) > 3, f"WR board in AM Rank order with tier bands ({len(base_rows)} rows, {len(set(bands))} tiers)")
    ros0 = {r["name"]: r["num"] for r in base_rows}
    shot(pg, "ipad_1024_ros_dark")

    lay = pick(pg, "ppg")
    ppg_rows = pg.evaluate(READ); h = pg.evaluate(HEAD)
    ok(order(ppg_rows) == order(base_rows), "Season PPG: the same rows in the same order, same ranks, tier bands and values")
    ok(lay["anims"] == 0, f"picking a stat moves no row ({lay['anims']} animations)")
    ok(pg.input_value("#rk-sort") == "spam" and h["text"].startswith("PPG") and "season" in h["text"] and not h["arrow"], f"the Sort stays AM Rank; the header reads Season PPG ({h['text']!r})")
    ok(pg.evaluate("document.activeElement && document.activeElement.classList.contains('rk-sh-pick')"), "focus returns to the chevron after a pick")
    shot(pg, "ipad_1024_ppg_dark")
    lay = pick(pg, "pts"); pts_rows = pg.evaluate(READ)
    ok(order(pts_rows) == order(base_rows) and lay["anims"] == 0, "Season Points: the same rows in the same order, nothing moves")
    # Season PPG x games = Season Points, for every player with games; players without games read — in both
    gp = lambda tip: int(re.search(r"in (\d+) games?", tip).group(1)) if re.search(r"in (\d+) games?", tip) else None
    bad, n = [], 0
    for a, b in zip(ppg_rows, pts_rows):
        if a["num"] == "—" or b["num"] == "—":
            if a["num"] != b["num"]: bad.append((a["name"], a["num"], b["num"]))
            continue
        g = gp(a["tip"]); n += 1
        if g is None or abs(f(a["num"]) * g - f(b["num"])) > 0.05 * g + 0.051: bad.append((a["name"], a["num"], b["num"], g))
    ok(n > 30 and not bad, f"Season PPG x games played = Season Points for every player ({n} compared){': ' + str(bad[:3]) if bad else ''}")
    # the small rank is that stat's own position rank among ranked players (ties share), or games played under the minimum
    def rank_ok(rows):
        ranked = [(f(r["num"]), int(r["sub"][2:])) for r in rows if r["sub"] and re.fullmatch(r"WR\d+", r["sub"])]
        # a clearly higher number always has the better rank (one decimal shown, so equal-looking numbers may rank either way)
        wrong = [(a, b) for a in ranked for b in ranked if a[0] > b[0] + 0.1 and a[1] >= b[1]]
        if sorted(x[1] for x in ranked) != list(range(1, len(ranked) + 1)) and len({x[0] for x in ranked}) == len(ranked): wrong.append("ranks are not 1..N")
        under = [r for r in rows if r["sub"] and r["sub"].endswith(" GP")]
        return len(ranked), wrong, all("Not ranked" in r["tip"] for r in under)
    for lab, rows in (("Season PPG", ppg_rows), ("Season Points", pts_rows)):
        cnt, wrong, under_ok = rank_ok(rows)
        ok(cnt > 30 and not wrong and under_ok, f"{lab}: every WR rank under a cell is his rank by {lab} ({cnt} ranked){': ' + str(wrong[:3]) if wrong else ''}")

    # the stat's name sorts: high to low, then low to high, the Sort menu follows
    pick(pg, "ppg")
    pg.click("#rk-head-row .rk-sh-sort"); pg.wait_for_timeout(500)
    h = pg.evaluate(HEAD); srt = pg.evaluate(READ)
    vals = [f(r["num"]) for r in srt]
    ok(pg.input_value("#rk-sort") == "ppg" and h["arrow"] and not h["up"] and h["aria"] == "descending" and "sorted high to low" in h["sortLabel"], f"tapping PPG sorts by Season PPG, high to low, with the arrow and aria-sort ({h['aria']})")
    ok(None not in vals and vals == sorted(vals, reverse=True) and h["rkHead"].startswith("PPG"), "rows run from the highest Season PPG down; the row number is the PPG rank")
    ok(pg.evaluate("localStorage.getItem('spm_rk_stat')") == "ppg", "the column choice is saved")
    shot(pg, "ipad_1024_ppg_sorted_dark")
    pg.click("#rk-head-row .rk-sh-sort"); pg.wait_for_timeout(500)
    h = pg.evaluate(HEAD); asc = pg.evaluate(READ); av = [f(r["num"]) for r in asc]
    ok(h["up"] and h["aria"] == "ascending" and pg.inner_text("#rk-dir") == "Low → High" and None not in av and av == sorted(av), "a second tap flips to low to high; the Sort control's direction follows")
    ok(asc and asc[0]["num"] not in ("—", None, ""), "low to high never puts a player without the stat first")
    shot(pg, "ipad_1024_ppg_asc_dark")
    # sorted by PPG (low to high), show ROS PPG: the order stays, the column changes
    lay = pick(pg, "ros"); keep = pg.evaluate(READ); h = pg.evaluate(HEAD)
    ok([r["name"] for r in keep] == [r["name"] for r in asc] and [r["rk"] for r in keep] == [r["rk"] for r in asc] and lay["anims"] == 0,
       "sorted by Season PPG, picking ROS PPG keeps the exact order and row numbers")
    ok(pg.input_value("#rk-sort") == "ppg" and pg.inner_text("#rk-dir") == "Low → High" and h["text"].startswith("ROS PPG") and not h["arrow"] and h["rkHead"].startswith("PPG"),
       "the sort is still Season PPG low to high; the column reads ROS PPG with no sort arrow")
    mism = [(r["name"], r["num"], ros0.get(r["name"])) for r in keep if r["num"] not in ("—", "Out") and ros0.get(r["name"]) != r["num"]]
    ok(not mism and any(r["sub"] and r["sub"].startswith("Proj · WR") for r in keep), f"each ROS PPG reads the same as on the AM Rank board{': ' + str(mism[:3]) if mism else ''}")
    shot(pg, "ipad_1024_ppg_sorted_ros_shown_dark")
    # Sort & filter's Sort menu: AM Rank restores the board exactly, the picked column stays
    pg.evaluate("() => { const s = document.getElementById('rk-sort'); s.value = 'spam'; s.dispatchEvent(new Event('change')); }"); pg.wait_for_timeout(500)
    back = pg.evaluate(READ)
    ok(order(back) == order(base_rows) and [r["num"] for r in back] == [r["num"] for r in base_rows], "AM Rank from the Sort menu restores the board exactly, ROS PPG in the column")
    # the Sort menu's Season Points shows Season Points in the column
    pg.evaluate("() => { const s = document.getElementById('rk-sort'); s.value = 'pts'; s.dispatchEvent(new Event('change')); }"); pg.wait_for_timeout(500)
    h = pg.evaluate(HEAD)
    ok(h["text"].startswith("Season Points") and h["arrow"] and h["aria"] == ("ascending" if pg.inner_text("#rk-dir") == "Low → High" else "descending"), f"sorting by Season Points from the Sort menu shows it in the column, sorted the Sort control's way ({h['text']!r}, {h['aria']})")
    pg.reload(); pg.wait_for_selector("#rank-body tr.player"); pg.wait_for_timeout(1200)
    ok(pg.evaluate(HEAD)["text"].startswith("Season Points") and pg.input_value("#rk-sort") == "pts", "after a reload the Season Points sort still shows Season Points")
    pg.evaluate("() => { const s = document.getElementById('rk-sort'); s.value = 'spam'; s.dispatchEvent(new Event('change')); }"); pg.wait_for_timeout(400)
    ok(pg.evaluate(HEAD)["text"].startswith("ROS PPG"), "back on AM Rank the column is the one you picked (ROS PPG), not the last sort")
    pick(pg, "pts")
    pg.reload(); pg.wait_for_selector("#rank-body tr.player"); pg.wait_for_timeout(1200)
    h = pg.evaluate(HEAD)
    ok(h["text"].startswith("Pts") and pg.input_value("#rk-sort") == "spam", "a picked column is remembered: after a reload, AM Rank order with Season Points in the column")
    # keyboard: Enter opens on the checked stat, arrows move, Enter picks, Escape closes and returns focus
    pg.focus("#rk-head-row .rk-sh-pick"); pg.keyboard.press("Enter"); pg.wait_for_timeout(150)
    st = pg.evaluate("() => ({ open: !document.getElementById('rk-stat-menu').hidden, f: document.activeElement.dataset.rkStat, role: document.activeElement.getAttribute('role'), exp: document.querySelector('#rk-head-row .rk-sh-pick').getAttribute('aria-expanded'), items: [...document.querySelectorAll('#rk-stat-menu [role=menuitemradio]')].map(e => e.textContent) })")
    ok(st["open"] and st["f"] == "pts" and st["role"] == "menuitemradio" and st["exp"] == "true" and len(st["items"]) == 3, f"Enter opens the menu on the current stat ({st})")
    shot(pg, "ipad_1024_menu_dark")
    ok(any("projected" in x for x in st["items"]) and sum("actual" in x for x in st["items"]) == 2, "each stat says whether it is projected or actual")
    pg.keyboard.press("Escape"); pg.wait_for_timeout(100)
    ok(pg.evaluate("document.getElementById('rk-stat-menu').hidden && document.activeElement.classList.contains('rk-sh-pick')"), "Escape closes the menu and focus is back on the chevron")
    was = order(pg.evaluate(READ))
    pg.keyboard.press("Enter"); pg.keyboard.press("Home"); pg.keyboard.press("Enter"); pg.wait_for_timeout(300)
    ok(pg.evaluate(HEAD)["text"].startswith("ROS PPG") and order(pg.evaluate(READ)) == was, "Home, Enter picks ROS PPG from the keyboard; the board is unchanged")
    pg.click("#rk-head-row .rk-sh-pick"); pg.mouse.click(5, 300); pg.wait_for_timeout(100)
    ok(pg.evaluate("document.getElementById('rk-stat-menu').hidden"), "a tap outside closes the menu")
    # the week view keeps its own table
    pg.evaluate("() => { const s = document.getElementById('rk-week'); s.value = s.options[s.options.length - 1].value; s.dispatchEvent(new Event('change')); }"); pg.wait_for_timeout(600)
    ok(pg.query_selector("#rk-head-row .rk-sh-pick") is None and pg.is_hidden("#rk-stat-lab"), "the week view has no stat column control")
    pg.context.close()

    # ---- reduced motion: a sort lands at once ----
    pg = page(w=820, h=1180, theme="light", motion="reduce")
    pos(pg, "WR")
    pg.click("#rk-head-row .rk-sh-sort")
    ok(pg.evaluate(LAY)["anims"] == 0 and pg.input_value("#rk-sort") == "ros", "reduced motion: tapping ROS PPG sorts without animating")
    h = pg.evaluate(HEAD)
    ok(h and not h["clipped"] and pg.evaluate(LAY)["doc"] <= 0, "820px (iPad portrait), light: the header fits, no sideways scroll")
    shot(pg, "ipad_820_ros_sorted_light")
    pg.context.close()

    # ---- widths and themes: header control where the column shows, Sort & filter's Column where it doesn't ----
    for w, theme in [(1440, "light"), (1180, "dark"), (768, "light"), (561, "dark")]:
        pg = page(w=w, h=900, theme=theme); pos(pg, "WR")
        h = pg.evaluate(HEAD); before = order(pg.evaluate(READ))
        ok(h and not h["clipped"] and pg.is_hidden("#rk-stat-lab") and pg.evaluate(LAY)["doc"] <= 0, f"{w}px {theme}: the header carries the control, the Sort & filter fallback is hidden, no overflow")
        pg.click("#rk-head-row .rk-sh-pick"); pg.wait_for_timeout(200); shot(pg, f"w{w}_menu_{theme}"); pg.keyboard.press("Escape")
        pick(pg, "ppg")
        ok(order(pg.evaluate(READ)) == before and not pg.evaluate(HEAD)["clipped"], f"{w}px: picking Season PPG keeps the board; its header fits")
        shot(pg, f"w{w}_ppg_{theme}")
        pg.context.close()
    for w, theme in [(390, "dark"), (375, "light"), (360, "dark"), (320, "light")]:
        pg = page(w=w, h=844, theme=theme, mobile=True); pos(pg, "WR")
        rows0 = pg.evaluate(READ)
        ok(pg.evaluate(HEAD) is None and all(r["line"] is None or r["line"].startswith("ROS") for r in rows0) and sum(1 for r in rows0 if r["line"]) > 30, f"{w}px {theme}: the column folds into the ROS line under the position")
        pg.click("#rk-more"); pg.wait_for_timeout(250)
        ok(pg.is_visible("#rk-stat-lab"), f"{w}px: Sort & filter offers Column")
        shot(pg, f"phone_{w}_sortfilter_{theme}")
        pg.evaluate("() => { const s = document.getElementById('rk-stat'); s.value = 'ppg'; s.dispatchEvent(new Event('change')); }"); pg.wait_for_timeout(400)
        rows1 = pg.evaluate(READ)
        ok(order(rows1) == order(rows0) and pg.input_value("#rk-sort") == "spam" and sum(1 for r in rows1 if r["line"] and r["line"].startswith("PPG")) > 30, f"{w}px: Column → Season PPG changes the line only, same order")
        summ = pg.inner_text("#rk-sum")
        ok("Season PPG column" in summ and pg.evaluate(LAY)["doc"] <= 0, f"{w}px: the summary names the column; no sideways scroll ({summ!r})")
        shot(pg, f"phone_{w}_ppg_{theme}")
        pg.context.close()
    br.close()

ok(not errs, f"no page errors{': ' + str(errs[:3]) if errs else ''}")
if failures:
    print(f"\n{len(failures)} stat column check(s) failed"); sys.exit(1)
print("\nAll stat column checks passed.")
