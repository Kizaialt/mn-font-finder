"""Builds data/get/<slug>.json: what the "Татах" button downloads for each library font (added 2026-12-22).

The button works like Google Fonts: one click, one ZIP with every style and the licence. The ZIP is put
together in the visitor's browser (assets/get.js) from the font's official files, so nothing is hosted here.

    {"n": family, "u": source page, "c": licence, "f": [[path in the zip, url], ...], "l": [file name, licence text]}
    {"n": ..., "z": url}    the source does not let other sites read its files: its own file or ZIP opens directly
    {"n": ...}              no direct file is known: the source page opens

Google families use Google's own list; MN editions and GitHub fonts are pinned to a commit.
Every "f" font is opened once here and must have Ө ө Ү ү. Run after tools/export_lib.mjs, before build_pages.mjs.

Usage: python tools/make_downloads.py [slug ...]      (no slugs: every free font and MN edition)
"""
import concurrent.futures as cf, io, json, os, pathlib, re, subprocess, sys, tempfile, urllib.parse, urllib.request, zipfile

from fontTools.ttLib import TTFont

import make_extra_previews as extra

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "get"
EDITIONS = ROOT.parent / "mn-font-editions"
STYLE = re.compile(r"(thin|hairline|extra|ultra|semi|demi|light|book|regular|normal|roman|medium|bold|black|heavy|italic|oblique|variable|var|vf|it|[1-9]00|wght|wdth|opsz|slnt|ital)*$")
SKIP = re.compile(r"(^|/)(\.|node_modules|test|old|archive|sources?/|src/|web|woff|hinted/|nerd|docs?/)", re.I)
LIC = re.compile(r"^(?!.*faq)(ofl|sil[-_ ]open[-_ ]font[-_ ]license|licen[sc]e|copying|unlicense|ufl|gust)([-_. ].*)?$", re.I)
norm = lambda s: re.sub(r"[^a-z0-9]", "", s.lower())
# The repository these come from carries another licence file; this is the makers' own, as recorded and checked by Debian (OFL 1.1 or LGPL 3)
LICENCES = {"ukij-": ("OFL.txt", ROOT / "tools" / "licences" / "ukij.txt")}


def fetch(url, tries=3):
    for k in range(tries):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (font list builder)"}), timeout=60).read()
        except Exception:
            if k == tries - 1:
                raise


def gh(path, jq):
    return subprocess.run(["gh", "api", path, "--jq", jq], capture_output=True, text=True, encoding="utf-8", check=True).stdout.strip()


def text(b):   # some licence files are older than UTF-8
    try:
        return b.decode("utf-8-sig")
    except UnicodeDecodeError:
        return b.decode("cp1252", "replace")


# Official ZIPs of projects whose own page is not on GitHub. (CTAN is left out: some of its mirrors refuse visitors.)
ZIPS = {k: "dejavu-fonts/dejavu-fonts" for k in ("dejavu-sans", "dejavu-serif", "dejavu-sans-mono")}
# Official files the search below does not find: opened directly, checked by hand 2026-12-23.
# Left on their page on purpose: Iosevka (its smallest official TTF package is 123 MB) and Pecita (the maker's server has no https, so browsers block the file).
CTAN = "https://tug.ctan.org/fonts/"      # one fixed CTAN server of the TeX Users Group: mirrors.ctan.org picks a random one, and some refuse visitors
DIRECT = {
    **{f"liberation-{k}": "https://github.com/liberationfonts/liberation-fonts/files/7261482/liberation-fonts-ttf-2.1.5.tar.gz" for k in ("sans", "serif", "mono")},
    **{f"adwaita-{k}": "https://gitlab.gnome.org/GNOME/adwaita-fonts/-/archive/51.0/adwaita-fonts-51.0.zip" for k in ("sans", "mono")},
    **{f"cmu-{k}": CTAN + "cm-unicode.zip" for k in ("classical-serif", "sans-serif-demi-condensed", "serif-upright-italic", "typewriter-text-variable-width")},
    "heuristica": CTAN + "heuristica.zip",
    "garamontio": "https://codeberg.org/m-casanova/Garamontio/releases/download/v1.339/garamontio_ttf.zip",
    "miracode": "https://github.com/IdreesInc/Miracode/releases/download/v1.0/Miracode.ttf",
    "xiaolai": "https://github.com/lxgw/kose-font/releases/download/v3.126/Xiaolai-Regular.ttf",
    "xiaolai-mono": "https://github.com/lxgw/kose-font/releases/download/v3.126/XiaolaiMono-Regular.ttf",
}
# Official repositories whose file names do not start with the family name: the regular style, its folder is the family.
KNOWN = {
    "hauora-sans": ("WCYS-Co/Hauora-Sans", "fonts/ttf/Hauora-Regular.ttf"),
    "opendyslexic": ("antijingoist/opendyslexic", "compiled/OpenDyslexic-Regular.otf"),
    **{f"ia-writer-{k.lower()}": ("iaolo/iA-Fonts", f"iA Writer {k}/Static/iAWriter{k}S-Regular.ttf") for k in ("Quattro", "Mono", "Duo")},
    "b2-hana": ("max32002/max-hana", "ttf/B2Hana-Regular.ttf"),
}


