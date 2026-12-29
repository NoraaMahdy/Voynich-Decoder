import csv, json, sys
from collections import Counter, defaultdict
from pathlib import Path
import numpy as np
from PIL import Image
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
import units_pages as U

OUT = U.OUT
WORD_GAP = 20.0


def main():
    scales = json.loads((U.IMGDIR / "scales.json").read_text(encoding="utf-8"))
    rows = list(csv.DictReader(open(U.ROOT / "prepared" / "component_annotations.csv", encoding="utf-8-sig")))
    by_page = defaultdict(list)
    for r in rows:
        by_page[r["page_id"]].append(r)
    out, tot_old, tot_new = {}, 0, 0
    for page, comps in sorted(by_page.items()):
        cand = [page[1:], page] if page.startswith("f") else [page]
        fname = next((c for c in cand if (U.IMGDIR / f"{c}.jpg").exists()), cand[0])
        img = U.IMGDIR / f"{fname}.jpg"
        old_words = sum(1 for c in comps if c["space_before"].strip().lower() == "true")
        if not img or not img.exists():
            out[page] = {"old_words": old_words, "note": "no image"}
            tot_old += old_words
            continue
        a = np.array(Image.open(img).convert("L")).astype(np.float32)
        h, w = a.shape
        full = scales.get(fname) or {}
        scale = w / full["width"] if full.get("width") else 1.0
        units = U.segment(U.binarise(a))
        lines = defaultdict(list)
        for c in comps:
            lines[c["line_id"]].append(c)
        new_words, new_units = 0, 0
        for lid, cs in lines.items():
            x0 = min(float(c["x"]) for c in cs) * scale
            x1 = max(float(c["x"]) + float(c["width"]) for c in cs) * scale
            y0 = min(float(c["y"]) for c in cs) * scale
            y1 = max(float(c["y"]) + float(c["height"]) for c in cs) * scale
            bu = [u for u in units if u[2] < y1 + 4 and u[3] > y0 - 4
                  and x0 - 10 <= (u[0] + u[1]) / 2 <= x1 + 10]
            if not bu:
                continue
            new_units += len(bu)
            bu.sort(key=lambda u: u[0])
            n = 1
            for p, q in zip(bu, bu[1:]):
                if q[0] - p[1] > WORD_GAP:
                    n += 1
            new_words += n
        out[page] = {"old_words": old_words, "new_words": new_words,
                     "old_components": len(comps), "new_units": new_units,
                     "lines": len(lines), "scale": scale}
        tot_old += old_words
        tot_new += new_words
        print(page, "old", old_words, "new", new_words, "units", new_units, "lines", len(lines))
    out["_total"] = {"old_words": tot_old, "new_words": tot_new}
    (OUT / "oldregions.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("TOTAL old", tot_old, "new", tot_new)


if __name__ == "__main__":
    main()
