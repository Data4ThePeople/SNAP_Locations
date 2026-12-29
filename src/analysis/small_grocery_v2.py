"""Pictures and cover for the small-grocery-stores post, redrawn in the new site design.

Same look and helpers as series_v2.py. SNAP numbers come from the saved, tied-out file
reports/data/post2.json. Map dots are read again from data/snap.duckdb with the query the
old cover used, and the counts must match the published ones.

Two pictures carry a Census number. It comes from the Census Bureau's national files, not from
adding up the county files, which hide some small counts. See DATASETS.md.

    ../.venv/bin/python -m analysis.small_grocery_v2      (from src/)
"""
import matplotlib.pyplot as plt
from PIL import Image

from analysis import panel
from analysis.series_v2 import BLUE, BOLD, DOTS, GRAY, USDA, Post, d4, load, must, split, us_map

CBP = "Census County Business Patterns, NAICS 445110"
# National rows for NAICS 445110, all legal forms, from cbp12us.zip and cbp23us.zip at
# https://www2.census.gov/programs-surveys/cbp/datasets/<year>/: all stores, 1 to 4 staff, 5 to 9 staff.
NATIONAL = {2012: (66047, 24861, 7433), 2023: (62947, 20679, 6511)}
SIZES = [("Small Grocery Store", "Small grocery"), ("Convenience Store", "Convenience"),
         ("Combination Grocery/Other", "Combination grocery/other"), ("Medium Grocery Store", "Medium grocery"),
         ("Supermarket", "Supermarket"), ("Large Grocery Store", "Large grocery")]
STATES = {"NY": "New York", "IL": "Illinois", "GA": "Georgia", "MD": "Maryland", "NJ": "New Jersey",
          "FL": "Florida", "CT": "Connecticut", "LA": "Louisiana"}


def pct(a, b):
    return round(100 * (b / a - 1), 1)


def share_cover(p, headline, sub, layers):
    """The cover again at 1200x630, the shape link previews use."""
    w, h = 1680, 882
    fig = plt.figure(figsize=(w / 200, h / 200), dpi=200)
    us_map(fig.add_axes([690 / w, 0.06, 860 / w, 0.88]), layers)
    y = (h - (102 + 76 * len(headline) + 26 + 48 * len(sub))) // 2 - 20

    def t(y, s, size, font, c, weight):
        fig.text(140 / w, 1 - y / h, s, fontsize=size * 0.36, family=font, color=c, fontweight=weight, va="top")
    fig.add_artist(plt.Rectangle((140 / w, 1 - (y + 8) / h), 64 / w, 8 / h, color=BLUE, transform=fig.transFigure))
    t(y + 40, "DATA STORY", 30, "Inter", BLUE, "semibold")
    y += 102
    for s in headline:
        t(y, s, 64, "Schibsted Grotesk", d4.TEXT, "bold")
        y += 76
    y += 26
    for s in sub:
        t(y, s, 36, "Inter", d4.TEXT_MUTED, "normal")
        y += 48
    t(h - 110, "Data 4 The People", 28, "Inter", d4.TEXT, "semibold")
    path = p.dir / f"{p.slug}-share-1200x630.png"
    d4.save(fig, path)
    plt.close(fig)
    Image.open(path).convert("RGB").resize((1200, 630), Image.LANCZOS).save(path)


def census_pictures(p, d, census_all, census_small, entry, tag):
    cb = d["cbp"]
    small, everything = cb["snap_small_pct"], cb["snap_all_pct"]
    p.key_figures_named(f"00-key-figures{tag}", [
        (f"−{abs(census_small):.0f}%", "change in small grocery businesses, 2012 to 2023, by the Census Bureau’s count"),
        (f"−{abs(small):.0f}%", "change in SNAP’s own Small Grocery category, 2012 to 2023"),
        (f"−{abs(entry):.0f}%", "change in small grocers joining SNAP each year, 2012–13 to 2018–19")],
        f"Three key figures: small grocery businesses fell {abs(census_small):.0f}% from 2012 to 2023 by the Census "
        f"Bureau's count. SNAP's own Small Grocery category fell {abs(small):.0f}% over the same years. The number of "
        f"small grocers joining SNAP each year fell {abs(entry):.0f}% from 2012-13 to 2018-19.")
    rows = [("Census,\nall grocery", census_all), ("Census,\nunder 10 staff", census_small),
            ("SNAP,\nall grocery", everything), ("SNAP,\nsmall grocery", small)]
    p.bars(f"02-census-vs-snap{tag}", [(n, v, "") for n, v in rows], fmt=lambda v: f"−{abs(v)}%", left=True,
           height=900, date="2012 to 2023", through="2023-12-31", source=f"{USDA}; {CBP}",
           color=lambda n: BLUE if n.startswith("Census") else d4.SERIES[1],
           title="SNAP’s small grocery count fell more than the Census count",
           caption="Percent change in the number of stores, 2012 to 2023.",
           alt="Bar chart of the percent change in grocery stores from 2012 to 2023, with Census counts in blue and SNAP "
               "counts in orange. " + " ".join(f"{n}: down {abs(v)}%.".replace("\n", " ") for n, v in rows))


