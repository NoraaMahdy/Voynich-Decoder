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
THRS = [0.040, 0.035, 0.030, 0.025, 0.020]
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
    M = np.array([g["sig"].flatten() for g in glyphs], dtype=bool)
    INK = M.astype(np.float32)
    DT = np.zeros((len(M), SZ * SZ), np.float32)
    for i, row in enumerate(M):
        DT[i] = ndimage.distance_transform_edt(~row.reshape(SZ, SZ)).flatten()
    cnt = INK.sum(axis=1) + 1e-9
    S1 = INK @ DT.T
    D = (S1 / cnt[:, None] + S1.T / cnt[None, :]) / 2 / SZ
    page_of = np.array([g["page"] for g in glyphs])
    print("glyphs", len(glyphs), flush=True)
    out = {"glyphs": len(glyphs), "thresholds": {}}
    for thr in THRS:
        leaders, label = [], np.zeros(len(M), int)
        for i in range(len(M)):
            if leaders:
                j = int(np.argmin(D[i, leaders]))
                if D[i, leaders[j]] <= thr:
                    label[i] = j
                    continue
            leaders.append(i)
            label[i] = len(leaders) - 1
        stab = {}
        for held in PAGES:
            tr = np.where(page_of != held)[0]
            te = np.where(page_of == held)[0]
            if len(te) == 0:
                continue
            led = []
            for i in tr:
                if led:
                    j = int(np.argmin(D[i, led]))
                    if D[i, led[j]] <= thr:
                        continue
                led.append(i)
            sim = D[np.ix_(te, led)]
            known = int((sim.min(axis=1) <= thr).sum())
            stab[held] = (len(te) - known) / len(te)
        by_line = defaultdict(list)
        for i, g in enumerate(glyphs):
            by_line[(g["page"], g["line"])].append(i)
        words = []
        for (page, ln), idxs in by_line.items():
            idxs.sort(key=lambda i: glyphs[i]["box"][0])
            cur = [idxs[0]]; sc = PAGES[page][0]
            for i in idxs[1:]:
                if glyphs[i]["box"][0] - glyphs[cur[-1]]["box"][2] > WORD_GAP_2000 * sc:
                    words.append(tuple(int(label[k]) for k in cur)); cur = [i]
                else:
                    cur.append(i)
            words.append(tuple(int(label[k]) for k in cur))
        types = len(set(words))
        out["thresholds"][f"{thr:.3f}"] = {"shapes": len(leaders), "types": types, "words": len(words),
                                           "novel_share": stab, "novel_max": max(stab.values()),
                                           "novel_mean": float(np.mean(list(stab.values())))}
        print(f"{thr:.3f} shapes {len(leaders)} types {types} novel_max {max(stab.values())*100:.1f}%", flush=True)
    (OUT / "thr_sweep.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
