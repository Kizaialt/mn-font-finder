// Local static server for testing MonFont pages: node tools/serve.mjs [port] [root]
// Serves the repo root by default. Like GitHub Pages, "/dir" redirects to "/dir/" and "/dir/" serves dir/index.html.
// Binds 127.0.0.1 only. The site's http->https redirect skips localhost and 127.x, so pages work here.
import http from "node:http";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const port = +(process.argv[2] || 8770);
const ROOT = path.resolve(process.argv[3] || path.join(here, ".."));
const TYPES = {
  ".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".mjs": "text/javascript; charset=utf-8",
  ".css": "text/css; charset=utf-8", ".json": "application/json; charset=utf-8", ".xml": "application/xml; charset=utf-8",
  ".txt": "text/plain; charset=utf-8", ".svg": "image/svg+xml", ".png": "image/png", ".jpg": "image/jpeg", ".webp": "image/webp",
  ".woff2": "font/woff2", ".woff": "font/woff", ".ttf": "font/ttf", ".otf": "font/otf", ".zip": "application/zip",
  ".mp4": "video/mp4", ".pdf": "application/pdf",
};

http.createServer((req, res) => {
  let rel;
  try { rel = decodeURIComponent(new URL(req.url, "http://x").pathname); } catch { res.writeHead(400); return res.end(); }
  let p = path.join(ROOT, rel);
  if (p !== ROOT && !p.startsWith(ROOT + path.sep)) { res.writeHead(403); return res.end(); }
  fs.stat(p, (err, st) => {
    if (!err && st.isDirectory()) {
      if (!rel.endsWith("/")) { res.writeHead(301, { Location: rel + "/" }); return res.end(); }
      p = path.join(p, "index.html");
    }
    fs.readFile(p, (err2, buf) => {
      if (err2) { res.writeHead(404, { "Content-Type": "text/plain; charset=utf-8" }); return res.end("404"); }
      res.writeHead(200, { "Content-Type": TYPES[path.extname(p).toLowerCase()] || "application/octet-stream", "Cache-Control": "no-store" });
      res.end(buf);
    });
  });
}).listen(port, "127.0.0.1", () => console.log("serving", ROOT, "on http://127.0.0.1:" + port));
