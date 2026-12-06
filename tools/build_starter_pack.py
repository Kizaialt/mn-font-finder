"""Build the MonFont starter pack: one zip of free fonts with every Mongolian letter.

Usage:
    python -I -X utf8 tools/build_starter_pack.py <cache-dir> [--offline]

- Downloads go to <cache-dir> (keep it outside the repo). A file already in the
  cache is reused, so a second run with the same cache gives a byte-identical zip.
- Sources: Google Fonts' own download list (fonts.google.com / fonts.gstatic.com)
  and the MN editions pinned on jsDelivr. Font files are never modified.
- Every TTF is checked with fontTools (Ө ө Ү ү, plus ₮ when the library says so,
  and the family name). A file that fails is dropped and reported.
- Writes downloads/monfont-starter-pack.zip and downloads/starter-pack.json.
"""
import io
import json
import re
import site
import sys
import urllib.request
import zipfile
from pathlib import Path

sys.path.append(site.getusersitepackages())  # fontTools under python -I
from fontTools.ttLib import TTFont  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
OUT_ZIP = REPO / "downloads" / "monfont-starter-pack.zip"
OUT_JSON = REPO / "downloads" / "starter-pack.json"
TOP = "MonFont-Starter-Pack"
MAX_BYTES = 25 * 1024 * 1024
ZIP_TIME = (2026, 1, 1, 0, 0, 0)

MN_COMMIT = "de7978c999b9db0b4da98dbb7aeb922d9ceb4b14"
MN_CDN = f"https://cdn.jsdelivr.net/gh/Kizaialt/mn-font-editions@{MN_COMMIT}/build/"
MN_TREE = f"https://data.jsdelivr.com/v1/packages/gh/Kizaialt/mn-font-editions@{MN_COMMIT}?structure=flat"
GF_LIST = "https://fonts.google.com/download/list?family="

# (family, kind, category, styles, use) -- order here is the order in the zip and README.
# category: S sans, R serif, D display, H handwriting, M mono. All chosen rows have tug=1.
FAMILIES = [
    ("Montserrat", "free", "S", ["Regular", "Bold"], "гарчиг, лого, постер"),
    ("Inter", "free", "S", ["Regular", "Bold"], "урт текст, вэб, танилцуулга; програмд «Inter 18pt» нэрээр гарна"),
    ("Nunito", "free", "S", ["Regular", "Bold"], "зөөлөн, найрсаг харагдах текст"),
    ("Rubik", "free", "S", ["Regular", "Bold"], "thumbnail, сошиал пост"),
    ("Oswald", "free", "S", ["Regular", "Bold"], "нарийн, өндөр гарчиг"),
    ("Cuprum", "free", "S", ["Regular", "Bold"], "нарийн гарчиг, хадмал"),
    ("Lora", "free", "R", ["Regular", "Bold", "Italic"], "ном, нийтлэл, урилга"),
    ("Merriweather", "free", "R", ["Regular", "Bold"], "хэвлэмэл текст, тайлан; програмд «Merriweather 24pt» нэрээр гарна"),
    ("Cormorant Garamond", "free", "R", ["Regular", "Bold", "Italic"], "хуримын урилга, гэрчилгээ"),
    ("Comfortaa", "free", "D", ["Regular", "Bold"], "дугуй хэлбэртэй лого, хүүхдийн бүтээгдэхүүн"),
    ("Lobster", "free", "D", ["Regular"], "кафе, баярын постер"),
    ("Yeseva One", "free", "D", ["Regular"], "гоё сэтгүүлийн гарчиг"),
    ("Tektur", "free", "D", ["Regular", "Bold"], "тоглоом, технологи"),
    ("Press Start 2P", "free", "D", ["Regular"], "пиксел, тоглоомын thumbnail"),
    ("Caveat", "free", "H", ["Regular", "Bold"], "гар бичмэл тэмдэглэл, хадмал"),
    ("Pacifico", "free", "H", ["Regular"], "баярын мэндчилгээ"),
    ("Bad Script", "free", "H", ["Regular"], "урилга, ил захидал"),
    ("JetBrains Mono", "free", "M", ["Regular", "Bold"], "код, тоо, хүснэгт"),
    ("Unbounded MN", "mn", "S", ["Regular", "Bold"], "өргөн, хүчтэй гарчиг"),
    ("Sofia Sans MN", "mn", "S", ["Regular", "Bold"], "олон зориулалттай текст"),
    ("Jost MN", "mn", "S", ["Regular", "Bold"], "цэвэрхэн геометр хэлбэр"),
    ("Dela Gothic One MN", "mn", "D", ["Regular"], "тод, бүдүүн постер"),
]

