#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""المعجم v3 — الوحدات المرفوضة بتتدمج في الكلمة بدل ما تشيلها.

الفرق عن v2: حدود الكلمة بتتحسب على كل المكوّنات في السطر (مقبولة ومرفوضة)،
والكلمة = سلسلة الأشكال المقبولة جوّه الحدود دي. المكوّن المرفوض بيسيب فجوة
معلَّمة في الكلمة ومش بيقسمها لكلمتين.

أمر واحد:  python3 results/units/textpages/units_lexicon_v3.py 0.12
"""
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

THR = float(sys.argv[1]) if len(sys.argv) > 1 else 0.12
SZ = 32
WORD_GAP_2000 = 20.0
MIN_AREA = 40
HLO, HHI = 0.5, 1.5   # نطاق ارتفاع الحرف نسبة لوسيط السطر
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


def sig(a, c):
    crop = a[int(c["y0"]):int(c["y1"]), int(c["x0"]):int(c["x1"])]
    if crop.size == 0:
        return None
    g = Image.fromarray(crop.astype(np.uint8)).resize((SZ, SZ), Image.BILINEAR)
    return np.array(g) <= 110          # الحبر غامق


def page_components(page, img_path, scale):
    """كل المكوّنات مع قرار القبول — نفس قاعدة الوحدة المنشورة."""
    a = np.array(Image.open(img_path).convert("L")).astype(np.float32)
    h, w = a.shape
    mask = T.binarise(a)
    xs0, xs1 = [], []
    import csv
    for b in csv.DictReader(open(T.BANDS, encoding="utf-8-sig")):
        if b["page"] == page and str(b.get("x0", "")).strip():
            xs0.append(int(float(b["x0"]) * scale)); xs1.append(int(float(b["x1"]) * scale))
    x0, x1 = (min(xs0), max(xs1)) if xs0 else (int(0.1 * w), int(0.9 * w))
    lines = T.lines_from_image(mask, x0, x1)
    lab, n = ndimage.label(mask, structure=np.ones((3, 3)))
    comps = []
    for i, sl in enumerate(ndimage.find_objects(lab), 1):
        if sl is None:
            continue
        sub = lab[sl] == i
        if int(sub.sum()) < MIN_AREA:
            continue
        ys, xs = np.nonzero(sub)
        comps.append({"x0": sl[1].start, "x1": sl[1].stop, "y0": sl[0].start, "y1": sl[0].stop,
                      "cx": sl[1].start + xs.mean(), "cy": sl[0].start + ys.mean(),
                      "fill": int(sub.sum()) / max(1, (sl[1].stop - sl[1].start) * (sl[0].stop - sl[0].start)),
                      "mean_g": float(a[sl][sub].mean())})
    if comps:
        gh = float(np.median([c["y1"] - c["y0"] for c in comps]))
        comps = [c for c in comps if (c["y1"] - c["y0"]) <= 3 * gh]
    line_of = {}
    for ci, c in enumerate(comps):
        for li, L in enumerate(lines):
            if L["ytop"] <= c["cy"] <= L["ybot"]:
                line_of[ci] = li
                break
    med = {}
    for li in range(len(lines)):
        hs = [comps[ci]["y1"] - comps[ci]["y0"] for ci in line_of if line_of[ci] == li]
        if hs:
            med[li] = float(np.median(hs))
    for ci, c in enumerate(comps):
        c["line"] = line_of.get(ci)
        ok = False
        if c["line"] is not None:
            L = lines[c["line"]]
            ch, cw = c["y1"] - c["y0"], c["x1"] - c["x0"]
            m = med.get(c["line"], 0)
            ok = (m and HLO * m <= ch <= HHI * m and 0.3 * ch <= cw <= 1.2 * ch
                  and ch >= 0.35 * m and cw >= 0.2 * ch
                  and not (c["fill"] > 0.8 or c["mean_g"] < 50)
                  and not (c["x0"] <= 2 or c["y0"] <= 2 or c["x1"] >= w - 2 or c["y1"] >= h - 2)
                  and not (c["y0"] <= L["ytop"] + 1 or c["y1"] >= L["ybot"] - 1))
        c["accepted"] = bool(ok)
    return a, comps, lines


def main():
    glyphs, per_page = [], {}
    for page, fullw, sec, fn in PAGES:
        p = ROOT / "data" / "full" / fn
        if not p.exists():
            print("missing", page, flush=True); continue
        sc = fullw / 2000.0
        a, comps, lines = page_components(page, str(p), sc)
        for c in comps:
            if not c["accepted"]:
                continue
            s = sig(a, c)
            if s is None:
                continue
            glyphs.append({"page": page, "section": sec, "sig": s, "line": c["line"],
                           "x0": c["x0"], "x1": c["x1"], "gi": len(glyphs)})
        per_page[page] = {"section": sec, "components": len(comps),
                          "accepted": sum(1 for c in comps if c["accepted"]), "lines": len(lines)}
        print(page, per_page[page], flush=True)

    M = np.array([g["sig"].flatten() for g in glyphs], dtype=bool)
    DT = np.zeros((len(M), SZ * SZ), np.float32)
    for i, row in enumerate(M):
        DT[i] = ndimage.distance_transform_edt(~row.reshape(SZ, SZ)).flatten()
    cnt = M.sum(axis=1).astype(np.float32) + 1e-9
    S1 = M.astype(np.float32) @ DT.T
    D = (S1 / cnt[:, None] + S1.T / cnt[None, :]) / 2 / SZ
    leaders, label = [], np.zeros(len(M), int)
    for i in range(len(M)):
        if leaders:
            j = int(np.argmin(D[i, leaders]))
            if D[i, leaders[j]] <= THR:
                label[i] = j; continue
        leaders.append(i); label[i] = len(leaders) - 1
    print("shapes", len(leaders), flush=True)

    page_of = np.array([g["page"] for g in glyphs])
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
        stab[page] = {"glyphs": int(len(te)), "novel": int(len(te) - known),
                      "novel_share": (len(te) - known) / len(te)}

    # حدود الكلمات: الفجوة بتقسم، إلا لو فيه وحدة مرفوضة جوه الفجوة بتربط الاتنين
    words = []
    gids = {}
    for page, fullw, sec, fn in PAGES:
        if page not in per_page:
            continue
        sc = fullw / 2000.0
        a2, comps, lines = page_components(page, str(ROOT / "data" / "full" / fn), sc)
        gid = {}
        for g in glyphs:
            if g["page"] == page:
                gid[(round(g["x0"]), round(g["line"]))] = g["gi"]
        gids[page] = gid
        byln_acc, byln_rej = defaultdict(list), defaultdict(list)
        for c in comps:
            if c["line"] is None:
                continue
            (byln_acc if c["accepted"] else byln_rej)[c["line"]].append(c)
        thr = WORD_GAP_2000 * sc
        for li, accs in byln_acc.items():
            accs.sort(key=lambda c: c["x0"])
            mh = float(np.median([c["y1"] - c["y0"] for c in accs])) if accs else 0
            rej = [r for r in byln_rej.get(li, [])
                   if mh and 0.4 * mh <= (r["y1"] - r["y0"]) <= 1.6 * mh
                   and (r["x1"] - r["x0"]) <= 1.5 * (r["y1"] - r["y0"])]
            cur = [accs[0]]
            for c in accs[1:]:
                gap = c["x0"] - cur[-1]["x1"]
                bridged = any(r["x0"] >= cur[-1]["x1"] - 5 and r["x1"] <= c["x0"] + 5 for r in rej)
                if gap > thr and not (bridged and gap <= 3 * thr):
                    words.append((cur, page, sec))
                    cur = [c]
                else:
                    cur.append(c)
            words.append((cur, page, sec))
    seqs, gaps_words, empty = [], 0, 0
    for cs, page, sec in words:
        gid = gids[page]
        seq = []
        for c in cs:
            gi = gid.get((round(c["x0"]), round(c["line"])))
            if gi is None:
                continue
            seq.append(int(label[gi]))
        if not seq:
            empty += 1
            continue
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
    out = {"version": "v3", "threshold": THR, "size": SZ, "word_gap_2000": WORD_GAP_2000,
           "rule": "word boundaries on all components; rejected units keep the word together",
           "pages": per_page, "glyphs": len(glyphs), "shapes": len(leaders),
           "words": len(seqs), "types": len(types), "hapax": sum(1 for v in types.values() if v == 1),
           "cross_section": len(cross),
           "cross_tokens": sum(types[w] for w in cross),
           "single_shape_words": single,
           "words_with_rejected_units": gaps_words, "words_without_accepted": empty,
           "stability": stab, "top": rows}
    tag = str(THR).replace(".", "")
    (OUT / f"lexicon_v3_thr{tag}.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    worst = max(stab.items(), key=lambda kv: kv[1]["novel_share"])
    md = [f"# المعجم v3 — {len(per_page)} صفحات نصية، chamfer {THR}", "",
          f"- حروف: {len(glyphs)}، أشكال: {len(leaders)}، كلمات: {len(seqs)}، مختلفة: {len(types)}، مرة واحدة: {out['hapax']}، عابرة للأقسام: {len(cross)}",
          f"- كلمات فيها وحدة مرفوضة (معلَّمة بفجوة): {gaps_words}، كلمات من غير أي شكل مقبول (مش محسوبة): {empty}",
          f"- أعلى جديد على صفحة محجوبة: {worst[0]} {worst[1]['novel_share'] * 100:.1f}%", "",
          "| صفحة | قسم | مكوّنات | مقبول | نسبة | أشكال جديدة (محجوبة) |", "|---|---|---|---|---|---|"]
    for page, st in per_page.items():
        s = stab.get(page, {})
        md.append(f"| {page} | {st['section']} | {st['components']} | {st['accepted']} | {100 * st['accepted'] / max(1, st['components']):.1f}% | {s.get('novel', 0)} ({s.get('novel_share', 0) * 100:.1f}%) |")
    md += ["", "## أول 40 كلمة تكرارًا", "", "| كلمة | حروف | مرات | أقسام |", "|---|---|---|---|"]
    for r in rows[:40]:
        md.append(f"| {r['word']} | {r['glyphs']} | {r['count']} | {', '.join(r['sections'])} |")
    (OUT / f"LEXICON_v3_thr{tag}.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(json.dumps({"pages": len(per_page), "glyphs": len(glyphs), "shapes": len(leaders),
                      "words": len(seqs), "types": len(types), "hapax": out["hapax"],
                      "cross": len(cross), "single_share": round(single / max(1, len(seqs)), 3),
                      "with_gaps": gaps_words, "empty": empty,
                      "top1": rows[0]["word"] + " x" + str(rows[0]["count"]),
                      "novel_max": [worst[0], round(worst[1]["novel_share"] * 100, 1)]}, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
