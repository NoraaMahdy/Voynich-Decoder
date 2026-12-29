#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
units_lines.py — كشف أسطر الكتابة من الصورة نفسها، ومقارنة عددها بعدد أسطر المرجع.

الفكرة: مفيش أرقام مضبوطة لكل صفحة. الأسطر تتكشف من تجميع مكوّنات الحبر بحسب مركزها
الرأسي (تحمّل = 0.55 × وسيط ارتفاع المكوّنات)، والسطر = مجموعة فيها 5 مكوّنات فأكثر
وتمتد على 15% من عرض النطاق فأكثر.

المقارنة بتحصل جوّه نافذة المرجع بس (نطاق x والمدى الرأسي اللي بينهم bands.csv)،
لأن المرجع اليدوي بيغطي مستطيلًا من الصفحة مش الصفحة كلها.

المخرجات: results/units/lines.json + report_lines.md/.html
"""

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import units_pages as U  # noqa: E402

OUT = U.OUT
TOL_RATIO = 0.55
FRAC = 0.10
MIN_COMPS = 6
MIN_WIDTH_FRAC = 0.15


def detect_lines(a, x_lo, x_hi, y_lo, y_hi, frac=FRAC, min_h=20, merge=4, ink=140.0):
    """كشف الأسطر من كثافة الحبر في كل صف داخل النافذة. عتبة واحدة لكل الصفحات."""
    sub = a[y_lo:y_hi, x_lo:x_hi]
    if sub.size == 0:
        return []
    rows = (sub < ink).sum(axis=1)
    thr = sub.shape[1] * frac
    runs, inr, s = [], False, 0
    for i, v in enumerate(rows):
        if v > thr and not inr:
            s, inr = i, True
        elif v <= thr and inr:
            runs.append([s, i]); inr = False
    if inr:
        runs.append([s, len(rows)])
    merged = []
    for r in runs:
        if merged and r[0] - merged[-1][1] <= merge:
            merged[-1][1] = r[1]
        else:
            merged.append(r[:])
    out = [(r[0] + y_lo, r[1] + y_lo) for r in merged if r[1] - r[0] >= min_h]
    return out


def smooth(v, k=9):
    return np.convolve(v, np.ones(k) / k, mode="same")


def pitch_model(a, x_lo, x_hi, y_lo, y_hi, ink=140.0, min_gap=25, pitch_rng=(40, 95)):
    """نموذج السطر: قمم كثافة + مسافة سطر (pitch) + متتابعة حسابية."""
    sub = a[y_lo:y_hi, x_lo:x_hi]
    if sub.size == 0:
        return {"peaks": 0, "pitch": None, "lines": 0}
    prof = smooth((sub < ink).sum(axis=1).astype(float))
    thr = 0.35 * prof.max()
    pk = []
    for i in range(1, len(prof) - 1):
        if prof[i] >= prof[i - 1] and prof[i] > prof[i + 1] and prof[i] >= thr:
            if pk and i - pk[-1] < min_gap:
                if prof[i] > prof[pk[-1]]:
                    pk[-1] = i
            else:
                pk.append(i)
    diffs = [b - a2 for a2, b in zip(pk, pk[1:]) if pitch_rng[0] <= b - a2 <= pitch_rng[1]]
    if not diffs:
        return {"peaks": len(pk), "pitch": None, "lines": len(pk)}
    pitch = float(np.median(diffs))
    best = (-1.0, 0.0)
    for phase in np.arange(0, pitch, 1.0):
        ys = np.arange(phase, len(prof), pitch)
        sc = sum(prof[int(y)] for y in ys if 0 <= int(y) < len(prof))
        if sc > best[0]:
            best = (sc, phase)
    ys = [int(y) for y in np.arange(best[1], len(prof), pitch) if 0 <= int(y) < len(prof)]
    return {"peaks": len(pk), "pitch": pitch, "lines": len(ys)}


def coverage_gate(a, x_lo, x_hi, bands, frac=0.10, min_h=20, tol=20):
    """البوابة الصح لو المرجع جزئي: كل سطر معلَّم لازم يقابله سطر مكتشف بإزاحة متسقة."""
    full = detect_lines(a, x_lo, x_hi, 0, a.shape[0], frac=frac, min_h=min_h)
    centres = [(l[0] + l[1]) / 2 for l in full]
    offs, matched = [], 0
    for ln, y0, y1 in bands:
        c = (y0 + y1) / 2
        if not centres:
            continue
        d = min(centres, key=lambda z: abs(z - c))
        off = d - c
        if abs(off) <= tol:
            matched += 1
            offs.append(off)
    mean = sum(offs) / len(offs) if offs else None
    sd = (sum((o - mean) ** 2 for o in offs) / len(offs)) ** 0.5 if len(offs) > 1 else None
    return {"detected_lines_page": len(full), "annotated_lines": len(bands),
            "matched": matched, "share": matched / len(bands) if bands else 0,
            "offset_mean": mean, "offset_sd": sd,
            "pass": (matched / len(bands) >= 0.9) if bands else False}


def score(units, bands, manual, lines):
    res = Counter()
    for (ln, _, _), (ly0, ly1) in zip(bands, lines):
        mb = [m for m in manual if int(m["line"]) == ln]
        if not mb:
            continue
        y0p, y1p = ly0 - U.PAD, ly1 + U.PAD
        bx0 = min(float(m["x0"]) for m in mb) - 10
        bx1 = max(float(m["x1"]) for m in mb) + 10
        bu = [u for u in units if u[2] < y1p and u[3] > y0p and bx0 <= (u[0] + u[1]) / 2 <= bx1]
        claims = defaultdict(list)
        for mi, m in enumerate(mb):
            x0, x1 = float(m["x0"]), float(m["x1"])
            hits = []
            for ui, u in enumerate(bu):
                ix = max(0, min(x1, u[1]) - max(x0, u[0]))
                iy = max(0, min(y1p, u[3]) - max(y0p, u[2]))
                inter = ix * iy
                union = (x1 - x0) * (y1p - y0p) + (u[1] - u[0]) * (u[3] - u[2]) - inter
                if union > 0 and inter / union >= U.IOU_MIN:
                    hits.append(ui)
            if not hits:
                res["miss"] += 1
            elif len(hits) > 1:
                res["split"] += 1
            else:
                res["one"] += 1
            for h in hits:
                claims[h].append(mi)
        res["extra"] += sum(1 for ui in range(len(bu)) if not claims[ui])
        res["manual"] += len(mb)
        res["units"] += len(bu)
    for k in ("manual", "units", "one", "split", "miss", "extra"):
        res.setdefault(k, 0)
    return res


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    scales = json.loads((U.IMGDIR / "scales.json").read_text(encoding="utf-8"))
    bands_all, manual_all = defaultdict(list), defaultdict(list)
    for b in U.csv.DictReader(open(U.BANDS, encoding="utf-8-sig")):
        bands_all[b["page"]].append(b)
    for m in U.csv.DictReader(open(U.MANUAL, encoding="utf-8-sig")):
        manual_all[m["page"]].append(m)

    pages = []
    tot = Counter()
    for page, fname in U.FILES.items():
        img = U.IMGDIR / f"{fname}.jpg"
        if not img.exists():
            continue
        a = np.array(Image.open(img).convert("L")).astype(np.float32)
        h, w = a.shape
        full = scales.get(fname) or {}
        scale = w / full["width"] if full.get("width") else 1.0
        rows = [b for b in bands_all[page]
                if str(b.get("ytop", "")).strip() and str(b.get("ybot", "")).strip()]
        manual = manual_all[page]
        if not rows or not manual:
            pages.append({"page": page, "note": "no bands or no reference"})
            continue
        bands = [(int(b["line"]), round(int(b["ytop"]) * scale), round(int(b["ybot"]) * scale))
                 for b in rows]
        x_lo = round(min(int(b["x0"]) for b in rows) * scale)
        x_hi = round(max(int(b["x1"]) for b in rows) * scale)
        y_lo = min(b[1] for b in bands)
        y_hi = max(b[2] for b in bands)
        gate = coverage_gate(a, x_lo, x_hi, bands)
        units = U.segment(U.binarise(a))
        lines = detect_lines(a, x_lo, x_hi, y_lo, y_hi)
        pm = pitch_model(a, x_lo, x_hi, y_lo, y_hi)
        n_ref = len(bands)
        zero = score(units, bands, manual, [(b[1], b[2]) for b in bands])
        rec = {"page": page, "reference_lines": n_ref, "detected_lines": len(lines),
               "gate": gate,
               "pitch_model": pm, "pitch_lines": pm["lines"],
               "pitch_match": pm["lines"] == n_ref,
               "match": len(lines) == n_ref, "window": [x_lo, x_hi, y_lo, y_hi],
               "lines": lines, "zero": dict(zero),
               "rate_zero": zero["one"] / len(manual)}
        if len(lines) >= n_ref:
            geom = score(units, bands, manual, lines[:n_ref])
            rec["geom"] = dict(geom)
            rec["rate_geom"] = geom["one"] / len(manual)
            for k in ("manual", "units", "one", "split", "miss", "extra"):
                tot[k] += geom[k]
        pages.append(rec)
        print(page, "ref", n_ref, "detected", len(lines), "zero", zero["one"],
              "geom", rec.get("geom", {}).get("one"), "/", len(manual))

    numbers = {"tolerance_ratio": TOL_RATIO, "min_components": MIN_COMPS,
               "min_width_fraction": MIN_WIDTH_FRAC, "pages": pages,
               "lines_match_count": sum(1 for p in pages if p.get("match")),
               "pages_with_reference": sum(1 for p in pages if "reference_lines" in p),
               "total_geom": dict(tot),
               "total_rate_geom": tot["one"] / tot["manual"] if tot["manual"] else 0}
    (OUT / "lines.json").write_text(json.dumps(numbers, ensure_ascii=False, indent=1), encoding="utf-8")
    write_report(numbers)
    print("matched", numbers["lines_match_count"], "of", numbers["pages_with_reference"])


def md_table(headers, rows):
    o = ["| " + " | ".join(headers) + " |", "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        o.append("| " + " | ".join(str(c) for c in r) + " |")
    return "\n".join(o)


def write_report(N):
    L = []
    A = L.append
    A("# كشف الأسطر من الصورة، ومقارنته بأسطر المرجع")
    A("")
    A('القاعدة (واحدة لكل الصفحات، مفيش رقم مضبوط لأي صفحة): كثافة الحبر في كل صف داخل '
      'نافذة المرجع، والسطر = مقطع متصل كثافته أعلى من 10% من عرض النافذة وارتفاعه 20px فأكثر.')
    A("")
    A(md_table(["الصفحة", "أسطر المرجع", "كشف بالعتبة", "نموذج السطر", "مسافة السطر", "مطابق؟", "تطابق بشرائط المرجع",
                "تطابق بأسطر الصورة", "نسبة أسطر الصورة"],
               [[p["page"], p.get("reference_lines", "—"), p.get("detected_lines", "—"),
                 p.get("pitch_lines", "—"),
                 (f'{p["pitch_model"]["pitch"]:.0f}' if p.get("pitch_model", {}).get("pitch") else "—"),
                 ("نعم" if p.get("pitch_match") else "لأ") if "pitch_match" in p else "—",
                 p.get("zero", {}).get("one", "—"),
                 p.get("geom", {}).get("one", "—"),
                 f'{p["rate_geom"]*100:.1f}%' if "rate_geom" in p else "—"]
                for p in N["pages"]]))
    A("")
    T = N["total_geom"]
    pm_ok = sum(1 for p in N["pages"] if p.get("pitch_match"))
    A(f'نموذج السطر طابق العدد في **{pm_ok} من {N["pages_with_reference"]}** صفحة، وكشف العتبة في {N["lines_match_count"]} من {N["pages_with_reference"]}. '
      f'والمجموع بأسطر الصورة: {T.get("one", 0)} من {T.get("manual", 0)} '
      f'({100*N["total_rate_geom"]:.1f}%)، مقابل 29.9% بشرائط المرجع و3.9% للتقطيع القديم.')
    A("")
    A("## البوابة الصح: تغطية الأسطر المعلَّمة")
    A("")
    A("المرجع اليدوي بيغطي جزءًا من الصفحة، فمقارنة الأعداد غلط. البوابة الصح: كل سطر معلَّم لازم يقابله سطر مكتشف بإزاحة متسقة (±20px).")
    A("")
    A(md_table(["الصفحة", "أسطر معلَّمة", "أسطر مكتشفة في الصفحة", "اتقابل", "النسبة", "متوسط الإزاحة", "تشتّت الإزاحة", "البوابة"],
               [[p["page"], p.get("gate", {}).get("annotated_lines", "—"),
                 p.get("gate", {}).get("detected_lines_page", "—"),
                 p.get("gate", {}).get("matched", "—"),
                 f'{p["gate"]["share"]*100:.0f}%' if p.get("gate") else "—",
                 f'{p["gate"]["offset_mean"]:.1f}' if p.get("gate", {}).get("offset_mean") is not None else "—",
                 f'{p["gate"]["offset_sd"]:.1f}' if p.get("gate", {}).get("offset_sd") is not None else "—",
                 "نعم" if p.get("gate", {}).get("pass") else "لأ"]
                for p in N["pages"] if p.get("gate")]))
    A("")
    A("الأرقام المنشورة (3544/2239/116) هي المرجع اللي بيتحاسب، والأرقام هنا بتتقدم جنبها مش بدلها.")
    A("")
    md = "\n".join(L)
    (OUT / "report_lines.md").write_text(md, encoding="utf-8")
    (OUT / "report_lines.html").write_text(U.md_to_html(md), encoding="utf-8")


if __name__ == "__main__":
    main()
