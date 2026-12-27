"""Automatic text-region detection for Voynich-Decoder (proposed module).

Replaces the hand-recorded rectangles in text_regions.py: from ink
components (Sauvola proposals at 2000px width) it infers text regions.

Method (declared, no learned model):
1. Keep glyph-sized components only (same filter as vision.py proposals:
   area 30-2000, height 15-90, width 5-80 at 2000px width). Large drawing
   masses and specks fall out here.
2. Cluster them into horizontal lines by vertical centre (tolerance 25px),
   as vision.py does. A line is "dense" when it holds >= 8 glyph-sized
   components spanning >= 15% of page width: drawing fragments rarely
   form long regular rows, text lines do.
3. Group dense lines whose vertical gap is < 120px into a block; the
   block rectangle is the envelope of its lines' components, padded by
   20px. A page may yield several blocks (paragraphs around a drawing).
4. A component is kept when its centre lies in any block rectangle.

Limits: rectangles are envelopes, so drawing parts inside the envelope
survive; a text block with < 8 glyphs per line (short labels) is missed;
thresholds are tuned at 2000px width and declared, not learned.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class AutoRectangle:
    x0: float
    y0: float
    x1: float
    y1: float
    lines: int
    components: int

    def contains_centre(self, cx: float, cy: float) -> bool:
        return self.x0 <= cx <= self.x1 and self.y0 <= cy <= self.y1

    def as_fractions(self, width: int, height: int) -> tuple:
        return (round(self.x0 / width, 4), round(self.y0 / height, 4),
                round(self.x1 / width, 4), round(self.y1 / height, 4))


def glyph_sized(comp: dict) -> bool:
    return (30 <= comp["width"] * comp["height"] <= 2000
            and 15 <= comp["height"] <= 90 and 5 <= comp["width"] <= 80)


def _centre(comp: dict) -> tuple:
    return (comp["x"] + comp["width"] / 2.0, comp["y"] + comp["height"] / 2.0)


def cluster_lines(components: list, tol: float = 25.0) -> list:
    """Group glyph-sized components into lines by vertical centre."""
    items = sorted((c for c in components if glyph_sized(c)),
                   key=lambda c: _centre(c)[1])
    lines: list = []
    for comp in items:
        cy = _centre(comp)[1]
        for line in lines:
            if abs(cy - line["cy"]) <= tol:
                line["comps"].append(comp)
                line["cy"] = sum(_centre(c)[1] for c in line["comps"]) / len(line["comps"])
                break
        else:
            lines.append({"cy": cy, "comps": [comp]})
    return sorted(lines, key=lambda l: l["cy"])


def detect_text_regions(components: list, width: int, height: int,
                        min_per_line: int = 8, min_span_frac: float = 0.15,
                        block_gap: float = 120.0, pad: float = 20.0) -> list:
    """Return list[AutoRectangle] inferred from ink components alone."""
    dense = []
    for line in cluster_lines(components):
        comps = line["comps"]
        span = max(c["x"] + c["width"] for c in comps) - min(c["x"] for c in comps)
        if len(comps) >= min_per_line and span >= min_span_frac * width:
            dense.append(line)
    blocks: list = []
    for line in dense:
        if blocks and line["cy"] - blocks[-1][-1]["cy"] <= block_gap:
            blocks[-1].append(line)
        else:
            blocks.append([line])
    rects = []
    for block in blocks:
        comps = [c for line in block for c in line["comps"]]
        rects.append(AutoRectangle(
            x0=max(0.0, min(c["x"] for c in comps) - pad),
            y0=max(0.0, min(c["y"] for c in comps) - pad),
            x1=min(float(width), max(c["x"] + c["width"] for c in comps) + pad),
            y1=min(float(height), max(c["y"] + c["height"] for c in comps) + pad),
            lines=len(block), components=len(comps)))
    return rects


def filter_auto(components: list, rects: list) -> tuple:
    """Split components into (kept, excluded) by auto rectangles."""
    kept, excluded = [], []
    for comp in components:
        cx, cy = _centre(comp)
        (kept if any(r.contains_centre(cx, cy) for r in rects) else excluded).append(comp)
    return kept, excluded
