"""Post 8 (snap-stores-leaving-2026) charts redrawn in the new site design, December 28, 2026.

Follows ~/.claude/d4tp-process/CHARTS.md, "Rebuilding an older chart". Only the look changes:
numbers come from the saved, tied-out files (reports/data/post8_beats.json,
post8_enrollment.json, post8_independents_map_points.npz). The New York City dots are read
again from data/snap.duckdb with post8_beats' own functions, and the counts must match the
saved ones or the script stops.

Each chart writes a PNG, a CSV (date, value, series) and a .meta.json to
posts/snap-stores-leaving-2026/images/v2/. The old pictures stay in images/.

    ../.venv/bin/python -m analysis.post8_v2      (from src/)
"""
import csv
import json
import os
import sys
from datetime import date
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.collections import LineCollection

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, os.path.expanduser("~/.claude/d4tp-process"))
import d4tp_chart_style as d4  # noqa: E402

from analysis import post8_beats as pb, usmap  # noqa: E402
from analysis.left_2026 import exits  # noqa: E402
from config import ROOT, connect  # noqa: E402

DATA = ROOT / "reports" / "data"
OUT = ROOT / "posts" / "snap-stores-leaving-2026" / "images" / "v2"
B = json.loads((DATA / "post8_beats.json").read_text())
E = json.loads((DATA / "post8_enrollment.json").read_text())
YEARS = [str(y) for y in range(2019, 2027)]
BLUE, GRAY = d4.ACCENT, d4.CONTEXT
USDA = "USDA, SNAP retailer historical data and live retailer list"
STILL = "#b9c0c7"      # stores still in SNAP: a light ground under the blue dots
METHOD = "https://github.com/Data4ThePeople/SNAP_Locations/blob/main/DATASETS.md"
d4.use()


def out(fig, stem, rows, *, cadence=None, through="2026-11-05", source=USDA, **meta):
    d4.save(fig, OUT / f"{stem}.png")
    plt.close(fig)
    with open(OUT / f"{stem}.csv", "w", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["date", "value", "series"])
        w.writerows(rows)
    d4.write_meta(OUT / stem, source=source, data_through=through, cadence=cadence,
                  method_link=METHOD, **meta)


def columns(stem, values, fmt, ticks, tickfmt, series, **meta):
    fig, ax = d4.figure()
    ax.bar(YEARS, values, width=0.66, color=[GRAY] * 7 + [BLUE])
    for i, v in enumerate(values):
        ax.annotate(fmt(v), (i, v), xytext=(0, 5), textcoords="offset points", ha="center", va="bottom",
                    fontsize=d4.TICK_PT, fontweight="semibold", color=BLUE if i == 7 else d4.TEXT)
    ax.set_yticks(ticks, [tickfmt(t) for t in ticks])
    ax.set_ylim(0, max(values) * 1.12)
    out(fig, stem, [(y, v, series) for y, v in zip(YEARS, values)], **meta)


def trend(stem, main, other, ticks, **meta):
    fig, ax = d4.figure()
    x = range(8)
    rows = []
    for slot, (name, key) in enumerate((main, other)):
        v = [B["rates"][key][y]["pct"] for y in YEARS]
        ax.plot(x, v, color=d4.SERIES[slot], lw=3 if slot else 3.5, zorder=3)
        ax.plot(7, v[-1], "o", color=d4.SERIES[slot], zorder=4, clip_on=False)
        ax.annotate(f"{name}\n{v[-1]}%", (7, v[-1]), xytext=(12, 0), textcoords="offset points", ha="left",
                    va="center", fontsize=d4.LABEL_PT, fontweight="semibold", color=d4.SERIES_TEXT[slot],
                    annotation_clip=False, linespacing=1.15)
        rows += [(y, a, name) for y, a in zip(YEARS, v)]
    ax.axvline(7, color=d4.TEXT_MUTED, lw=1, ls=(0, (4, 4)), zorder=1)
    ax.annotate("live list", (7, ticks[-1] * 0.03), xytext=(12, 0), textcoords="offset points",
                fontsize=d4.NOTE_PT, color=d4.TEXT_MUTED, annotation_clip=False)
    ax.set_xticks(x, YEARS)
    ax.set_xlim(-0.25, 7)
    ax.set_yticks(ticks, [f"{t}%" for t in ticks])
    ax.set_ylim(0, ticks[-1])
    out(fig, stem, rows, **meta)


