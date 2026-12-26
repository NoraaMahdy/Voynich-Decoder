"""Text-region exclusion for Voynich-Decoder, transferred from voynich-research.

Source work: NoraaMahdy/voynich-research,
ideas/2026-12-26/shape-table-from-images/
- README-shape-table.md section 2 step 2 and section 6: each page's text block
  is a rectangle given as fractions of the full image; drawings are excluded
  by restricting segmentation to that rectangle. The rectangles are specified
  per page by a human, NOT detected automatically.
- seg2.py (git blob 3c55be405ad39f579fc1b18ce68e47b0da475533,
  sha256 18fd91109c11b51df8e314488083a2040b2e30086d775470a81fffef05dc4771):
  takes the region as CLI fractions X0 Y0 X1 Y1 and segments ink only inside.
- bands.csv (git blob 6dd959b3c453eb94fa7928b743580a804024de54,
  sha256 d95f68971899e6d1036e206acd3ccc5e98abb2d28412ea2e2a08d874ba44416c):
  per-line y bands and x extents for the 50 manually segmented lines.
- manual.csv (git blob 626d5d6407dc1ef6dd695fe1d7330e7e58942bb4,
  sha256 6afb4ef1e83886fe6467ee7a5a09ba3a6818b5fa317cc51ec24157e362f0088b):
  the manual reference used to measure the effect.

This module carries the same logic into Decoder form: known text rectangles
plus optional line bands, and a filter that keeps only components whose
centre falls inside a text region. It does not detect regions on new pages;
a page without a recorded rectangle is reported as unknown, never guessed.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class TextRectangle:
    """Text block as fractions of full image size (README section 6)."""
    page: str
    x0: float
    y0: float
    x1: float
    y1: float

    def contains_centre(self, cx: float, cy: float, width: int, height: int) -> bool:
        return (self.x0 * width <= cx <= self.x1 * width
                and self.y0 * height <= cy <= self.y1 * height)


# Rectangles recorded in voynich-research README-shape-table.md section 6.
TEXT_RECTANGLES: dict[str, TextRectangle] = {
    "f2r": TextRectangle("f2r", 0.15, 0.655, 0.56, 0.82),
    "f17r": TextRectangle("f17r", 0.15, 0.07, 0.72, 0.24),
    "f66r": TextRectangle("f66r", 0.06, 0.05, 0.87, 0.47),
    "f78r": TextRectangle("f78r", 0.04, 0.13, 0.46, 0.32),
    "f100r": TextRectangle("f100r", 0.06, 0.63, 0.92, 0.80),
}


@dataclass(frozen=True)
class LineBand:
    """One manually read line: y band and x extent, full-resolution pixels."""
    page: str
    line: int
    ytop: float
    ybot: float
    x0: float
    x1: float


def load_bands(path: str) -> list[LineBand]:
    """Load bands.csv, skipping lines whose band was not stored (f68v1)."""
    import csv
    bands: list[LineBand] = []
    with open(path, encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            if not (row.get("ytop") or "").strip():
                continue
            bands.append(LineBand(
                page=row["page"], line=int(row["line"]),
                ytop=float(row["ytop"]), ybot=float(row["ybot"]),
                x0=float(row["x0"]), x1=float(row["x1"]),
            ))
    return bands


def component_centre(comp: dict) -> tuple[float, float]:
    return (comp["x"] + comp["width"] / 2.0, comp["y"] + comp["height"] / 2.0)


def in_text_rectangle(comp: dict, page: str, width: int, height: int) -> bool | None:
    """True/False if the page has a recorded rectangle, None if unknown."""
    rect = TEXT_RECTANGLES.get(page)
    if rect is None:
        return None
    cx, cy = component_centre(comp)
    return rect.contains_centre(cx, cy, width, height)


def filter_to_text_regions(components: list[dict], page: str,
                           width: int, height: int) -> tuple[list[dict], list[dict], bool]:
    """Split components into (kept, excluded, region_known).

    Unknown page: nothing is excluded and region_known is False, so callers
    must not claim drawing exclusion happened.
    """
    if page not in TEXT_RECTANGLES:
        return list(components), [], False
    kept, excluded = [], []
    for comp in components:
        (kept if in_text_rectangle(comp, page, width, height) else excluded).append(comp)
    return kept, excluded, True