def has_letters(data):
    return all(ord(c) in TTFont(io.BytesIO(data), lazy=True).getBestCmap() for c in "ӨөҮү")


def release(e):
    """The project's own ZIP: from ZIPS, or the best one in its latest GitHub release. It must hold this font with Ө ө Ү ү."""
    src = ZIPS.get(e["slug"]) or (re.match(r"https://github\.com/([^/]+/[^/#?]+)", e["url"]) or [0, None])[1]
    if not src:
        return None
    urls, fam = [src], norm(e["family"])
    if not src.startswith("https:"):
        try:
            urls = gh(f"repos/{src}/releases/latest", ".assets[]|select(.size<90000000)|.browser_download_url").split("\n")
        except subprocess.CalledProcessError:
            return None
        name = lambda u: u.rsplit("/", 1)[-1].lower()
        urls = [u for u in urls if u.endswith(".zip") and not re.search(r"woff|web|nerd|[-_]nf|source|src|hinted", name(u))]
        urls.sort(key=lambda u: (fam not in norm(name(u)), "ttf" not in name(u), len(name(u))))
    for u in urls[:2]:
        z = zipfile.ZipFile(io.BytesIO(fetch(u)))
        for n in z.namelist():
            if re.search(r"\.(ttf|otf)$", n, re.I) and "__MACOSX" not in n:
                try:
                    f = TTFont(io.BytesIO(z.read(n)), lazy=True)
                except Exception:   # a broken file in the ZIP says nothing about the others
                    continue
                if fam in {norm(f["name"].getDebugName(i) or "") for i in (1, 4, 16)} and has_letters(z.read(n)):
                    return {"z": u}
    return None


TREES = {}
def git_tree(repo):
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0"}
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
        run = lambda *a: subprocess.run(["git", *a], capture_output=True, text=True, encoding="utf-8", check=True, env=env).stdout      # noqa: E731
        run("clone", "-q", "--bare", "--depth", "1", "--filter=blob:none", f"https://github.com/{repo}", t + "/r")
        return run("-C", t + "/r", "rev-parse", "HEAD").strip(), [p for p in run("-C", t + "/r", "ls-tree", "-r", "-z", "--name-only", "HEAD").split("\0") if p]


def tree(repo):
    if repo not in TREES:
        try:
            sha = gh(f"repos/{repo}/commits/HEAD", ".sha")
            TREES[repo] = sha, gh(f"repos/{repo}/git/trees/{sha}?recursive=1", '.tree[]|select(.type=="blob")|.path').split("\n")
        except subprocess.CalledProcessError:      # the API has an hourly limit: ask git itself, for the list of files only
            TREES[repo] = git_tree(repo)
    return TREES[repo]


def google(e):
    d = json.loads(fetch("https://fonts.google.com/download/list?family=" + urllib.parse.quote(e["family"])).decode().split("\n", 1)[1])["manifest"]
    lic = next(f for f in d["files"] if LIC.match(f["filename"]))
    return {"f": [[r["filename"], r["url"]] for r in d["fileRefs"]], "l": [lic["filename"], lic["contents"]]}


def edition(e):
    sha = re.search(r"mn-font-editions/([0-9a-f]{40})/", (ROOT / "index.html").read_text(encoding="utf-8").split("const MN_RAW", 1)[1])[1]
    d = EDITIONS / "build" / e["zip"]
    files = subprocess.run(["git", "-C", str(EDITIONS), "ls-tree", "-r", "--name-only", sha, f"build/{e['zip']}/"], capture_output=True, text=True, check=True).stdout.split("\n")
    fonts = [f for f in files if f.endswith(".ttf")]
    lic = next(f for f in files if LIC.match(f.rsplit("/", 1)[-1]))
    base = f"https://raw.githubusercontent.com/Kizaialt/mn-font-editions/{sha}/"
    return {"f": [[f.split("/", 2)[2], base + urllib.parse.quote(f)] for f in fonts], "l": [lic.rsplit("/", 1)[-1], text((EDITIONS / lic).read_bytes())]}


