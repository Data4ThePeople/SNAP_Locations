"""Tie out the map in dist/snap-map-v2.html against USDA's raw files.

Reads the numbers back out of the published file itself (the dots, not only the
labels) and recomputes them in pandas from data/raw/hist.csv and the live list
the map says it uses. `mappable` and the historical `format` come from
data/snap-map.duckdb, as in tieout_live.py. Writes TIEOUT_MAP.md and exits
non-zero on any mismatch.

    SNAP_DB=snap-map.duckdb python src/tieout_map.py
"""
import base64
import gzip
import json
import re
import sys

import numpy as np
import pandas as pd

from config import CSV_PATH, ROOT, connect
from fetch_live import LIVE_DIR

html = (ROOT / "dist" / "snap-map-v2.html").read_text(encoding="utf-8")
at = html.index("window.__SNAP__ = {meta: ") + len("window.__SNAP__ = {meta: ")
meta, end = json.JSONDecoder().raw_decode(html, at)
buf = gzip.decompress(base64.b64decode(re.compile(r'points: ?"([^"]+)"').search(html, end).group(1)))
n = meta["count"]
fmt = np.frombuffer(buf, np.uint8, n, n * 8)
mask = np.frombuffer(buf, np.uint32, n, n * 12)
snap, last = meta["live"]["date"], len(meta["years"]) - 1

h = pd.read_csv(CSV_PATH, dtype=str, encoding="utf-8-sig")
h["rid"] = h["Record ID"].astype("int64")
h["auth"] = pd.to_datetime(h["Authorization Date"].str.strip(), format="%m/%d/%Y", errors="coerce")
h["end"] = pd.to_datetime(h["End Date"].str.strip().replace("", None), format="%m/%d/%Y", errors="coerce")
with gzip.open(LIVE_DIR / f"snap-live-{snap}.csv.gz", "rt", encoding="utf-8") as fh:
    lv = pd.read_csv(fh, dtype=str)
lv["rid"] = lv["Record_ID"].astype("int64")
con = connect(read_only=True)
ds = con.execute("SELECT record_id rid, mappable, format FROM dim_store").df().set_index("rid")
con.close()
ok_map, hist = set(ds.index[ds["mappable"]]), set(h["rid"])

rows = []
def tie(item, built, raw):  # noqa: E302
    rows.append((item, built, raw, "match" if built == raw else "MISMATCH"))

shown = set()  # noqa: E305
for i, y in enumerate(meta["years"][:-1]):
    d = pd.Timestamp(f"{y}-12-31")
    ids = set(h.loc[(h["auth"] <= d) & (h["end"].isna() | (h["end"] >= d)), "rid"]) & ok_map
    shown |= ids
    tie(f"Stores, December 31, {y}", int(((mask >> i) & 1).sum()), len(ids))
rmp = lv["Store_Type"].eq("Restaurant Meals Program")
mkt = lv["Store_Type"].eq("Farmers and Markets") & ~lv["rid"].isin(hist)
kept = lv[~rmp & ~mkt]
kept = kept[~kept["rid"].isin(hist) | kept["rid"].isin(ok_map)]
only = kept[~kept["rid"].isin(hist)]
live = ((mask >> last) & 1) == 1
tie(f"Stores, {meta['live']['label']}", int(live.sum()), len(kept))
tie("Stores only on the live list", meta["live"]["only_in_live"], len(only))
tie("Stores with a dot on at least one date", n, len(shown | set(kept["rid"])))
never = ok_map - shown - set(kept["rid"])
ends = h.groupby("rid")["end"].max()
before = sum(1 for r in never if pd.notna(ends.get(r)) and ends[r] < pd.Timestamp("2006-12-31"))
tie("Opened and closed between two December 31sts", meta["excluded_shortlived_count"], len(never) - before)
tie("Percent of mappable stores", meta["excluded_shortlived_pct"], round(100 * (len(never) - before) / len(ok_map), 1))
tie("Left SNAP before December 31, 2006", meta["excluded_before_first"], before)
for f, t in (("Super Store", "Super Store"), ("Supermarket", "Supermarket"), ("Grocery (size not given)", "Grocery Store")):
    tie(f"{f}, {meta['live']['label']}", int((live & (fmt == meta["formats"].index(f))).sum()),
        int(kept["rid"].map(ds["format"]).eq(f).sum()) + int(only["Store_Type"].eq(t).sum()))

out = ["# Tie-out of the map (dist/snap-map-v2.html)", "",
       f"Built by `src/tieout_map.py`. Counts are read back from the published file and recomputed from "
       f"`data/raw/hist.csv` and `data/raw/live/snap-live-{snap}.csv.gz`.", "",
       "| Item | On the map | Recomputed | Result |", "|---|---:|---:|---|"]
out += [f"| {a} | {b:,} | {c:,} | {r} |" for a, b, c, r in rows]
(ROOT / "TIEOUT_MAP.md").write_text("\n".join(out) + "\n")
bad = [r for r in rows if r[3] != "match"]
print("\n".join(map(str, rows[-12:])), f"\n{len(rows) - len(bad)} of {len(rows)} match")
sys.exit(bool(bad))
