import csv, json, sys
from collections import defaultdict
from pathlib import Path
import numpy as np
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
import units_shapes as S
import units_pages as U
import units_learned as L
scales = json.loads((U.IMGDIR/"scales.json").read_text())
bands_all, manual_all = defaultdict(list), defaultdict(list)
for b in csv.DictReader(open(U.BANDS, encoding="utf-8-sig")): bands_all[b["page"]].append(b)
for m in csv.DictReader(open(U.MANUAL, encoding="utf-8-sig")): manual_all[m["page"]].append(m)
recs = {p: L.build(p, scales, bands_all, manual_all) for p in S.PAGES}
Xs = np.vstack([ln["X"] for p in S.PAGES for ln in recs[p]["lines"]])
ys = np.concatenate([ln["y"] for p in S.PAGES for ln in recs[p]["lines"]])
model = L.fit(Xs, ys)
model["thr"] = float(np.quantile(L.predict(model, Xs), 1 - float(ys.mean())))
per = {}
for p in S.PAGES:
    units = L.strips_for(recs[p], model)
    per[p] = [s for s in (S.sig_of(recs[p]["mask"], u) for u in units) if s is not None]
res = {}
for held in S.PAGES:
    train = [s for p in S.PAGES if p != held for s in per[p]]
    M = np.array(train, dtype=bool).astype(np.int16)
    reps = []
    for i in range(len(M)):
        if not reps: reps.append(M[i]); continue
        R = np.array(reps, dtype=np.int16)
        sim = 1 - (np.count_nonzero(R != M[i], axis=1) / 256)
        if sim.max() < 0.85: reps.append(M[i])
    R = np.array(reps, dtype=np.int16)
    H = np.array(per[held], dtype=bool).astype(np.int16)
    sims = 1 - (np.count_nonzero(R[None, :, :] != H[:, None, :], axis=2) / 256)
    known = int((sims.max(axis=1) >= 0.85).sum())
    res[held] = {"units": len(H), "known": known, "novel": len(H)-known,
                 "novel_share": (len(H)-known)/len(H) if len(H) else 0,
                 "train_shapes": len(reps)}
    print(held, "units", len(H), "novel", len(H)-known, f'{(len(H)-known)/len(H)*100:.1f}%', "train shapes", len(reps))
json.dump(res, open(U.ROOT/"results"/"units"/"numbers"/"shape_stability.json","w"), ensure_ascii=False, indent=1)