def frame(w, h, xs, ys, foot):
    """A map figure `w` x `h` px, with `foot` px under the map for the legend."""
    fig = plt.figure(figsize=(w / d4.DPI, h / d4.DPI), dpi=d4.DPI)
    ax = fig.add_axes([0.02, foot / h, 0.96, 1 - (foot + 30) / h])
    ax.set_axis_off()
    ax.set_xlim(min(xs), max(xs))
    ax.set_ylim(min(ys), max(ys))
    ax.set_aspect("equal")
    return fig, ax


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    left = [B["exits"][y]["left"] for y in YEARS]
    columns("01-exits-by-year", left, lambda v: f"{v:,}", range(0, 20001, 5000), lambda t: f"{t:,}",
            "Stores that left SNAP, January 1 to November 5",
            title="SNAP stores that left by November 5, by year",
            caption="Stores that left SNAP between January 1 and November 5 of each year.",
            alt="Bar chart of the stores that left SNAP between January 1 and November 5 of each year. It was 15,224 "
                "in 2019, between 8,872 and 11,215 from 2020 to 2024, 14,493 in 2025 and 21,923 in 2026, the highest "
                "of the eight years. The 2026 bar is blue and the earlier years are gray.")

    # 02: where the rise above the 2019-2025 average came from
    wf = B["waterfall"]
    fig, ax = d4.figure()
    names = ["2019–2025\naverage", "Independent\nconvenience", "Other\nconvenience", "Grocery,\nany size",
             "All other\nstores", "2026"]
    assert [s["group"].replace(" ", "").lower() for s in wf["steps"]] == \
        [n.replace("\n", "").replace(" ", "").lower() for n in names[1:5]]
    level, rows = wf["start"], [("2019-2025 average", wf["start"], "Stores that left")]
    ax.bar(0, wf["start"], width=0.66, color=GRAY)
    tops = [wf["start"]]
    for i, s in enumerate(wf["steps"], 1):
        ax.plot([i - 1 + 0.33, i - 0.33], [level, level], color=d4.TEXT_MUTED, lw=1)
        ax.bar(i, s["change"], bottom=level, width=0.66, color=BLUE)
        level += s["change"]
        tops.append(level)
        rows.append(("2026 minus 2019-2025 average", s["change"], s["group"]))
    assert level == wf["end"]
    ax.plot([4.33, 4.67], [level, level], color=d4.TEXT_MUTED, lw=1)
    ax.bar(5, wf["end"], width=0.66, color=GRAY)
    tops.append(level)
    rows.append(("2026", wf["end"], "Stores that left"))
    words = [f"{wf['start']:,}"] + [f"+{s['change']:,}" for s in wf["steps"]] + [f"{wf['end']:,}"]
    for i, (t, w) in enumerate(zip(tops, words)):
        ax.annotate(w, (i, t), xytext=(0, 5), textcoords="offset points", ha="center", va="bottom",
                    fontsize=d4.TICK_PT, fontweight="semibold", color=BLUE if 0 < i < 5 else d4.TEXT)
    ax.set_xticks(range(6), names)
    ax.tick_params(axis="x", labelsize=d4.NOTE_PT - 0.5)
    ax.set_yticks([])      # every bar carries its number; the room goes to the names
    ax.grid(False)
    ax.set_ylim(0, level * 1.12)
    out(fig, "02-extra-exits-by-type", rows, title="Where the extra exits came from, by store type",
        caption="Each blue bar is a store type's 2026 exits minus its own 2019 to 2025 average.",
        alt="Waterfall chart from the 2019 to 2025 average of 11,682 exits to 21,923 in 2026. Blue bars show what each "
            "store type added: independent convenience stores 4,714, other convenience stores 2,827, grocery stores of "
            "any size 2,150 and all other stores 550.")

    trend("03-independents-trend", ("Independent", "independent_convenience"), ("Chain", "chain_convenience"),
          range(0, 21, 5), title="Share of convenience stores that left SNAP",
          caption="Percent of stores authorized on December 31 of the year before that left by November 5.",
          alt="Line chart of the share of convenience stores that left SNAP by November 5 of each year, 2019 to 2026. "
              "Independent stores ranged from 7.5% to 11.5% through 2025, then rose to 18.2% in 2026. Chain stores "
              "ranged from 1.0% to 3.2%, then reached 3.9% in 2026.")

    # 04: national dot map
    z = np.load(DATA / "post8_independents_map_points.npz")
    n_ind = B["rates"]["independent_convenience"]["2026"]["left"]
    assert int(z["n_left"]) == n_ind
    rings = [np.array(usmap.albers(*zip(*r))).T for r in usmap.rings()]
    allp = np.vstack(rings)
    fig, ax = frame(1800, 1290, allp[:, 0], allp[:, 1], 130)
    ax.add_collection(LineCollection(rings, colors=GRAY, linewidths=0.6, zorder=1))
    for k, c, s, a in (("still", "#a9b1b9", 0.9, 0.7), ("left", BLUE, 2.2, 0.85)):
        x, y = usmap.albers(z[k][:, 0].tolist(), z[k][:, 1].tolist())
        ax.scatter(x, y, s=s, c=c, marker=".", linewidths=0, alpha=a, zorder=2 if k == "still" else 3)
    legend(fig, 130 / 1290, [(f"{n_ind:,} independent convenience stores that left", BLUE),
                             ("All stores still in SNAP", d4.TEXT_MUTED)])
    n48 = len(z["left"])
    out(fig, "04-independents-map", [("2026", n_ind, "Independent convenience stores that left SNAP"),
                                     ("2026", n48, "of which shown on the map (lower 48 states)")],
        title="Independent convenience stores that left SNAP, 2026", width="wide",
        caption=f"January 1 to November 5, 2026. The count is national; the map shows the lower 48 states "
                f"({n48:,} of {n_ind:,}).",
        alt=f"Dot map of the lower 48 states. Blue dots mark independent convenience stores that left SNAP between January "
            f"1 and November 5, 2026, {n_ind:,} nationally. Gray dots mark stores still in SNAP. The blue dots are "
            "spread across the country and thickest in large metro areas, including New York, Houston, Los Angeles, "
            "Chicago, Detroit and South Florida.")

    # 05: places
    top = B["places"]["top"]
    names = [r["place"].replace(" County", "").replace("Miami Dade", "Miami-Dade") for r in top]
    vals = [r["left"] for r in top]
    fig, ax = d4.figure(1600, 1200)
    ax.barh(names, vals, height=0.62, color=[BLUE] + [GRAY] * 9)
    for i, v in enumerate(vals):
        ax.annotate(f"{v:,}", (v, i), xytext=(6, 0), textcoords="offset points", va="center",
                    fontsize=d4.TICK_PT, fontweight="semibold", color=d4.TEXT if i else BLUE)
    ax.invert_yaxis()
    ax.set_xlim(0, max(vals) * 1.12)
    ax.set_xticks([])
    ax.grid(False)
    ax.spines["bottom"].set_visible(False)
    ax.tick_params(axis="y", labelcolor=d4.TEXT)
    out(fig, "05-places", [("2026", v, n) for n, v in zip(names, vals)],
        title="Places with the most small stores leaving SNAP, 2026",
        caption="Convenience stores and small groceries that left between January 1 and November 5, 2026.",
        alt="Bar chart of the ten places where the most convenience stores and small groceries left SNAP in 2026. New York "
            "City, in blue, had 1,368. Harris County, Texas had 518, Los Angeles 497, Cook County, Illinois 250, "
            "Philadelphia 249, Wayne County, Michigan 177, Dallas 163, Tarrant County, Texas 126, Miami-Dade 115 and "
            "Bexar County, Texas 102.")

    trend("06-nyc-trend", ("New York City", "nyc_small"), ("Rest of the US", "us_small_outside_nyc"),
          range(0, 31, 10), title="Small stores leaving SNAP: New York City and the US",
          caption="Percent of convenience stores and small groceries authorized on December 31 of the year before "
                  "that left by November 5.",
          alt="Line chart of the share of convenience stores and small groceries that left SNAP by November 5 of each "
              "year, 2019 to 2026. New York City ranged from 11.5% to 17.3% through 2025, then rose to 29.6% in 2026. "
              "The rest of the US ranged from 5.1% to 8.4%, then rose to 12.7%.")

    # 07: New York City dot map, read again and checked against the saved counts
    con = connect(read_only=True)
    snap = con.execute("SELECT any_value(snapshot_date) FROM live_store").fetchone()[0]
    ids = {r[0] for r in con.execute(
        "SELECT record_id FROM dim_store WHERE state = 'NY' AND upper(trim(county)) IN ('"
        + "','".join(sorted(pb.NYC_COUNTIES)) + "')").fetchall()}
    gone = [(g["longitude"], g["latitude"]) for g in exits(con, date(2025, 12, 31), snap, live=True)
            if not g["replaced"] and g["record_id"] in ids and g["format"] in (pb.CONV, pb.SMALL)]
    still = [(r["lon"], r["lat"]) for r in pb.universe_live(con, snap)
             if r["state"] == "NY" and r["county"] in pb.NYC_COUNTIES]
    con.close()
    m = B["nyc_map"]
    assert (len(gone), len(still)) == (m["left_conv_small"], m["still_in_snap"]), (len(gone), len(still), m)
    boro = [r for c in pb.counties() if c[0] in pb.NYC_FIPS for r in c[3]]
    k = np.cos(np.radians(40.7))
    boro = [np.array(r) * [k, 1] for r in boro]
    allp = np.vstack(boro)
    fig, ax = frame(1600, 1690, allp[:, 0], allp[:, 1], 130)
    ax.add_collection(LineCollection(boro, colors=GRAY, linewidths=1.0, zorder=1))
    for pts, c, s, a, zo in ((still, STILL, 14, 0.8, 2), (gone, BLUE, 24, 0.9, 3)):
        p = np.array(pts, float) * [k, 1]
        ax.scatter(p[:, 0], p[:, 1], s=s, c=c, marker=".", linewidths=0, alpha=a, zorder=zo)
    legend(fig, 130 / 1690, [(f"{len(gone):,} small stores that left", BLUE),
                             (f"{len(still):,} stores still in SNAP", d4.TEXT_MUTED)])
    out(fig, "07-nyc-map", [("2026", len(gone), "Convenience stores and small groceries that left SNAP"),
                            ("2026", len(still), "All stores still in SNAP")],
        title="New York City small stores that left SNAP, 2026", width="wide",
        source=USDA + "; Census Bureau county boundaries",
        caption="Convenience stores and small groceries that left between January 1 and November 5, 2026.",
        alt=f"Dot map of New York City's five boroughs. Blue dots mark the {len(gone):,} convenience stores and small "
            f"groceries that left SNAP between January 1 and November 5, 2026. Gray dots mark the {len(still):,} stores "
            "still in SNAP. The blue dots are thickest in the Bronx, northern Manhattan and central Brooklyn.")

    columns("08-exits-per-new-store", [B["entries"][y]["ratio"] for y in YEARS], lambda v: f"{v:.2f}",
            [0, 0.5, 1, 1.5, 2, 2.5], lambda t: f"{t:.1f}", "Stores that left for every new store",
            title="SNAP stores that left for every new store, by year",
            caption="Stores that left divided by new stores, January 1 to November 5 of each year.",
            alt="Bar chart of the number of stores that left SNAP for every new store, January 1 to November 5 of each "
                "year. It was 1.25 in 2019, between 0.64 and 0.80 from 2020 to 2024, 1.42 in 2025 and 2.50 in 2026. "
                "The 2026 bar is blue and the earlier years are gray.")

    # 10: enrollment by month
    mon = [(t, v) for t, v in E["us_monthly"].items() if t >= "2020-01"]
    xs = [int(t[:4]) + (int(t[5:]) - 1) / 12 for t, _ in mon]
    ys = [v / 1e6 for _, v in mon]
    fig, ax = d4.figure()
    ax.plot(xs, ys, color=BLUE, lw=3.5)
    ax.plot(xs[-1], ys[-1], "o", color=BLUE)
    ax.annotate(f"{ys[-1]:.1f} million, July 2026", (xs[-1], ys[-1]), xytext=(4, -12), textcoords="offset points",
                ha="right", va="top", fontsize=d4.LABEL_PT, fontweight="semibold", color=BLUE)
    ax.set_xticks(range(2020, 2027), [str(y) for y in range(2020, 2027)])
    ax.set_xlim(2019.9, 2026.75)
    ax.set_yticks(range(0, 51, 10))
    ax.set_ylim(0, 50)
    peak = max(mon, key=lambda r: r[1])
    assert peak[0] == E["us_peak_2020_2026"][1]
    out(fig, "10-enrollment", [(t, v, "People on SNAP") for t, v in mon], through="2026-07", cadence="monthly",
        title="People on SNAP each month, 2020 to July 2026", caption="Millions of people, monthly.",
        source="USDA, SNAP Data Tables, data as of October 9, 2026",
        alt=f"Line chart of people on SNAP each month from January 2020 to July 2026. It rose from {ys[0]:.1f} million "
            f"to above 40 million in spring 2020, stayed between about 41 and 43 million through most of 2025, and then "
            f"fell to {ys[-1]:.1f} million in July 2026.")

    # 11: change in enrollment by party control
    T = E["trifecta_2026"]
    src = [("Republican trifecta states", T["Republican"]), ("Divided states", T["Divided"]),
           ("Democratic trifecta states*", T["Democratic"]), ("New York City", E["nyc_otda"]),
           ("United States", E["us"])]
    fig, ax = d4.figure(1600, 1200)
    rows = []
    for i, (name, r) in enumerate(src):
        ch, lost = r["jul2025"], E["chart_people_lost"][name]
        fewer = f"{lost / 1e6:.1f} million" if lost >= 1e6 else f"{round(lost, -3):,}"
        label = name.replace(" states", f" states ({len(r['states'])})") if "states" in r else name
        ax.barh(i, ch["pct"], height=0.42, color=GRAY if name == "United States" else BLUE)
        ax.annotate(label, (0, i - 0.27), xytext=(-8, 0), textcoords="offset points", ha="right", va="bottom", fontsize=d4.TICK_PT, color=d4.TEXT)
        ax.annotate(f"−{abs(ch['pct'])}%, {fewer} fewer", (ch["pct"], i), xytext=(-8, 0),
                    textcoords="offset points", ha="right", va="center", fontsize=d4.TICK_PT,
                    fontweight="semibold", color=d4.TEXT)
        rows.append(("2025-07 to 2026-07", ch["pct"], label))
    ax.axvline(0, color=d4.TEXT_MUTED, lw=1)
    ax.set_ylim(4.45, -0.75)
    ax.set_xlim(-28, 0.15)
    ax.set_xticks([])
    ax.set_yticks([])
    ax.grid(False)
    ax.spines["bottom"].set_visible(False)
    out(fig, "11-enrollment-change", rows, through="2026-07",
        title="Change in people on SNAP, July 2025 to July 2026",
        caption="By party control of state government in 2026, with the number of states in parentheses. "
                "*Not counting New York City.",
        source="USDA, SNAP Data Tables, data as of October 9, 2026; New York State Office of Temporary and Disability "
               "Assistance for New York City; Ballotpedia for party control",
        alt="Bar chart of the change in people on SNAP from July 2025 to July 2026. States where Republicans control the "
            "governor's office and legislature fell 16.1%, or 2.5 million people. Divided states fell 14.9%, or 1.2 "
            "million. States where Democrats control all three fell 10.1%, or 1.6 million, not counting New York City, "
            "which fell 8.7%, or 155,000. The United States fell 13.2%, or 5.5 million.")


