"""The files GitHub Pages serves: the page's runtime files only, never the repo's docs, tests, pipeline or tooling.

  python3 tests/site_files.py --stage DIR   copy them into DIR (the build job uploads DIR)
  python3 tests/site_files.py --check       fail if index.html or legal.html reads a local file outside them

Until Dec 2026 the build uploaded the whole checkout (`path: .`), so CLAUDE.md, tests/, docs/ (audit screenshots),
.claude/ and pipeline/ were public pages on the live site. The page reads only what SITE_FILES lists: the two pages,
the icons (favicon.svg, icons/ for the Home Screen), the manifest and data/ (stats, history, snapshots, market lists, projections…); the editor reads and writes
the repository through the GitHub API, never through Pages. A new runtime file outside data/ goes in SITE_FILES.
"""
import argparse, os, re, shutil, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE_FILES = ["index.html", "legal.html", "favicon.svg", "manifest.webmanifest"]
SITE_DIRS = ["data", "icons"]

def local_refs(text):
    """Local paths a page loads: fetch / get string literals, href / src attributes, manifest icons."""
    refs = set(re.findall(r'\b(?:fetch|get)\(\s*[`"]([^`"]+)[`"]', text))
    refs |= set(re.findall(r'\b(?:href|src)="([^"]+)"', text))
    refs |= set(re.findall(r'"src"\s*:\s*"([^"]+)"', text))   # manifest.webmanifest icons
    out = set()
    for r in refs:
        r = r.split("#")[0].split("?")[0]
        if not r or "://" in r or r.startswith(("mailto:", "data:", "#", "javascript:")) or r in ("./", "/"): continue
        if not re.search(r"\.[a-z]+$|/", r): continue   # header names and CSV columns read with get("…")
        out.add(r)
    return out

def served(path):
    p = path.split("${")[0]
    return p in SITE_FILES or any(p.startswith(d + "/") for d in SITE_DIRS)

def check():
    bad = []
    for page in ("index.html", "legal.html", "manifest.webmanifest"):
        text = open(os.path.join(ROOT, page), encoding="utf-8").read()
        bad += [f"{page}: {r}" for r in sorted(local_refs(text)) if not served(r)]
    missing = [f for f in SITE_FILES + SITE_DIRS if not os.path.exists(os.path.join(ROOT, f))]
    return bad, missing

def stage(dest):
    if os.path.exists(dest): sys.exit(f"{dest} already exists")
    os.makedirs(dest)
    for f in SITE_FILES: shutil.copy2(os.path.join(ROOT, f), os.path.join(dest, f))
    for d in SITE_DIRS: shutil.copytree(os.path.join(ROOT, d), os.path.join(dest, d))

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage"); ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    bad, missing = check()
    if bad or missing:
        sys.exit("Not in the deployed files: " + ", ".join(bad + missing) + " (add them to SITE_FILES in tests/site_files.py)")
    if a.stage:
        stage(a.stage); print(f"Staged {len(SITE_FILES)} files and {', '.join(SITE_DIRS)}/ in {a.stage}")
    elif a.check:
        print("Every local file the pages load is deployed")