MN_LETTERS = [0x04E8, 0x04E9, 0x04AE, 0x04AF]
TUGRIK = 0x20AE


def http_get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "monfont-starter-pack-builder"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.read()


def cached(cache, rel, url, offline):
    p = cache / rel
    if p.exists():
        return p.read_bytes()
    if offline:
        raise FileNotFoundError(f"not in cache (offline): {p}")
    data = http_get(url)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(data)
    return data


def library_rows():
    """Read cat/tug/licence for our families from index.html so the pack stays honest."""
    html = (REPO / "index.html").read_text(encoding="utf-8")
    rows = {}
    for m in re.finditer(r'^\s*\["([^"]+)", "[^"]*", "([SRDHM])", ([01]), "[^"]*", "([OAU])"', html, re.M):
        rows[m.group(1)] = (m.group(2), int(m.group(3)), {"O": "OFL", "A": "Apache-2.0", "U": "UFL"}[m.group(4)])
    for m in re.finditer(r'^\s*\["([^"]+ MN)", "[^"]*", "([SRDHM])", ([01]),', html, re.M):
        rows[m.group(1)] = (m.group(2), int(m.group(3)), "OFL")
    return rows


def google_files(cache, family, styles, offline):
    key = family.replace(" ", "")
    raw = cached(cache, f"google/{key}/download-list.json", GF_LIST + family.replace(" ", "+"), offline)
    text = raw.decode("utf-8")
    if text.startswith(")]}'"):
        text = text.split("\n", 1)[1]
    man = json.loads(text)["manifest"]
    lic = None
    for f in man["files"]:
        if f["filename"] in ("OFL.txt", "LICENSE.txt", "UFL.txt"):
            lic = (f["filename"], f["contents"].encode("utf-8"))
    refs = {r["filename"]: r["url"] for r in man["fileRefs"]}
    picks = []
    for style in styles:
        name = pick_google_file(refs, key, style)
        if name is None:
            print(f"  ! {family}: no file for {style}")
            continue
        data = cached(cache, f"google/{key}/{name}", refs[name], offline)
        picks.append((style, Path(name).name, data))
    return picks, lic


def pick_google_file(refs, key, style):
    names = sorted(refs)
    # 1) static/<Key>-<Style>.ttf  2) static/<Key>_<N>pt-<Style>.ttf (smallest optical size)
    # 3) single-style families: <Key>-<Style>.ttf at the top level  4) variable as-is.
    for n in names:
        if n == f"static/{key}-{style}.ttf":
            return n
    opsz = [n for n in names if re.fullmatch(rf"static/{re.escape(key)}_(\d+)pt-{style}\.ttf", n)]
    if opsz:
        return sorted(opsz, key=lambda n: int(re.search(r"_(\d+)pt-", n).group(1)))[0]
    if f"{key}-{style}.ttf" in refs:
        return f"{key}-{style}.ttf"
    italic = "Italic" in style
    var = [n for n in names if "VariableFont" in n and ("Italic" in n) == italic and "/" not in n]
    return var[0] if var else None


def mn_files(cache, family, styles, offline, tree):
    z = family.replace(" ", "")
    picks = []
    for style in styles:
        for rel in (f"{z}/static/{z}-{style}.ttf", f"{z}/{z}-{style}.ttf"):
            if "/build/" + rel in tree:
                data = cached(cache, f"mn/{rel}", MN_CDN + rel, offline)
                picks.append((style, Path(rel).name, data))
                break
        else:
            print(f"  ! {family}: no file for {style}")
    lic = ("OFL.txt", cached(cache, f"mn/{z}/OFL.txt", MN_CDN + f"{z}/OFL.txt", offline))
    return picks, lic


