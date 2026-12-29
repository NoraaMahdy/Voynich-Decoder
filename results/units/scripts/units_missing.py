import csv, json, sys
from collections import Counter, defaultdict
from pathlib import Path
import numpy as np
from PIL import Image
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
import units_pages as U

OUT = U.OUT


def main():
    scales = json.loads((U.IMGDIR / "scales.json").read_text(encoding="utf-8"))
    bands_all, manual_all = defaultdict(list), defaultdict(list)
    for b in csv.DictReader(open(U.BANDS, encoding="utf-8-sig")):
        bands_all[b["page"]].append(b)
    for m in csv.DictReader(open(U.MANUAL, encoding="utf-8-sig")):
        manual_all[m["page"]].append(m)

    cats = Counter()
    examples = defaultdict(list)
    for page, fname in U.FILES.items():
        img = U.IMGDIR / f"{fname}.jpg"
        if not img.exists():
            continue
        a = np.array(Image.open(img).convert("L")).astype(np.float32)
        h, w = a.shape
        full = scales.get(fname) or {}
        scale = w / full["width"] if full.get("width") else 1.0
        mask = U.binarise(a)
        units = U.segment(mask)
        bands = [(int(b["line"]), round(int(b["ytop"]) * scale), round(int(b["ybot"]) * scale))
                 for b in bands_all[page]
                 if str(b.get("ytop", "")).strip() and str(b.get("ybot", "")).strip()]
        manual = [dict(m, x0=float(m["x0"]) * scale, x1=float(m["x1"]) * scale)
                  for m in manual_all[page]]
        for ln, y0, y1 in bands:
            mb = [m for m in manual if int(m["line"]) == ln]
            if not mb:
                continue
            y0p, y1p = y0 - U.PAD, y1 + U.PAD
            bx0 = min(m["x0"] for m in mb) - 10
            bx1 = max(m["x1"] for m in mb) + 10
            bu = [u for u in units if u[2] < y1p and u[3] > y0p and bx0 <= (u[0] + u[1]) / 2 <= bx1]
            for m in mb:
                hits = 0
                for u in bu:
                    ix = max(0, min(m["x1"], u[1]) - max(m["x0"], u[0]))
                    iy = max(0, min(y1p, u[3]) - max(y0p, u[2]))
                    inter = ix * iy
                    union = (m["x1"] - m["x0"]) * (y1p - y0p) + (u[1] - u[0]) * (u[3] - u[2]) - inter
                    if union > 0 and inter / union >= U.IOU_MIN:
                        hits += 1
                if hits:
                    continue
                x0i, x1i = int(m["x0"]), int(m["x1"])
                y0i, y1i = int(y0p), int(y1p)
                box_area = max(1, (x1i - x0i) * (y1i - y0i))
                msub = mask[y0i:y1i, x0i:x1i]
                gsub = a[y0i:y1i, x0i:x1i]
                mask_frac = float(msub.sum() / box_area) if msub.size else 0.0
                raw_frac = float((gsub < 140).sum() / box_area) if gsub.size else 0.0
                min_g = float(gsub.min()) if gsub.size else 255.0
                # هل في وحدة أكبر بتبلع المستطيل؟
                cover = 0.0
                cover_u = None
                for u in bu:
                    ix = max(0, min(m["x1"], u[1]) - max(m["x0"], u[0]))
                    iy = max(0, min(y1p, u[3]) - max(y0p, u[2]))
                    ov = ix * iy / box_area
                    ua = (u[1] - u[0]) * (u[3] - u[2])
                    if ov >= 0.7 and ua >= 2 * box_area and ov > cover:
                        cover, cover_u = ov, u
                dark_cols = 0
                mcols = 0
                for xi in range(x0i, max(x0i + 1, x1i)):
                    if int((gsub[:, xi - x0i] < 140).sum()) >= 2:
                        dark_cols += 1
                    if int(msub[:, xi - x0i].sum()) >= 2:
                        mcols += 1
                ncols = max(1, x1i - x0i)
                if dark_cols == 0:
                    cat = "D_faragh"
                elif mcols == 0:
                    cat = "A_faint"
                elif cover_u is not None:
                    cat = "B_merged"
                else:
                    cat = "E_other"
                cats[cat] += 1
                if len(examples[cat]) < 6:
                    examples[cat].append({"page": page, "line": ln, "label": m.get("label"),
                                          "x0": x0i, "x1": x1i, "y0": y0i, "y1": y1i,
                                          "mask_frac": round(mask_frac, 3), "dark_cols": dark_cols, "mask_cols": mcols, "ncols": ncols,
                                          "raw_frac": round(raw_frac, 3),
                                          "min_gray": round(min_g, 1),
                                          "cover": round(cover, 2)})
    out = {"iou_min": U.IOU_MIN, "pad": U.PAD, "categories": dict(cats),
           "total_missing": sum(cats.values()), "examples": {k: v for k, v in examples.items()}}
    (OUT / "missing.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(out["categories"], ensure_ascii=False), "total", out["total_missing"])
    for k, v in examples.items():
        print("==", k, len(v))
        for e in v[:4]:
            print("  ", e)


if __name__ == "__main__":
    main()
