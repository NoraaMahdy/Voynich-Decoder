"""حد الحرف من توزيع عرض الفجوات في كل صفحة (تعريف مكتوب، بدون تظبيط لكل سطر)."""
import csv, json, sys
from collections import Counter, defaultdict
from pathlib import Path
import numpy as np
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
import units_pages as U, units_learned as L, units_shapes as S

def gap_widths(mask, y0, y1, x0, x1):
    sub = mask[int(y0):int(y1), int(x0):int(x1)]
    if sub.size == 0: return []
    col = sub.any(axis=0)
    out, i, n = [], 0, len(col)
    while i < n:
        if not col[i]:
            j = i
            while j < n and not col[j]: j += 1
            if i > 0 and j < n: out.append(j - i)
            i = j
        else: i += 1
    return out

def page_threshold(all_gaps):
    if not all_gaps: return None, "no_gaps"
    mx = max(all_gaps)
    hist = np.zeros(mx + 1)
    for g in all_gaps: hist[g] += 1
    sm = np.convolve(hist, np.ones(3) / 3, mode="same")
    peaks = [i for i in range(1, len(sm) - 1) if sm[i] >= sm[i-1] and sm[i] > sm[i+1] and sm[i] >= 0.05 * sm.max()]
    if len(peaks) < 2: return None, f"one_peak({len(peaks)})"
    p1, p2 = peaks[0], peaks[1]
    if sm[p2] < 0.10 * sm[p1]: return None, "single_dominant_peak"
    return (p1 + p2) / 2.0, f"peaks {p1},{p2}"

def strips(mask, y0, y1, x0, x1, thr):
    sub = mask[int(y0):int(y1), int(x0):int(x1)]
    if sub.size == 0: return []
    col = sub.any(axis=0); n = len(col)
    cuts = []; i = 0
    while i < n:
        if not col[i]:
            j = i
            while j < n and not col[j]: j += 1
            if i > 0 and j < n and (j - i) >= thr: cuts.append((i, j))
            i = j
        else: i += 1
    bounds = [0] + [c[0] for c in cuts] + [n]
    out = []
    for a, b in zip(bounds, bounds[1:]):
        seg = sub[:, a:b]
        if seg.sum() < U.MIN_AREA: continue
        xs = np.nonzero(seg.any(axis=0))[0]; ys = np.nonzero(seg.any(axis=1))[0]
        if len(xs) == 0 or len(ys) == 0: continue
        out.append([int(x0)+a+int(xs[0]), int(x0)+a+int(xs[-1])+1, int(y0)+int(ys[0]), int(y0)+int(ys[-1])+1])
    return out

def main():
    scales = json.loads((U.IMGDIR/"scales.json").read_text())
    bands_all, manual_all = defaultdict(list), defaultdict(list)
    for b in csv.DictReader(open(U.BANDS, encoding="utf-8-sig")): bands_all[b["page"]].append(b)
    for m in csv.DictReader(open(U.MANUAL, encoding="utf-8-sig")): manual_all[m["page"]].append(m)
    recs = {p: L.build(p, scales, bands_all, manual_all) for p in S.PAGES}
    tot = Counter(); per = {}
    for p in S.PAGES:
        r = recs[p]; gaps = []
        for ln in r["lines"]:
            gaps += gap_widths(r["mask"], ln["y0"], ln["y1"], ln["x0"], ln["x1"])
        thr, note = page_threshold(gaps)
        if thr is None:
            per[p] = {"calibratable": False, "note": note, "gaps": len(gaps)}
            print(p, "NOT CALIBRATABLE", note); continue
        units = []
        for ln in r["lines"]:
            units += strips(r["mask"], ln["y0"], ln["y1"], ln["x0"], ln["x1"], thr)
        sc = U.score_page(units, r["bands"], r["manual"], text_filter=False)
        per[p] = {"calibratable": True, "threshold_px": thr, "note": note, "units": len(units),
                  "manual": sc["manual"], "one": sc["one"],
                  "units_per_glyph": sc["units"]/sc["manual"] if sc["manual"] else 0,
                  "extra": sc["extra"]}
        for k in ("manual","units","one","split","miss","extra"): tot[k] += sc[k]
        print(p, "thr", round(thr,1), note, "units", len(units), "manual", sc["manual"], "one", sc["one"], f'{sc["units"]/sc["manual"]:.2f}/glyph')
    out = {"rule": "page-level gap-width histogram; threshold = midpoint of first two peaks; <2 peaks => not calibratable",
           "pages": per, "total": dict(tot),
           "rate": tot["one"]/tot["manual"] if tot["manual"] else 0,
           "units_per_glyph": tot["units"]/tot["manual"] if tot["manual"] else 0}
    json.dump(out, open("results/units/gaprule.json","w"), ensure_ascii=False, indent=1)
    print("TOTAL", dict(tot), round(out["rate"]*100,1), round(out["units_per_glyph"],2))

if __name__ == "__main__": main()
