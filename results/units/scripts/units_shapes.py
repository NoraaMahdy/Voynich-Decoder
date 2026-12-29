"""مخزون الأشكال + معجم على الوحدات الجديدة، من أمر واحد."""
import csv, json, sys
from collections import Counter, defaultdict
from pathlib import Path
import numpy as np
from PIL import Image
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
import units_pages as U
import units_learned as L

OUT = U.OUT
PAGES = ["f2r", "f17r", "f78r", "f100r", "f103r", "f111r"]
SIG = 16
THRESHOLDS = [0.80, 0.85, 0.90]
WORD_GAP = 20.0
OLD = {"tokens": 3544, "types": 2239, "cross": 116, "shapes": 159}


def section(p):
    n = int("".join(ch for ch in p.split("f")[1] if ch.isdigit()))
    if n <= 66:
        return "botanical"
    if n <= 73:
        return "astronomical"
    if n <= 84:
        return "balneological"
    if n <= 86:
        return "foldout"
    if n <= 102:
        return "pharmaceutical"
    return "recipes"


def sig_of(mask, u):
    sub = mask[u[2]:u[3], u[0]:u[1]]
    if sub.size == 0:
        return None
    img = Image.fromarray((sub * 255).astype(np.uint8)).resize((SIG, SIG), Image.BILINEAR)
    return (np.array(img) > 110).flatten()


