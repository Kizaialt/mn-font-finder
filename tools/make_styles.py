"""Which styles of a family lack Mongolian letters the family has: "m" in data/get/<slug>.json, for the font pages, the
details view, the list of single files and the README in the ZIP. Run after tools/make_downloads.py, then node tools/build_pages.mjs:

    python -X utf8 tools/make_styles.py <folder>     (pip install fonttools; font files are kept in <folder>/cache, as for make_langs.py)

Every file people get is opened, all styles, also those inside a source's own ZIP. A letter counts when the file has it and
it is not an empty glyph; ₮ counts only where the library says the font has it. "m" is a list of [styles, letters]:
  styles    "Bold", "Bold, Bold Italic", "i" for all italics, "*" for every file
  letters   the ones that are missing, or "mn" when most of the alphabet is
assets/get.js turns it into words (MonGet.lacks). tools/styles.json remembers what was read: {slug: [files id, m]}, so the next
run opens only new or changed fonts. A font whose files do not arrive is named and keeps no "m": nothing is said about it.
"""
import hashlib, io, json, re, sys, tarfile, urllib.parse, urllib.request, zipfile
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path

from make_langs import MONGOLIAN, ROOT, RUSSIAN, fetch

CAPS = RUSSIAN[:RUSSIAN.index("П")] + "Ө" + RUSSIAN[RUSSIAN.index("П"):RUSSIAN.index("У") + 1] + "Ү" + RUSSIAN[RUSSIAN.index("У") + 1:]
ORDER = "ӨөҮү" + "".join(c for c in CAPS + CAPS.lower() if c not in "ӨөҮү") + "₮"     # Ө ө Ү ү first, as everywhere on the site
MEMORY = ROOT / "tools/styles.json"
norm = lambda s: re.sub(r"[^a-z0-9]", "", (s or "").lower())
ident = lambda d: hashlib.sha1("\n".join([u for _, u in d["f"]] if "f" in d else [d["z"]]).encode()).hexdigest()[:6]


def look(data):              # family, style, is it an italic, the missing letters
    from fontTools.pens.boundsPen import ControlBoundsPen
    from fontTools.ttLib import TTFont
    f = TTFont(io.BytesIO(data), lazy=True, fontNumber=0); cmap, glyphs, out, n = f.getBestCmap() or {}, f.getGlyphSet(), "", f["name"]
    for ch in ORDER:
        g = cmap.get(ord(ch)); pen = ControlBoundsPen(glyphs)
        if g and g != ".notdef": glyphs[g].draw(pen)
        if not pen.bounds: out += ch
    style = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", n.getDebugName(17) or n.getDebugName(2) or "Regular").strip()
    return n.getDebugName(16) or n.getDebugName(1), style, bool(re.search(r"italic|oblique", style, re.I)), out


def read(job):
    import logging; logging.disable()      # remarks about old fonts
    family, paths = job
    try:
        out = []
        for p in paths:
            b = Path(p).read_bytes()
            if b[:2] == b"PK":
                z = zipfile.ZipFile(io.BytesIO(b))
                out += [look(z.read(i)) for i in z.namelist() if re.search(r"\.(ttf|otf)$", i, re.I) and "__MACOSX" not in i]
            elif b[:2] == b"\x1f\x8b":
                with tarfile.open(fileobj=io.BytesIO(b)) as z: out += [look(z.extractfile(i).read()) for i in z if re.search(r"\.(ttf|otf)$", i.name, re.I)]
            else: out.append(look(b))
        own = [x for x in out if norm(x[0]) == norm(family)]     # a source's ZIP can hold other families too
        return own or out or ValueError("no fonts inside")
    except Exception as e: return e


