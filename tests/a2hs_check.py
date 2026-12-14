"""Add to Home Screen check (Alan, Dec 14, 2026): the Home Screen identity and the install banner.

Run from the repo root:  CHROMIUM=/path/to/chromium python3 tests/a2hs_check.py      (SHOTS=dir saves screenshots)

The site is served under /adequate/, its GitHub Pages base path. Every check is emulated in Chromium with an iPhone /
Android user agent, touch and a phone viewport: not a real iPhone, so Safari's own Share sheet is never exercised.
Checks:
  - identity: the manifest's id, start_url and scope are the site's base path (the canonical URL's path) and cover the
    page; every manifest icon and the apple-touch-icon exist as PNGs of the stated size (180 for iOS, 192 / 512 and a
    maskable 512 for Android) under that scope; the SVG favicon stays.
  - timing: nothing on load; two taps alone or 10 seconds alone don't show it; two taps and 10 seconds do; 45 seconds
    with no tap do. Exact iPhone copy "Tap Share, then Add to Home Screen.", the icon loads.
  - where: iPhone and iPad Safari only; never Chrome / Firefox / Edge for iOS, an app's built-in browser, Android or
    desktop without a native prompt, or the installed app (navigator.standalone, display-mode: standalone).
  - Android: only after the browser's own beforeinstallprompt; Install opens it; installing or declining ends it.
  - dismissal: × hides it and it stays away across reloads (spm_a2hs); other keys untouched.
  - out of the way: hidden while a dialog (player drawer) is open, the search field has focus (keyboard), a toast or
    the trade verdict bar is up; back afterwards; the page gets room underneath so the footer isn't covered.
  - layout at 320 / 360 / 375 / 390 in both themes: inside the viewport, no sideways scroll, × at least 40px.
  - smoke: board rows, tab switches, no page errors.
"""
import functools, http.server, json, os, re, socketserver, struct, sys, threading
HERE = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(HERE, "league_hub_check.py"), encoding="utf-8").read()
exec(src.split("failures = []")[0])   # ROOT, sleeper(), sync_playwright

