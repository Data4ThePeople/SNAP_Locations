"""Charts and covers for the August 2026 series, redrawn in the new site design.

stocking-rule, dollar-store-domination, chain-pharmacies, diverging-two-americas,
super-stores, convenience-stores and the snap-retailer-map page (December 28, 2026). Follows ~/.claude/d4tp-process/CHARTS.md, "Rebuilding an older chart":
only the look changes. Numbers come from the saved, tied-out files
reports/data/post1.json, post3.json, post4.json, post5.json, post6.json and post7.json. Map dots are read again from data/snap.duckdb with the
same queries the old covers used, and the counts must match the published ones.

Each chart writes a PNG, a CSV (date, value, series) and a .meta.json to
posts/<slug>/images/v2/.

    ../.venv/bin/python -m analysis.series_v2 [slug ...]      (from src/)
"""
import csv
import json
import os
import sys
import textwrap
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.collections import LineCollection

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, os.path.expanduser("~/.claude/d4tp-process"))
import d4tp_chart_style as d4  # noqa: E402

from analysis import panel, usmap  # noqa: E402
from analysis.hero import ACTIVE, points, split  # noqa: E402
from config import ROOT  # noqa: E402

DATA = ROOT / "reports" / "data"
BLUE, GRAY = d4.ACCENT, d4.CONTEXT
DOTS = "#a9b1b9"          # context dots on a map: a light ground under the blue ones
USDA = "USDA, SNAP retailer historical data"
METHOD = "https://github.com/Data4ThePeople/SNAP_Locations/blob/main/DATASETS.md"
BOLD = {"fontweight": "semibold"}
d4.use()


def load(n):
    return json.loads((DATA / f"post{n}.json").read_text())


class Post:
    def __init__(self, slug):
        self.slug = slug
        self.dir = ROOT / "posts" / slug / "images" / "v2"
        self.dir.mkdir(parents=True, exist_ok=True)

    def out(self, fig, stem, rows, *, source=USDA, through="2025-12-31", **meta):
        d4.save(fig, self.dir / f"{stem}.png")
        plt.close(fig)
        with open(self.dir / f"{stem}.csv", "w", newline="") as fh:
            w = csv.writer(fh, lineterminator="\n")
            w.writerow(["date", "value", "series"])
            w.writerows(rows)
        d4.write_meta(self.dir / stem, source=source, data_through=through, method_link=METHOD, **meta)

    def key_figures(self, items, alt):
        """Three numbers in a row, each with its words under it."""
        fig = plt.figure(figsize=(8, 3), dpi=d4.DPI)
        for i, (value, words) in enumerate(items):
            x = 0.025 + i * 0.33
            fig.text(x, 0.80, value, fontsize=27, color=BLUE, fontweight="bold", va="center")
            fig.text(x, 0.65, textwrap.fill(words, 20), fontsize=d4.NOTE_PT, color=d4.TEXT, va="top",
                     linespacing=1.25)
            if i:
                fig.add_artist(plt.Line2D([x - 0.02] * 2, [0.06, 0.92], color=d4.GRID, lw=1))
        self.out(fig, "00-key-figures", [("", v, w) for v, w in items], title="Key figures", caption="", alt=alt)

    def bars(self, stem, rows, *, fmt, color, left=False, room=1.2, height=1000, date="", **meta):
        """Horizontal bars. rows = [(label, value, words after the number)]."""
        fig, ax = d4.figure(1600, height)
        names, vals = [r[0] for r in rows], [r[1] for r in rows]
        ax.barh(names, vals, height=0.62, color=[color(n) for n in names])
        for i, (_, v, more) in enumerate(rows):
            s = -1 if left else 1
            ax.annotate(fmt(v) + more, (v, i), xytext=(6 * s, 0), textcoords="offset points",
                        va="center", ha="right" if left else "left", fontsize=d4.TICK_PT, **BOLD)
        ax.invert_yaxis()
        ax.set_xlim(*((min(vals) * room, 0) if left else (0, max(vals) * room)))
        ax.set_xticks([])
        ax.grid(False)
        ax.spines["bottom"].set_visible(False)
        ax.tick_params(axis="y", labelcolor=d4.TEXT)
        if left:
            ax.yaxis.tick_right()
        self.out(fig, stem, [(date, v, n.replace("\n", " ")) for n, v in zip(names, vals)], **meta)

    def lines(self, stem, years, series, *, top, step, xticks, nudge=None, bottom=0, first_tick=0, names_only=False,
              **meta):
        """series = [(name, values)] in slot order, labeled at the line ends."""
        fig, ax = d4.figure()
        for slot, (name, v) in enumerate(series):
            ax.plot(years, v, color=d4.SERIES[slot], lw=3.2, zorder=4 if slot == 0 else 3)
            ax.plot(years[-1], v[-1], "o", color=d4.SERIES[slot], zorder=5, clip_on=False)
            label = name if names_only else (
                f"{name}\n{v[-1]:,}" if len(series) <= 4 and v[-1] else f"{name}, {v[-1]:,}")
            ax.annotate(label,
                        (years[-1], v[-1]), xytext=(12, (nudge or {}).get(name, 0)),
                        textcoords="offset points", ha="left", va="center", linespacing=1.15,
                        fontsize=d4.TICK_PT, color=d4.SERIES_TEXT[slot], annotation_clip=False, **BOLD)
        ax.set_xticks(xticks)
        ax.set_xlim(years[0] - 0.3, years[-1])
        ax.set_yticks(range(first_tick, top + 1, step), [f"{t:,}" for t in range(first_tick, top + 1, step)])
        ax.set_ylim(bottom, max(top, max(max(v) for _, v in series) * 1.02))
        self.out(fig, stem, [(y, a, n.replace("\n", " ")) for n, v in series for y, a in zip(years, v)], cadence="yearly", **meta)

    def table(self, stem, head, rows, xs, *, height, csv_rows, bold=None, **meta):
        """A table as a picture. xs = right edge of each column (the first is a left edge)."""
        fig = plt.figure(figsize=(8, height / d4.DPI), dpi=d4.DPI)
        lines = max(h.count("\n") for h in head) + 1
        px = lambda y: 1 - y / height  # noqa: E731
        y0 = 40 + 46 * lines
        step = (height - y0 - 40) / len(rows)
        for i, h in enumerate(head):
            fig.text(xs[i], px(y0 - 14), h, fontsize=d4.NOTE_PT, color=d4.TEXT_MUTED, va="bottom",
                     ha="right" if i else "left", linespacing=1.15)
        fig.add_artist(plt.Line2D([xs[0], xs[-1]], [px(y0)] * 2, color=d4.TEXT, lw=1.2))
        for j, r in enumerate(rows):
            yc = y0 + step * (j + 0.5)
            for i, cell in enumerate(r):
                strong = i in (0, len(r) - 1) or j == bold
                fig.text(xs[i], px(yc), cell, fontsize=d4.TICK_PT, va="center", ha="right" if i else "left",
                         color=BLUE if j == bold else d4.TEXT, fontweight="semibold" if strong else "normal")
            fig.add_artist(plt.Line2D([xs[0], xs[-1]], [px(y0 + step * (j + 1))] * 2, color=d4.GRID, lw=0.8))
        self.out(fig, stem, csv_rows, **meta)

    def cover(self, headline, sub, layers):
        """1680x1080: words on the left, the map on the right."""
        fig = plt.figure(figsize=(1680 / 200, 1080 / 200), dpi=200)
        ax = fig.add_axes([690 / 1680, 0.1, 860 / 1680, 0.8])
        us_map(ax, layers)
        t = lambda y, s, size, font, c, w: fig.text(140 / 1680, 1 - y / 1080, s, fontsize=size * 0.36,  # noqa: E731
                                                   family=font, color=c, fontweight=w, va="top")
        y = 330
        fig.add_artist(plt.Rectangle((140 / 1680, 1 - (y + 8) / 1080), 64 / 1680, 8 / 1080, color=BLUE,
                                     transform=fig.transFigure))
        t(y + 40, "DATA STORY", 30, "Inter", BLUE, "semibold")
        y += 102
        for s in headline:
            t(y, s, 64, "Schibsted Grotesk", d4.TEXT, "bold")
            y += 76
        y += 26
        for s in sub:
            t(y, s, 36, "Inter", d4.TEXT_MUTED, "normal")
            y += 48
        t(970, "Data 4 The People", 28, "Inter", d4.TEXT, "semibold")
        d4.save(fig, self.dir / f"{self.slug}-hero-1680x1080.png")
        plt.close(fig)