def check_font(data, family, need_tug):
    f = TTFont(io.BytesIO(data), lazy=True)
    cmap = f.getBestCmap() or {}
    need = MN_LETTERS + ([TUGRIK] if need_tug else [])
    missing = [f"U+{c:04X}" for c in need if c not in cmap]
    name = f["name"]
    fam = name.getDebugName(16) or name.getDebugName(1) or ""
    problems = []
    if missing:
        problems.append("missing " + " ".join(missing))
    if not fam.startswith(family):
        problems.append(f"name table says {fam!r}")
    return problems


def zinfo(path, is_dir=False):
    zi = zipfile.ZipInfo(path, date_time=ZIP_TIME)
    zi.create_system = 3
    zi.external_attr = ((0o40755 << 16) | 0x10) if is_dir else (0o100644 << 16)
    zi.compress_type = zipfile.ZIP_STORED if is_dir else zipfile.ZIP_DEFLATED
    return zi


def readme_mn(entries):
    lines = [f"  - {e['family']}: {', '.join(e['styles'])} ({e['use']})" for e in entries]
    mn_count = sum(1 for e in entries if e["kind"] == "mn")
    return "\n".join([
        "MonFont үнэгүй фонтын багц",
        "==========================",
        "",
        f"Энэ багцад {len(entries)} үнэгүй фонт байна. Бүгд Ө, Ү үсэгтэй, ₮ тэмдэгтэй.",
        f"Сүүлийн {mn_count} нь MN хувилбар: эх фонтод нь MonFont Ө ө Ү ү ₮-г нэмсэн.",
        "Бүгдийг зар сурталчилгаанд ашиглаж болно.",
        "",
        "Доторх фонтууд",
        "--------------",
        *lines,
        "",
        "Фонт бүр fonts/ доторх өөрийн хавтастай. Хавтас бүрт лицензийн файл (OFL.txt) бий.",
        "",
        "Windows дээр суулгах",
        "--------------------",
        "1. Багцаа задлаад fonts/ хавтсыг нээнэ.",
        "2. .ttf файлуудаа сонгоод хулганы баруун товчийг дарна.",
        "3. \"Install for all users\" (Бүх хэрэглэгчид суулгах) гэснийг сонгоно.",
        "4. Word, Photoshop зэрэг програмаа хааж дахин нээнэ.",
        "",
        "Mac дээр суулгах",
        "----------------",
        ".ttf файл дээр давхар товшиход Font Book нээгдэнэ. \"Install\" товчийг дарна.",
        "Олон файлыг нэг дор Font Book руу чирж оруулж болно.",
        "",
        "iPhone дээр",
        "-----------",
        "iPhone фонтыг шууд суулгадаггүй. Фонт суулгадаг апп хэрэгтэй.",
        "Алхам алхмаар заавар: https://monfont.space/guide/iphone/",
        "",
        "Android болон CapCut",
        "--------------------",
        "Ихэнх Android утас системдээ гадны фонт суулгуулдаггүй.",
        "Харин CapCut зэрэг апп дотроо .ttf файлыг оруулж ашиглаж болно.",
        "CapCut-д фонт оруулах заавар: https://monfont.space/guide/capcut/",
        "",
        "Лиценз энгийнээр",
        "----------------",
        "Бүх фонт SIL Open Font License 1.1 (OFL) лицензтэй.",
        "- Зар сурталчилгаа, лого, хэвлэл, видео, вэбэд үнэгүй ашиглаж болно.",
        "- Фонтоор хийсэн зураг, бичлэг, баримт бичиг тань өөрийнх. Тэдгээрт фонтын лиценз хамаарахгүй.",
        "- Фонтыг бусдад дамжуулж болно. Ингэхдээ лицензийн файлыг нь хамт өгнө.",
        "- Фонтыг дангаар нь зарж болохгүй.",
        "Лицензийн бүрэн эх нь фонт бүрийн хавтас дахь OFL.txt файлд бий.",
        "",
        "Илүү олон фонт, Монгол үсэг бүрэн эсэхийг шалгах: https://monfont.space",
        "",
    ])


