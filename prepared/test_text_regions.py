"""Measure text-region exclusion against manual.csv (42 lines, 2000px)."""
import csv, json, sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from voynichlab.text_regions import TEXT_RECTANGLES, load_bands, in_text_rectangle

SEG = Path(__file__).parent.parent / "segmentation"
FULL_W = {"f2r": 2691, "f17r": 2649, "f78r": 2793, "f100r": 2676, "f103r": 2688, "f111r": 2622}
SIZE2000 = {"f2r": (2000, 2802), "f17r": (2000, 2826), "f78r": (2000, 2693),
            "f100r": (2000, 2807), "f103r": (2000, 2831), "f111r": (2000, 2886)}

manual = defaultdict(list)
for r in csv.DictReader(open(SEG / "manual.csv", encoding="utf-8-sig")):
    manual[(r["page"], int(r["line"]))].append((float(r["x0"]), float(r["x1"])))
bands = {(b.page, b.line): b for b in load_bands(str(SEG / "bands.csv"))}

comps = {}
for page in FULL_W:
    rows = list(csv.DictReader(open(SEG / f"proposals2000/{page}/component_annotations.csv",
                                     encoding="utf-8-sig")))
    comps[page] = [{"x": float(r["x"]), "y": float(r["y"]),
                    "width": float(r["width"]), "height": float(r["height"])} for r in rows]


def measure(mode):
    """mode: 'before' band-y only; 'after' band-y + band-x + rectangle if known."""
    tot = defaultdict(int); per_page = defaultdict(lambda: defaultdict(int))
    for (page, line), chars in sorted(manual.items()):
        if (page, line) not in bands:
            continue
        band = bands[(page, line)]
        s = 2000 / FULL_W[page]
        # full-res height from 2000px aspect
        w2, h2 = SIZE2000[page]
        sy = h2 / (FULL_W[page] * h2 / w2)  # = s, kept explicit
        ytop, ybot = band.ytop * s, band.ybot * s
        bx0, bx1 = band.x0 * s, band.x1 * s
        sel = []
        for c in comps[page]:
            cy = c["y"] + c["height"] / 2
            cx = c["x"] + c["width"] / 2
            if not (ytop <= cy < ybot):
                continue
            if mode == "after":
                if not (bx0 <= cx <= bx1):
                    continue
                inside = in_text_rectangle(c, page, w2, h2)
                if inside is False:
                    continue
            sel.append(c)
        spans = [(x0 * s, x1 * s) for x0, x1 in chars]
        touched = [set() for _ in sel]
        for i, c in enumerate(sel):
            for j, (x0, x1) in enumerate(spans):
                if c["x"] < x1 and c["x"] + c["width"] > x0:
                    touched[i].add(j)
        per_char = defaultdict(int)
        for t in touched:
            for j in t:
                per_char[j] += 1
        d = per_page[page]
        d["manual"] += len(spans); d["auto"] += len(sel)
        d["extra"] += sum(1 for t in touched if not t)
        for j in range(len(spans)):
            n = per_char.get(j, 0)
            if n == 0: d["miss"] += 1
            elif n > 1: d["split"] += 1
            else:
                i = next(i for i, t in enumerate(touched) if j in t)
                d["match" if len(touched[i]) == 1 else "merge"] += 1
    for page, d in per_page.items():
        for k, v in d.items(): tot[k] += v
    return tot, per_page


result = {}
for mode in ("before", "after"):
    tot, per_page = measure(mode)
    result[mode] = {"total": dict(tot), "per_page": {p: dict(d) for p, d in sorted(per_page.items())}}
    print(mode, dict(tot), "match%=", round(100 * tot["match"] / tot["manual"], 2))

# whole-page component counts, rectangle filter alone (f2r focus + all known)
page_counts = {}
for page in sorted(comps):
    w2, h2 = SIZE2000[page]
    known = page in TEXT_RECTANGLES
    inside = sum(1 for c in comps[page] if in_text_rectangle(c, page, w2, h2)) if known else None
    page_counts[page] = {"components_total": len(comps[page]), "rectangle_known": known,
                         "inside_rectangle": inside,
                         "excluded": (len(comps[page]) - inside) if known else None}
    print(page, page_counts[page])
result["page_counts"] = page_counts
Path(__file__).with_name("results.json").write_text(json.dumps(result, indent=2, ensure_ascii=False))
