# MonFont · Монгол фонт

**https://monfont.space/**

Компьютер дээрээ суусан фонтуудаас **Ө ө Ү ү** үсгийг бүрэн агуулсныг нь олж, сурталчилгаанд хууль ёсоор ашиглаж болох эсэхийг харуулдаг үнэгүй хэрэгсэл. Фонт бүрийн үсгийн хүснэгтийг (cmap) болон файлд бичигдсэн лицензийн мэдээллийг шууд уншдаг.

A free tool that finds which fonts on your computer really contain the Mongolian Cyrillic letters **Ө ө Ү ү**, and whether they can legally be used in ads. It reads each font file's character map and embedded license information directly.

- **My fonts:** scans installed fonts (Chrome / Edge on a computer, via the Local Font Access API). Sorts them by Mongolian support (ready / partial / no Cyrillic), checks every style (so a family that breaks only in, say, Narrow is flagged), and labels each font's license from what the file says: open license, comes with Windows, license required, personal/demo, or unknown.
- **Check font files:** drop `.ttf`, `.otf` or `.ttc` files to check them before installing. Works in any modern browser.
- **Font library:** fonts verified to contain every Mongolian letter:
  - **Free:** open-license fonts from Google Fonts plus DejaVu and Liberation, each with its license and official download link.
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

The cards first load a tiny file per font (`previews/s/`, about 2 KB, only the letters of the default sentence), and only when a card comes near the screen; the full preview follows when a visitor types other letters. After changing previews, the default sentence, `GALLERY_DATA` or a collection's sample text, run `python -X utf8 tools/make_small_previews.py` (it rebuilds what is missing or outdated, and fails if a font lacks Ө ө Ү ү), then `node tools/build_pages.mjs`. `sw.js` keeps previews on the visitor's device between visits.

## Static pages, guides and the starter pack

Besides the app, the site has plain HTML pages so search engines can find each font: `font/<slug>/` (every free, MN and Windows font), `mogul/<slug>/` (traced Mogul fonts, information only, no downloads), `collection/<slug>/` (fonts grouped by job, from `data/collections.json`), `guide/<slug>/` (app guides, from `content/guides/*.json`), plus `sitemap.xml`, `robots.txt` and `404.html`. They are generated files: after changing the font lists in `index.html`, `mogul.json`, the collections or a guide, rebuild them all:

```bash
node tools/export_lib.mjs    # font lists in index.html -> data/library.json
python tools/make_downloads.py [slug ...]   # new fonts -> data/get/<slug>.json, what the download button gets
node tools/build_pages.mjs   # -> font/ mogul/ collection/ guide/ sitemap.xml
node tools/check_links.mjs   # every internal link and sitemap URL must resolve
```

Slugs are the name in lower case with every run of other characters turned into `-` (Unbounded MN → `unbounded-mn`; Mogul pages drop the "Mogul " prefix). The app uses the same rule for its links: `?font=<slug>` opens a font, `?c=<slug>` opens a collection, `?t=<text>` sets the sample text.

The free starter pack (`downloads/monfont-starter-pack.zip`, open-licence fonts with every Mongolian letter and their licence files) is rebuilt with `python -I -X utf8 tools/build_starter_pack.py <cache folder>`; fonts already in the cache are reused, so the zip stays byte-identical. To test locally, run `node tools/serve.mjs 8770` and open http://127.0.0.1:8770/.

Analytics are off. To switch on privacy-friendly counting (no cookies), set `ANALYTICS.goatcounter` in `index.html` to the GoatCounter site code.

## Suggesting a font

Made a font with full Mongolian Cyrillic support? [Open an issue](https://github.com/Kizaialt/mn-font-finder/issues/new?title=Font%20suggestion%3A%20) with the font name, where to get it and its license.