RINGS = None


def us_map(ax, layers):
    """Lower 48 outlines with dot layers, back to front: [(xy, color, size, alpha)]."""
    global RINGS
    if RINGS is None:
        RINGS = [np.array(usmap.albers(*zip(*r))).T for r in usmap.rings()]
    ax.set_axis_off()
    ax.add_collection(LineCollection(RINGS, colors=GRAY, linewidths=0.6, zorder=1))
    for i, ((x, y), c, s, a) in enumerate(layers):
        ax.scatter(x, y, s=s, c=c, marker=".", linewidths=0, alpha=a, zorder=2 + i)
    p = np.vstack(RINGS)
    ax.set_xlim(p[:, 0].min(), p[:, 0].max())
    ax.set_ylim(p[:, 1].min(), p[:, 1].max())
    ax.set_aspect("equal")


def legend(fig, names, y, size=d4.TICK_PT, gap=0.04):
    """Series names in their own colors, centered on one line."""
    rend = fig.canvas.get_renderer()
    ts = [fig.text(0, y, n, fontsize=size, color=d4.SERIES_TEXT[i], va="center", **BOLD) for i, n in enumerate(names)]
    ws = [t.get_window_extent(rend).width / fig.bbox.width for t in ts]
    x = (1 - sum(ws) - gap * (len(ts) - 1)) / 2
    for t, w in zip(ts, ws):
        t.set_x(x)
        x += w + gap


def must(name, got, want):
    if got != want:
        raise SystemExit(f"{name}: read {got:,}, published {want:,}")


def stocking_rule(con):
    p, d = Post("stocking-rule"), load(7)
    w = d["worst_case"]
    must("cost", d["policy"]["impact"]["cost_year_one_small"], 407)
    p.key_figures([(f"{w['stages']['conv']['population'] / 1e6:.1f} million",
                    "people whose ZIP code would have no SNAP retailer if convenience stores drop out"),
                   ("$407", "USDA’s estimate of a small store’s cost to comply in the first year"),
                   ("Nov. 4, 2026", "the date by which every SNAP retailer has to meet the standard")],
                  "Three key figures: 6.1 million people live in a ZIP code that would have no SNAP retailer at all if "
                  "convenience stores drop out. $407 is what USDA estimates it costs a small store to comply in the "
                  "first year. November 4, 2026 is the date by which every SNAP retailer has to meet the new standard.")
    con.execute(f"""CREATE OR REPLACE TEMP TABLE _z AS
        SELECT DISTINCT p.record_id, lpad(trim(p.zip_code), 5, '0') AS zip, p.format,
               p.longitude AS lon, p.latitude AS lat
        FROM panel p JOIN fact_spell s USING(record_id)
        WHERE NOT s.date_anomaly AND {ACTIVE.format(y=2025)}
          AND p.zip_code IS NOT NULL AND length(trim(p.zip_code)) BETWEEN 3 AND 5""")
    keep = "zip IN (SELECT zip FROM _z WHERE format <> 'Convenience Store')"

    def dots(where):
        r = con.execute(f"""SELECT avg(lon), avg(lat) FROM _z WHERE {where}
            AND lon BETWEEN {usmap.LO48[0]} AND {usmap.LO48[2]}
            AND lat BETWEEN {usmap.LO48[1]} AND {usmap.LO48[3]} GROUP BY zip""").fetchall()
        return usmap.albers([a for a, _ in r], [b for _, b in r]), len(r)
    (kept, n_kept), (none, n_none) = dots(keep), dots(f"NOT ({keep})")
    national = con.execute(f"SELECT count(DISTINCT zip) FROM _z WHERE NOT ({keep})").fetchone()[0]
    must("ZIP codes that keep a store", n_kept, 20571)
    must("ZIP codes with none", n_none, 3077)
    must("ZIP codes with none, national", national, w["stages"]["conv"]["zips_to_zero"])
    fig = plt.figure(figsize=(9, 6.9), dpi=d4.DPI)
    ax = fig.add_axes([0.02, 0.15, 0.96, 0.83])
    us_map(ax, [(kept, DOTS, 5, 0.75), (none, BLUE, 11, 0.95)])
    fig.text(0.5, 0.105, f"{n_none:,} ZIP codes would have no SNAP retailer", ha="center", va="center",
             fontsize=18, color=BLUE, **BOLD)
    fig.text(0.5, 0.045, f"{n_kept:,} would keep at least one", ha="center", va="center", fontsize=18,
             color=d4.TEXT_MUTED, **BOLD)
    p.out(fig, "01-worst-case-map", [("2025-12-31", n_none, "ZIP codes with no SNAP retailer, lower 48"),
                                     ("2025-12-31", n_kept, "ZIP codes that keep at least one, lower 48"),
                                     ("2025-12-31", national, "ZIP codes with no SNAP retailer, national")],
          title="The places that would be left with no SNAP retailer", width="wide",
          caption="One dot per ZIP code, lower 48 states. Not a forecast: this is the most that could be lost, if "
                  "every convenience store gave up its SNAP authorization. Nationally, it is 3,169 ZIP codes.",
          alt="Dot map of the lower 48 states, one dot per ZIP code. Gray dots mark the 20,571 ZIP codes that would "
              "still have a SNAP retailer if every convenience store gave up its authorization. Blue dots mark the "
              "3,077 that would have none. They are spread across the interior, the Plains, the rural East and New "
              "England, while large cities stay gray.")
    b = w["bands"]
    p.bars("02-worst-case-bands", [(r["band"].capitalize(), r["pct"], f"  ({r['zeroed']:,} of {r['zips']:,})") for r in b],
           fmt=lambda v: f"{v}%", color=lambda n: BLUE, room=1.55,
           title="It lands almost entirely on the smallest places", date="2025-12-31",
           source=USDA + "; 2020 Decennial Census",
           caption="Percent of ZIP codes left with no SNAP retailer if convenience stores leave SNAP, by 2020 Census population.",
           alt="Bar chart of the share of ZIP codes left with no SNAP retailer if every convenience store gave up its "
               "authorization, by population. " + " ".join(
                   f"{r['band'].capitalize()}: {r['pct']}%, {r['zeroed']:,} of {r['zips']:,}." for r in b))
    p.cover(["The stocking", "rule’s risk", "to SNAP"], ["ZIP codes that could lose", "every SNAP store"],
            [(kept, DOTS, 1.6, 0.6), (none, BLUE, 5, 0.95)])


