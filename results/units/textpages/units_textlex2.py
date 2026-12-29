import csv, json, sys
from collections import Counter, defaultdict
from pathlib import Path
import numpy as np
from PIL import Image
from scipy import ndimage
sys.path.insert(0, str(Path(__file__).resolve().parent))
import units_textpage as T

ROOT = Path(__file__).resolve().parent
while not (ROOT / "prepared").exists() and ROOT != ROOT.parent:
    ROOT = ROOT.parent
OUT = ROOT / "results" / "units" / "textpages"

# --- داخلية: تحويل الصورة لحبر (Sauvola) وحدود الأشرطة، بدل أي ملف مساعد ---
K = 0.15
BANDS = ROOT / "prepared" / "bands.csv"


def binarise(a, win=25, k=K):
    m = ndimage.uniform_filter(a, win)
    s = np.sqrt(np.maximum(ndimage.uniform_filter(a * a, win) - m * m, 0))
    return a < m * (1 + k * (s / 128.0 - 1))

PAGES = {"f99v": (2802 / 2000.0, str(ROOT / "data" / "full" / "f99v_full.jpg"), "pharmaceutical"),
         "f100r": (2676 / 2000.0, str(ROOT / "data" / "full" / "100r_full.jpg"), "pharmaceutical"),
         "f103r": (2688 / 2000.0, str(ROOT / "data" / "full" / "f103r_full.jpg"), "recipes"),
         "f111r": (2622 / 2000.0, str(ROOT / "data" / "full" / "f111r_full.jpg"), "recipes")}
THR = 0.04
SZ = 32
WORD_GAP_2000 = 20.0


def sig(a, box):
    x0, y0, x1, y1 = [int(v) for v in box]
    crop = a[max(0, y0):y1, max(0, x0):x1]
    if crop.size == 0:
        return None
    g = Image.fromarray(crop.astype(np.uint8)).resize((SZ, SZ), Image.BILINEAR)
    return np.array(g) <= 110


def main():
    glyphs = []
    for page, (sc, path, sec) in PAGES.items():
        acc, stats, lines = T.run(page, path, sc)
        a = np.array(Image.open(path).convert("L")).astype(np.float32)
        for r in acc:
            s = sig(a, r["box"])
            if s is not None:
                glyphs.append({"page": page, "section": sec, "sig": s, "box": r["box"], "line": r["line"]})
        print(page, len(acc), flush=True)
    M = np.array([g["sig"].flatten() for g in glyphs], dtype=bool)
    INK = M.astype(np.float32)
    DT = np.zeros((len(M), SZ * SZ), np.float32)
    for i, row in enumerate(M):
        DT[i] = ndimage.distance_transform_edt(~row.reshape(SZ, SZ)).flatten()
    cnt = INK.sum(axis=1) + 1e-9
    S1 = INK @ DT.T
    D = (S1 / cnt[:, None] + S1.T / cnt[None, :]) / 2 / SZ
    leaders = []
    label = np.zeros(len(M), int)
    for i in range(len(M)):
        if leaders:
            j = int(np.argmin(D[i, leaders]))
            if D[i, leaders[j]] <= THR:
                label[i] = j
                continue
        leaders.append(i)
        label[i] = len(leaders) - 1
    print("shapes", len(leaders), flush=True)
    by_page_line = defaultdict(list)
    for i, g in enumerate(glyphs):
        by_page_line[(g["page"], g["line"])].append(i)
    words = []
    for (page, ln), idxs in by_page_line.items():
        idxs.sort(key=lambda i: glyphs[i]["box"][0])
        cur = [idxs[0]]
        sc = PAGES[page][0]
        for i in idxs[1:]:
            if glyphs[i]["box"][0] - glyphs[cur[-1]]["box"][2] > WORD_GAP_2000 * sc:
                words.append((tuple(int(label[k]) for k in cur), glyphs[cur[0]]["section"], page))
                cur = [i]
            else:
                cur.append(i)
        words.append((tuple(int(label[k]) for k in cur), glyphs[cur[0]]["section"], page))
    types = Counter(w for w, _, _ in words)
    hapax = sum(1 for v in types.values() if v == 1)
    secs = defaultdict(set)
    for w, sec, _ in words:
        secs[w].add(sec)
    cross = [w for w, s in secs.items() if len(s) > 1]
    cross_tokens = sum(types[w] for w in cross)
    out = {"glyphs": len(glyphs), "shapes": len(leaders), "words": len(words),
           "types": len(types), "hapax": hapax, "cross_section": len(cross),
           "cross_share_tokens": cross_tokens / len(words) if words else 0,
           "old": {"words": 3544, "types": 2239, "cross": 116},
           "per_page": {p: sum(1 for w, _, pg in words if pg == p) for p in PAGES},
           "threshold": THR, "word_gap_2000": WORD_GAP_2000}
    (OUT / "textlexicon.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in out.items() if k != "per_page"}, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
