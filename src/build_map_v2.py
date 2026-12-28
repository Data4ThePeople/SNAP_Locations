"""Bundle the map in the December 2026 site design into dist/snap-map-v2.html.

Same engine and bundle format as build_standalone.py. The page is web/v2, the
data is web/v2/data. Run it through src/update_map.py, or alone after a change
to the page.

    python src/build_map_v2.py
"""
import base64
import gzip
import json

from build_standalone import DIST, WEB, deck_source, guard
from config import env

V2 = WEB / "v2"


def build():
    points = (V2 / "data" / "points.bin").read_bytes()
    meta = json.loads((V2 / "data" / "meta.json").read_text())
    packed = base64.b64encode(gzip.compress(points, 9, mtime=0)).decode("ascii")
    carto = env("CARTO_KEY")
    if not carto:
        raise SystemExit("ABORT: no CARTO_KEY in .env, so the base map would be watermarked")
    scripts = [deck_source(),
               f"window.CARTO_KEY = {json.dumps(carto)};window.__SNAP__ = "
               f'{{meta: {json.dumps(meta, separators=(",", ":"))},points: "{packed}"}};',
               (V2 / "app.js").read_text()]
    html = (V2 / "index.html").read_text()
    for mark, text in (("/*__D4CSS__*/", (V2 / "d4tp_chart.css").read_text()),
                       ("/*__CSS__*/", (V2 / "style.css").read_text()),
                       ("<!--__SCRIPTS__-->", "\n".join(f"<script>\n{guard(s)}\n</script>" for s in scripts))):
        if html.count(mark) != 1:
            raise SystemExit(f"ABORT: {mark} should appear once in web/v2/index.html")
        html = html.replace(mark, text)
    if html.count("</script>") != 3:
        raise SystemExit("ABORT: expected 3 script blocks")
    out = DIST / "snap-map-v2.html"
    out.write_text(html, encoding="utf-8")
    print(f"wrote {out} ({out.stat().st_size / 1e6:.2f} MB), last step {meta['live']['label']}")


if __name__ == "__main__":
    build()