def dollar_store_domination(con):
    p, d = Post("dollar-store-domination"), load(1)
    ctx, z, sp = d["context"], d["dollar_only_zip"], d["dollar_only_split"]
    yrs, stock = ctx["Dollar Store"]["years"], ctx["Dollar Store"]["stock"]
    surv = sorted(d["survival"], key=lambda r: -r["rate"])
    share = [round(100 * r["dollar_only"] / r["with_dollar"]) for r in (z[0], z[-1])]
    p.key_figures([(f"+{100 * (stock[-1] / stock[0] - 1):.0f}%", "change in SNAP-authorized dollar stores since 2006"),
                   (f"{100 * surv[0]['rate']:.0f}%",
                    "of dollar stores authorized in 2008–2012 are still authorized"),
                   (f"{share[1]}%", f"of ZIP codes with a dollar store have no grocery store, up from {share[0]}% in 2008")],
                  "Three key figures: SNAP-authorized dollar stores are up 307% since 2006. 78% of dollar stores "
                  "authorized in 2008 to 2012 are still authorized today. 26% of ZIP codes with a dollar store have no "
                  "grocery store at all, up from 8% in 2008.")
    names = [("Dollar stores", "Dollar Store"), ("Super stores", "Super Store"), ("Supermarkets", "Supermarket"),
             ("Medium grocery", "Grocery (Medium)"), ("Small grocery", "Grocery (Small)")]
    p.lines("01-growth", yrs, [(n, ctx[k]["stock"]) for n, k in names], top=40000, step=10000,
            xticks=[2006, 2010, 2015, 2020, 2025], nudge={"Super stores": 7, "Supermarkets": -8},
            title="Dollar stores passed every grocery format",
            caption="SNAP-authorized stores on December 31 of each year.",
            alt="Line chart of SNAP-authorized stores on December 31 of each year, 2006 to 2025. Dollar stores climb from "
                "9,181 to 37,361 and pass every other line. Super stores and supermarkets stay near 20,000. Medium "
                "grocery stays near 11,000, and small grocery falls from about 14,000 to 8,000.")
    label = {"Dollar Store": "Dollar stores", "Super Store": "Super stores", "Supermarket": "Supermarkets",
             "Combination Grocery/Other": "Combination\ngrocery/other", "Grocery (Large)": "Large grocery",
             "Convenience Store": "Convenience stores", "Grocery (Medium)": "Medium grocery",
             "Grocery (Small)": "Small grocery"}
    p.bars("02-retention", [(label[r["format"]], round(100 * r["rate"], 1), "") for r in surv],
           fmt=lambda v: f"{v:g}%", height=1150, date="2025-12-31",
           color=lambda n: BLUE if n == "Dollar stores" else d4.SERIES[1] if n == "Small grocery" else GRAY,
           title="Dollar stores stayed. Small grocers did not.",
           caption="Percent of stores that joined SNAP in 2008 to 2012 that were still authorized in 2025.",
           alt="Bar chart of the share of stores that joined SNAP in 2008 to 2012 and were still authorized in 2025. "
               + " ".join(f"{label[r['format']]}: {100 * r['rate']:g}%.".replace("\n", " ") for r in surv))
    p.lines("03-dollar-only-zips", [r["yr"] for r in z], [("ZIP codes", [r["dollar_only"] for r in z])],
            top=5000, step=1000, xticks=[2008, 2012, 2016, 2020, 2024], through="2024-12-31",
            title="More places now have a dollar store and no grocery store",
            caption="ZIP codes with a SNAP-authorized dollar store and no authorized grocery store of any size.",
            alt="Line chart of ZIP codes that have a SNAP-authorized dollar store and no grocery store, meaning no "
                "supermarket, super store, or large, medium or small grocery store. The line rises steadily from 682 ZIP "
                "codes in 2008 to 4,141 in 2024.")
    must("joined", sp["new_never"] + sp["new_lost"], 3664)
    p.bars("04-dollar-only-split", [("Never had an\nauthorized grocery", sp["new_never"], ""),
                                    ("Had one, and it\nleft SNAP by 2024", sp["new_lost"], "")],
           fmt=lambda v: f"{v:,}", height=700, color=lambda n: BLUE if n.startswith("Never") else d4.SERIES[1],
           date="2008 to 2024", through="2024-12-31",
           title="Most of these places never had an authorized grocery",
           caption="The 3,664 ZIP codes that joined the list from 2008 to 2024.",
           alt="Bar chart of the 3,664 ZIP codes that came to have a dollar store and no grocery store between 2008 and "
               "2024. 2,181 never had an authorized grocery. 1,483 had one that left SNAP by 2024.")
    st = d["dollar_only_states"]
    for r in st:
        must(r["state"], r["y2008"] - r["exited"] + r["new_never"] + r["new_lost"], r["y2024"])
    cols = [("y2008", "2008"), ("exited", "Left the list"), ("new_never", "New dollar store, never a grocery"),
            ("new_lost", "Grocery left SNAP"), ("y2024", "2024")]
    p.table("05-dollar-only-states", ["State", "2008", "Left\nthe list", "New dollar\nstore, never\na grocery",
                                      "Grocery\nleft SNAP", "2024"],
            [[r["state"], str(r["y2008"]), f"−{r['exited']}", f"+{r['new_never']}", f"+{r['new_lost']}", str(r["y2024"])]
             for r in st], [0.02, 0.24, 0.42, 0.64, 0.83, 0.98], height=1500,
            csv_rows=[("2008 to 2024", r[k], f"{r['state']}: {n}") for r in st for k, n in cols], through="2024-12-31",
            title="How each state got from 2008 to 2024",
            caption="ZIP codes with a dollar store and no grocery store. Left the list: nearly always because a grocery "
                    "store became authorized there. Grocery left SNAP: some of these ZIP codes had a dollar store all "
                    "along, and most gained one too.",
            alt="Table of the ten states that added the most ZIP codes with a dollar store and no grocery store, 2008 to "
                "2024. Pennsylvania leads, 25 to 250. Illinois goes from 18 to 229 and is the only state where groceries "
                "leaving SNAP outnumber new dollar stores in places that never had a grocery. Texas goes from 90 to 297, "
                "mostly new dollar stores.")
    cen = d["chain_census"]
    p.table("06-chain-census", ["Chain", "SNAP-\nauthorized", "Reported\nstores", "Ratio"],
            [[c["brand"], f"{c['authorized']:,}", f"{c['reported']:,}", f"{c['ratio']:.2f}"] for c in cen],
            [0.02, 0.56, 0.80, 0.98], height=620,
            csv_rows=[(t, c[k], f"{c['brand']}: {k}") for c in cen
                      for k, t in (("authorized", "2025-12-31"), ("reported", "early 2025 to February 2026"))],
            title="The SNAP counts match the companies’ own, almost exactly",
            source=USDA + "; Dollar General and Dollar Tree investor releases; trade press for Family Dollar",
            caption="SNAP authorizations on December 31, 2025, and company store counts from early 2025 to February 2026.",
            alt="Table comparing SNAP authorizations at the end of 2025 with each company's reported store count. Dollar "
                "General: 20,997 authorized and 20,942 reported, a ratio of 1.00. Dollar Tree: 9,005 and 9,000, a ratio "
                "of 1.00. Family Dollar: 7,346 and 7,600, a ratio of 0.97.")
    _, n06 = points(con, "p.format = 'Dollar Store'", 2006)
    new, n25 = points(con, "p.format = 'Dollar Store'", 2025)
    must("dollar stores 2006", n06, stock[0])
    must("dollar stores 2025", n25, stock[-1])
    p.cover(["Dollar stores", "across", "America"], ["Where they take SNAP"],
            [(new, BLUE, 1.6, 0.8)])


