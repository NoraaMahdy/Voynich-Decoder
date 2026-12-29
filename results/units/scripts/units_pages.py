#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
units_pages.py — نفس تعريف الوحدة على كل الصفحات اللي عندها مرجع يدوي، من غير أي ضبط لكل صفحة.

أمر واحد:
    python3 scripts/units_pages.py

المدخل:
    data/units/*.jpg        صور 2000px من Yale IIIF (f2r + الستة اللي عندها مرجع)
    data/units/scales.json  مقاس كل صورة كاملة الدقة (من info.json) لحساب معامل التحويل
    prepared/bands.csv      حدود y لكل سطر (بالمقاس الكامل)
    prepared/manual.csv     المرجع اليدوي: 2,132 حرفًا على 50 سطرًا و7 صفحات

قاعدة المحاذاة (واحدة لكل الصفحات، مش مضبوطة على أي صفحة):
    y_الصورة = y_الشريط × (عرض_الصورة / العرض_الكامل)

المخرجات: results/units/pages.json، report_pages.md، report_pages.html
"""

import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

# جذر المستودع: أول أب فيه prepared/ — الباكدج مكانه results/units، فالمسار مش ثابت
ROOT = next(p for p in Path(__file__).resolve().parents if (p / "prepared").is_dir())
OUT = ROOT / "results" / "units"
IMGDIR = ROOT / "data" / "units"
BANDS = ROOT / "prepared" / "bands.csv"
MANUAL = ROOT / "prepared" / "manual.csv"

FILES = {"f2r": "f2r", "f17r": "17r", "f68v1": "68v", "f78r": "78r",
         "f100r": "100r", "f103r": "103r", "f111r": "111r"}
K = 0.15
CLOSE = 1
PAD = 3
IOU_MIN = 0.20
MIN_AREA = 20
MIN_H = 8
SPLIT_RATIO = 1.6
H_LO, H_HI = 0.6, 2.0      # فلتر شبيه بالكتابة: الارتفاع نسبة لوسيط ارتفاع الوحدات في السطر
W_MAX_RATIO = 1.6


def binarise(a, win=25, k=K):
    m = ndimage.uniform_filter(a, win)
    s = np.sqrt(np.maximum(ndimage.uniform_filter(a * a, win) - m * m, 0))
    return a < m * (1 + k * (s / 128.0 - 1))


def segment(mask, close_r=CLOSE):
    msk = (ndimage.binary_closing(mask, structure=np.ones((2 * close_r + 1, 2 * close_r + 1)))
           if close_r else mask)
    lab, _ = ndimage.label(msk, structure=np.ones((3, 3)))
    objs = ndimage.find_objects(lab)
    raw = []
    for i, sl in enumerate(objs, 1):
        if sl is None:
            continue
        area = int((lab[sl] == i).sum())
        y0, y1 = sl[0].start, sl[0].stop
        x0, x1 = sl[1].start, sl[1].stop
        if area < MIN_AREA or (y1 - y0) < MIN_H:
            continue
        raw.append([x0, x1, y0, y1])
    widths = sorted(u[1] - u[0] for u in raw)
    med = widths[len(widths) // 2] if widths else 20
    units = []
    for x0, x1, y0, y1 in raw:
        if (x1 - x0) > SPLIT_RATIO * med:
            col = msk[y0:y1, x0:x1].sum(axis=0)
            n = int(round((x1 - x0) / med))
            cuts = []
            for j in range(1, n):
                pos = int((x1 - x0) * j / n)
                lo, hi = max(1, pos - 6), min(len(col) - 1, pos + 6)
                cuts.append(lo + int(np.argmin(col[lo:hi])))
            prev = 0
            for c in sorted(set(cuts)) + [x1 - x0]:
                if c - prev > 3:
                    units.append([x0 + prev, x0 + c, y0, y1])
                prev = c
        else:
            units.append([x0, x1, y0, y1])
    return units


def score_page(units, bands, manual, text_filter=False):
    res = Counter()
    for ln, y0, y1 in bands:
        mb = [m for m in manual if int(m["line"]) == ln]
        if not mb:
            continue
        y0p, y1p = y0 - PAD, y1 + PAD
        bx0 = min(float(m["x0"]) for m in mb) - 10
        bx1 = max(float(m["x1"]) for m in mb) + 10
        bu = [u for u in units if u[2] < y1p and u[3] > y0p and bx0 <= (u[0] + u[1]) / 2 <= bx1]
        if text_filter and bu:
            hs = sorted(u[3] - u[2] for u in bu)
            ws = sorted(u[1] - u[0] for u in bu)
            mh = hs[int(0.25 * (len(hs) - 1))]
            mw = ws[int(0.25 * (len(ws) - 1))]
            bu = [u for u in bu
                  if H_LO * mh <= (u[3] - u[2]) <= H_HI * mh and (u[1] - u[0]) <= W_MAX_RATIO * mw]
        claims = defaultdict(list)
        for mi, m in enumerate(mb):
            x0, x1 = float(m["x0"]), float(m["x1"])
            hits = []
            for ui, u in enumerate(bu):
                ix = max(0, min(x1, u[1]) - max(x0, u[0]))
                iy = max(0, min(y1p, u[3]) - max(y0p, u[2]))
                inter = ix * iy
                union = (x1 - x0) * (y1p - y0p) + (u[1] - u[0]) * (u[3] - u[2]) - inter
                if union > 0 and inter / union >= IOU_MIN:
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
    scales = json.loads((IMGDIR / "scales.json").read_text(encoding="utf-8"))
    bands_all = defaultdict(list)
    for b in csv.DictReader(open(BANDS, encoding="utf-8-sig")):
        bands_all[b["page"]].append(b)
    manual_all = defaultdict(list)
    for m in csv.DictReader(open(MANUAL, encoding="utf-8-sig")):
        manual_all[m["page"]].append(m)

    pages = []
    total = Counter()
    total_f = Counter()
    for page, fname in FILES.items():
        img = IMGDIR / f"{fname}.jpg"
        if not img.exists():
            continue
        a = np.array(Image.open(img).convert("L")).astype(np.float32)
        h, w = a.shape
        full = scales.get(fname) or {}
        scale = w / full["width"] if full.get("width") else 1.0
        bands = [(int(b["line"]), round(int(b["ytop"]) * scale), round(int(b["ybot"]) * scale))
                 for b in bands_all[page]
                 if str(b.get("ytop", "")).strip() and str(b.get("ybot", "")).strip()]
        manual = [dict(m, x0=float(m["x0"]) * scale, x1=float(m["x1"]) * scale)
                  for m in manual_all[page]]
        units = segment(binarise(a))
        raw = score_page(units, bands, manual, text_filter=False)
        filt = score_page(units, bands, manual, text_filter=True)
        pages.append({"page": page, "image": f"{fname}.jpg", "size": [w, h],
                      "full_size": [full.get("width"), full.get("height")], "scale": scale,
                      "bands": len(bands), "manual": raw["manual"],
                      "raw": dict(raw), "filtered": dict(filt)})
        for k in ("manual", "units", "one", "split", "miss", "extra"):
            total[k] += raw[k]
            total_f[k] += filt[k]
        print(page, "manual", raw["manual"], "one", raw["one"], "extras", raw["extra"],
              "-> filtered one", filt["one"], "extras", filt["extra"])

    numbers = {
        "definition": {"k": K, "close": CLOSE, "iou_min": IOU_MIN, "pad": PAD,
                       "min_area": MIN_AREA, "min_h": MIN_H, "split_ratio": SPLIT_RATIO,
                       "separator": "ink disconnection"},
        "alignment": "y_image = y_band * (image_width / full_width); no per-page tuning",
        "text_filter": {"height_ratio": [H_LO, H_HI], "width_max_ratio": W_MAX_RATIO},
        "pages": pages,
        "total_raw": dict(total),
        "total_filtered": dict(total_f),
        "total_match_rate_raw": total["one"] / total["manual"] if total["manual"] else 0,
        "total_match_rate_filtered": total_f["one"] / total_f["manual"] if total_f["manual"] else 0,
    }
    (OUT / "pages.json").write_text(json.dumps(numbers, ensure_ascii=False, indent=1), encoding="utf-8")
    write_report(numbers)
    print("TOTAL raw", dict(total), "filtered", dict(total_f))


def md_table(headers, rows):
    out = ["| " + " | ".join(headers) + " |", "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        out.append("| " + " | ".join(str(c) for c in r) + " |")
    return "\n".join(out)


def write_report(N):
    L = []
    A = L.append
    T, F = N["total_raw"], N["total_filtered"]
    A("# تعريف الوحدة على سبع صفحات: قياس من غير ضبط لكل صفحة")
    A("")
    A("كل رقم هنا من `python3 scripts/units_pages.py`، ومحفوظ في `results/units/pages.json`.")
    A("")
    A("## 1. القاعدة")
    A("")
    A(f'نفس التعريف بالحرف: حبر بعتبة سوفولا (k={N["definition"]["k"]})، وحدة = مكوّن متصل بعد إغلاق '
      f'شكلي {N["definition"]["close"]}، إهمال أقل من {N["definition"]["min_area"]}px² أو '
      f'{N["definition"]["min_h"]}px ارتفاع، تقسيم الأعرض من {N["definition"]["split_ratio"]}× '
      f'وسيط العرض. الفاصل = انقطاع الحبر.')
    A("")
    A(f'المحاذاة: {N["alignment"]}. **مفيش أي ضبط لكل صفحة، ولا إزاحة مضبوطة على المرجع.** '
      f'ده الفرق عن تقرير f2r اللي فيه إزاحات in-sample. المحورين x وy بيتحولوا بنفس '
      f'المعامل (عرض الصورة ÷ العرض الكامل)، لأن إحداثيات المرجع مكتوبة على الصورة كاملة الدقة.')
    A("")
    A("## 2. النتيجة لكل صفحة")
    A("")
    A(md_table(["الصفحة", "المقاس", "أسطر", "حروف يدوية", "وحدات", "تطابق", "مقسم", "فائت", "زائد", "نسبة التطابق"],
               [[p["page"], f'{p["size"][0]}×{p["size"][1]}', p["bands"], p["manual"],
                 p["raw"]["units"], p["raw"]["one"], p["raw"]["split"], p["raw"]["miss"],
                 p["raw"]["extra"], f'{100*p["raw"]["one"]/max(p["manual"],1):.1f}%']
                for p in N["pages"]]))
    A("")
    A(f'**المجموع: {T["one"]} من {T["manual"]} ({100*N["total_match_rate_raw"]:.1f}%)**، '
      f'مقابل 3.9% (74 من 1,893) للتقطيع القديم على نفس المرجع.')
    A("")
    A("## 3. فلتر الكتابة (بدل المرجع)")
    A("")
    A(f'قاعدة تفرّق حبر الكتابة عن الرسم من غير مرجع: الوحدة تفضل لو ارتفاعها بين '
      f'{N["text_filter"]["height_ratio"][0]}× و{N["text_filter"]["height_ratio"][1]}× '
      f'وسيط ارتفاع وحدات السطر، وعرضها أقل من {N["text_filter"]["width_max_ratio"]}× وسيط العرض.')
    A("")
    A(md_table(["الصفحة", "تطابق قبل", "تطابق بعد", "زائد قبل", "زائد بعد", "الزائد اللي اتشال"],
               [[p["page"], p["raw"]["one"], p["filtered"]["one"], p["raw"]["extra"],
                 p["filtered"]["extra"], p["raw"]["extra"] - p["filtered"]["extra"]]
                for p in N["pages"]]))
    A("")
    A(f'المجموع: الزائد من {T["extra"]} لـ{F["extra"]} (اتشال '
      f'{100*(T["extra"]-F["extra"])/max(T["extra"],1):.1f}%)، والتطابق من {T["one"]} لـ{F["one"]} '
      f'({100*N["total_match_rate_filtered"]:.1f}%).')
    A("")
    A("## 4. اللي لازم يتقال صريح")
    A("")
    A("- ضبط إزاحة الشرائط في تقرير f2r كان على نفس الصفحة (in-sample). الأرقام اللي فوق هي اللي بتتحاسب.")
    A(f'- الفلتر مش حل مجاني: بيشيل {100*(T["extra"]-F["extra"])/max(T["extra"],1):.0f}% من الزائد، '
      f'بس بيشيل معاه {100*(T["one"]-F["one"])/max(T["one"],1):.0f}% من التطابقات كمان. '
      f'فمينفعش يتقال إنه حسّن التعريف؛ قايض حاجة بحاجة.')
    A(f'- التباين بين الصفحات كبير: من {min(100*p["raw"]["one"]/max(p["manual"],1) for p in N["pages"] if p["manual"]):.1f}% '
      f'لـ{max(100*p["raw"]["one"]/max(p["manual"],1) for p in N["pages"] if p["manual"]):.1f}%. '
      f'يعني التعريف مش ثابت عبر الأيدي والصفحات.')
    A('- f68v1 مالهاش صفوف شرائط بقيم، فمالهاش قياس هنا خالص (0 من 0).')
    A("- f68v1 صفحة طية (8,135px كاملة الدقة) ومرجعها اليدوي بدون صور في الأصل، فنتيجتها أقل موثوقية.")
    A("")
    md = "\n".join(L)
    (OUT / "report_pages.md").write_text(md, encoding="utf-8")
    (OUT / "report_pages.html").write_text(md_to_html(md), encoding="utf-8")


def md_to_html(md):
    import html as H
    import re

    def inline(t):
        t = H.escape(t)
        t = re.sub(r"`([^`]+)`", r'<code dir="ltr">\1</code>', t)
        t = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", t)
        return t

    out, lines, i = [], md.split("\n"), 0
    while i < len(lines):
        ln = lines[i]
        if not ln.strip():
            i += 1
            continue
        if ln.startswith("#"):
            lv = len(ln) - len(ln.lstrip("#"))
            out.append(f"<h{lv}>{inline(ln[lv:].strip())}</h{lv}>")
            i += 1
            continue
        if ln.startswith("|"):
            block = []
            while i < len(lines) and lines[i].startswith("|"):
                block.append(lines[i])
                i += 1
            cells = [[c.strip() for c in r.strip().strip("|").split("|")] for r in block]
            head, body = cells[0], [r for r in cells[1:] if not re.match(r"^-{2,}$", r[0].replace(" ", ""))]
            cls = ' class="keep"' if len(body) <= 14 else ""
            out.append(f"<table{cls}><thead><tr>" + "".join(f"<th>{inline(c)}</th>" for c in head) + "</tr></thead><tbody>")
            for r in body:
                out.append("<tr>" + "".join(f"<td>{inline(c)}</td>" for c in r) + "</tr>")
            out.append("</tbody></table>")
            continue
        if ln.startswith("- "):
            items = []
            while i < len(lines) and lines[i].startswith("- "):
                items.append(inline(lines[i][2:]))
                i += 1
            out.append("<ul>" + "".join(f"<li>{x}</li>" for x in items) + "</ul>")
            continue
        para = [ln]
        i += 1
        while i < len(lines) and lines[i].strip() and not lines[i].startswith(("|", "#", "- ")):
            para.append(lines[i])
            i += 1
        out.append("<p>" + inline(" ".join(para)) + "</p>")

    css = """
    @page { size: A4; margin: 16mm 14mm; }
    body { direction: rtl; text-align: right; font-family: 'Noto Naskh Arabic', serif;
           font-size: 10.5pt; line-height: 1.65; color: #111; }
    h1 { font-size: 17pt; margin: 0 0 10pt 0; line-height: 1.4; }
    h2 { font-size: 13pt; margin: 15pt 0 6pt 0; border-bottom: 1px solid #bbb; padding-bottom: 3pt; }
    p { margin: 0 0 7pt 0; }
    ul { margin: 0 0 8pt 0; padding-right: 16pt; }
    table { width: 100%; border-collapse: collapse; margin: 6pt 0 10pt 0; font-size: 8.6pt; }
    th, td { border: 1px solid #999; padding: 2.5pt 3.5pt; text-align: center; }
    th { background: #ececec; }
    tr { page-break-inside: avoid; }
    thead { display: table-header-group; }
    table.keep { page-break-inside: avoid; }
    h2 { page-break-after: avoid; }
    code { font-family: 'DejaVu Sans Mono', monospace; font-size: 8.6pt; direction: ltr;
           unicode-bidi: embed; white-space: nowrap; }
    """
    return ('<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8">'
            f"<title>وحدة الرمز على سبع صفحات</title><style>{css}</style></head><body>"
            + "\n".join(out) + "</body></html>")


if __name__ == "__main__":
    main()
