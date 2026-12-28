"""Push posts/snap-retailer-map/POST.md to Prismic as a draft.

The importer keeps a page's hidden search data word for word. This page's data
describes the dataset, so it changes with the map. This runs the normal importer
and swaps in the block from reports/visualization-page-meta.md, section 7.

    ~/.claude/tools/prismic/.venv/bin/python src/analysis/map_page_push.py [-n]
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path.home() / ".claude" / "tools" / "prismic"))
import to_prismic as tp  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
POST = ROOT / "posts" / "snap-retailer-map" / "POST.md"
PAGE = "https://www.data4thepeople.com/p/snap-retailer-map"


def schema(_live, cover):
    md = (ROOT / "reports" / "visualization-page-meta.md").read_text()
    s = re.search(r"```json\n(.*?)\n```", md.split("## 7. Schema", 1)[1], re.S).group(1)
    day = re.search(r"(?m)^updated: (\S+)", POST.read_text()).group(1)
    s = (s.replace("[[PRISMIC HERO URL]]?auto=format,compress", cover)
         .replace('"datePublished": "[[YYYY-MM-DDTHH:MM:SS-04:00]]"', '"datePublished": "2026-08-17T20:00:00-04:00"')
         .replace('"dateModified": "[[YYYY-MM-DDTHH:MM:SS-04:00]]"', f'"dateModified": "{day}T09:00:00-05:00"')
         .replace("https://www.data4thepeople.com/p/[[slug]]/", PAGE))
    assert "[[" not in s, "a placeholder is left in the schema"
    json.loads(s)
    print("    schema: replaced from reports/visualization-page-meta.md")
    return s


tp.new_schema_cover = schema
sys.argv = ["prismic", str(POST), "--publish", *sys.argv[1:]]
tp.main()