def chain_pharmacies(con):
    p, d = Post("chain-pharmacies"), load(4)
    ch, br, st = d["chain"], d["brands"], d["states"][:8]
    ended = sum(sum(d["endings"][str(y)].values()) for y in range(2022, 2026))
    must("authorizations ended", ended, 5054)
    p.key_figures([(f"−{abs(ch['2021_to_latest_pct'])}%", "change in authorized drug chain stores, 2021 to 2025"),
                   (f"{ended:,}", "drug chain authorizations ended, 2022 to 2025"),
                   (f"{d['zips']['lost']:,}", "ZIP codes lost their last SNAP-authorized chain pharmacy since 2021")],
                  "Three key figures: authorized drug chain stores fell 24.3% between 2021 and 2025. 5,054 drug chain "
                  "authorizations ended from 2022 to 2025. 1,068 ZIP codes lost their last SNAP-authorized chain "
                  "pharmacy since 2021.")
    yrs, v = ch["years"], ch["stock"]
    fig, ax = d4.figure()
    ax.plot(yrs, v, color=BLUE, lw=3.5, zorder=3)
    ax.plot(yrs[-1], v[-1], "o", color=BLUE, zorder=4, clip_on=False)
    ax.annotate(f"{v[-1]:,}", (yrs[-1], v[-1]), xytext=(0, -14), textcoords="offset points", ha="right", va="top",
                fontsize=d4.LABEL_PT, color=BLUE, **BOLD)
    ax.axvline(2021, color=d4.TEXT_MUTED, lw=1, ls=(0, (4, 4)), zorder=1)
    ax.annotate("collapse begins", (2021, 22700), xytext=(-8, 0), textcoords="offset points", ha="right", va="center",
                fontsize=d4.NOTE_PT, color=d4.TEXT_MUTED)
    ax.set_xticks([2006, 2011, 2016, 2021, 2025])
    ax.set_xlim(2005.7, 2025.3)
    ax.set_yticks(range(0, 25001, 5000), [f"{t:,}" for t in range(0, 25001, 5000)])
    ax.set_ylim(0, 25000)
    p.out(fig, "01-drug-chain-arc", [(y, a, "Chain pharmacies") for y, a in zip(yrs, v)], cadence="yearly",
          title="Chain pharmacies held flat, then fell off a cliff",
          caption="SNAP-authorized chain pharmacies on December 31 of each year.",
          alt="Line chart of SNAP-authorized chain pharmacies on December 31 of each year, 2006 to 2025. The line climbs "
              "from 11,878 to about 20,000 by 2013, stays level through 2021, then falls to 14,828 in 2025. A dashed "
              "line at 2021 is labeled collapse begins.")
    big = [(b, x) for b, x in sorted(br.items(), key=lambda kv: -kv[1]["peak"]) if x["peak"] >= 200]
    p.table("02-chain-table", ["Chain", "Peak", "Year", "2025", "Change"],
            [[b, f"{x['peak']:,}", str(x["peak_year"]), f"{x['latest']:,}", f"−{abs(x['pct']):.1f}%"] for b, x in big],
            [0.02, 0.42, 0.58, 0.76, 0.98], height=580, bold=2,
            csv_rows=[r for b, x in big for r in ((x["peak_year"], x["peak"], f"{b}: peak"), (2025, x["latest"], b))],
            title="Peak and current count, chain by chain",
            caption="SNAP-authorized stores. Duane Reade is counted with Walgreens, and Longs Drugs with CVS.",
            alt="Table of peak and current SNAP authorizations for three pharmacy chains. Walgreens peaked at 9,388 in "
                "2013 and has 7,453, down 20.6%. CVS peaked at 8,173 in 2020 and has 7,201, down 11.9%. Rite Aid peaked "
                "at 3,184 in 2010 and has 2, down 99.9%. Duane Reade is counted with Walgreens and Longs Drugs with CVS.")
    full = {"PA": "Pennsylvania", "MI": "Michigan", "OR": "Oregon", "CA": "California", "NY": "New York",
            "WA": "Washington", "OH": "Ohio", "WV": "West Virginia"}
    p.bars("03-states", [(full[r["state"]], r["pct"], f"  ({r['then']:,} to {r['now']:,})") for r in st],
           fmt=lambda v: f"−{abs(v)}%", left=True, room=1.75, height=1150, date="2021 to 2025",
           color=lambda n: BLUE if n == "Pennsylvania" else GRAY,
           title="Where the pharmacies were",
           caption="Largest percent drops in authorized chain pharmacies, 2021 to 2025, with the number of stores in "
                   "parentheses. States with at least 150 in 2021.",
           alt="Bar chart of the largest state drops in SNAP-authorized chain pharmacies, 2021 to 2025, among states with at "
               "least 150 in 2021. Pennsylvania fell the most, 54.9%, from 1,041 stores to 470. Michigan fell 47.1%, "
               "Oregon 41.3%, California 37.2%, New York 36.9%, Washington 34.3%, Ohio 32.9% and West Virginia 32.5%.")
    from analysis.post4_pharmacy import DRUG_BRANDS
    drug = "p.brand IN (%s)" % ",".join(f"'{b}'" for b in DRUG_BRANDS)
    now, n = points(con, drug, 2025)
    s = split(con, drug, 2016, 2025)
    must("chain pharmacies 2025", n, v[-1])
    must("left since 2016", s["lost"][1], 6181)
    p.cover(["Chain", "pharmacies", "leaving SNAP"], ["Where they left,", "and where they stayed"],
            [(now, DOTS, 2.6, 0.9), (s["lost"][0], BLUE, 3.2, 0.9)])


