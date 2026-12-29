"""حد الحرف من الحبر: انحدار لوجستي، تحقق leave-one-page-out."""
import csv, json, sys
from collections import Counter, defaultdict
from pathlib import Path
import numpy as np
from PIL import Image
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
import units_pages as U

OUT = U.OUT
FEATS = ["col_norm", "smooth3", "minratio", "gap_run", "dist_ink", "height_norm", "pos"]


def line_matrix(a, mask, x0, x1, y0, y1):
    sub = mask[int(y0):int(y1), int(x0):int(x1)]
    g = a[int(y0):int(y1), int(x0):int(x1)]
    if sub.size == 0:
        return None
    col = sub.sum(axis=0).astype(float)
    hh = max(1.0, sub.shape[0])
    n = len(col)
    smooth = np.convolve(col, np.ones(3) / 3, mode="same")
    mean = max(1.0, col.mean())
    # طول سلسلة الفراغ الحاوية لكل عمود
    gap_run = np.zeros(n)
    i = 0
    while i < n:
        if col[i] == 0:
            j = i
            while j < n and col[j] == 0:
                j += 1
            gap_run[i:j] = j - i
            i = j
        else:
            i += 1
    dist_ink = np.zeros(n)
    i = 0
    while i < n:
        if col[i] > 0:
            dist_ink[i] = 0
            i += 1
        else:
            j = i
            while j < n and col[j] == 0:
                j += 1
            left = i if i == 0 else 0
            for k in range(i, j):
                dl = k - i + 1 if i > 0 else 99
                dr = j - k if j < n else 99
                dist_ink[k] = min(dl, dr)
            i = j
    heights = np.zeros(n)
    for k in range(n):
        ys = np.nonzero(sub[:, k])[0]
        heights[k] = (ys[-1] - ys[0] + 1) if len(ys) else 0
    X = np.column_stack([col / hh, smooth / hh, col / mean, gap_run, dist_ink,
                         heights / hh, np.arange(n) / max(1, n - 1)])
    return X


def build(page, scales, bands_all, manual_all):
    fname = U.FILES[page]
    img = U.IMGDIR / f"{fname}.jpg"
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
    data = []
    for ln, y0, y1 in bands:
        mb = [m for m in manual if int(m["line"]) == ln]
        if not mb:
            continue
        x0 = min(m["x0"] for m in mb) - 10
        x1 = max(m["x1"] for m in mb) + 10
        y0p, y1p = y0 - U.PAD, y1 + U.PAD
        X = line_matrix(a, mask, x0, x1, y0p, y1p)
        if X is None:
            continue
        xs = np.arange(len(X)) + int(x0)
        lab = np.zeros(len(X), int)
        for i, x in enumerate(xs):
            left = any(m["x1"] <= x for m in mb)
            right = any(m["x0"] >= x for m in mb)
            inside = any(m["x0"] <= x <= m["x1"] for m in mb)
            if not inside and left and right:
                lab[i] = 1
        data.append({"page": page, "line": ln, "x0": int(x0), "x1": int(x1),
                     "y0": int(y0p), "y1": int(y1p), "X": X, "y": lab, "mb": mb})
    return {"a": a, "mask": mask, "bands": bands, "manual": manual, "lines": data, "scale": scale}


def fit(X, y, iters=400, lr=0.5):
    mu, sd = X.mean(axis=0), X.std(axis=0) + 1e-9
    Z = (X - mu) / sd
    w = np.zeros(Z.shape[1])
    b = 0.0
    for _ in range(iters):
        p = 1 / (1 + np.exp(-(Z @ w + b)))
        grad = Z.T @ (p - y) / len(y)
        w -= lr * grad
        b -= lr * (p - y).mean()
    return {"mu": mu, "sd": sd, "w": w, "b": b}


def predict(m, X):
    Z = (X - m["mu"]) / m["sd"]
    return 1 / (1 + np.exp(-(Z @ m["w"] + m["b"])))


