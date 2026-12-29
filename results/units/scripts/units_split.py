import csv, json, sys
from collections import Counter, defaultdict
from pathlib import Path
import numpy as np
from PIL import Image
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
import units_pages as U

OUT = U.OUT
RATIOS = [1.6, 1.4, 1.2, 1.0]
OVL = 0.3


def merge_units(units, gap_max, ovl=OVL, wmax=None):
    us = [list(u) for u in units]
    us.sort(key=lambda u: u[0])
    out = []
    for u in us:
        if out:
            v = out[-1]
            g = u[0] - v[1]
            ov = min(u[3], v[3]) - max(u[2], v[2])
            hmin = min(u[3] - u[2], v[3] - v[2])
            if (g <= gap_max and hmin > 0 and ov / hmin >= ovl
                    and (wmax is None or max(u[1], v[1]) - min(u[0], v[0]) <= wmax)):
                v[1] = max(v[1], u[1])
                v[2] = min(v[2], u[2])
                v[3] = max(v[3], u[3])
                continue
        out.append(u)
    return out


def main():
    scales = json.loads((U.IMGDIR / "scales.json").read_text(encoding="utf-8"))
    bands_all, manual_all = defaultdict(list), defaultdict(list)
    for b in csv.DictReader(open(U.BANDS, encoding="utf-8-sig")):
        bands_all[b["page"]].append(b)
    for m in csv.DictReader(open(U.MANUAL, encoding="utf-8-sig")):
        manual_all[m["page"]].append(m)
    tot = {g: Counter() for g in RATIOS}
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
        rec = {}
        for g in RATIOS:
            U.SPLIT_RATIO = g
            mu = U.segment(mask)
            sc = U.score_page(mu, bands, manual, text_filter=False)
            rec[g] = {"units_page": len(mu), "units_per_glyph": sc["units"] / sc["manual"] if sc["manual"] else 0, "one": sc["one"], "extras": sc["extra"],
                      "miss": sc["miss"], "split": sc["split"]}
            for k in ("manual", "units", "one", "split", "miss", "extra"):
                tot[g][k] += sc[k]
            print(page, "split", g, "units", len(mu), "one", sc["one"], "extras", sc["extra"])
        pages[page] = rec
    out = {"split_ratio": RATIOS,
           "pages": pages, "totals": {}}
    for g in RATIOS:
        out["totals"][g] = dict(tot[g])
        out["totals"][g]["rate"] = tot[g]["one"] / tot[g]["manual"]
        print("TOTAL split", g, dict(tot[g]), round(out["totals"][g]["rate"] * 100, 1))
    (OUT / "split_sweep.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
