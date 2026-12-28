"""Cover for the-stores-that-stayed-intro in the new site design (December 28, 2026).

Same picture as the old day 0 hero (analysis/hero.py): every store authorized to accept SNAP at the end of
2025, one dot each, lower 48. Same query, and the count must match the published one. The post file is in the
research-projects repo, so the cover is written there. The cover layout is series_v2.Post.cover.

    ../.venv/bin/python -m analysis.intro_cover_v2      (from src/)
"""
from analysis import panel
from analysis.hero import points
from analysis.series_v2 import BLUE, Post, must
from config import ROOT

SLUG = "the-stores-that-stayed-intro"


class Intro(Post):
    def __init__(self):
        self.slug = SLUG
        self.dir = ROOT.parent / "research-projects" / "posts" / SLUG / "images" / "v2"
        self.dir.mkdir(parents=True, exist_ok=True)


def main():
    xy, n = points(panel.build(), "TRUE", 2025)
    must("stores at the end of 2025", n, 249083)
    Intro().cover(["The stores", "that stayed"], ["A map of SNAP retailers,", "2006 to 2025"], [(xy, BLUE, 0.7, 0.8)])
    print(f"matched {n:,} stores, {len(xy[0]):,} dots in the lower 48")


if __name__ == "__main__":
    main()
