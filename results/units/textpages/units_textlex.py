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

PAGES = {"f99v": (2802 / 2000.0, str(ROOT / "data" / "full" / "f99v_full.jpg")),
         "f100r": (2676 / 2000.0, str(ROOT / "data" / "full" / "100r_full.jpg")),
         "f103r": (2688 / 2000.0, str(ROOT / "data" / "full" / "f103r_full.jpg")),
         "f111r": (2622 / 2000.0, str(ROOT / "data" / "full" / "f111r_full.jpg"))}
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
    pages = {}
    all_sigs = []
    for page, (sc, path) in PAGES.items():
        acc, stats, lines = T.run(page, path, sc)
        a = np.array(Image.open(path).convert("L")).astype(np.float32)
        words = []
        by_line = defaultdict(list)
        for r in acc:
            by_line[r["line"]].append(r)
        for ln, rs in by_line.items():
            rs.sort(key=lambda r: r["box"][0])
            cur = [rs[0]]
            for r in rs[1:]:
                if r["box"][0] - cur[-1]["box"][2] > WORD_GAP_2000 * sc:
                    words.append(cur); cur = [r]
                else:
                    cur.append(r)
            words.append(cur)
        pages[page] = {"stats": dict(stats), "lines": len(lines), "accepted": len(acc), "words": len(words)}
        for r in acc:
            s = sig(a, r["box"])
            if s is not None:
                all_sigs.append((page, s, r))
        print(page, "accepted", len(acc), "words", len(words), flush=True)
    M = np.array([s.flatten() for _, s, _ in all_sigs], dtype=bool)
    INK = M.astype(np.float32)
    DT = np.zeros((len(M), SZ * SZ), np.float32)
    for i, row in enumerate(M):
        DT[i] = ndimage.distance_transform_edt(~row.reshape(SZ, SZ)).flatten()
    cnt = INK.sum(axis=1) + 1e-9
    S1 = INK @ DT.T
    D = (S1 / cnt[:, None] + S1.T / cnt[None, :]) / 2 / SZ
    print("matrix", D.shape, flush=True)
    leaders = []
    for i in range(len(M)):
        if leaders:
            j = int(np.argmin(D[i, leaders]))
            if D[i, leaders[j]] <= THR:
                continue
        leaders.append(i)
    print("shapes", len(leaders), flush=True)
    page_of = [p for p, _, _ in all_sigs]
    stab = {}
    for held in PAGES:
        tr = [i for i in range(len(M)) if page_of[i] != held]
        te = [i for i in range(len(M)) if page_of[i] == held]
        if not te:
            continue
        led = []
        for i in tr:
            if led:
                j = int(np.argmin(D[i, led]))
                if D[i, led[j]] <= THR:
                    continue
            led.append(i)
        sim = D[np.ix_(te, led)]
        known = int((sim.min(axis=1) <= THR).sum())
        stab[held] = {"units": len(te), "train_shapes": len(led), "novel": len(te) - known,
                      "novel_share": (len(te) - known) / len(te)}
        print("stab", held, stab[held], flush=True)
    out = {"pages": pages, "glyphs": len(M), "shapes": len(leaders), "threshold": THR, "stability": stab}
    (OUT / "textlex.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("TOTAL glyphs", len(M), "shapes", len(leaders), flush=True)


if __name__ == "__main__":
    main()