def cover():
    """The cover in the new look: words on the left, the national map on the right. 1680x1080."""
    from PIL import Image, ImageChops, ImageDraw, ImageFont
    fonts = Path.home() / ".claude/d4tp-process/fonts"
    m = Image.open(OUT / "04-independents-map.png").convert("RGB")
    m = m.crop((0, 0, m.width, m.height - 130))                                  # without the legend
    m = m.crop(ImageChops.difference(m, Image.new("RGB", m.size, "white")).getbbox())
    m = m.resize((860, round(m.height * 860 / m.width)), Image.LANCZOS)
    img = Image.new("RGB", (1680, 1080), "white")
    img.paste(m, (1680 - 860 - 130, (1080 - m.height) // 2))
    d = ImageDraw.Draw(img)
    f = lambda name, size: ImageFont.truetype(str(fonts / name), size)  # noqa: E731
    x, y = 140, 330
    d.rectangle([x, y, x + 64, y + 8], fill=BLUE)
    y += 40
    d.text((x, y), "DATA STORY", font=f("Inter-SemiBold.ttf", 30), fill=BLUE)
    y += 62
    for line in ("Small stores", "are leaving", "SNAP"):
        d.text((x, y), line, font=f("SchibstedGrotesk-Bold.ttf", 64), fill=d4.TEXT)
        y += 76
    y += 26
    for line in ("Where independent", "convenience stores left"):
        d.text((x, y), line, font=f("Inter-Regular.ttf", 36), fill=d4.TEXT_MUTED)
        y += 48
    d.text((x, 970), "Data 4 The People", font=f("Inter-SemiBold.ttf", 28), fill=d4.TEXT)
    img.save(OUT / "snap-stores-leaving-2026-hero-1680x1080.png")


def legend(fig, y, items):
    """Colored words, centered under a map."""
    r = fig.canvas.get_renderer()
    ts = [fig.text(0, y * 0.5, s, fontsize=d4.NOTE_PT, fontweight="semibold", color=c, va="center") for s, c in items]
    ws = [t.get_window_extent(r).width / fig.bbox.width for t in ts]
    x = (1 - sum(ws) - 0.03 * (len(ws) - 1)) / 2
    for t, w in zip(ts, ws):
        t.set_x(x)
        x += w + 0.03


if __name__ == "__main__":
    main()
    cover()
