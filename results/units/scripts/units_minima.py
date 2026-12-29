import csv, json, sys
from collections import Counter, defaultdict
from pathlib import Path
import numpy as np
from PIL import Image
from scipy import ndimage
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
import units_pages as U

OUT = U.OUT


def segment_minima(mask, close_r=1, frac=0.25, min_piece=5):
    msk = ndimage.binary_closing(mask, structure=np.ones((2 * close_r + 1, 2 * close_r + 1)))
    lab, _ = ndimage.label(msk, structure=np.ones((3, 3)))
    objs = ndimage.find_objects(lab)
    units = []
    for i, sl in enumerate(objs, 1):
        if sl is None:
            continue
        sub = lab[sl] == i
        area = int(sub.sum())
        y0, y1 = sl[0].start, sl[0].stop
        x0, x1 = sl[1].start, sl[1].stop
        if area < U.MIN_AREA or (y1 - y0) < U.MIN_H:
            continue
        col = sub.sum(axis=0).astype(float)
        w = len(col)
        if w < 12:
            units.append([x0, x1, y0, y1])
            continue
        mean = col.mean()
        cuts = []
        for j in range(3, w - 3):
            if col[j] <= frac * mean and col[j] <= col[j - 1] and col[j] <= col[j + 1]:
                cuts.append(j)
        prev, pieces = 0, []
        for c in cuts + [w]:
            if c - prev >= min_piece:
                pieces.append((prev, c))
                prev = c
        if prev < w and w - prev >= 3:
            pieces.append((prev, w))
        if len(pieces) <= 1:
            units.append([x0, x1, y0, y1])
        else:
            for a, b in pieces:
                colsum = sub[:, a:b].any(axis=0)
                units.append([x0 + a, x0 + b, y0, y1])
    return units


def main():
    scales = json.loads((U.IMGDIR / "scales.json").read_text(encoding="utf-8"))
    bands_all, manual_all = defaultdict(list), defaultdict(list)
    for b in csv.DictReader(open(U.BANDS, encoding="utf-8-sig")):
        bands_all[b["page"]].append(b)
    for m in csv.DictReader(open(U.MANUAL, encoding="utf-8-sig")):
        manual_all[m["page"]].append(m)
    tot = Counter()
    pages = {}
    for page, fname in U.FILES.items():
        img = U.IMGDIR / f"{fname}.jpg"
        if not img.exists():
            continue
        a = np.array(Image.open(img).convert("L")).astype(np.float32)
        h, w = a.shape
        full = scales.get(fname) or {}
        scale = w / full["width"] if full.get("width") else 1.0
        mask = U.binarise(a)
        bands = [(int(b["line"]), round(int(b["ytop"]) * scale), round(int(b["ybot"]) * scale))
                 for b in bands_all[page]
                 if str(b.get("ytop", "")).strip() and str(b.get("ybot", "")).strip()]
        manual = [dict(m, x0=float(m["x0"]) * scale, x1=float(m["x1"]) * scale)
                  for m in manual_all[page]]
        base = U.score_page(U.segment(mask), bands, manual, text_filter=False)
        mu = segment_minima(mask)
        sc = U.score_page(mu, bands, manual, text_filter=False)
        pages[page] = {"base": dict(base), "minima": dict(sc), "units_page": len(mu)}
        for k in ("manual", "units", "one", "split", "miss", "extra"):
            tot[k] += sc[k]
        print(page, "base one", base["one"], "miss", base["miss"], "-> minima one", sc["one"],
              "miss", sc["miss"], "units", len(mu))
    out = {"rule": "split every component at all deep ink minima (col <= 25% of mean)",
           "pages": pages, "total": dict(tot),
           "rate": tot["one"] / tot["manual"], "units_per_glyph": tot["units"] / tot["manual"]}
    (OUT / "minima.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("TOTAL", dict(tot), round(out["rate"] * 100, 1), "units/glyph", round(out["units_per_glyph"], 2))


if __name__ == "__main__":
    main()
