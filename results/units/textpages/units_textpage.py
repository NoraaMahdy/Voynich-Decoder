import csv, json, sys
from pathlib import Path
from collections import defaultdict
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage
sys.path.insert(0, str(Path(__file__).resolve().parent))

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

MIN_AREA = 40
MIN_PITCH_FRAC = 0.020
PEAK_FRAC = 0.18


def lines_from_image(mask, x0, x1):
    prof = mask[:, x0:x1].sum(axis=1).astype(float)
    sm = np.convolve(prof, np.ones(5) / 5, mode="same")
    min_pitch = int(mask.shape[0] * MIN_PITCH_FRAC)
    thr = sm.max() * PEAK_FRAC
    peaks = []
    for i in range(2, len(sm) - 2):
        if sm[i] >= sm[i-1] and sm[i] > sm[i+1] and sm[i] >= thr:
            if peaks and i - peaks[-1] < min_pitch:
                if sm[i] > sm[peaks[-1]]:
                    peaks[-1] = i
            else:
                peaks.append(i)
    bounds = [0]
    for a, b in zip(peaks, peaks[1:]):
        bounds.append(a + int(np.argmin(sm[a:b+1])))
    bounds.append(len(sm) - 1)
    return [{"peak": p, "ytop": bounds[i], "ybot": bounds[i+1]} for i, p in enumerate(peaks)]


def run(page, img_path, scale):
    a = np.array(Image.open(img_path).convert("L")).astype(np.float32)
    h, w = a.shape
    mask = binarise(a)
    xs0, xs1 = [], []
    for b in csv.DictReader(open(BANDS, encoding="utf-8-sig")):
        if b["page"] == page and str(b.get("x0", "")).strip():
            xs0.append(int(float(b["x0"]) * scale)); xs1.append(int(float(b["x1"]) * scale))
    x0, x1 = (min(xs0), max(xs1)) if xs0 else (int(0.1 * w), int(0.9 * w))
    lines = lines_from_image(mask, x0, x1)
    lab, n = ndimage.label(mask, structure=np.ones((3, 3)))
    objs = ndimage.find_objects(lab)
    comps = []
    for i, sl in enumerate(objs, 1):
        if sl is None:
            continue
        sub = lab[sl] == i
        if int(sub.sum()) < MIN_AREA:
            continue
        ys, xs = np.nonzero(sub)
        bw = sl[1].stop - sl[1].start; bh = sl[0].stop - sl[0].start
        fill = int(sub.sum()) / max(1, bw * bh)
        mean_g = float(a[sl][sub].mean())
        comps.append({"x0": sl[1].start, "x1": sl[1].stop, "y0": sl[0].start, "y1": sl[0].stop,
                      "cx": sl[1].start + xs.mean(), "cy": sl[0].start + ys.mean(),
                      "fill": fill, "mean_g": mean_g})
    if comps:
        gh = float(np.median([c["y1"] - c["y0"] for c in comps]))
        comps = [c for c in comps if (c["y1"] - c["y0"]) <= 3 * gh]
    line_of = {}
    for ci, c in enumerate(comps):
        for li, L in enumerate(lines):
            if L["ytop"] <= c["cy"] <= L["ybot"]:
                line_of[ci] = li
                break
    stats = defaultdict(int)
    accepted = []
    med = {}
    for li in range(len(lines)):
        hs = [comps[ci]["y1"] - comps[ci]["y0"] for ci in line_of if line_of[ci] == li]
        if hs:
            med[li] = float(np.median(hs))
    for ci, c in enumerate(comps):
        stats["components"] += 1
        if ci not in line_of:
            stats["no_line"] += 1
            continue
        li = line_of[ci]; L = lines[li]
        ch, cw = c["y1"] - c["y0"], c["x1"] - c["x0"]
        m = med.get(li, 0)
        if not m or not (0.5 * m <= ch <= 1.5 * m):
            stats["height"] += 1
            continue
        if not (0.3 * ch <= cw <= 1.2 * ch):
            stats["aspect"] += 1
            continue
        if c.get("fill", 0) > 0.8 or c.get("mean_g", 255) < 50:
            stats["solid_or_black"] += 1
            continue
        if c["x0"] <= 2 or c["y0"] <= 2 or c["x1"] >= w - 2 or c["y1"] >= h - 2:
            stats["image_border"] += 1
            continue
        if c["y0"] <= L["ytop"] + 1 or c["y1"] >= L["ybot"] - 1:
            stats["touches_line"] += 1
            continue
        stats["accepted"] += 1
        accepted.append({"line": li, "peak": L["peak"],
                         "box": [c["x0"] - 3, c["y0"] - 3, c["x1"] + 3, c["y1"] + 3]})
    print(page, dict(stats), "lines", len(lines), flush=True)
    return accepted, stats, lines


def sheet(accepted, img_path, out_path, n=100):
    im = Image.open(img_path).convert("RGB")
    sel = accepted[:n]
    cw, chh, cols = 150, 190, 10
    rows = max(1, (len(sel) + cols - 1) // cols)
    s = Image.new("RGB", (cols * cw, rows * chh + 28), "white")
    d = ImageDraw.Draw(s)
    d.text((6, 6), f"{out_path.split('/')[-1]} - {len(sel)} accepted", fill="black")
    for i, r in enumerate(sel):
        x0, y0, x1, y1 = r["box"]
        c = im.crop((x0, y0, x1, y1))
        c = c.resize((c.width * 4, c.height * 4), Image.NEAREST)
        if c.width > cw - 6:
            c = c.crop((0, 0, cw - 6, c.height))
        if c.height > chh - 24:
            c = c.crop((0, 0, c.width, chh - 24))
        rr, cc = divmod(i, cols)
        px, py = cc * cw + 3, 28 + rr * chh + 3
        s.paste(c, (px, py))
        d.text((px, py + chh - 22), f"{i+1}. L{r['line']}", fill="black")
    s.save(out_path)
    print("sheet", out_path, s.size, len(sel), flush=True)


def main():
    for page, path, sc in [("f103r", str(ROOT / "data" / "full" / "f103r_full.jpg"), 2688 / 2000.0),
                           ("f111r", str(ROOT / "data" / "full" / "f111r_full.jpg"), 2622 / 2000.0)]:
        acc, stats, lines = run(page, path, sc)
        json.dump({"page": page, "stats": dict(stats), "lines": len(lines), "accepted": acc[:300]},
                  open(f"{OUT}/textpage_{page}.json", "w"), ensure_ascii=False, indent=1)
        sheet(acc, path, f"{OUT}/sheet_text_{page}.png", 100)


if __name__ == "__main__":
    main()