def diverging_two_americas(con):
    p, d = Post("diverging-two-americas"), load(5)
    arc, mix, sp = d["arc"], d["mix"], d["spread"]
    lost = d["grocer_test"]["lost_last_grocery"]["total"]
    p.key_figures([(f"{mix['2006']['groc_drug_pct']:.0f}% to {mix['2025']['groc_drug_pct']:.0f}%",
                    "grocery and chain pharmacy share of food stores in these ZIP codes, 2006 to 2025"),
                   (f"{lost:,}", "ZIP codes had a grocery store in 2006 and have none today"),
                   (f"{sp['lost_grocer']['median']:,}", "median population where the last grocery store left, against "
                                                       f"{sp['kept_grocer']['median']:,} where it stayed")],
                  "Three key figures: grocery and chain pharmacy fell from 51% to 30% of the food stores in these ZIP "
                  "codes between 2006 and 2025. 2,387 ZIP codes had a grocery store of any size in 2006 and have none "
                  "today. The median population where the last grocery store left is 1,984, against 15,612 where it stayed.")
    order = [("Convenience", "conv", "convenience"), ("Grocery", "groc", "grocery"), ("Dollar", "dollar", "dollar"),
             ("Chain pharmacy", "drug", "pharmacy")]
    p.lines("01-twenty-year-arc", arc["years"], [(n, arc[k]) for n, k, _ in order], top=10000, step=2000,
            xticks=[2006, 2011, 2016, 2021, 2025], nudge={"Chain pharmacy": 13, "Dollar": 6},
            title="Dollar and convenience grew. Grocery and pharmacy did not.",
            caption="SNAP-authorized stores in the 1,068 ZIP codes that lost their last chain pharmacy from 2021 to 2025.",
            alt="Line chart of SNAP-authorized stores by type in the 1,068 ZIP codes that lost their last chain pharmacy, "
                "2006 to 2025. Convenience stores rise from 5,707 to 8,768. Grocery stores of every size fall from 5,567 "
                "to 4,662. Dollar stores climb from 497 to 2,138. Chain pharmacies peak at 1,291 in 2016 and fall to zero.")
    fig, axes = plt.subplots(1, 2, figsize=(8, 4.9), dpi=d4.DPI)
    fig.subplots_adjust(0.05, 0.15, 0.95, 0.98, wspace=0.12)
    rows = []
    for ax, y in zip(axes, ("2006", "2025")):
        m = [(n, mix[y][k], mix[y]["pct"][k], i) for i, (n, _, k) in enumerate(order) if mix[y][k]]
        wedges, _ = ax.pie([x[1] for x in m], colors=[d4.SERIES[x[3]] for x in m], startangle=90, counterclock=False,
                           radius=1, wedgeprops={"width": 0.40, "edgecolor": "white", "linewidth": 2})
        for wd, (n, c, pct, i) in zip(wedges, m):
            a = np.radians((wd.theta1 + wd.theta2) / 2)
            ax.text(1.29 * np.cos(a), 1.18 * np.sin(a), f"{pct:.0f}%", ha="center", va="center",
                    fontsize=d4.LABEL_PT, color=d4.SERIES_TEXT[i], **BOLD)
            rows.append((y, pct, n))
        ax.text(0, 0.17, y, ha="center", va="center", fontsize=20, fontweight="bold")
        ax.text(0, -0.17, f"{mix[y]['total']:,}\nstores", ha="center", va="center", fontsize=12, color=d4.TEXT_MUTED)
        ax.set_xlim(-1.5, 1.5)
        ax.set_ylim(-1.25, 1.3)
    legend(fig, [n for n, _, _ in order], 0.07)
    p.out(fig, "02-mix-2006-2025", rows, title="Grocery and pharmacy fell from half to under a third",
          caption="Percent of SNAP-authorized stores in the 1,068 ZIP codes that lost their last chain pharmacy.",
          alt="Two donut charts of SNAP-authorized stores by type in the same ZIP codes. In 2006, of 12,707 stores: "
              "convenience 45%, grocery 44%, chain pharmacy 7% and dollar 4%. In 2025, of 15,568 stores: convenience 56%, "
              "grocery 30%, dollar 14% and no chain pharmacies.")

    def boxes(stem, keys, ticks, **meta):
        fig, ax = d4.figure(1600, 900)
        rows = []
        for i, (key, name, c) in enumerate(keys):
            s = sp[key]
            ax.plot([s["p10"], s["p90"]], [i, i], color=c, lw=2, zorder=2)
            for e in ("p10", "p90"):
                ax.plot([s[e]] * 2, [i - 0.12, i + 0.12], color=c, lw=2, zorder=2)
            ax.barh(i, s["p75"] - s["p25"], left=s["p25"], height=0.46, color=c, zorder=3)
            ax.plot([s["median"]] * 2, [i - 0.23, i + 0.23], color="white", lw=3, zorder=4)
            ax.annotate(f"median {s['median']:,}", (s["median"], i - 0.23), xytext=(0, 6), textcoords="offset points",
                        ha="left" if s["median"] < 5000 else "center", va="bottom", fontsize=d4.TICK_PT, color=d4.TEXT,
                        bbox={"facecolor": "white", "edgecolor": "none", "pad": 1}, **BOLD)
            rows += [("2020", s[k], f"{name}: {k}") for k in ("p10", "p25", "median", "p75", "p90")]
        ax.set_yticks([0, 1], [f"{n}\n{sp[k]['n']:,} ZIP codes" for k, n, _ in keys])
        ax.tick_params(axis="y", labelcolor=d4.TEXT)
        ax.set_ylim(1.5, -0.62)
        ax.set_xlim(0, sp[keys[1][0]]["p90"] * 1.06)
        ax.set_xticks(ticks, [f"{t:,}" for t in ticks])
        ax.grid(False, axis="y")
        ax.grid(True, axis="x")
        p.out(fig, stem, rows, source=USDA + "; 2020 Decennial Census", **meta)

    note = "ZIP code population (2020 Census), by whether the ZIP code still had one in 2025. Box: the middle half. White line: the median. Thin lines: 10th to 90th percentile."
    boxes("03-pharmacy-size", [("lost_pharmacy", "Lost pharmacy", BLUE), ("kept_pharmacy", "Kept pharmacy", GRAY)],
          range(0, 60001, 20000), title="Smaller places lost their chain pharmacy", caption=note,
          alt="Box plot of population for the 876 ZIP codes that had a chain pharmacy in 2006 and have none today, and the "
              "5,834 that still have one. Where it was lost, the median is 15,391 and the middle half runs 8,142 to "
              "26,214. Where it was kept, the median is 28,057 and the middle half runs 17,863 to 40,352.")
    boxes("04-grocery-size", [("lost_grocer", "Lost grocery", BLUE), ("kept_grocer", "Kept grocery", GRAY)],
          range(0, 40001, 10000), title="And far smaller places lost their grocery store", caption=note,
          alt="Box plot of population for the 2,340 ZIP codes that had a grocery store in 2006 and have none today, and the "
              "14,357 that still have one. Where it was lost, the median is 1,984 and the middle half runs 972 to 3,883. "
              "Where it was kept, the median is 15,612 and the middle half runs 5,796 to 29,858.")
    from analysis.post5_synthesis import GROC
    con.execute(f"""CREATE OR REPLACE TEMP TABLE _g AS
        SELECT y.yr, p.zip_code AS zip, count(DISTINCT p.record_id) AS n
        FROM (VALUES (2006), (2025)) AS y(yr)
        JOIN fact_spell f ON NOT f.date_anomaly AND f.auth_date <= make_date(y.yr,12,31)
                         AND (f.end_date IS NULL OR f.end_date >= make_date(y.yr,12,31))
        JOIN panel p ON p.record_id = f.record_id
        WHERE p.format IN {GROC} AND p.zip_code IS NOT NULL AND length(p.zip_code) = 5 GROUP BY 1, 2""")
    con.execute("""CREATE OR REPLACE TEMP TABLE _l AS SELECT zip FROM _g WHERE yr = 2006
        AND zip NOT IN (SELECT zip FROM _g WHERE yr = 2025)""")
    must("ZIP codes that lost their last grocery", con.execute("SELECT count(*) FROM _l").fetchone()[0], lost)
    now, n = points(con, f"p.format IN {GROC}", 2025)
    gone, g = points(con, f"p.format IN {GROC} AND p.zip_code IN (SELECT zip FROM _l)", 2006)
    must("grocery stores 2025", n, 63497)
    must("last grocery stores", g, 2680)
    p.cover(["Two Americas,", "further apart"], ["ZIP codes that lost", "their last grocery store"],
            [(now, DOTS, 1.0, 0.5), (gone, BLUE, 5, 0.95)])


