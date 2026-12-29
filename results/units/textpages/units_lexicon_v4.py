#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""المعجم v4 — وصف الشكل: توزيع اتجاه الحدود (8 صناديق). أمر واحد: python3 units_lexicon_v4.py 0.15"""
import json, sys
from collections import Counter, defaultdict
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import units_lexicon_v3 as V
import units_descriptors as D

ROOT = V.ROOT
OUT = ROOT / "results" / "units" / "textpages"
THR = float(sys.argv[1]) if len(sys.argv) > 1 else 0.15
GAP = float(sys.argv[2]) if len(sys.argv) > 2 else 20.0


def d1(X, v):
    return 0.5 * np.abs(X - v).sum(axis=1)


def cluster(X, thr):
    leaders, label = [], np.zeros(len(X), int)
    for i in range(len(X)):
        if leaders:
            d = d1(X[leaders], X[i]); j = int(np.argmin(d))
            if d[j] <= thr:
                label[i] = j; continue
        leaders.append(i); label[i] = len(leaders) - 1
    return leaders, label


def main():
    glyphs, comps_by_page = [], {}
    for page, fullw, sec, fn in V.PAGES:
        a, comps, lines = V.page_components(page, str(ROOT / "data" / "full" / fn), fullw / 2000.0)
        comps_by_page[page] = comps
        for c in comps:
            if not c["accepted"]:
                continue
            crop = a[int(c["y0"]):int(c["y1"]), int(c["x0"]):int(c["x1"])]
            if crop.size == 0:
                continue
            glyphs.append({"page": page, "section": sec, "crop": crop.astype(np.uint8),
                           "x0": c["x0"], "line": c["line"], "gi": len(glyphs)})
    X = np.array([D.orient(g) for g in glyphs], np.float32)
    leaders, label = cluster(X, THR)
    sizes = Counter(label.tolist())
    mx = max(sizes.values()) / len(X)
    print("shapes", len(leaders), "max_share", round(mx, 3), flush=True)

    pages = np.array([g["page"] for g in glyphs])
    stab = {}
    for page, _, _, _ in V.PAGES:
        te = np.where(pages == page)[0]
        if not len(te):
            continue
        Xtr = X[np.where(pages != page)[0]]
        led, _ = cluster(Xtr, THR)
        L = Xtr[led]
        dmin = (0.5 * np.abs(L[None, :, :] - X[te][:, None, :]).sum(axis=2)).min(axis=1)
        stab[page] = {"glyphs": int(len(te)), "novel": int((dmin > THR).sum()),
                      "novel_share": float((dmin > THR).mean())}

    gids = {}
    for g in glyphs:
        gids.setdefault(g["page"], {})[(round(g["x0"]), round(g["line"]))] = g["gi"]
    seqs = []
    for page, fullw, sec, fn in V.PAGES:
        sc = fullw / 2000.0
        comps = comps_by_page[page]
        acc = defaultdict(list); rej = defaultdict(list)
        for c in comps:
            if c["line"] is None:
                continue
            (acc if c["accepted"] else rej)[c["line"]].append(c)
        gid = gids[page]; thr = GAP * sc
        for li, cs in acc.items():
            cs.sort(key=lambda c: c["x0"])
            mh = float(np.median([c["y1"] - c["y0"] for c in cs]))
            rr = rej.get(li, [])
            cur = [cs[0]]
            for c in cs[1:]:
                gap = c["x0"] - cur[-1]["x1"]
                bridged = any(r["x1"] > cur[-1]["x1"] - 5 and r["x0"] < c["x0"] + 5 for r in rr)
                if gap > thr and not (bridged and gap <= 3 * thr):
                    seq = [int(label[gid[(round(q["x0"]), round(q["line"]))]]) for q in cur
                           if (round(q["x0"]), round(q["line"])) in gid]
                    if seq:
                        seqs.append((tuple(seq), sec))
                    cur = [c]
                else:
                    cur.append(c)
            seq = [int(label[gid[(round(q["x0"]), round(q["line"]))]]) for q in cur
                   if (round(q["x0"]), round(q["line"])) in gid]
            if seq:
                seqs.append((tuple(seq), sec))
    types = Counter(w for w, _ in seqs)
    secs = defaultdict(set)
    for w, sec in seqs:
        secs[w].add(sec)
    cross = [w for w, s in secs.items() if len(s) > 1]
    single = sum(1 for w, _ in seqs if len(set(w)) == 1)
    named = {i: f"S{i + 1:03d}" for i in range(len(leaders))}
    rows = [{"word": " ".join(named[s] for s in w), "glyphs": len(w), "count": c,
             "sections": sorted(secs[w])} for w, c in types.most_common(200)]
    worst = max(stab.items(), key=lambda kv: kv[1]["novel_share"])
    out = {"version": "v4", "descriptor": "orientation8", "threshold": THR, "glyphs": len(glyphs),
           "shapes": len(leaders), "max_shape_share": round(mx, 3), "words": len(seqs),
           "types": len(types), "hapax": sum(1 for v in types.values() if v == 1),
           "word_gap_2000": GAP, "mean_len": round(sum(len(w) for w, _ in seqs) / max(1, len(seqs)), 2), "cross_section": len(cross), "cross_tokens": sum(types[w] for w in cross),
           "single_shape_words": single, "stability": stab, "top": rows}
    (OUT / "lexicon_v4.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    md = [f"# المعجم v4 — توزيع اتجاه الحدود، عتبة {THR}", "",
          f"- حروف: {len(glyphs)}، أشكال: {len(leaders)}، أكبر شكل: {mx * 100:.1f}%",
          f"- كلمات: {len(seqs)}، مختلفة: {len(types)}، مرة واحدة: {out['hapax']}، عابرة للأقسام: {len(cross)}",
          f"- أعلى جديد على صفحة محجوبة: {worst[0]} {worst[1]['novel_share'] * 100:.1f}%", "",
          "| صفحة | حروف | أشكال جديدة (محجوبة) |", "|---|---|---|"]
    for page, st in stab.items():
        md.append(f"| {page} | {st['glyphs']} | {st['novel']} ({st['novel_share'] * 100:.1f}%) |")
    md += ["", "## أول 40 كلمة تكرارًا", "", "| كلمة | حروف | مرات | أقسام |", "|---|---|---|---|"]
    for r in rows[:40]:
        md.append(f"| {r['word']} | {r['glyphs']} | {r['count']} | {', '.join(r['sections'])} |")
    (OUT / "LEXICON_v4.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(json.dumps({"glyphs": len(glyphs), "shapes": len(leaders), "max_share": round(mx, 3),
                      "words": len(seqs), "types": len(types), "hapax": out["hapax"],
                      "gap": GAP, "mean_len": out["mean_len"], "cross": len(cross), "single_share": round(single / max(1, len(seqs)), 3),
                      "novel_max": [worst[0], round(worst[1]["novel_share"] * 100, 1)],
                      "top": [rows[0]["word"], rows[0]["count"]]}, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
