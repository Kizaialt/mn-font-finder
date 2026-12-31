"""Which fonts look alike: data/similar.json, {slug: [six slugs, closest first]}, for «Төстэй фонтууд» on the font pages.
Run after tools/make_small_previews.py when fonts were added or changed, then node tools/build_pages.mjs:

    python -X utf8 tools/make_similar.py            (about a minute; pip install fonttools brotli numpy pillow)

Every font is drawn from the preview file the site shows it with (data/previews.json), at the same x-height, and measured:
weight, contrast, width, slant, x-height, feet (serif, straight or rounded), corners, roughness, inner lines, joined letters, pixel steps.
On top of that the letters themselves are compared, blurred a little. Only fonts of one category are compared, and one
family name (Noto, Rubik ...) may take two of the six places. Windows fonts cannot be drawn here (we have no files of
them): they borrow the list of a free font known to look like them. The same previews always give the same file.
"""
import io, json, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
XH, PAD, N = 48, 40, 6                       # x-height in pixels; margin round a letter; fonts in a list
LETTERS = "нопстхэлгуавекмөү" + "АБДЖНОРСҮӨМ"
# weight of each measurement in the distance, in standard deviations of the category
WEIGHT = {"stroke": 1.5, "contrast": 1.0, "width": 1.1, "slant": 1.2, "xheight": .7, "feet": 1.0, "straight": .9, "steps": 1.8, "rough": 1.0, "holes": .8, "joined": .8, "mono": .4}
SHAPE = 2.2                                  # and of the letter shapes
OTHER = .3                                   # what the other category costs (display and handwriting only)
LIKE = {"arial": "arimo", "microsoft-sans-serif": "arimo", "times-new-roman": "tinos", "courier-new": "cousine", "calibri": "carlito", "verdana": "dejavu-sans",
        "tahoma": "dejavu-sans", "segoe-ui": "open-sans", "segoe-ui-variable": "open-sans", "bahnschrift": "dinish", "consolas": "inconsolata-lgc-mn",
        "cambria": "charis-sil", "palatino-linotype": "gentium-plus"}


