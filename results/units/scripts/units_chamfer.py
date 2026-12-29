"""مخزون الأشكال بمقياس القديم نفسه: قصاصة 64×64، تصغير 32×32، chamfer متناظرة، عنقدة قائد 0.04."""
import csv, json, sys
from collections import defaultdict
from pathlib import Path
import numpy as np
from PIL import Image
from scipy import ndimage
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
import units_pages as U
import units_learned as L
import units_shapes as S

OUT = U.OUT
THR = 0.04
SZ = 32


def crop32(mask, u):
    sub = mask[u[2]:u[3], u[0]:u[1]]
    if sub.size == 0:
        return None
    img = Image.fromarray((sub * 255).astype(np.uint8)).resize((SZ, SZ), Image.BILINEAR)
    return np.array(img) > 110


def main():
    scales = json.loads((U.IMGDIR / "scales.json").read_text(encoding="utf-8"))
    bands_all, manual_all = defaultdict(list), defaultdict(list)
    for b in csv.DictReader(open(U.BANDS, encoding="utf-8-sig")):
        bands_all[b["page"]].append(b)
    for m in csv.DictReader(open(U.MANUAL, encoding="utf-8-sig")):
        manual_all[m["page"]].append(m)
    recs = {p: L.build(p, scales, bands_all, manual_all) for p in S.PAGES}
    Xs = np.vstack([ln["X"] for p in S.PAGES for ln in recs[p]["lines"]])
    ys = np.concatenate([ln["y"] for p in S.PAGES for ln in recs[p]["lines"]])
    model = L.fit(Xs, ys)
    model["thr"] = float(np.quantile(L.predict(model, Xs), 1 - float(ys.mean())))

    page_units, page_img, page_counts = {}, {}, {}
    for p in S.PAGES:
        units = L.strips_for(recs[p], model)
        crops = [crop32(recs[p]["mask"], u) for u in units]
        keep = [(u, c) for u, c in zip(units, crops) if c is not None]
        page_units[p] = [u for u, _ in keep]
        page_img[p] = [c for _, c in keep]
        page_counts[p] = len(keep)
    all_img = [c for p in S.PAGES for c in page_img[p]]
    page_of = [p for p in S.PAGES for _ in page_img[p]]
    print("units", {p: page_counts[p] for p in S.PAGES}, "total", len(all_img))

    def chamfer_matrix(imgs):
        A = np.array([c.flatten() for c in imgs], dtype=bool)
        INK = A.astype(np.float32)
        n = len(imgs)
        DT = np.zeros((n, SZ * SZ), np.float32)
        for i, c in enumerate(imgs):
            DT[i] = ndimage.distance_transform_edt(~c).flatten()
        S1 = INK @ DT.T                      # مجموع dt_j عند حبر i
        cnt = INK.sum(axis=1) + 1e-9
        T1 = S1 / cnt[:, None]
        T2 = S1.T / cnt[None, :]
        return (T1 + T2) / 2 / SZ

    D = chamfer_matrix(all_img)
    # عنقدة قائد على كل الوحدات
    leaders, lab = [], []
    for i in range(len(all_img)):
        if leaders:
            j = int(np.argmin(D[i, leaders]))
            if D[i, leaders[j]] <= THR:
                lab.append(j)
                continue
        leaders.append(i)
        lab.append(len(leaders) - 1)
    print("shapes_all", len(leaders))

    # الثبات: قادة من ٥ صفحات، اختبر السادسة
    stab = {}
    for held in S.PAGES:
        idx_tr = [i for i in range(len(all_img)) if page_of[i] != held]
        idx_te = [i for i in range(len(all_img)) if page_of[i] == held]
        led = []
        for i in idx_tr:
            if led:
                j = int(np.argmin(D[i, led]))
                if D[i, led[j]] <= THR:
                    continue
            led.append(i)
        sim = D[np.ix_(idx_te, led)]
        known = int((sim.min(axis=1) <= THR).sum())
        stab[held] = {"units": len(idx_te), "train_shapes": len(led), "known": known,
                      "novel": len(idx_te) - known,
                      "novel_share": (len(idx_te) - known) / len(idx_te) if idx_te else 0}
        print(held, "units", len(idx_te), "train shapes", len(led),
              "novel", len(idx_te) - known, f'{(len(idx_te)-known)/len(idx_te)*100:.1f}%')

    out = {"metric": "64x64 crop -> 32x32, symmetric chamfer /32, leader clustering, threshold 0.04",
           "threshold": THR, "units_total": len(all_img), "shapes_all": len(leaders),
           "shapes_old": 159, "old_units": 12884, "pages": S.PAGES,
           "units_per_page": page_counts, "stability": stab}
    (OUT / "chamfer_shapes.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("SHAPES", len(leaders), "vs old 159")


if __name__ == "__main__":
    main()
