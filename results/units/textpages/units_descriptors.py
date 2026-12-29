#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ثلاثة أوصاف للشكل على نفس الحروف المقبولة: كثافة 8×8، عزم الصورة، اتجاه الحدود."""
import json, sys, pickle
from collections import Counter
from pathlib import Path
import numpy as np
from PIL import Image
from scipy import ndimage

sys.path.insert(0, str(Path(__file__).resolve().parent))
import units_lexicon_v3 as V

ROOT = V.ROOT
OUT = ROOT / "results" / "units" / "textpages"
CACHE = Path("/tmp/glyphs_cache.pkl")


def build():
    if CACHE.exists():
        return pickle.loads(CACHE.read_bytes())
    glyphs = []
    for page, fullw, sec, fn in V.PAGES:
        a, comps, lines = V.page_components(page, str(ROOT / "data" / "full" / fn), fullw / 2000.0)
        for c in comps:
            if not c["accepted"]:
                continue
            crop = a[int(c["y0"]):int(c["y1"]), int(c["x0"]):int(c["x1"])]
            if crop.size == 0:
                continue
            glyphs.append({"page": page, "crop": crop.astype(np.uint8)})
    CACHE.write_bytes(pickle.dumps(glyphs))
    return glyphs


def density(g):
    small = np.array(Image.fromarray(g["crop"]).resize((8, 8), Image.BILINEAR)).astype(np.float32)
    v = (small < 110).astype(np.float32).flatten()
    return v / (np.linalg.norm(v) + 1e-9)


def moments(g):
    img = (g["crop"] < 110).astype(np.float32)
    if img.sum() < 1:
        return np.zeros(7, np.float32)
    m = ndimage.center_of_mass(img)
    ys, xs = np.mgrid[0:img.shape[0], 0:img.shape[1]]
    y = ys - m[0]; x = xs - m[1]
    mu = {}
    for p in range(4):
        for q in range(4):
            if p + q <= 3:
                mu[(p, q)] = float((x ** p * y ** q * img).sum())
    def nrm(p, q):
        r = (p + q) / 2 + 1
        den = (mu[(0, 0)] ** r) if mu[(0, 0)] else 1e-9
        return mu[(p, q)] / den if (p, q) in mu else 0.0
    n20, n02, n11, n30, n03, n21, n12 = (nrm(2, 0), nrm(0, 2), nrm(1, 1), nrm(3, 0), nrm(0, 3), nrm(2, 1), nrm(1, 2))
    h = [n20 + n02,
         (n20 - n02) ** 2 + 4 * n11 ** 2,
         (n30 - 3 * n21) ** 2 + (3 * n12 - n03) ** 2,
         (n30 + n21) ** 2 + (n12 + n03) ** 2,
         (n30 - 3 * n21) * (n30 + n21) * ((n30 + n21) ** 2 - 3 * (n12 + n03) ** 2) + (3 * n12 - n03) * (n12 + n03) * (3 * (n30 + n21) ** 2 - (n12 + n03) ** 2),
         (n20 - n02) * ((n30 + n21) ** 2 - (n12 + n03) ** 2) + 4 * n11 * (n30 + n21) * (n12 + n03),
         (3 * n12 - n03) * (n30 + n21) * ((n30 + n21) ** 2 - 3 * (n12 + n03) ** 2) - (n30 - 3 * n21) * (n12 + n03) * (3 * (n30 + n21) ** 2 - (n12 + n03) ** 2)]
    return np.array([np.sign(v) * np.log10(1 + abs(v)) for v in h], np.float32)


def orient(g):
    img = (g["crop"] < 110).astype(np.float32)
    gx = ndimage.sobel(img, axis=1); gy = ndimage.sobel(img, axis=0)
    mag = np.hypot(gx, gy); ang = (np.arctan2(gy, gx) + np.pi) % np.pi
    h, _ = np.histogram(ang, bins=8, range=(0, np.pi), weights=mag)
    return (h / (h.sum() + 1e-9)).astype(np.float32)


def leader(X, thr, metric):
    leaders, lab = [], np.zeros(len(X), int)
    for i in range(len(X)):
        if leaders:
            L = X[leaders]
            if metric == "l2":
                d = np.linalg.norm(L - X[i], axis=1)
            else:
                d = 0.5 * np.abs(L - X[i]).sum(axis=1)
            j = int(np.argmin(d))
            if d[j] <= thr:
                lab[i] = j; continue
        leaders.append(i); lab[i] = len(leaders) - 1
    return leaders, lab


def novel_share(X, pages, thr, metric, leaders_pages):
    pass


def main():
    glyphs = build()
    pages = np.array([g["page"] for g in glyphs])
    descs = {"density8x8": (density, "l2"), "moments7": (moments, "l2"), "orientation8": (orient, "l1")}
    rows = []
    for name, (fn, metric) in descs.items():
        X = np.array([fn(g) for g in glyphs], np.float32)
        if name == "moments7":
            sd = X.std(axis=0) + 1e-6
            Xn = X / sd
        else:
            Xn = X
        for thr in [round(x, 3) for x in np.linspace(0.05, 1.2, 24)] if name != "moments7" else [round(x, 2) for x in np.linspace(0.1, 4.0, 24)]:
            leaders, lab = leader(Xn, thr, metric)
            sizes = Counter(lab.tolist())
            share = max(sizes.values()) / len(Xn)
            rows.append({"descriptor": name, "threshold": thr, "shapes": len(leaders),
                         "max_share": round(float(share), 3)})
        print(name, "swept", flush=True)
    (OUT / "descriptor_sweep.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    # المرشحون اللي بيحققوا أول شرطين
    ok = [r for r in rows if 40 <= r["shapes"] <= 150 and r["max_share"] <= 0.20]
    print("candidates", [(r["descriptor"], r["threshold"], r["shapes"], r["max_share"]) for r in ok], flush=True)


if __name__ == "__main__":
    main()