failures = []
def ok(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond: failures.append(msg)

BASE = "/adequate/"
class H(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **k): super().__init__(*a, directory=ROOT, **k)
    def log_message(self, *a): pass
    def translate_path(self, path):
        p = path.split("?")[0].split("#")[0]
        if not p.startswith(BASE): return os.path.join(ROOT, "__nothing__")
        return super().translate_path("/" + path[len(BASE):])
    def guess_type(self, path):
        return "application/manifest+json" if path.endswith(".webmanifest") else super().guess_type(path)
srv = socketserver.TCPServer(("127.0.0.1", 0), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()
ORIGIN = f"http://127.0.0.1:{srv.server_address[1]}"
URL = ORIGIN + BASE
SHOTS = os.environ.get("SHOTS")
if SHOTS: os.makedirs(SHOTS, exist_ok=True)

def png_size(path):
    b = open(path, "rb").read(24)
    return struct.unpack(">II", b[16:24]) if b[:8] == b"\x89PNG\r\n\x1a\n" else None

# ---------- identity (files) ----------
html = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
man = json.load(open(os.path.join(ROOT, "manifest.webmanifest"), encoding="utf-8"))
canon = re.search(r'<link rel="canonical" href="https://[^/"]+(/[^"]*)"', html).group(1)
ok(man.get("id") == man.get("start_url") == man.get("scope") == canon == BASE,
   f"Manifest id, start_url and scope are the base path {BASE} (canonical path {canon}): {man.get('id')}, {man.get('start_url')}, {man.get('scope')}")
ok(man.get("display") == "standalone" and man.get("short_name") == "Adequate" and man.get("name", "").startswith("Adequate"), "Manifest opens standalone as Adequate")
icons = man.get("icons", [])
for ic in icons:
    f = ic["src"].split("?")[0]
    path = os.path.join(ROOT, f)
    if ic.get("type") == "image/png":
        w = int(ic["sizes"].split("x")[0])
        ok(png_size(path) == (w, w), f"Manifest icon {f} is a {w}x{w} PNG")
    else:
        ok(os.path.exists(path), f"Manifest icon {f} exists")
sizes = {(ic.get("sizes"), ic.get("purpose", "any")) for ic in icons}
ok({("192x192", "any"), ("512x512", "any"), ("512x512", "maskable")} <= sizes, "Manifest has 192 and 512 icons and a maskable 512")
at = re.search(r'<link rel="apple-touch-icon" href="([^"]+)"', html)
ok(bool(at) and png_size(os.path.join(ROOT, at.group(1).split("?")[0])) == (180, 180), "apple-touch-icon is a 180x180 PNG")
ok('rel="icon" href="favicon.svg' in html and 'rel="manifest" href="manifest.webmanifest' in html, "Favicon and manifest links stay")
ok("serviceWorker" not in html, "No service worker")

UA = {
    "iphone": "Mozilla/5.0 (iPhone; CPU iPhone OS 18_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.5 Mobile/15E148 Safari/604.1",
    "ipad": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.5 Safari/605.1.15",
    "crios": "Mozilla/5.0 (iPhone; CPU iPhone OS 18_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) CriOS/131.0.6778.73 Mobile/15E148 Safari/604.1",
    "fxios": "Mozilla/5.0 (iPhone; CPU iPhone OS 18_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) FxiOS/133.0 Mobile/15E148 Safari/605.1.15",
    "instagram": "Mozilla/5.0 (iPhone; CPU iPhone OS 18_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148 Instagram 360.0.0.30.109",
    "fbios": "Mozilla/5.0 (iPhone; CPU iPhone OS 18_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148 [FBAN/FBIOS;FBAV/480.0.0.0]",
    "android": "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36",
    "desktop": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
}
STATE = """() => { const b = document.getElementById('a2hs'), r = b && b.getBoundingClientRect(), x = b && b.querySelector('.a2hs-x');
  const ico = b && b.querySelector('.a2hs-ico');
  return { el: !!b, vis: !!b && getComputedStyle(b).display !== 'none' && r.height > 0, text: b ? b.querySelector('.a2hs-t').textContent : '', said: b ? b.querySelector('.a2hs-t').innerText.replace(/\\s+/g, ' ').trim() : '',
    l: r ? r.left : 0, r: r ? r.right : 0, t: r ? r.top : 0, b: r ? r.bottom : 0, vw: innerWidth, vh: innerHeight,
    xw: x ? x.offsetWidth : 0, xh: x ? x.offsetHeight : 0, ico: ico ? ico.complete && ico.naturalWidth : 0,
    install: !!(b && b.querySelector('[data-a2hs-install]')), key: localStorage.getItem('spm_a2hs'),
    doc: document.documentElement.scrollWidth - innerWidth, pad: parseFloat(getComputedStyle(document.body).paddingBottom),
    st: window.SPM && SPM.a2hs ? SPM.a2hs() : null }; }"""

with sync_playwright() as p:
    br = p.chromium.launch(**({"executable_path": os.environ["CHROMIUM"]} if os.environ.get("CHROMIUM") else {}))
    errs = []
    def page(kind="iphone", w=390, h=844, theme="dark", keep=False, init="", mobile=True):
        ctx = br.new_context(viewport={"width": w, "height": h}, device_scale_factor=2 if SHOTS else 1, user_agent=UA[kind],
                             **({"has_touch": True, "is_mobile": True} if mobile else {}))
        pg = ctx.new_page()
        pg.on("pageerror", lambda e: errs.append(f"{kind}: {e}"))
        pg.clock.install()
        pg.route("https://api.sleeper.app/**", sleeper)
        pg.route(re.compile(r"https://(sleepercdn\.com|a\.espncdn\.com|fonts\.(googleapis|gstatic)\.com|use\.typekit\.net|p\.typekit\.net)/.*"), lambda r: r.abort())
        pg.add_init_script(f"if (!sessionStorage.getItem('t')) {{ sessionStorage.setItem('t', '1'); localStorage.clear(); localStorage.setItem('spm_theme', '{theme}'); localStorage.setItem('other_app', 'x'); }}" + init)
        pg.goto(URL + "#rankings"); pg.wait_for_selector("#rank-body tr.player")
        return pg
    def st(pg): return pg.evaluate(STATE)
    def taps(pg, n=2):
        for i in range(n): pg.locator("#pos-chips button").nth(1 + i % 3).click(); pg.wait_for_timeout(100)
    def run(pg, ms): pg.clock.run_for(ms); pg.wait_for_timeout(50)

    # ---------- timing + copy (iPhone Safari) ----------
    pg = page()
    run(pg, 3000); ok(not st(pg)["el"], "iPhone Safari: nothing on load")
    taps(pg); ok(not st(pg)["el"], "Two taps in the first seconds aren't enough")
    run(pg, 8000); s = st(pg)
    ok(s["vis"], f"Two taps + 10 seconds on screen show the banner ({s['st']})")
    ok(s["text"] == "Add Adequate to your Home ScreenTap Share, then Add to Home Screen.", f"iPhone copy: {s['text']!r}")
    ok(s["ico"] == 180 and not s["install"], f"App icon loads (natural width {s['ico']}), no Install button on iPhone")
    ok(s["pad"] >= s["b"] - s["t"], f"The page gets room under it ({s['pad']}px for a {s['b'] - s['t']:.0f}px banner)")
    ok(pg.locator("#rank-body tr.player").count() > 50, "Board rows still render")
    if SHOTS:
        pg.screenshot(path=os.path.join(SHOTS, "iphone-390-dark.png"))
        pg.evaluate("() => scrollTo(0, document.body.scrollHeight)"); pg.wait_for_timeout(200)
        pg.screenshot(path=os.path.join(SHOTS, "iphone-390-dark-footer.png")); pg.evaluate("() => scrollTo(0, 0)")
    pg.context.close()

    pg = page(); run(pg, 30000); ok(not st(pg)["el"], "30 seconds with no tap: not yet")
    run(pg, 16000); ok(st(pg)["vis"], "45 seconds on screen show it without a tap"); pg.context.close()
    pg = page(); taps(pg, 5); run(pg, 5000); ok(not st(pg)["el"], "Many taps but under 10 seconds: not yet"); pg.context.close()

    # ---------- dismissal persists ----------
    pg = page(); taps(pg); run(pg, 11000)
    pg.locator(".a2hs-x").click(); s = st(pg)
    ok(not s["el"] and json.loads(s["key"] or "{}").get("off") == "dismissed", f"× hides it and remembers ({s['key']})")
    ok(pg.evaluate("localStorage.getItem('other_app')") == "x", "Other keys on the origin are untouched")
    pg.reload(); pg.wait_for_selector("#rank-body tr.player"); taps(pg); run(pg, 60000); s = st(pg)
    ok(not s["el"] and s["st"]["why"] == "dismissed", f"Still dismissed after a reload and a minute ({s['st']['why']})")
    pg.reload(); pg.wait_for_selector("#rank-body tr.player"); run(pg, 60000)
    ok(not st(pg)["el"], "And after a second reload"); pg.context.close()

    # ---------- standalone (the installed app) ----------
    pg = page(init="Object.defineProperty(navigator, 'standalone', { get: () => true });"); taps(pg); run(pg, 60000); s = st(pg)
    ok(not s["el"] and s["st"]["why"] == "standalone", f"Standalone (navigator.standalone): never shown ({s['st']['why']})"); pg.context.close()
    MM = ("const _mm = window.matchMedia.bind(window); window.matchMedia = q => /display-mode: standalone/.test(q) ? "
          "{ matches: true, media: q, addEventListener() {}, removeEventListener() {}, addListener() {}, removeListener() {} } : _mm(q);")
    for kind in ("iphone", "android"):
        pg = page(kind, init=MM)
        pg.evaluate("() => { const e = new Event('beforeinstallprompt', { cancelable: true }); e.prompt = () => {}; e.userChoice = Promise.resolve({ outcome: 'accepted' }); dispatchEvent(e); }")
        taps(pg); run(pg, 60000)
        ok(not st(pg)["el"], f"Standalone display mode ({kind}): never shown"); pg.context.close()

    # ---------- unsupported surfaces ----------
    for kind in ("crios", "fxios", "instagram", "fbios", "android"):
        pg = page(kind); taps(pg); run(pg, 60000); s = st(pg)
        ok(not s["el"], f"{kind}: no banner (no Safari Share sheet / no native prompt; {s['st']['why']})"); pg.context.close()
    pg = page("desktop", 1440, 900, mobile=False); taps(pg); run(pg, 60000)
    ok(not st(pg)["el"], "Desktop Chrome: no banner"); pg.context.close()
    pg = page("desktop", 1440, 900, mobile=False)
    pg.evaluate("() => { const e = new Event('beforeinstallprompt', { cancelable: true }); e.prompt = () => {}; e.userChoice = Promise.resolve({ outcome: 'accepted' }); dispatchEvent(e); }")
    taps(pg); run(pg, 60000); ok(not st(pg)["el"], "Desktop with a native prompt: no banner (phones only)"); pg.context.close()
    pg = page("ipad", 820, 1180, init="Object.defineProperty(navigator, 'maxTouchPoints', { get: () => 5 });"); taps(pg); run(pg, 11000); s = st(pg)
    ok(s["vis"] and "Tap Share" in s["text"], "iPad Safari (desktop-class UA, touch): shown with the Share copy"); pg.context.close()

    # ---------- Android native prompt ----------
    for outcome in ("accepted", "dismissed"):
        pg = page("android")
        pg.evaluate("o => { window.__prompted = 0; const e = new Event('beforeinstallprompt', { cancelable: true }); e.prompt = () => { window.__prompted++; }; e.userChoice = Promise.resolve({ outcome: o }); dispatchEvent(e); window.__bipPrevented = e.defaultPrevented; }", outcome)
        taps(pg); run(pg, 11000); s = st(pg)
        ok(s["vis"] and s["install"] and "Tap Share" not in s["text"], f"Android ({outcome}): Install button, no iOS copy ({s['text']!r})")
        pg.locator("[data-a2hs-install]").click(); pg.wait_for_timeout(100); s = st(pg)
        want = "installed" if outcome == "accepted" else "dismissed"
        ok(pg.evaluate("window.__prompted") == 1 and not s["el"] and json.loads(s["key"] or "{}").get("off") == want,
           f"Android ({outcome}): Install opens the browser's prompt once, then the banner ends ({s['key']})")
        pg.context.close()

    # ---------- out of the way ----------
    pg = page(); taps(pg); run(pg, 11000); ok(st(pg)["vis"], "Shown before the yield checks")
    pg.locator("#rank-body tr.player .pl-name, #rank-body tr.player td").first.click(); pg.wait_for_timeout(500)
    open_ = pg.evaluate("() => !!document.querySelector('dialog[open]')")
    ok(open_ and not st(pg)["vis"], f"Player drawer open: banner steps aside (dialog open {open_})")
    pg.keyboard.press("Escape"); pg.wait_for_timeout(400)
    ok(not st(pg)["vis"], "Drawer closed with Escape: the keyboard-hint toast is up, banner still aside")
    run(pg, 8000); ok(st(pg)["vis"], "Toast gone: banner back")
    pg.focus("#rank-search"); ok(not st(pg)["vis"], "Search focused (keyboard up): banner steps aside")
    pg.evaluate("() => document.activeElement.blur()"); ok(st(pg)["vis"], "Search blurred: back")
    pg.evaluate("() => { const t = document.getElementById('toast'); t.textContent = 'Saved'; t.hidden = false; }")
    ok(not st(pg)["vis"], "A toast is up: banner steps aside")
    pg.evaluate("() => { document.getElementById('toast').hidden = true; }")
    pg.evaluate("() => document.getElementById('tab-trade').click()"); pg.wait_for_timeout(400)
    ok(st(pg)["vis"], "Trade tab without a verdict: banner shown")
    pg.evaluate("() => { const t = document.getElementById('tc-sticky'); t.hidden = false; }"); pg.wait_for_timeout(50)
    tcs = pg.evaluate("() => getComputedStyle(document.getElementById('tc-sticky')).display")
    ok(tcs == "none" or not st(pg)["vis"], f"Sticky trade verdict up: banner steps aside (bar display {tcs})")
    pg.evaluate("() => { document.getElementById('tc-sticky').hidden = true; document.getElementById('tab-rankings').click(); }"); pg.wait_for_timeout(300)
    ok(st(pg)["vis"] and pg.locator("#rank-body tr.player").count() > 50, "Back on Rankings: banner and board")
    pg.context.close()

    # ---------- layout: narrow phones, both themes ----------
    for theme in ("dark", "light"):
        for w in (320, 360, 375, 390):
            pg = page(theme=theme, w=w, h=740); taps(pg); run(pg, 11000); s = st(pg)
            ok(s["vis"] and s["l"] >= 0 and s["r"] <= s["vw"] and s["b"] <= s["vh"] and s["doc"] <= 0 and s["xw"] >= 40 and s["xh"] >= 40 and "Tap Share, then Add to Home Screen." in s["said"] and s["b"] - s["t"] <= 64,
               f"{w}px {theme}: says {s['said']!r} in {s['b'] - s['t']:.0f}px, inside the screen ({s['l']:.0f}–{s['r']:.0f} of {s['vw']}, bottom {s['b']:.0f}/{s['vh']}), no sideways scroll ({s['doc']}), × {s['xw']}x{s['xh']}")
            if SHOTS and w in (320, 390): pg.screenshot(path=os.path.join(SHOTS, f"iphone-{w}-{theme}.png"))
            pg.context.close()

    # ---------- smoke: every tab, no errors ----------
    pg = page(); taps(pg); run(pg, 11000)
    for t in ("trade", "rankings"):
        pg.evaluate(f"() => document.getElementById('tab-{t}').click()"); pg.wait_for_timeout(300)
    ok(pg.evaluate("() => location.pathname") == BASE and pg.locator("#rank-body tr.player").count() > 50, "Tabs switch under the base path")
    pg.context.close()
    ok(not errs, f"No page errors ({errs[:3]})")
    br.close()

print(f"\n{len(failures)} failure(s)" if failures else "\nAll Add to Home Screen checks passed.")
sys.exit(1 if failures else 0)