def super_stores(con):
    p, ru = Post("super-stores"), load(3)["rucc"]
    f = ru["formats"]
    yrs = list(range(2006, 2026))
    seg = lambda k, a: [f[k][a][str(y)] for y in yrs]  # noqa: E731
    idx = lambda v: [round(100 * x / v[0], 1) for x in v]  # noqa: E731
    chg = lambda k, a: 100 * (seg(k, a)[-1] / seg(k, a)[0] - 1)  # noqa: E731
    p.key_figures([(f"+{chg('Super Store', 'metro'):.0f}%",
                    f"change in metro super stores since 2006; nonmetro ones fell {-chg('Super Store', 'nonmetro'):.0f}%"),
                   (f"{ru['pop_nonmetro'] / 1e6:.1f} million", "Americans live in nonmetro counties"),
                   (f"+{chg('Dollar Store', 'nonmetro'):.0f}%", "change in nonmetro dollar stores since 2006")],
                  "Three key figures: metro super stores are up 33% since 2006, while nonmetro ones fell 5%. 46.3 million "
                  "Americans live in nonmetro counties. Nonmetro dollar stores are up 286% since 2006.")
    p.lines("01-metro-vs-nonmetro", yrs,
            [("Super stores,\nmetro", idx(seg("Super Store", "metro"))),
             ("Supermarkets,\nmetro", idx(seg("Supermarket", "metro"))),
             ("Super stores,\nnonmetro", idx(seg("Super Store", "nonmetro"))),
             ("Supermarkets,\nnonmetro", idx(seg("Supermarket", "nonmetro")))],
            top=130, step=10, bottom=87, first_tick=90, names_only=True, xticks=[2006, 2010, 2015, 2020, 2025],
            nudge={"Super stores,\nnonmetro": 24, "Supermarkets,\nnonmetro": -14},
            source=USDA + "; USDA ERS Rural-Urban Continuum Codes",
            title="Metro America gained big stores. Nonmetro America lost them.",
            caption="SNAP-authorized stores on December 31 of each year, with 2006 set to 100. The scale does not start "
                    "at zero.",
            alt="Line chart of SNAP-authorized super stores and supermarkets, 2006 to 2025, with 2006 set to 100. In metro "
                "counties, super stores climb to 133 and supermarkets to 112. In nonmetro counties, super stores end near "
                "95 and supermarkets near 93. Nonmetro super stores drop sharply in 2020, when Kmart closed stores.")

    def share(k):
        c = f[k]["by_code"]
        d = {a: v["2025"] - v["2006"] for a, v in c.items()}
        return round(100 * d["1"] / sum(d.values()))
    p.bars("02-metro-1m-share", [("Super stores", share("Super Store"), ""), ("Supermarkets", share("Supermarket"), "")],
           fmt=lambda v: f"{v}%", height=700, date="2006 to 2025",
           color=lambda n: BLUE if n == "Super stores" else d4.SERIES[1],
           source=USDA + "; USDA ERS Rural-Urban Continuum Codes",
           title="The million-person metros took almost all of the growth",
           caption="Percent of each format’s net growth in SNAP-authorized stores, 2006 to 2025, that was in metro areas "
                   "of a million people or more.",
           alt="Bar chart of the share of net growth in SNAP-authorized stores, 2006 to 2025, that was in metro areas of a "
               "million people or more. Super stores: 74%. Supermarkets: 95%.")
    rungs = ["1  metro of 1M+", "2  metro 250k–1M", "3  metro under 250k", "4  town of 20k+, near metro",
             "5  town of 20k+, remote", "6  town of 5–20k, near metro", "7  town of 5–20k, remote", "8  rural, near metro",
             "9  rural, remote"]
    kinds = [("Super stores", "Super Store"), ("Supermarkets", "Supermarket"), ("Dollar", "Dollar Store"),
             ("Convenience", "Convenience Store"), ("Small grocery", "Grocery (Small)")]
    val = [[100 * (f[k]["by_code"][str(c)]["2025"] / f[k]["by_code"][str(c)]["2006"] - 1) for _, k in kinds]
           for c in range(1, 10)]
    fig = plt.figure(figsize=(8, 7), dpi=d4.DPI)
    ax = fig.add_axes([0.385, 0.07, 0.585, 0.85])
    for row, vs in enumerate(val):
        ax.axhline(row, color=d4.GRID, lw=0.8, zorder=1)
        groups = []                                    # dots too close to tell apart are stacked, as in the old chart
        for v, i in sorted((v, i) for i, v in enumerate(vs)):
            if groups and v - groups[-1][-1][0] < 11:
                groups[-1].append((v, i))
            else:
                groups.append([(v, i)])
        for g in groups:
            for n, (v, i) in enumerate(g):
                ax.plot(v, row + (n - (len(g) - 1) / 2) * 0.27, "o", ms=9, color=d4.SERIES[i], mec="white", mew=1,
                        zorder=3)
    ax.axvline(0, color=d4.TEXT_MUTED, lw=1.2, zorder=2)
    ax.axhline(2.5, color=d4.TEXT_MUTED, lw=1, ls=(0, (4, 4)), zorder=2)
    ax.set_yticks(range(9), rungs)
    ax.tick_params(axis="y", labelcolor=d4.TEXT, labelsize=d4.NOTE_PT)
    ax.set_ylim(8.6, -0.6)
    ax.set_xlim(-80, 370)
    ax.set_xticks([0, 100, 200, 300], ["0%", "+100%", "+200%", "+300%"])
    ax.grid(False, axis="y")
    ax.grid(True, axis="x")
    legend(fig, [n for n, _ in kinds], 0.965, size=d4.NOTE_PT, gap=0.022)
    p.out(fig, "03-rucc-gradient", [("2006 to 2025", round(v, 1), f"{rungs[c]}: {kinds[i][1]}")
                                    for c, vs in enumerate(val) for i, v in enumerate(vs)],
          source=USDA + "; USDA ERS Rural-Urban Continuum Codes",
          title="Dollar stores grow everywhere. Others grow where people are.",
          caption="Percent change in SNAP-authorized stores, 2006 to 2025, by Rural-Urban Continuum Code. The dashed line "
                  "separates metro counties, above, from nonmetro ones. Near metro means next to a metro area.",
          alt="Dot chart of the percent change in SNAP-authorized stores, 2006 to 2025, for nine kinds of county, from metros "
              "of a million or more down to remote rural counties. Dollar stores grow 270% to 348% on every row. "
              "Convenience stores fade from 105% to 20%. Super stores and supermarkets grow in metro counties and mostly "
              "shrink in nonmetro ones. Small grocery shrinks on eight of nine rows.")
    from analysis import rucc
    lookup, _ = rucc.load()
    xy, n = {True: [], False: []}, {True: 0, False: 0}
    for lon, lat, st, cty, c in con.execute(f"""
            SELECT p.longitude, p.latitude, p.state, p.county, count(DISTINCT s.record_id)
            FROM panel p JOIN fact_spell s USING(record_id)
            WHERE p.format IN ('Dollar Store', 'Convenience Store') AND NOT s.date_anomaly
              AND {ACTIVE.format(y=2025)} GROUP BY 1, 2, 3, 4""").fetchall():
        k = lookup(st, cty)
        if k is None:
            continue
        n[k <= 3] += c
        if usmap.LO48[0] <= lon <= usmap.LO48[2] and usmap.LO48[1] <= lat <= usmap.LO48[3]:
            xy[k <= 3].append((lon, lat))
    must("nonmetro dollar and convenience stores", n[False], 33521)
    metro, rest = (usmap.albers(*zip(*xy[a])) for a in (True, False))
    p.cover(["Super stores", "for some"], ["Dollar and convenience", "stores outside the metros"],
            [(metro, DOTS, 0.9, 0.45), (rest, BLUE, 2.2, 0.85)])