def strips_for(rec, model):
    """يقطع السطر عند الأعمدة اللي الموديل يقول عليها حد."""
    out = []
    for ln in rec["lines"]:
        p = predict(model, ln["X"])
        cut = p >= model.get("thr", 0.5)
        start = None
        for i, c in enumerate(cut):
            if c and start is not None:
                out.append((ln, start, i))
                start = None
            elif not c and start is None:
                start = i
        if start is not None:
            out.append((ln, start, len(cut)))
    units = []
    for ln, i0, i1 in out:
        x0, x1 = ln["x0"] + i0, ln["x0"] + i1
        sub = rec["mask"][ln["y0"]:ln["y1"], x0:x1]
        if sub.size == 0 or sub.sum() < U.MIN_AREA:
            continue
        ys = np.nonzero(sub.any(axis=1))[0]
        xs = np.nonzero(sub.any(axis=0))[0]
        if len(ys) == 0 or len(xs) == 0:
            continue
        units.append([x0 + int(xs[0]), x0 + int(xs[-1]) + 1,
                      ln["y0"] + int(ys[0]), ln["y0"] + int(ys[-1]) + 1])
    return units


def main():
    scales = json.loads((U.IMGDIR / "scales.json").read_text(encoding="utf-8"))
    bands_all, manual_all = defaultdict(list), defaultdict(list)
    for b in csv.DictReader(open(U.BANDS, encoding="utf-8-sig")):
        bands_all[b["page"]].append(b)
    for m in csv.DictReader(open(U.MANUAL, encoding="utf-8-sig")):
        manual_all[m["page"]].append(m)
    pages = [p for p in ("f2r", "f17r", "f78r", "f100r", "f103r", "f111r")
             if (U.IMGDIR / f"{U.FILES[p]}.jpg").exists()]
    recs = {p: build(p, scales, bands_all, manual_all) for p in pages}
    res, tot = {}, Counter()
    for held in pages:
        Xs = np.vstack([ln["X"] for p in pages if p != held for ln in recs[p]["lines"]])
        ys = np.concatenate([ln["y"] for p in pages if p != held for ln in recs[p]["lines"]])
        model = fit(Xs, ys)
        prior = float(ys.mean())
        Pall = predict(model, np.vstack([ln["X"] for ln in recs[held]["lines"]]))
        thr = float(np.quantile(Pall, 1 - prior))
        model["thr"] = thr
        units = strips_for(recs[held], model)
        sc = U.score_page(units, recs[held]["bands"], recs[held]["manual"], text_filter=False)
        res[held] = {"score": dict(sc), "units_page": len(units),
                     "rate": sc["one"] / sc["manual"] if sc["manual"] else 0,
                     "units_per_glyph": sc["units"] / sc["manual"] if sc["manual"] else 0,
                     "train_lines": len([ln for p in pages if p != held for ln in recs[p]["lines"]]),
                     "train_pos_share": float(ys.mean()), "threshold": float(thr)}
        for k in ("manual", "units", "one", "split", "miss", "extra"):
            tot[k] += sc[k]
        print(held, "one", sc["one"], "miss", sc["miss"], "units/glyph",
              round(res[held]["units_per_glyph"], 2), "rate", round(res[held]["rate"] * 100, 1))
    out = {"model": "logistic regression on column ink features",
           "features": FEATS, "validation": "leave-one-page-out",
           "pages": res, "total": dict(tot),
           "rate": tot["one"] / tot["manual"], "units_per_glyph": tot["units"] / tot["manual"],
           "baseline": {"one": 988, "manual": 1893, "rate": 988 / 1893, "units_per_glyph": 5906 / 1893}}
    (OUT / "learned.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("TOTAL", dict(tot), round(out["rate"] * 100, 1), "units/glyph", round(out["units_per_glyph"], 2))


if __name__ == "__main__":
    main()
