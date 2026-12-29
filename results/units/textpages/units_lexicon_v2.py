#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""المعجم الجديد: حروف الصفحات النصية التسع، chamfer 0.025، فاصل الكلمة 20px (على مقياس 2000)."""
import json
import sys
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

THR = float(sys.argv[1]) if len(sys.argv) > 1 else 0.025
SZ = 32
WORD_GAP_2000 = 20.0
PAGES = [
    ("f99v", 2802, "pharmaceutical", "f99v_full.jpg"),
    ("f100r", 2676, "pharmaceutical", "100r_full.jpg"),
    ("f103r", 2688, "recipes", "f103r_full.jpg"),
    ("f104r", 2677, "recipes", "f104r_full.jpg"),
    ("f105r", 2662, "recipes", "f105r_full.jpg"),
    ("f107v", 2689, "recipes", "f107v_full.jpg"),
    ("f111r", 2622, "recipes", "f111r_full.jpg"),
    ("f114v", 2671, "recipes", "f114v_full.jpg"),
    ("f116r", 2559, "recipes", "f116r_full.jpg"),
]


def sig(a, box):
    x0, y0, x1, y1 = [int(v) for v in box]
    crop = a[max(0, y0):y1, max(0, x0):x1]
    if crop.size == 0:
        return None
    g = Image.fromarray(crop.astype(np.uint8)).resize((SZ, SZ), Image.BILINEAR)
    return np.array(g) <= 110


def main():
    glyphs, per_page = [], {}
    for page, fullw, sec, fn in PAGES:
        p = ROOT / "data" / "full" / fn
        if not p.exists():
            print("missing", page, flush=True)
            continue
        sc = fullw / 2000.0
        acc, stats, lines = T.run(page, str(p), sc)
        a = np.array(Image.open(p).convert("L")).astype(np.float32)
        n = 0
        for r in acc:
            s = sig(a, r["box"])
            if s is None:
                continue
            glyphs.append({"page": page, "section": sec, "sig": s, "box": r["box"], "line": r["line"]})
            n += 1
        per_page[page] = {"section": sec, "components": stats.get("components", 0),
                          "accepted": n, "lines": len(lines),
                          "share": n / max(1, stats.get("components", 0))}
        print(page, n, "of", stats.get("components", 0), flush=True)

    M = np.array([g["sig"].flatten() for g in glyphs], dtype=bool)
    INK = M.astype(np.float32)
    DT = np.zeros((len(M), SZ * SZ), np.float32)
    for i, row in enumerate(M):
        DT[i] = ndimage.distance_transform_edt(~row.reshape(SZ, SZ)).flatten()
    cnt = INK.sum(axis=1) + 1e-9
    S1 = INK @ DT.T
    D = (S1 / cnt[:, None] + S1.T / cnt[None, :]) / 2 / SZ
    leaders, label = [], np.zeros(len(M), int)
    for i in range(len(M)):
        if leaders:
            j = int(np.argmin(D[i, leaders]))
            if D[i, leaders[j]] <= THR:
                label[i] = j
                continue
        leaders.append(i)
        label[i] = len(leaders) - 1
    print("shapes", len(leaders), flush=True)

    page_of = np.array([g["page"] for g in glyphs])
    stab = {}
    for held in PAGES:
        te = np.where(page_of == held[0])[0]
        if not len(te):
            continue
        tr = np.where(page_of != held[0])[0]
        led = []
        for i in tr:
            if led:
                j = int(np.argmin(D[i, led]))
                if D[i, led[j]] <= THR:
                    continue
            led.append(i)
        known = int((D[np.ix_(te, led)].min(axis=1) <= THR).sum())
        stab[held[0]] = {"glyphs": int(len(te)), "novel": int(len(te) - known),
                         "novel_share": (len(te) - known) / len(te)}

    by_line = defaultdict(list)
    for i, g in enumerate(glyphs):
        by_line[(g["page"], g["line"])].append(i)
    words = []
    for (page, ln), idxs in by_line.items():
        idxs.sort(key=lambda i: glyphs[i]["box"][0])
        sc = dict((p[0], p[1] / 2000.0) for p in PAGES)[page]
        cur = [idxs[0]]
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
    named = {}
    for i, w in enumerate(leaders):
        named[i] = f"S{i + 1:03d}"
    single = sum(1 for w, _, _ in words if len(set(w)) == 1)
    lendist = Counter(len(w) for w, _, _ in words)
    rows = []
    for w, c in types.most_common():
        rows.append({"word": " ".join(named[s] for s in w), "glyphs": len(w), "count": c,
                     "sections": sorted(secs[w])})
    out = {"version": "v2", "threshold": THR, "size": SZ, "word_gap_2000": WORD_GAP_2000,
           "pages": per_page, "glyphs": len(glyphs), "shapes": len(leaders),
           "words": len(words), "types": len(types), "hapax": hapax,
           "cross_section": len(cross), "cross_tokens": cross_tokens,
           "cross_share": cross_tokens / len(words) if words else 0,
           "stability": stab,
           "single_shape_words": single, "single_shape_share": single / max(1, len(words)),
           "len_dist": dict(sorted(lendist.items())), "top": rows[:200],
           "old": {"words": 3544, "types": 2239, "cross": 116, "shapes": 159, "pages": 12}}
    (OUT / f"lexicon_thr{str(THR).replace('.', '')}.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")

    worst = max(stab.items(), key=lambda kv: kv[1]["novel_share"])
    md = [f"# المعجم — الصفحات النصية التسع، chamfer {THR}", "",
          f"- صفحات: {len(per_page)}، حروف: {len(glyphs)}، أشكال: {len(leaders)}، كلمات: {len(words)}، مختلفة: {len(types)}، مرة واحدة: {hapax}، عابرة للأقسام: {len(cross)}",
          f"- أعلى نسبة شكل جديد على صفحة محجوبة: {worst[0]} {worst[1]['novel_share'] * 100:.1f}%", "",
          "| صفحة | قسم | مكوّنات | حروف مقبولة | نسبة | أشكال جديدة (محجوبة) |", "|---|---|---|---|---|---|"]
    for page, st in per_page.items():
        s = stab.get(page, {})
        md.append(f"| {page} | {st['section']} | {st['components']} | {st['accepted']} | {st['share'] * 100:.1f}% | {s.get('novel', 0)} ({s.get('novel_share', 0) * 100:.1f}%) |")
    md += ["", "## أول 40 كلمة تكرارًا", "", "| كلمة | حروف | مرات | أقسام |", "|---|---|---|---|"]
    for r in rows[:40]:
        md.append(f"| {r['word']} | {r['glyphs']} | {r['count']} | {', '.join(r['sections'])} |")
    (OUT / f"LEXICON_thr{str(THR).replace('.', '')}.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(json.dumps({"pages": len(per_page), "glyphs": len(glyphs), "shapes": len(leaders),
                      "words": len(words), "types": len(types), "hapax": hapax,
                      "cross": len(cross), "single_share": round(single / max(1, len(words)), 3),
                      "worst": [worst[0], round(worst[1]["novel_share"] * 100, 1)]},
                     ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
