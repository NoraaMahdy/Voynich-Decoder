"""Evaluate auto text-region detection vs manual rectangles + manual.csv."""
import csv, json, sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "text-regions"))
from auto_regions import detect_text_regions, filter_auto
from voynichlab.text_regions import TEXT_RECTANGLES, load_bands, in_text_rectangle

SEG = HERE.parent / "segmentation"
FULL_W = {"f2r": 2691, "f17r": 2649, "f78r": 2793, "f100r": 2676, "f103r": 2688, "f111r": 2622}
SIZE2000 = {"f2r": (2000, 2802), "f17r": (2000, 2826), "f78r": (2000, 2693),
            "f100r": (2000, 2807), "f103r": (2000, 2831), "f111r": (2000, 2886)}

def load_comps(path):
    return [{"x": float(r["x"]), "y": float(r["y"]),
             "width": float(r["width"]), "height": float(r["height"])}
            for r in csv.DictReader(open(path, encoding="utf-8-sig"))]

comps = {p: load_comps(SEG / f"proposals2000/{p}/component_annotations.csv") for p in FULL_W}
rects = {p: detect_text_regions(comps[p], *SIZE2000[p]) for p in FULL_W}

def iou_union(auto, manual, w, h):
    """IoU between union of auto rects and the manual rectangle (pixel grid, step 4)."""
    mx0, my0, mx1, my1 = manual.x0*w, manual.y0*h, manual.x1*w, manual.y1*h
    inter = union = 0
    for y in range(0, h, 4):
        for x in range(0, w, 4):
            a = any(r.contains_centre(x, y) for r in auto)
            m = mx0 <= x <= mx1 and my0 <= y <= my1
            inter += a and m
            union += a or m
    return inter / union if union else 0.0

page_eval = {}
for page in sorted(comps):
    w, h = SIZE2000[page]
    kept, excluded = filter_auto(comps[page], rects[page])
    entry = {"components": len(comps[page]), "auto_rects": [r.as_fractions(w, h) for r in rects[page]],
             "kept": len(kept), "excluded": len(excluded),
             "excluded_pct": round(100*len(excluded)/len(comps[page]), 1)}
    if page in TEXT_RECTANGLES:
        entry["manual_rect"] = [TEXT_RECTANGLES[page].x0, TEXT_RECTANGLES[page].y0,
                                TEXT_RECTANGLES[page].x1, TEXT_RECTANGLES[page].y1]
        entry["iou_vs_manual"] = round(iou_union(rects[page], TEXT_RECTANGLES[page], w, h), 4)
        inside = sum(1 for c in comps[page] if in_text_rectangle(c, page, w, h))
        entry["manual_kept"] = inside
    page_eval[page] = entry
    print(page, entry)

# manual.csv re-measurement: band-y + band-x + auto rect (vs manual rect 158/3.65%)
manual = defaultdict(list)
for r in csv.DictReader(open(SEG / "manual.csv", encoding="utf-8-sig")):
    manual[(r["page"], int(r["line"]))].append((float(r["x0"]), float(r["x1"])))
bands = {(b.page, b.line): b for b in load_bands(str(SEG / "bands.csv"))}

def measure(mode):
    tot = defaultdict(int); per_page = defaultdict(lambda: defaultdict(int))
    for (page, line), chars in sorted(manual.items()):
        if (page, line) not in bands:
            continue
        band = bands[(page, line)]; s = 2000 / FULL_W[page]
        ytop, ybot, bx0, bx1 = band.ytop*s, band.ybot*s, band.x0*s, band.x1*s
        sel = []
        for c in comps[page]:
            cx, cy = c["x"]+c["width"]/2, c["y"]+c["height"]/2
            if not (ytop <= cy < ybot and bx0 <= cx <= bx1):
                continue
            if mode == "auto" and not any(r.contains_centre(cx, cy) for r in rects[page]):
                continue
            if mode == "manual" and in_text_rectangle(c, page, *SIZE2000[page]) is False:
                continue
            sel.append(c)
        spans = [(x0*s, x1*s) for x0, x1 in chars]
        touched = [set() for _ in sel]
        for i, c in enumerate(sel):
            for j, (x0, x1) in enumerate(spans):
                if c["x"] < x1 and c["x"]+c["width"] > x0:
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
    for d in per_page.values():
        for k, v in d.items(): tot[k] += v
    return tot, per_page

result = {"pages": page_eval}
for mode in ("manual", "auto"):
    tot, per_page = measure(mode)
    result[mode] = {"total": dict(tot), "per_page": {p: dict(d) for p, d in sorted(per_page.items())}}
    print(mode, dict(tot), "match%=", round(100*tot["match"]/tot["manual"], 2))
(HERE / "results.json").write_text(json.dumps(result, indent=2, ensure_ascii=False))

# recall of manual rectangle area + pages without manual rectangle (12-page set)
recall = {}
for page in sorted(comps):
    if page not in TEXT_RECTANGLES: continue
    w,h = SIZE2000[page]; m = TEXT_RECTANGLES[page]
    hit = tot = 0
    for y in range(int(m.y0*h), int(m.y1*h), 4):
        for x in range(int(m.x0*w), int(m.x1*w), 4):
            tot += 1; hit += any(r.contains_centre(x,y) for r in rects[page])
    recall[page] = round(hit/tot,4)
print("manual-area recall", recall)
result["manual_area_recall"] = recall

rows = list(csv.DictReader(open(HERE.parent/"prepare-missing/component_annotations.csv", encoding="utf-8-sig")))
from PIL import Image, ImageDraw
twelve = {}
for page in sorted({r["page_id"] for r in rows}):
    cs = [{"x":float(r["x"]),"y":float(r["y"]),"width":float(r["width"]),"height":float(r["height"])}
          for r in rows if r["page_id"]==page]
    img = Image.open(HERE.parent/f"prepare-missing/images10/{page}.jpg")
    rr = detect_text_regions(cs, img.width, img.height)
    kept, ex = filter_auto(cs, rr)
    twelve[page] = {"components": len(cs), "rects": [r.as_fractions(img.width,img.height) for r in rr],
                    "kept": len(kept), "excluded": len(ex)}
    print(page, twelve[page])
    if page in ("f33r","f1v"):
        d = ImageDraw.Draw(img)
        for r in rr: d.rectangle([r.x0,r.y0,r.x1,r.y1], outline=(255,0,0), width=6)
        img.save(HERE/f"annotated-{page}.jpg", quality=85)
result["twelve_pages"] = twelve
(HERE/"results.json").write_text(json.dumps(result, indent=2, ensure_ascii=False))