def readme_en(entries):
    lines = [f"  - {e['family']}: {', '.join(e['styles'])}" for e in entries]
    return "\n".join([
        "MonFont Starter Pack",
        "====================",
        "",
        f"{len(entries)} free font families. Every one has the full Mongolian Cyrillic alphabet",
        "(including Ө ө Ү ү) and the tugrik sign ₮. Families ending in \"MN\" are MonFont's",
        "editions of open-source fonts, with Ө ө Ү ү ₮ added.",
        "",
        "What's inside",
        "-------------",
        *lines,
        "",
        "Each family has its own folder under fonts/, with its licence file (OFL.txt).",
        "",
        "Install",
        "-------",
        "Windows: select the .ttf files, right-click, choose \"Install for all users\".",
        "         Then restart Word, Photoshop and other open programs.",
        "Mac:     double-click a .ttf file to open Font Book, then click Install.",
        "iPhone:  you need an app that installs fonts. Guide: https://monfont.space/guide/iphone/",
        "Android: most phones cannot install system fonts, but apps such as CapCut can",
        "         import a .ttf file. Guide: https://monfont.space/guide/capcut/",
        "",
        "Licence in plain words",
        "----------------------",
        "All fonts are under the SIL Open Font License 1.1 (OFL).",
        "- Free to use in ads, logos, print, video and on the web.",
        "- Images, videos and documents you make with them are yours; the licence does not apply to them.",
        "- You may share the fonts with others, together with their licence file.",
        "- You may not sell the fonts on their own.",
        "The full text is in OFL.txt in each family's folder.",
        "",
        "More fonts, and a checker for Mongolian letters: https://monfont.space",
        "",
    ])


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    offline = "--offline" in sys.argv
    if not args:
        sys.exit(__doc__)
    cache = Path(args[0]).resolve()
    cache.mkdir(parents=True, exist_ok=True)
    lib = library_rows()
    tree = {f["name"] for f in json.loads(cached(cache, "mn/tree.json", MN_TREE, offline))["files"]}

    entries, dropped, members = [], [], []
    for family, kind, cat, styles, use in FAMILIES:
        row = lib.get(family)
        if row is None:
            dropped.append(f"{family}: not in the library")
            continue
        lcat, tug, lic_name = row
        if lic_name not in ("OFL", "Apache-2.0"):
            dropped.append(f"{family}: licence {lic_name}")
            continue
        picks, lic = (mn_files(cache, family, styles, offline, tree) if kind == "mn"
                      else google_files(cache, family, styles, offline))
        if lic is None:
            dropped.append(f"{family}: no licence file")
            continue
        good = []
        for style, fname, data in picks:
            problems = check_font(data, family, tug)
            if problems:
                dropped.append(f"{family} {style} ({fname}): {'; '.join(problems)}")
            else:
                good.append((style, fname, data))
        if not good:
            dropped.append(f"{family}: no usable files")
            continue
        folder = f"{TOP}/fonts/{family}/"
        members.append((folder, None))
        for _, fname, data in good:
            members.append((folder + fname, data))
        members.append((folder + lic[0], lic[1]))
        entries.append({"family": family, "kind": kind, "category": lcat,
                        "styles": [s for s, _, _ in good], "license": lic_name, "use": use})

    readmes = [(f"{TOP}/README-MN.txt", readme_mn(entries).encode("utf-8")),
               (f"{TOP}/README-EN.txt", readme_en(entries).encode("utf-8"))]
    all_members = [(f"{TOP}/", None), *readmes, (f"{TOP}/fonts/", None), *members]

    OUT_ZIP.parent.mkdir(parents=True, exist_ok=True)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        for path, data in all_members:
            if data is None:
                zf.writestr(zinfo(path, is_dir=True), b"")
            else:
                zf.writestr(zinfo(path), data, compresslevel=9)
    blob = buf.getvalue()
    if len(blob) > MAX_BYTES:
        sys.exit(f"zip is {len(blob)} bytes, over the {MAX_BYTES} limit")
    OUT_ZIP.write_bytes(blob)

    manifest = {"version": 1, "file": "/downloads/monfont-starter-pack.zip", "bytes": len(blob),
                "families": [{k: e[k] for k in ("family", "kind", "category", "styles", "license")}
                             for e in entries]}
    OUT_JSON.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")

    fonts = sum(1 for p, d in members if d is not None and p.endswith(".ttf"))
    print(f"{len(entries)} families, {fonts} font files, {len(blob):,} bytes -> {OUT_ZIP}")
    for e in entries:
        print(f"  {e['kind']:4} {e['category']} {e['family']}: {' '.join(e['styles'])} [{e['license']}]")
    if dropped:
        print("Dropped:")
        for d in dropped:
            print("  - " + d)


if __name__ == "__main__":
    main()
