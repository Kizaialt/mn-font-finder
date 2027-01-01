# MonFont · Монгол фонт

**https://monfont.space/**

Компьютер дээрээ суусан фонтуудаас **Ө ө Ү ү** үсгийг бүрэн агуулсныг нь олж, сурталчилгаанд хууль ёсоор ашиглаж болох эсэхийг харуулдаг үнэгүй хэрэгсэл. Фонт бүрийн үсгийн хүснэгтийг (cmap) болон файлд бичигдсэн лицензийн мэдээллийг шууд уншдаг.

A free tool that finds which fonts on your computer really contain the Mongolian Cyrillic letters **Ө ө Ү ү**, and whether they can legally be used in ads. It reads each font file's character map and embedded license information directly.

- **My fonts:** scans installed fonts (Chrome / Edge on a computer, via the Local Font Access API). Sorts them by Mongolian support (ready / partial / no Cyrillic), checks every style (so a family that breaks only in, say, Narrow is flagged), and labels each font's license from what the file says: open license, comes with Windows, license required, personal/demo, or unknown.
- **Check font files:** drop `.ttf`, `.otf` or `.ttc` files to check them before installing. Works in any modern browser.
- **Font library:** fonts verified to contain every Mongolian letter:
  - **Free:** open-license fonts from Google Fonts, GitHub, Font Library and their makers' own sites, each with its license, source and download. The one font that is free for personal use only is marked as such.
  - **MN editions:** open-license fonts that lacked Ө ө Ү ү ₮, with those letters added by MonFont ([mn-font-editions](https://github.com/Kizaialt/mn-font-editions)).
  - **Comes with Windows:** Windows fonts that pass the check, usable in ads, logos and print under Microsoft's font terms.
  - **Paid:** places to buy fonts with Mongolian support, plus a way for designers to suggest their fonts.
  - Click any library font for the same detail view as installed fonts: every style, variable-axis sliders, the Mongolian alphabet and its license (designer, license text link, source).
- **License guide:** what you can and can't do with each kind of font, in Mongolian and English.
- **Shortlist:** star fonts for a project and share the list as a link.

Everything runs in the browser. No fonts or font lists are uploaded anywhere. Free-font previews load from Google Fonts and jsDelivr. License information is general guidance, not legal advice.

## Updating the Google Fonts list

```bash
pip install fonttools brotli
python tools/update_gallery.py
```

The script checks every Google Font with an extended-Cyrillic subset against the full Mongolian alphabet, looks up each family's license in the google/fonts repository, and rewrites the list in `index.html`. The non-Google free fonts, the Windows list and the paid sources are maintained by hand in `index.html` (`EXTRA_FREE`, `WINDOWS_LIB`, `PAID_LIB`). Card previews for `EXTRA_FREE` come from `previews/`; rebuild them with `python tools/make_extra_previews.py` after adding a font there.

Cards never wait for a font file of their own. `tools/make_small_previews.py` cuts every font down to the letters of the default sentence and packs ~50 fonts into one file (`previews/p/<hash>.bin`, 22 files, 2.2 MB for the whole library). The first 16 cards' fonts are written into `index.html` itself; the packs follow in the background right after the first paint. For a visitor's own text and the details view there is one ~12 KB file per font with the whole Mongolian alphabet, Latin, digits and everyday signs (`previews/m/<slug>.woff2`, or the full preview when it is hardly bigger), fetched ahead for the cards on screen. Rare letters and other weights come from the full preview or Google Fonts. With data saver on, or on a 2G line, nothing is fetched ahead.

After any change to the font lists, `previews/`, the default sentence or a collection's sample text, run

```bash
python -X utf8 tools/make_small_previews.py   # pip install fonttools brotli uharfbuzz opentype-sanitizer
node tools/build_pages.mjs
```

The first one also refreshes `data/library.json`, rebuilds only what changed, writes the list of packs into `index.html` (between the `previews` marks, never edit it by hand) and stops with an error if a font lacks a file or Ө ө Ү ү. Its output has no dates in it, so a second run changes nothing.

`sw.js` keeps the site on the visitor's device: the app opens from there at once, also without a connection, while the worker asks the server for a newer version. A page nobody has touched yet then shows the new version by itself; otherwise it comes with the next visit. So after a push you may see the old page for about a second.

## Static pages, guides and the starter pack

Besides the app, the site has plain HTML pages so search engines can find each font: `font/<slug>/` (every free, MN and Windows font), `mogul/<slug>/` (traced Mogul fonts, information only, no downloads), `collection/<slug>/` (fonts grouped by job, from `data/collections.json`), `guide/<slug>/` (app guides, from `content/guides/*.json`), the English versions of all but the Mogul pages under `en/`, plus `sitemap.xml`, `robots.txt` and `404.html`. They are generated files: after changing the font lists in `index.html`, `mogul.json`, the collections or a guide, rebuild them all:

```bash
node tools/export_lib.mjs    # font lists in index.html -> data/library.json
python -X utf8 tools/make_small_previews.py   # previews of new or changed fonts, and their list in index.html
python tools/make_downloads.py [slug ...]   # new fonts -> data/get/<slug>.json, what the download button gets
python -X utf8 tools/make_similar.py   # new or changed fonts -> data/similar.json, «Төстэй фонтууд» on the font pages (about a minute; pip install fonttools brotli numpy pillow)
python -X utf8 tools/make_styles.py <folder>  # new or changed fonts, all styles -> "m" in data/get/<slug>.json: «Bold хувилбарт Ө ө Ү ү үсэг алга» (opens only what is new, see tools/styles.json; pip install fonttools)
python -X utf8 tools/make_langs.py <folder>  # new or changed font files -> data/langs.json, which fonts also have every letter of Kazakh, Buryat, Tuvan, Kalmyk, Kyrgyz and Tatar (seconds, once the files are in <folder>/cache; pip install fonttools)
node tools/build_pages.mjs   # -> font/ mogul/ collection/ guide/ en/ sitemap.xml
node tools/check_links.mjs   # every internal link and sitemap URL must resolve
```

A page keeps its date in `sitemap.xml` until its content changes: the build compares each new page with the one from the last build (not counting `?v=` versions and the tab icon), so build on top of the committed pages and commit both together.

The pages' own words are in `tools/page_text.mjs`, Mongolian and English side by side; licence sentences and categories come from the app. A guide or collection gets an English page once every text in its file has `"en"` (sample texts stay Mongolian).

Slugs are the name in lower case with every run of other characters turned into `-` (Unbounded MN → `unbounded-mn`; Mogul pages drop the "Mogul " prefix). The app uses the same rule for its links: `?font=<slug>` opens a font, `?c=<slug>` opens a collection, `?t=<text>` sets the sample text, `?lang=en` (or `mn`) opens the app in that language without changing the visitor's own choice.

The «Багцаар татах» dialog reads `data/bundles.json`, and below the ZIPs it lists the free fonts that are in none of them, as links to their sources. That list needs no file of its own: it is every free and MN font without an entry in `data/sizes.json`. Both files come from `tools/make_bundles.mjs`; after adding fonts run its `sizes`, `zips` and `upload` steps (described at the top of the script).

The app no longer links to the starter pack: an open collection has its own download link, which puts Regular and Bold of its fonts in one ZIP (`MonGet.many` in `assets/get.js`). The pack itself is still there for old links. It (`downloads/monfont-starter-pack.zip`, open-licence fonts with every Mongolian letter and their licence files) is rebuilt with `python -I -X utf8 tools/build_starter_pack.py <cache folder>`; fonts already in the cache are reused, so the zip stays byte-identical. To test locally, run `node tools/serve.mjs 8770` and open http://127.0.0.1:8770/.

Analytics are off. To switch on privacy-friendly counting (no cookies), set `ANALYTICS.goatcounter` in `index.html` to the GoatCounter site code.

## Suggesting a font

Made a font with full Mongolian Cyrillic support? [Open an issue](https://github.com/Kizaialt/mn-font-finder/issues/new?title=Font%20suggestion%3A%20) with the font name, where to get it and its license.