def convenience_stores(con):
    p, d = Post("convenience-stores"), load(6)
    st, surv = d["stock"], {r["segment"]: r["rate"] for r in d["survival"]}
    mu, cy = (d["fuel_margin"]["companies"][k] for k in ("Murphy USA", "Casey's General Stores"))
    fuel = st["series"]["chains that sell fuel"]
    p.key_figures([(f"+{100 * (fuel[-1] / fuel[0] - 1):.0f}%", "change in chains that sell fuel since 2006"),
                   (f"{surv['chains that sell fuel']}%",
                    f"of their 2008–2012 stores are still authorized, against {surv['single-owner stores']}% for single-owner "
                    "stores"),
                   (f"+{mu['pct']:.0f}%", "change in Murphy USA’s fuel margin per gallon after 2020")],
                  "Three key figures: chains that sell fuel are up 258% since 2006. 78.7% of their stores from 2008 to 2012 "
                  "are still authorized, against 14.2% for single-owner stores. Murphy USA's fuel margin per gallon grew "
                  "103% after 2020.")
    order = [("Chains that\nsell fuel", "chains that sell fuel"), ("Single-owner\nstores", "single-owner stores"),
             ("Dollar stores", "dollar stores"), ("Other chains", "other chains")]
    p.lines("01-growth-by-owner", st["years"],
            [(n, [round(100 * v / st["series"][k][0], 1) for v in st["series"][k]]) for n, k in order],
            top=400, step=100, names_only=True, xticks=[2006, 2010, 2015, 2020, 2025],
            nudge={"Dollar stores": 7, "Chains that\nsell fuel": -3},
            title="Only the fuel chains kept pace with the dollar store",
            caption="SNAP-authorized stores on December 31 of each year, with 2006 set to 100.",
            alt="Line chart of SNAP-authorized stores on December 31 of each year, 2006 to 2025, with 2006 set to 100. Dollar "
                "stores, the benchmark, reach 407. Chains that sell fuel track them closely and reach 358. Other chains "
                "reach 263. Single-owner stores level off after 2013 and end at 160.")
    yrs = list(range(2016, 2026))
    p.lines("02-fuel-margin", yrs, [("Casey’s", [cy["series"][str(y)] for y in yrs]),
                                    ("Murphy USA", [mu["series"][str(y)] for y in yrs])],
            top=40, step=10, names_only=True, xticks=[2016, 2019, 2022, 2025],
            source="Murphy USA and Casey's annual reports (Form 10-K)",
            title="Fuel profit doubled after 2020 and stayed there",
            caption="Cents earned per gallon of fuel sold. Casey’s fiscal year ends in April.",
            alt="Line chart of retail fuel margin in cents per gallon, 2016 to 2025, from company 10-K filings. Casey's climbs "
                "from about 19 cents before 2020 to about 39. Murphy USA climbs from about 13 cents to about 28. Both "
                "roughly double after 2020 and neither returns to its old range.")
    p.bars("03-survival-by-owner", [(n, surv[k], "") for n, k in (("Chains that\nsell fuel", "chains that sell fuel"),
                                    ("Dollar stores", "dollar stores"), ("Other chains", "other chains"),
                                    ("Single-owner\nstores", "single-owner stores"))],
           fmt=lambda v: f"{v}%", height=900, date="2025-12-31",
           color=lambda n: BLUE if n.startswith("Chains") else d4.SERIES[1] if n.startswith("Single") else GRAY,
           title="A chain store stays. A single-owner store usually does not.",
           caption="Percent of stores that joined SNAP in 2008 to 2012 that were still authorized in 2025.",
           alt="Bar chart of the share of stores that joined SNAP in 2008 to 2012 and were still authorized in 2025. Chains "
               "that sell fuel: 78.7%. Dollar stores: 78.2%. Other chains: 33.1%. Single-owner stores: 14.2%.")
    from analysis.post6_fuel import FUEL_FORWARD
    ff = ",".join("'" + b.replace("'", "''") + "'" for b in FUEL_FORWARD)
    conv = "p.format = 'Convenience Store' AND "
    blue, nf = points(con, conv + f"p.brand IN ({ff})", 2025)
    rest, nr = points(con, conv + f"(p.brand IS NULL OR p.brand NOT IN ({ff}))", 2025)
    must("fuel chain stores", nf, fuel[-1])
    must("other convenience stores", nr, 95685)
    p.cover(["The fuel", "advantage"], ["Convenience store chains", "that sell fuel"],
            [(rest, DOTS, 1.0, 0.5), (blue, BLUE, 1.8, 0.85)])