def github(e, repo, known):
    sha, paths = tree(repo)
    fonts = [p for p in paths if re.search(r"\.(ttf|otf)$", p, re.I) and (p == known or not SKIP.search(p))]
    fam, groups = norm(e["family"]), {}
    for p in fonts:
        stem = norm(re.sub(r"\[.*?\]", "", p.rsplit("/", 1)[-1].rsplit(".", 1)[0]))
        if stem.startswith(fam) and STYLE.match(stem[len(fam):]):
            groups.setdefault((p.rpartition("/")[0], p[-3:].lower()), []).append(p)
    if e["slug"] in KNOWN:
        stem = known.rsplit("-", 1)[0] + "-"; groups = {("", ""): [p for p in paths if p.startswith(stem) and p[-4:] == known[-4:] and STYLE.match(norm(p[len(stem):].rsplit(".", 1)[0]))]}
    elif known and not any(known in g for g in groups.values()):
        groups = {("", ""): [known]} if known in paths else {}
    if not groups:
        return None
    best = max(groups.items(), key=lambda g: (known in g[1], g[0][1] == "ttf", len(g[1]), -len(g[0][0])))[1]
    d = best[0].rpartition("/")[0]
    near = lambda p: len(pathlib.PurePosixPath(p).parent.parts) if d.startswith(p.rpartition("/")[0]) else -1
    lics = sorted((p for p in paths if LIC.match(p.rsplit("/", 1)[-1]) and near(p) >= 0), key=lambda p: (-near(p), "ofl" not in p.lower()))
    raw = lambda p: f"https://raw.githubusercontent.com/{repo}/{sha}/" + urllib.parse.quote(p)
    out = {"f": [[p.rsplit("/", 1)[-1], raw(p)] for p in best]}
    if lics:
        out["l"] = [re.sub(r"\.(md|markdown)$|^([^.]+)$", lambda m: (m[2] or "") + ".txt", lics[0].rsplit("/", 1)[-1]), text(fetch(raw(lics[0])))]
    return out


def other(e):
    if e["slug"] in DIRECT:
        return {"z": DIRECT[e["slug"]]}
    if e["slug"] in KNOWN:
        return github(e, *KNOWN[e["slug"]])
    src = extra.SOURCES.get(pathlib.PurePosixPath(e["pv"]).stem) if e.get("pv") else None
    url = src[0] if src else ""
    m = re.match(r"https://raw\.githubusercontent\.com/([^/]+/[^/]+)/(?:refs/heads/)?[^/]+/(.+)$", url)
    r = re.match(r"https://github\.com/([^/]+/[^/#?]+)", e["url"])
    if m or (r and "/releases/" not in url):
        got = github(e, m[1] if m else r[1], urllib.parse.unquote(m[2]) if m else None)
        if got:
            return got
    if e["url"].startswith("https://fontlibrary.org"):
        z = re.search(r'href="([^"]+/assets/downloads/[^"]+\.zip|/assets/downloads/[^"]+\.zip)"', fetch(e["url"]).decode("utf-8", "replace"))
        if z:
            return {"z": urllib.parse.urljoin("https://fontlibrary.org/", z[1])}
    if url.startswith("https://") and "cdn.jsdelivr.net/fontsource" not in url:
        return {"z": url}
    return release(e) or {}


def check(d):
    """The regular style must open and have the four letters."""
    f = min(d["f"], key=lambda x: (not re.search(r"regular", x[0], re.I), "static/" not in x[0], len(x[0])))
    return has_letters(fetch(f[1]))


# Files that stand in another folder of the repository than the rest of the family
MORE = {"monocraft": ["dist/Monocraft-ttf/Monocraft.ttf"]}


def one(e):
    try:
        d = google(e) if e["url"].startswith("https://fonts.google.com/") else edition(e) if e["kind"] == "mn" else other(e)
        own = next((v for k, v in LICENCES.items() if e["slug"].startswith(k)), None)
        if own and d.get("f"):
            d["l"] = [own[0], own[1].read_text(encoding="utf-8")]; d["f"] = [[n.replace("-b.ttf", "-Bold.ttf"), u] for n, u in d["f"]]
        if e["slug"] in MORE and d.get("f"):
            at = re.match(r"https://raw\.githubusercontent\.com/[^/]+/[^/]+/[^/]+/", d["f"][0][1])[0]
            d["f"] += [[p.split("/")[-1], at + p] for p in MORE[e["slug"]]]
        if d.get("f") and not check(d):
            d, note = {}, "NO Ө Ү in the file found"
        else:
            note = ""
    except Exception as x:
        return e, None, repr(x)[:140]
    return e, {"n": e["family"], "u": e["url"], "c": e["lic"], **d}, note


def main(only):
    OUT.mkdir(parents=True, exist_ok=True)
    fonts = [e for e in json.loads((ROOT / "data/library.json").read_text(encoding="utf-8"))["fonts"] if e["kind"] in ("free", "mn") and (not only or e["slug"] in only)]
    count = {"files": 0, "direct": 0, "page": 0}
    with cf.ThreadPoolExecutor(8) as ex:
        for e, d, note in ex.map(one, fonts):
            if d is None:
                print("FAILED", e["slug"], note)
                continue
            kind = "files" if "f" in d else "direct" if "z" in d else "page"
            count[kind] += 1
            if note or kind == "page" or (kind == "files" and "l" not in d):
                print(kind, e["slug"], note or ("" if kind == "page" else "no licence file"), e["url"])
            path = OUT / f"{e['slug']}.json"
            old = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
            if old.get("m") and (old.get("f"), old.get("z")) == (d.get("f"), d.get("z")):
                d["m"] = old["m"]          # the same files: what tools/make_styles.py found still holds
            path.write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":")), encoding="utf-8", newline="\n")
    print(count)


if __name__ == "__main__":
    main(set(sys.argv[1:]))
