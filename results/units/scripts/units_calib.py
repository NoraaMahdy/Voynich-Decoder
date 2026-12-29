import csv, json, sys
from collections import defaultdict, Counter
from pathlib import Path
import numpy as np
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
import units_pages as U, units_learned as L, units_shapes as S
scales = json.loads((U.IMGDIR/"scales.json").read_text())
bands_all, manual_all = defaultdict(list), defaultdict(list)
for b in csv.DictReader(open(U.BANDS, encoding="utf-8-sig")): bands_all[b["page"]].append(b)
for m in csv.DictReader(open(U.MANUAL, encoding="utf-8-sig")): manual_all[m["page"]].append(m)
recs = {p: L.build(p, scales, bands_all, manual_all) for p in S.PAGES}
Xs = np.vstack([ln["X"] for p in S.PAGES for ln in recs[p]["lines"]])
ys = np.concatenate([ln["y"] for p in S.PAGES for ln in recs[p]["lines"]])
model = L.fit(Xs, ys)
base = float(ys.mean())
res = {}
for mult in (1.0, 1.3, 1.6, 2.0):
    tot = Counter(); per = {}
    for p in S.PAGES:
        Pall = L.predict(model, np.vstack([ln["X"] for ln in recs[p]["lines"]]))
        model["thr"] = float(np.quantile(Pall, max(0.0, 1 - base * mult)))
        units = L.strips_for(recs[p], model)
        sc = U.score_page(units, recs[p]["bands"], recs[p]["manual"], text_filter=False)
        per[p] = {"units": len(units), "manual": sc["manual"], "one": sc["one"],
                  "units_per_glyph": sc["units"] / sc["manual"] if sc["manual"] else 0}
        for k in ("manual","units","one","split","miss","extra"): tot[k] += sc[k]
        print(mult, p, "units", len(units), "manual", sc["manual"], "one", sc["one"])
    res[str(mult)] = {"per_page": per, "total": dict(tot), "rate": tot["one"]/tot["manual"],
                      "units_per_glyph": tot["units"]/tot["manual"]}
    print("TOTAL", mult, dict(tot), round(res[str(mult)]["rate"]*100,1), round(res[str(mult)]["units_per_glyph"],2))
json.dump({"prior": base, "results": res}, open("results/units/calib.json","w"), ensure_ascii=False, indent=1)