class Pictures(Post):
    def key_figures_named(self, stem, items, alt):
        """Post.key_figures always writes 00-key-figures; send it to another name."""
        real, self.out = self.out, lambda fig, _stem, rows, **m: Post.out(self, fig, stem, rows, **m)
        try:
            self.key_figures(items, alt)
        finally:
            self.out = real


def main():
    con = panel.build()
    p, d = Pictures("small-grocery-stores"), load(2)
    fl, cb = d["flows"], d["cbp"]
    eu = {r["store_type"]: r for r in d["entry_change_usda"]}
    entry = eu["Small Grocery Store"]["pct"]
    must("peak", max(fl["stock"]), 14795)
    must("latest", fl["stock"][-1], 7987)

    a, b = NATIONAL[2012], NATIONAL[2023]
    must("2012 county sum and national total", cb["cbp"]["2012"]["establishments"], a[0])
    must("2012 county sum and national total, under 10", cb["cbp"]["2012"]["under_10_emp"], a[1] + a[2])
    census_pictures(p, d, pct(a[0], b[0]), pct(a[1] + a[2], b[1] + b[2]), entry, "")

    yrs, v = fl["years"], fl["stock"]
    fig, ax = d4.figure()
    ax.plot(yrs, v, color=BLUE, lw=3.5, zorder=3)
    for y, dy, ha, va in ((2012, 10, "center", "bottom"), (2020, -12, "center", "top"), (2025, -12, "right", "top")):
        n = v[yrs.index(y)]
        ax.plot(y, n, "o", color=BLUE, zorder=4, clip_on=False)
        ax.annotate(f"{n:,}", (y, n), xytext=(0, dy), textcoords="offset points", ha=ha, va=va,
                    fontsize=d4.LABEL_PT, color=BLUE, **BOLD)
    ax.set_xticks([2007, 2012, 2016, 2020, 2025])
    ax.set_xlim(2006.7, 2025.3)
    ax.set_yticks(range(0, 15001, 5000), [f"{t:,}" for t in range(0, 15001, 5000)])
    ax.set_ylim(0, 16500)
    p.out(fig, "01-small-grocery-arc", [(y, n, "Small grocery stores") for y, n in zip(yrs, v)], cadence="yearly",
          title="Authorized small grocers fell by nearly half",
          caption="SNAP-authorized small grocery stores on December 31 of each year.",
          alt="Line chart of small grocery stores authorized to take SNAP on December 31 of each year, 2007 to 2025. The "
              "line rises to a peak of 14,795 stores in 2012, falls steeply through 2019, reaches its low of 7,611 in "
              "2020, and ends at 7,987 in 2025.")

    p.table("03-size-ladder", ["USDA store type", "Change in new\nsign-ups"],
            [[n, f"{eu[k]['pct']:+.0f}%".replace("-", "−")] for k, n in SIZES], [0.10, 0.90], height=900,
            csv_rows=[("2012-13 to 2018-19", eu[k]["pct"], n) for k, n in SIZES], through="2019-12-31",
            title="The fall sorts by store size",
            caption="Percent change in new SNAP sign-ups per year, 2012–13 average to 2018–19 average.",
            alt="Table of the change in new SNAP sign-ups per year, from the 2012-13 average to the 2018-19 average, by "
                "USDA store type. " + " ".join(
                    f"{n}: {'down' if eu[k]['pct'] < 0 else 'up'} {abs(eu[k]['pct']):.0f}%." for k, n in SIZES))

    st = d["states"][:8]
    p.bars("04-states", [(STATES[r["state"]], r["pct"], f"  ({r['then']:,} to {r['now']:,})") for r in st],
           fmt=lambda v: f"−{abs(v):g}%", left=True, room=1.8, height=1150, date="2012 to 2025",
           color=lambda n: BLUE if n == "New York" else GRAY,
           title="New York lost the most, by a wide margin",
           caption="Largest percent drops in authorized small grocers, 2012 to 2025, with the number of stores in "
                   "parentheses. States with at least 150 in 2012.",
           alt="Bar chart of the eight largest state drops in SNAP-authorized small grocers, 2012 to 2025, among states "
               "with at least 150 in 2012. " + " ".join(
                   f"{STATES[r['state']]}: down {abs(r['pct']):g}%" + (f", from {r['then']:,} stores to {r['now']:,}."
                                                                      if r["state"] == "NY" else ".") for r in st))

    s = split(con, "p.format = 'Grocery (Small)'", 2006, 2025)
    must("left since 2006", s["lost"][1], 12957)
    must("authorized then and now", s["kept"][1], 690)
    must("authorized since 2006", s["added"][1], 7297)
    layers = [(s["added"][0], DOTS, 2.6, 0.9), (s["kept"][0], DOTS, 2.6, 0.9), (s["lost"][0], BLUE, 2.6, 0.85)]
    words = ["Small grocery", "stores leaving", "SNAP"], ["Where they left,", "2006 to 2025"]
    p.cover(*words, layers)
    share_cover(p, *words, layers)
    print("done", p.slug)


if __name__ == "__main__":
    main()
