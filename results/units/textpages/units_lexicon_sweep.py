#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""مسح عتبة chamfer على الصفحات النصية التسع بنفس قاعدة الوحدة."""
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

sys.path.insert(0, str(Path(__file__).resolve().parent))
import units_textpage as T
from units_lexicon_v2 import PAGES, sig, SZ, WORD_GAP_2000

ROOT = Path(__file__).resolve().parent
while not (ROOT / "prepared").exists() and ROOT != ROOT.parent:
    ROOT = ROOT.parent
OUT = ROOT / "results" / "units" / "textpages"


def load():
    glyphs = []
    for page, fullw, sec, fn in PAGES:
        p = ROOT / "data" / "full" / fn
        if not p.exists():
            continue
        acc, stats, _ = T.run(page, str(p), fullw / 2000.0)
        a = np.array(Image.open(p).convert("L")).astype(np.float32)
        for r in acc:
            s = sig(a, r["box"])
            if s is None:
                continue
            glyphs.append({"page": page, "section": sec, "sig": s, "box": r["box"], "line": r["line"]})
    return glyphs


def main():
    glyphs = load()
    M = np.array([g["sig"].flatten() for g in glyphs], dtype=bool)
    INK = M.astype(np.float32)
    DT = np.zeros((len(M), SZ * SZ), np.float32)
    for i, row in enumerate(M):
        DT[i] = ndimage.distance_transform_edt(~row.reshape(SZ, SZ)).flatten()
    cnt = INK.sum(axis=1) + 1e-9
    S1 = INK @ DT.T
    D = (S1 / cnt[:, None] + S1.T / cnt[None, :]) / 2 / SZ
    page_of = np.array([g["page"] for g in glyphs])
    gaps = {page: fullw / 2000.0 for page, fullw, _, _ in PAGES}
    res = []
    thrs = [float(x) for x in sys.argv[1:]] or [0.040, 0.035, 0.030, 0.025, 0.020]
    for THR in thrs:
        leaders, label = [], np.zeros(len(M), int)
        for i in range(len(M)):
            if leaders:
                j = int(np.argmin(D[i, leaders]))
                if D[i, leaders[j]] <= THR:
                    label[i] = j
                    continue
            leaders.append(i)
            label[i] = len(leaders) - 1
        stab = {}
        for page, _, _, _ in PAGES:
            te = np.where(page_of == page)[0]
            if not len(te):
                continue
            tr = np.where(page_of != page)[0]
            led = []
            for i in tr:
                if led:
                    j = int(np.argmin(D[i, led]))
                    if D[i, led[j]] <= THR:
                        continue
                led.append(i)
            known = int((D[np.ix_(te, led)].min(axis=1) <= THR).sum())
            stab[page] = (len(te) - known) / len(te)
        by_line = defaultdict(list)
        for i, g in enumerate(glyphs):
            by_line[(g["page"], g["line"])].append(i)
        words = []
        for (page, ln), idxs in by_line.items():
            idxs.sort(key=lambda i: glyphs[i]["box"][0])
            cur = [idxs[0]]
            for i in idxs[1:]:
                if glyphs[i]["box"][0] - glyphs[cur[-1]]["box"][2] > WORD_GAP_2000 * gaps[page]:
                    words.append((tuple(int(label[k]) for k in cur), glyphs[cur[0]]["section"]))
                    cur = [i]
                else:
                    cur.append(i)
            words.append((tuple(int(label[k]) for k in cur), glyphs[cur[0]]["section"]))
        types = Counter(w for w, _ in words)
        secs = defaultdict(set)
        for w, s in words:
            secs[w].add(s)
        res.append({"threshold": THR, "shapes": len(leaders), "words": len(words),
                    "types": len(types), "hapax": sum(1 for v in types.values() if v == 1),
                    "cross": sum(1 for s in secs.values() if len(s) > 1),
                    "novel_max": round(max(stab.values()) * 100, 1),
                    "novel_max_page": max(stab, key=stab.get),
                    "novel_by_page": {k: round(v * 100, 1) for k, v in stab.items()}})
        print(res[-1]["threshold"], res[-1]["shapes"], res[-1]["types"], res[-1]["novel_max"], flush=True)
    (OUT / "lexicon_sweep_v2.json").write_text(json.dumps({"pages": len(PAGES), "glyphs": len(glyphs), "rows": res}, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