def words_of(units):
    if not units:
        return []
    hs = sorted(u[3] - u[2] for u in units)
    med = hs[len(hs) // 2] or 30
    order = sorted(range(len(units)), key=lambda i: ((units[i][2] + units[i][3]) / 2, units[i][0]))
    lines, cur = [], [order[0]]
    for idx in order[1:]:
        cy = (units[idx][2] + units[idx][3]) / 2
        last = (units[cur[-1]][2] + units[cur[-1]][3]) / 2
        if cy - last <= 0.6 * med:
            cur.append(idx)
        else:
            lines.append(cur)
            cur = [idx]
    lines.append(cur)
    out = []
    for ln in lines:
        ln = sorted(ln, key=lambda i: units[i][0])
        w = [ln[0]]
        for a, b in zip(ln, ln[1:]):
            if units[b][0] - units[a][1] > WORD_GAP:
                out.append(w)
                w = [b]
            else:
                w.append(b)
        out.append(w)
    return out


def main():
    scales = json.loads((U.IMGDIR / "scales.json").read_text(encoding="utf-8"))
    bands_all, manual_all = defaultdict(list), defaultdict(list)
    for b in csv.DictReader(open(U.BANDS, encoding="utf-8-sig")):
        bands_all[b["page"]].append(b)
    for m in csv.DictReader(open(U.MANUAL, encoding="utf-8-sig")):
        manual_all[m["page"]].append(m)
    recs = {p: L.build(p, scales, bands_all, manual_all) for p in PAGES}
    Xs = np.vstack([ln["X"] for p in PAGES for ln in recs[p]["lines"]])
    ys = np.concatenate([ln["y"] for p in PAGES for ln in recs[p]["lines"]])
    model = L.fit(Xs, ys)
    Pall = L.predict(model, Xs)
    model["thr"] = float(np.quantile(Pall, 1 - float(ys.mean())))

    per_page, sigs, all_units = {}, [], []
    for p in PAGES:
        units = L.strips_for(recs[p], model)
        per_page[p] = {"units": len(units)}
        for u in units:
            s = sig_of(recs[p]["mask"], u)
            if s is not None:
                sigs.append(s)
                all_units.append((p, u))
    M = np.array(sigs, dtype=bool).astype(np.int16)
    print("units", len(all_units))

    counts = {}
    for th in THRESHOLDS:
        reps, lab = [], []
        for i in range(len(M)):
            if not reps:
                reps.append(M[i]); lab.append(0); continue
            R = np.array(reps, dtype=np.int16)
            sim = 1 - (np.count_nonzero(R != M[i], axis=1) / SIG / SIG)
            j = int(np.argmax(sim))
            if sim[j] >= th:
                lab.append(j)
            else:
                reps.append(M[i]); lab.append(len(reps) - 1)
        counts[th] = len(reps)
        if abs(th - 0.85) < 1e-9:
            labels = lab
    print("shapes", counts)

    # المعجم: كلمة = وحدات بينها فجوة ≤ 20px، والشكل = معرّف المجموعة عند 0.85
    tokens, page_tokens = [], {}
    for p in PAGES:
        units = L.strips_for(recs[p], model)
        ws = words_of(units)
        page_tokens[p] = len(ws)
        tokens.extend([tuple(w) for w in ws])
    types = Counter(tokens)
    hapax = sum(1 for w, c in types.items() if c == 1)
    word_secs = defaultdict(set)
    idx = 0
    for p in PAGES:
        n = page_tokens[p]
        for w in tokens[idx:idx + n]:
            word_secs[w].add(section(p))
        idx += n
    cross = [w for w, s in word_secs.items() if len(s) > 1]
    cross_tokens = sum(types[w] for w in cross)

    N = {"units_total": len(all_units), "shapes": {str(k): v for k, v in counts.items()},
         "shapes_old": OLD["shapes"], "per_page": per_page,
         "lexicon": {"tokens": len(tokens), "types": len(types), "hapax": hapax,
                     "cross": len(cross),
                     "cross_share_tokens": cross_tokens / len(tokens) if tokens else 0},
         "old": OLD, "word_gap": WORD_GAP, "pages": PAGES,
         "model": "learned column-boundary split (leave-one-page-in), 20px word gaps"}
    (OUT / "shapes_lexicon.json").write_text(json.dumps(N, ensure_ascii=False, indent=1), encoding="utf-8")

    rows = [["عدد الكلمات", OLD["tokens"], len(tokens), f'{len(tokens)-OLD["tokens"]:+d}'],
            ["الكلمات المختلفة", OLD["types"], len(types), f'{len(types)-OLD["types"]:+d}'],
            ["ظهرت مرة واحدة", "—", hapax, "—"],
            ["العابرة للأقسام", OLD["cross"], len(cross), f'{len(cross)-OLD["cross"]:+d}'],
            ["مخزون الأشكال", OLD["shapes"], counts[0.85], f'{counts[0.85]-OLD["shapes"]:+d}'],
            ["الصفحات", "12", len(PAGES), f'{len(PAGES)-12:+d}']]
    md = ["# مخزون الأشكال والمعجم على الوحدات الجديدة", "",
          "الأمر: `python3 scripts/units_shapes.py` → `results/units/shapes_lexicon.json`.", "",
          "## مخزون الأشكال", "",
          "| عتبة التشابه | عدد الأشكال |", "|---|---|"]
    for th in THRESHOLDS:
        md.append(f'| {th:.2f} | {counts[th]} |')
    md += ["", f'القديم: {OLD["shapes"]} نوع على ١٢ صفحة. الجديد على {len(PAGES)} صفحات و{len(all_units)} وحدة.', "",
           "## المقارنة", "", "| الرقم | القديم | الجديد | الفرق |", "|---|---|---|---|"]
    md += [f'| {r[0]} | {r[1]} | {r[2]} | {r[3]} |' for r in rows]
    md += ["", f'الفرق في عدد الصفحات: القديم ١٢ والجديد {len(PAGES)}، فالفرق في الكلمات لازم يقرأ مع الفرق ده.', ""]
    Path(OUT / "report_shapes.md").write_text("\n".join(md), encoding="utf-8")
    Path(OUT / "report_shapes.html").write_text(U.md_to_html("\n".join(md)), encoding="utf-8")
    print("LEX", len(tokens), len(types), len(cross))


if __name__ == "__main__":
    main()