def snap_retailer_map(_con):
    """Cover and still picture for the map page, from the map's own data (src/update_map.py)."""
    p, d = Post("snap-retailer-map"), ROOT / "web" / "v2" / "data"
    m = json.loads((d / "meta.json").read_text())
    b, n = (d / "points.bin").read_bytes(), m["count"]
    xy = np.frombuffer(b, np.float32, n * 2).reshape(-1, 2)
    own = np.frombuffer(b, np.uint8, n, n * 9)
    mask = np.frombuffer(b, np.uint32, n, n * 12)
    on = ((mask >> (len(m["years"]) - 1)) & 1) == 1
    must("stores on the last step", int(on.sum()), m["per_year_totals"][str(m["years"][-1])])
    low = on & (xy[:, 0] > -125) & (xy[:, 0] < -66.5) & (xy[:, 1] > 24) & (xy[:, 1] < 49.5)
    # One layer in a fixed random order, so neither owner type is drawn over the other.
    at = np.random.default_rng(0).permutation(np.flatnonzero(low))
    colors = np.array([BLUE, d4.SERIES[1], GRAY])[own[at]]
    dots = np.array(usmap.albers(*xy[at].T.tolist()))
    day = panel_date(m["live"]["date"])
    where = (f"The dots are densest east of the Mississippi and along the coasts, and sparse across the "
             f"interior West. Alaska, Hawaii and the territories are counted but not shown.")
    p.cover(["Every store", "that accepted", "SNAP"], ["An interactive map,", "2006 to 2026"], [(dots, colors, 1.3, 0.85)])
    print(f"  {on.sum():,} stores, {low.sum():,} in the lower 48, {day}")
    fig = plt.figure(figsize=(1600 / d4.DPI, 1100 / d4.DPI), dpi=d4.DPI)
    us_map(fig.add_axes([0.01, 0.01, 0.98, 0.9]), [(dots, colors, 1.6, 0.85)])
    ts = [fig.text(x, 0.95, w, fontsize=d4.TICK_PT, color=c, va="center", **BOLD) for x, w, c in (
        (0.33, "Chain", d4.SERIES_TEXT[0]), (0.43, "Independent", d4.SERIES_TEXT[1]), (0.615, "Unknown", d4.TEXT_MUTED))]
    assert ts
    rows = [(f"{y}-12-31" if y != m["years"][-1] else m["live"]["date"],
             int((((mask >> i) & 1 == 1) & (own == k)).sum()), name)
            for k, name in enumerate(("Chain", "Independent", "Unknown")) for i, y in enumerate(m["years"])]
    p.out(fig, "01-map", rows, source=USDA + " and live retailer list", through=m["live"]["date"], width="full",
          title="Every store authorized to accept SNAP", caption=f"One dot per store, by owner, {day}.",
          alt=f"Dot map of the {on.sum():,} stores authorized to accept SNAP on {day}. Chains are blue, independent "
              f"stores orange and unknown owners gray. " + where)


def panel_date(iso):
    from datetime import date
    t = date.fromisoformat(iso)
    return f"{t:%B} {t.day}, {t.year}"


POSTS = {"snap-retailer-map": snap_retailer_map, "stocking-rule": stocking_rule, "dollar-store-domination": dollar_store_domination,
         "chain-pharmacies": chain_pharmacies, "diverging-two-americas": diverging_two_americas,
         "super-stores": super_stores, "convenience-stores": convenience_stores}


def main():
    con = panel.build()
    for slug in sys.argv[1:] or POSTS:
        POSTS[slug](con)
        print("done", slug)


if __name__ == "__main__":
    main()