def gaps(files, tug):
    groups = {}
    for _, style, italic, miss in files:
        letters = miss.replace("₮", "")
        what = "mn" if len(letters) > 30 else letters + ("₮" if tug and "₮" in miss else "")
        if what: groups.setdefault(what, {})[style] = italic
    styles, italics = {x[1] for x in files}, {x[1] for x in files if x[2]}
    name = lambda g: "*" if set(g) == styles else "i" if len(g) > 1 and set(g) == italics else ", ".join(sorted(g, key=lambda s: (len(s), s)))
    return [[name(g), what] for what, g in sorted(groups.items())]


def arrive(url, path):       # a source's own ZIP or file, from wherever it is
    try:
        b = urllib.request.urlopen(urllib.request.Request(urllib.parse.quote(url, safe=":/%?=&#+~@!,;()'"), headers={"User-Agent": "Mozilla/5.0"}), timeout=120).read()
        if b[:4] not in (b"PK\3\4", b"\0\1\0\0", b"OTTO", b"true") and b[:2] != b"\x1f\x8b": raise ValueError("not a font or a ZIP")
        part = path.with_suffix(".part"); part.write_bytes(b); part.replace(path); return None
    except Exception as e: return f"{url}: {e}"


def main(folder):
    lib = {e["slug"]: e for e in json.loads((ROOT / "data/library.json").read_text(encoding="utf-8"))["fonts"]}
    get = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in sorted((ROOT / "data/get").glob("*.json"))}
    get = {s: d for s, d in get.items() if s in lib and ("f" in d or "z" in d)}
    old = json.loads(MEMORY.read_text(encoding="utf-8")) if MEMORY.exists() else {}
    key = lambda s: ident(get[s]) + ("₮" if lib[s]["tug"] else "")
    fresh = [s for s in get if old.get(s, [""])[0] != key(s)]
    cache = Path(folder) / "cache"; cache.mkdir(parents=True, exist_ok=True)
    at = lambda u: cache / hashlib.sha1(u.encode()).hexdigest()
    urls = {u: fetch for s in fresh for _, u in get[s].get("f", [])} | {get[s]["z"]: arrive for s in fresh if "f" not in get[s]}
    new = [u for u in urls if not at(u).exists()]
    with ThreadPoolExecutor(24) as ex: bad = [e for e in ex.map(lambda u: urls[u](u, at(u)), new) if e]
    files = lambda s: [at(u) for u in ([u for _, u in get[s]["f"]] if "f" in get[s] else [get[s]["z"]])]
    here = [s for s in fresh if all(p.exists() for p in files(s))]
    with ProcessPoolExecutor() as ex: seen = dict(zip(here, ex.map(read, ((lib[s]["family"], files(s)) for s in here), chunksize=4)))

    now = {s: old[s] for s in get if s not in fresh}
    for s, x in seen.items():
        if isinstance(x, Exception): bad.append(f"{s}: {x}")
        else: now[s] = [key(s)] + ([g] if (g := gaps(x, lib[s]["tug"])) else [])
    for s, d in get.items():
        m = now.get(s, [""])[1:]
        if d.get("m") == (m[0] if m else None): continue
        d.pop("m", None)
        if m: d["m"] = m[0]
        (ROOT / f"data/get/{s}.json").write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":")), encoding="utf-8", newline="\n")
    MEMORY.write_text("{\n" + ",\n".join(f'"{s}": {json.dumps(now[s], ensure_ascii=False)}' for s in sorted(now)) + "\n}\n", encoding="utf-8", newline="\n")
    print(f"{sum(at(u).exists() for u in new)} files downloaded, {len(seen)} fonts read; {len(now)} of {len(get)} fonts checked, styles that lack letters:")
    for s in sorted(now):
        for styles, what in (now[s][1:] or [[]])[0]: print(f"  {s}: {styles} no {what}")
    left = [s for s in get if s not in now]
    if left: print(f"NOT CHECKED ({len(left)}):", " ".join(left)); print("\n".join(sorted(set(bad)))); sys.exit(1)


if __name__ == "__main__":
    if len(sys.argv) != 2: sys.exit("python -X utf8 tools/make_styles.py <folder>")
    main(sys.argv[1])
