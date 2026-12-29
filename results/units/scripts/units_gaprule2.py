"""نفس قاعدة الفجوات لكن على وحدات مدموجة أولاً (فجوة <=2px وتداخل رأسي)."""
import csv, json, sys
from collections import Counter, defaultdict
from pathlib import Path
import numpy as np
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
import units_pages as U, units_learned as L, units_shapes as S
import units_gaprule as G

def merge2(units, gap_max=2.0, ovl=0.3, wmax=None):
    us = [list(u) for u in units]; us.sort(key=lambda u: u[0]); out = []
    for u in us:
        if out:
            v = out[-1]
            g = u[0] - v[1]
            ov = min(u[3], v[3]) - max(u[2], v[2])
            hmin = min(u[3]-u[2], v[3]-v[2])
            if (g <= gap_max and hmin > 0 and ov/hmin >= ovl
                    and (wmax is None or max(u[1], v[1]) - min(u[0], v[0]) <= wmax)):
                v[1] = max(v[1], u[1]); v[2] = min(v[2], u[2]); v[3] = max(v[3], u[3]); continue
        out.append(u)
    return out

def main():
    scales = json.loads((U.IMGDIR/"scales.json").read_text())
    bands_all, manual_all = defaultdict(list), defaultdict(list)
    for b in csv.DictReader(open(U.BANDS, encoding="utf-8-sig")): bands_all[b["page"]].append(b)
    for m in csv.DictReader(open(U.MANUAL, encoding="utf-8-sig")): manual_all[m["page"]].append(m)
    recs = {p: L.build(p, scales, bands_all, manual_all) for p in S.PAGES}
    tot = Counter(); per = {}
    for p in S.PAGES:
        r = recs[p]
        raw = U.segment(r["mask"])
        ws = sorted(u[1]-u[0] for u in raw)
        wmax = 1.6*ws[len(ws)//2] if ws else None
        mu = merge2(raw, wmax=wmax)
        gaps = []
        for ln in r["lines"]:
            bu = [u for u in mu if u[2] < ln["y1"] and u[3] > ln["y0"] and ln["x0"] <= (u[0]+u[1])/2 <= ln["x1"]]
            bu.sort(key=lambda u: u[0])
            for a, b in zip(bu, bu[1:]):
                g = b[0] - a[1]
                if g > 0: gaps.append(g)
        thr, note = G.page_threshold(gaps)
        if thr is None:
            per[p] = {"calibratable": False, "note": note, "gaps": len(gaps), "merged_units": len(mu)}
            print(p, "NOT CALIBRATABLE", note, "merged", len(mu)); continue
        units = []
        for ln in r["lines"]:
            bu = [u for u in mu if u[2] < ln["y1"] and u[3] > ln["y0"] and ln["x0"] <= (u[0]+u[1])/2 <= ln["x1"]]
            bu.sort(key=lambda u: u[0])
            cur = None
            for u in bu:
                if cur is None:
                    cur = list(u); continue
                if u[0] - cur[1] >= thr:
                    units.append(cur); cur = list(u)
                else:
                    cur[1] = max(cur[1], u[1]); cur[2] = min(cur[2], u[2]); cur[3] = max(cur[3], u[3])
            if cur: units.append(cur)
        sc = U.score_page(units, r["bands"], r["manual"], text_filter=False)
        per[p] = {"calibratable": True, "threshold_px": thr, "note": note, "merged_units": len(mu),
                  "units": len(units), "manual": sc["manual"], "one": sc["one"],
                  "units_per_glyph": sc["units"]/sc["manual"] if sc["manual"] else 0, "extra": sc["extra"]}
        for k in ("manual","units","one","split","miss","extra"): tot[k] += sc[k]
        print(p, "thr", round(thr,1), note, "merged", len(mu), "units", len(units), "manual", sc["manual"], "one", sc["one"], f'{sc["units"]/sc["manual"]:.2f}/glyph')
    out = {"rule": "merge fragments (gap<=2px, vertical overlap>=30%), then page gap-width histogram, threshold = midpoint of first two peaks",
           "pages": per, "total": dict(tot),
           "rate": tot["one"]/tot["manual"] if tot["manual"] else 0,
           "units_per_glyph": tot["units"]/tot["manual"] if tot["manual"] else 0}
    json.dump(out, open("results/units/gaprule2.json","w"), ensure_ascii=False, indent=1)
    print("TOTAL", dict(tot), round(out["rate"]*100,1), round(out["units_per_glyph"],2))

if __name__ == "__main__": main()
