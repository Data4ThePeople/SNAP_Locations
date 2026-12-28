"""Rebuild the map in the new design (dist/snap-map-v2.html) on USDA's newest live list.

Post 8 reports the November 5, 2026 list from data/snap.duckdb, so this never
writes there. It works on a copy (data/snap-map.duckdb) and web/v2/data.

    python src/update_map.py
"""
import os
import shutil
import subprocess
import sys

from config import DATA, ROOT
from fetch_live import LIVE_DIR, fetch

fetch()
newest = sorted(LIVE_DIR.glob("snap-live-*.csv.gz"))[-1].name[len("snap-live-"):-len(".csv.gz")]
shutil.copy(DATA / "snap.duckdb", DATA / "snap-map.duckdb")
env = {**os.environ, "SNAP_DB": "snap-map.duckdb", "SNAP_LIVE": newest, "SNAP_MAP_DATA": "web/v2/data"}
for step in ("load_live.py", "export_map.py", "verify_map.py", "build_map_v2.py"):
    if (ROOT / "src" / step).exists():
        print(f"\n=== {step} ({newest})", flush=True)
        subprocess.run([sys.executable, str(ROOT / "src" / step)], env=env, check=True)