def draw(job):
    """→ (slug, {measurement: value}, blurred letters as one vector)"""
    slug, path = job
    import numpy as np
    from fontTools.ttLib import TTFont
    from fontTools.varLib import instancer
    from PIL import Image, ImageDraw, ImageFilter, ImageFont
    f = TTFont(path, recalcTimestamp=False)
    if "fvar" in f:                          # the weight the cards show
        f = instancer.instantiateVariableFont(f, {a.axisTag: min(max(400, a.minValue), a.maxValue) if a.axisTag == "wght" else a.defaultValue for a in f["fvar"].axes})
    f.flavor = None; b = io.BytesIO(); f.save(b); data = b.getvalue()
    font = lambda size: ImageFont.truetype(io.BytesIO(data), size, layout_engine=ImageFont.Layout.BASIC)
    big = font(400); box = big.getbbox("н", anchor="ls"); size = max(12, min(400, round(400 * XH / max(1, -box[1]))))
    F = font(size)
    def pic(text, w=None):
        x0, y0, x1, y1 = F.getbbox(text, anchor="ls"); w = w or max(1, x1 - x0) + 2 * PAD; h = 4 * XH
        im = Image.new("L", (w, h)); ImageDraw.Draw(im).text(((w - (x1 - x0)) // 2 - x0, round(2.6 * XH)), text, font=F, fill=255, anchor="ls")
        return im
    ink = {c: np.asarray(pic(c)) > 90 for c in LETTERS}
    base = round(2.6 * XH)

    def runs(a):                             # length of the run of ink each pixel lies in, along the rows
        out = np.zeros(a.shape, int); p = np.pad(a, ((0, 0), (1, 1))).astype(np.int8); d = np.diff(p, axis=1)
        for (y, s), (_, e) in zip(np.argwhere(d == 1), np.argwhere(d == -1)): out[y, s:e] = e - s
        return out
    def skew(a, k):                          # shift every row by k·y: diagonals become columns
        h, w = a.shape; out = np.zeros((h, w + h), bool)
        for y in range(h): o = y if k > 0 else h - 1 - y; out[y, o:o + w] = a[y]
        return out
    def thick(a):
        d = lambda k: (lambda r: np.stack([r[y, (y if k > 0 else a.shape[0] - 1 - y):][:a.shape[1]] for y in range(a.shape[0])]))(runs(skew(a, k).T).T)
        return np.minimum(np.minimum(runs(a), runs(a.T).T), np.minimum(d(1), d(-1)) * 1.4142)[a]
    T = np.concatenate([thick(ink[c]) for c in LETTERS if ink[c].any()])
    edge = sum(int((a[:, 1:] != a[:, :-1]).sum() + (a[1:] != a[:-1]).sum()) for a in ink.values()); area = sum(int(a.sum()) for a in ink.values())
    lower = [c for c in LETTERS if c.islower()]; adv = [F.getlength(c) / XH for c in lower]

    def slant():
        best = (-1, 0); ys = np.arange(4 * XH)
        for deg in range(-14, 41, 2):
            s = 0
            for c in "нптНР":
                if not ink[c].any(): continue
                y, x = np.nonzero(ink[c]); q = np.round(x + (y - base) * np.tan(np.radians(deg))).astype(int); n = np.bincount(q - q.min()); s += float((n.astype(float) ** 2).sum()) / max(1, n.sum()) / XH
            if s > best[0] + 1e-6: best = (s, deg)
        return best[1]
    def row(c, up): return int(ink[c][base - 1 - round(up * XH)].sum())
    feet = [row(c, .03) / max(1, row(c, .3)) for c in "нптх"]
    straight = []
    for c in LETTERS:                        # corners and curves: how much of the outline runs exactly across or upright
        g = np.asarray(Image.fromarray((ink[c] * 255).astype("uint8")).filter(ImageFilter.GaussianBlur(1.2)), float); dy, dx = np.gradient(g); m = np.hypot(dx, dy); k = m > 20
        if k.any(): a = np.degrees(np.arctan2(np.abs(dy[k]), np.abs(dx[k]))); straight.append(float(((a < 6) | (a > 84)).mean()))
    side = [np.diff(np.flatnonzero(np.diff(np.pad(np.abs(np.diff(a.astype(np.int8), axis=0)), ((0, 0), (1, 1))).ravel())))[::2] for a in ink.values()]
    side = np.concatenate(side); steps = float((side > 3).mean()) if len(side) else 0      # a curve moves a pixel or two from row to row, a pixel font jumps
    def parts(a, blank):                     # connected areas of ink, or of paper enclosed by ink: runs joined row by row
        a = ~a if blank else a; up, back, n = [], [], 0
        def root(i):
            while back[i] != i: i = back[i]
            return i
        for y in range(a.shape[0]):
            d = np.diff(np.pad(a[y], 1).astype(np.int8)); now = [[s, e, len(back) + k] for k, (s, e) in enumerate(zip(np.flatnonzero(d == 1), np.flatnonzero(d == -1)))]
            back += [r[2] for r in now]
            for s, e, i in now:
                for s2, e2, k in up:
                    if s2 < e and s < e2: back[root(i)] = root(k)
            up = now
        return sum(back[i] == i for i in range(len(back))) - blank
    word = np.asarray(pic("нинини")) > 90
    m = {"stroke": float(np.median(T)) / XH, "contrast": float(np.percentile(T, 15) / max(1, np.percentile(T, 85))), "width": float(np.mean(adv)), "slant": slant(),
         "xheight": XH / max(1, -F.getbbox("Н", anchor="ls")[1]), "feet": min(3, float(np.mean(feet))), "straight": float(np.mean(straight or [0])), "steps": steps,
         "rough": edge * float(np.median(T)) / max(1, area), "holes": min(6, float(np.mean([parts(ink[c], True) for c in "ноаНОА" if c in ink]))),
         "joined": 6 / max(1, parts(word, False)), "mono": float(np.std(adv) < .02)}
    vec = []
    for c in LETTERS:                        # the letter itself, slightly out of focus, one x-height to 12 pixels
        w = 5 * XH; im = pic(c, w).filter(ImageFilter.GaussianBlur(XH / 14)).crop((XH, round(.6 * XH), 4 * XH, round(3.4 * XH))).resize((36, 34), Image.BOX); v = np.asarray(im, float).ravel()
        vec.append(v / max(1, np.sqrt((v ** 2).sum())))
    return slug, {k: round(v, 3) for k, v in m.items()}, np.round(np.concatenate(vec), 3)


def lists(fonts, got):
    import numpy as np
    out = {}
    for group in ("S", "R", "M", "DH"):      # whether a script counts as display or handwriting is a matter of taste: those two may meet
        fs = [f for f in fonts if f["cat"] in group and f["slug"] in got]; keys = list(WEIGHT); cat = np.array([f["cat"] for f in fs])
        M = np.array([[got[f["slug"]][0][k] for k in keys] for f in fs]); lo, hi = np.percentile(M, 2, axis=0), np.percentile(M, 98, axis=0)
        Z = np.clip(M, lo, hi); Z = (Z - Z.mean(0)) / np.maximum(Z.std(0), .02) * np.array([WEIGHT[k] for k in keys])
        V = np.stack([got[f["slug"]][1] for f in fs]) / len(LETTERS) ** .5
        shape = np.sqrt(np.maximum(0, 2 - 2 * V @ V.T)); shape = shape / np.median(shape)
        first = [f["family"].split()[0] for f in fs]
        for i, f in enumerate(fs):
            D = np.round(np.sqrt(((Z - Z[i]) ** 2).sum(1)) / 4 + SHAPE * shape[i] + OTHER * (cat != cat[i]), 4); pick, names = [], {}
            for j in sorted(range(len(fs)), key=lambda j: (D[j], fs[j]["slug"])):
                if j == i or fs[j]["lic"] == "Personal use only" or names.get(first[j], 0) == 2: continue
                names[first[j]] = names.get(first[j], 0) + 1; pick.append(fs[j]["slug"])
                if len(pick) == N: break
            out[f["slug"]] = pick
    return out


if __name__ == "__main__":
    read = lambda p: json.loads((ROOT / p).read_text(encoding="utf-8"))
    files = read("data/previews.json")["fonts"]; fonts, seen = [], set()
    for f in read("data/library.json")["fonts"]:
        if f["slug"] not in seen: seen.add(f["slug"]); fonts.append(f)
    missing = [f["slug"] for f in fonts if f["kind"] != "windows" and f["slug"] not in files]
    if missing: sys.exit(f"run tools/make_small_previews.py first, no preview for: {missing}")
    with ProcessPoolExecutor() as ex: got = {s: (m, v) for s, m, v in ex.map(draw, [(f["slug"], str(ROOT / files[f["slug"]]["file"])) for f in fonts if f["slug"] in files], chunksize=8)}
    out = lists(fonts, got)
    for w, like in LIKE.items():
        if w in seen and w not in out and like in out: out[w] = ([like] + out[like])[:N]
    (ROOT / "data/similar.json").write_text("{\n" + ",\n".join(f'"{s}": {json.dumps(out[s])}' for s in sorted(out)) + "\n}\n", encoding="utf-8", newline="\n")
    print(f"{len(got)} fonts drawn, {len(out)} lists; without one: {' '.join(sorted(seen - set(out))) or 'none'}")
    if "--measures" in sys.argv: print(json.dumps({s: m for s, (m, _) in got.items()}))
