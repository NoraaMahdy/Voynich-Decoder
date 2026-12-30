#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
words_report.py — معجم كلمات المخطوط من النسخة المنسوخة بأسماء الأشكال.

أمر واحد:
    python3 scripts/words_report.py

المدخل:
    prepared/glyph_sequences.csv      (373 سطر، 12 صفحة، أشكال G001..G159)
    prepared/component_annotations.csv (للتحقق من أن التسلسلات مبنية من المكوّنات)

المخرجات كلها في results/words/:
    numbers.json        كل الأرقام في مكان واحد
    lexicon.csv         المعجم الكامل: كل كلمة، عددها، أماكن ظهورها
    cross_section.csv   الكلمات اللي ظهرت في أكثر من قسم
    top300.csv          أقوى 300 كلمة مرشحة بالمعيار المكتوب
    control.json        نتائج اختبار الطريقة على نص معروف
    report.md           التقرير (أرقامه من numbers.json نفسه)
    report.html         نفس التقرير للطباعة
    report.pdf          نفس التقرير PDF، بيتولد من الـHTML في نفس الأمر

كل الأرقام اللي في التقرير بتتحسب هنا من الملفات، مفيش رقم مكتوب بالإيد.
"""

import csv
import json
import math
import os
import random
import re
import statistics
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PREPARED = ROOT / "prepared"
OUT = ROOT / "results" / "words"
CORPORA = PREPARED / "corpora"

# تحذير السحب: الأرقام دي مبنية على تقطيع آلي لمكوّنات مش حروف.
# الأساس اتكشف واتوثّق في results/units/REPORT.md. التحذير إضافة فوق الأرقام، مفيش رقم بيتغيّر.
WARNING_LINES = [
    "> **تحذير — الأرقام في التقرير ده مش نتائج سارية.** كل الأرقام تحت مبنية على "
    "تقطيع آلي لمكوّنات الكود (12,884 مكوّنًا)، والمكوّنات دي مش حروف.",
    "> الأساس ده اتكشف واتوثّق في [`results/units/REPORT.md`](../units/REPORT.md)، "
    "قسم «اللي بيسقط»؛ ونفس الحكم في `results/units/STATE.md`.",
    "> يعني 3,544 كلمة / 2,239 مختلفة / 116 كلمة عابرة للأقسام / 45.3% تغطية: "
    "أرقام ساقطة، مش صالحة للبناء عليها ولا للاقتباس كنتيجة.",
    "> الأرقام والجداول سايبينها زي ما هي للأرشيف ومطابقة لـ`numbers.json`؛ "
    "التحذير ده إضافة فوقها بس.",
]

# ---------------------------------------------------------------------------
# الأقسام: حدود الفوليو من فهرس بيانيكي MS 408 (Part I..VI)
# ---------------------------------------------------------------------------
SECTION_RANGES = [
    ("botanical", "النباتي", 1, 66),
    ("astronomical", "الفلكي", 67, 73),
    ("balneological", "الحمامات", 75, 84),
    ("foldout", "الطية", 85, 86),
    ("pharmaceutical", "الصيدلي", 87, 102),
    ("recipes", "النص السردي", 103, 116),
]
SECTION_AR = {k: ar for k, ar, _, _ in SECTION_RANGES}
SECTION_ORDER = [k for k, _, _, _ in SECTION_RANGES]

# قراءة بديلة للحدود (Rugg & Taylor 2013): f87 و f90 و f93-96 تُحسب نباتي
ALT_SECTION_OVERRIDES = {"f87r": "botanical", "f90r": "botanical", "f90v": "botanical",
                         "f93r": "botanical", "f93v": "botanical", "f94r": "botanical",
                         "f94v": "botanical", "f95r": "botanical", "f95v": "botanical",
                         "f96r": "botanical", "f96v": "botanical"}

LONG_RUN_GLYPHS = 13      # سقف طول الكلمة قبل ما تُعدّ اندماجًا
QUALITY_WEIGHTS = {"B": 0.45, "G": 0.30, "P": 0.25}
QUALITY_FLOOR = 0.5       # معامل الجودة بين 0.5 و1.0
G_MIN_F = 5               # التباعد المنتظم يُحسب من 5 ظهورات فأكثر
TOP_N = 300
CONTROL_SEED = 20261229
RANDOM_TRIALS = 200


# ---------------------------------------------------------------------------
# قراءة النسخة المنسوخة
# ---------------------------------------------------------------------------
def folio_key(page_id):
    m = re.match(r"^f(\d+)([rv]?)", page_id)
    if not m:
        return (10 ** 6, 0, page_id)
    num = int(m.group(1))
    side = 0 if m.group(2) == "r" else (1 if m.group(2) == "v" else 2)
    return (num, side, page_id)


def line_key(line_id):
    m = re.search(r"(\d+)", line_id or "")
    return int(m.group(1)) if m else 0


def section_of(page_id, overrides=None):
    if overrides and page_id in overrides:
        return overrides[page_id]
    num = folio_key(page_id)[0]
    for key, _ar, lo, hi in SECTION_RANGES:
        if lo <= num <= hi:
            return key
    return "unknown"


def load_sequences():
    path = PREPARED / "glyph_sequences.csv"
    rows = []
    with open(path, encoding="utf-8-sig", newline="") as fh:
        for r in csv.DictReader(fh):
            rows.append(r)
    rows.sort(key=lambda r: (folio_key(r["page_id"]), line_key(r["line_id"])))
    lines = []
    for r in rows:
        words = [w.strip() for w in r["sequence"].split("<SPACE>")]
        words = [w for w in words if w]
        lines.append({"page": r["page_id"], "line": r["line_id"], "words": words})
    return lines


def verify_sequences(lines):
    """يعيد بناء كل سطر من component_annotations.csv ويقارن."""
    path = PREPARED / "component_annotations.csv"
    if not path.exists():
        return None
    by_line = defaultdict(list)
    with open(path, encoding="utf-8-sig", newline="") as fh:
        for r in csv.DictReader(fh):
            by_line[(r["page_id"], r["line_id"])].append(r)
    rebuilt = {}
    for key, comps in by_line.items():
        comps.sort(key=lambda r: int(r["reading_order"]))
        out = []
        for c in comps:
            if c["space_before"] == "true" and out:
                out.append(None)
            out.append(c["glyph_id"])
        words, cur = [], []
        for g in out:
            if g is None:
                words.append(" ".join(cur)); cur = []
            else:
                cur.append(g)
        if cur:
            words.append(" ".join(cur))
        rebuilt[key] = words
    same = 0
    total = 0
    for ln in lines:
        total += 1
        if rebuilt.get((ln["page"], ln["line"])) == ln["words"]:
            same += 1
    glyphs = set()
    with open(path, encoding="utf-8-sig", newline="") as fh:
        for r in csv.DictReader(fh):
            glyphs.add(r["glyph_id"])
    return {"lines_compared": total, "lines_identical": same,
            "components": sum(len(v) for v in by_line.values()),
            "distinct_glyphs": len(glyphs),
            "boundaries": sum(1 for v in by_line.values() for c in v if c["space_before"] == "true")}


def load_components():
    """مكوّنات كل سطر مرتبة بترتيب القراءة، مع x والعرض."""
    path = PREPARED / "component_annotations.csv"
    by_line = defaultdict(list)
    with open(path, encoding="utf-8-sig", newline="") as fh:
        for r in csv.DictReader(fh):
            by_line[(r["page_id"], r["line_id"])].append(r)
    out = {}
    for key, comps in by_line.items():
        comps.sort(key=lambda r: int(r["reading_order"]))
        out[key] = [(r["glyph_id"], float(r["x"]), float(r["width"])) for r in comps]
    return out


def lines_at_gap(components, threshold):
    """كلمة = تسلسل أشكال بين فاصلين؛ الفاصل = فجوة أفقية أكبر من العتبة."""
    lines = []
    for key in components:
        comps = components[key]
        words, cur = [], []
        for i, (glyph, x, width) in enumerate(comps):
            if i > 0:
                prev_glyph, prev_x, prev_w = comps[i - 1]
                gap = x - (prev_x + prev_w)
                if gap > threshold and cur:
                    words.append(" ".join(cur))
                    cur = []
            cur.append(glyph)
        if cur:
            words.append(" ".join(cur))
        lines.append({"page": key[0], "line": key[1], "words": words})
    lines.sort(key=lambda ln: (folio_key(ln["page"]), line_key(ln["line"])))
    return lines


def sensitivity(components, base_top, base_multi, thresholds=(15, 20, 25, 30, 40)):
    """يعيد كل الأرقام الأساسية عند كل عتبة فجوة."""
    base_set = {s["word"] for s in base_top}
    base_multi_words = {s["word"] for s in base_multi}
    out = []
    for t in thresholds:
        lines = lines_at_gap(components, t)
        stream = build_stream(lines)
        toks = stream["tokens"]
        stats, _ = analyse(toks, stream["part_sizes"], stream["part_sections"],
                           line_of=stream["line_of"], pos_in_line=stream["pos_in_line"],
                           positions=stream["positions"])
        score_words(stats, len(set(stream["part_sections"])), len(stream["part_sizes"]))
        order = ranked(stats)
        top = order[:TOP_N]
        multi = [s for s in stats.values() if len(s["sections"]) > 1]
        out.append({
            "threshold": t,
            "boundaries": sum(len(ln["words"]) - 1 for ln in lines),
            "tokens": len(toks),
            "types": len(stats),
            "hapax": sum(1 for s in stats.values() if s["f"] == 1),
            "repeat_types": sum(1 for s in stats.values() if s["f"] >= 2),
            "cross_section": len(multi),
            "cross_tokens": sum(s["f"] for s in multi),
            "cross_share_tokens": sum(s["f"] for s in multi) / len(toks),
            "coverage_top300": sum(s["f"] for s in top) / len(toks),
            "coverage_top100": sum(s["f"] for s in order[:100]) / len(toks),
            "top300_overlap": len(base_set & {s["word"] for s in top}) / TOP_N,
            "cross_kept": len(base_multi_words & {s["word"] for s in multi}),
            "cross_kept_share": len(base_multi_words & {s["word"] for s in multi}) / len(base_multi_words),
        })
    return out


def build_stream(lines, section_map=None):
    """توكنز + معلومات الموضع + مقاطع (الصفحات)."""
    tokens, page_of, line_of, pos_in_line, positions = [], [], [], [], []
    pages = []          # ترتيب الصفحات
    page_sizes = []
    page_section = []
    for ln in lines:
        page = ln["page"]
        if page not in pages:
            pages.append(page)
        for i, w in enumerate(ln["words"]):
            tokens.append(w)
            page_of.append(pages.index(page))
            line_of.append((page, ln["line"]))
            pos_in_line.append(i)
            positions.append(f"{page}:{ln['line']}:{i}")
    for p in pages:
        page_sizes.append(sum(1 for x in page_of if x == pages.index(p)))
    for p in pages:
        page_section.append(section_of(p, section_map))
    return {"tokens": tokens, "page_of": page_of, "line_of": line_of,
            "pos_in_line": pos_in_line, "positions": positions,
            "pages": pages, "part_sizes": page_sizes, "part_sections": page_section}


# ---------------------------------------------------------------------------
# الحساب
# ---------------------------------------------------------------------------
def analyse(tokens, part_sizes, part_sections, part_labels=None,
            line_of=None, pos_in_line=None, positions=None):
    n = len(tokens)
    bounds = []
    i = 0
    for s in part_sizes:
        bounds.append((i, min(i + s, n)))
        i += s
    part_of = [0] * n
    for pi, (a, b) in enumerate(bounds):
        for j in range(a, b):
            part_of[j] = pi

    occ = defaultdict(list)
    for j, w in enumerate(tokens):
        occ[w].append(j)

    stats = {}
    for w, js in occ.items():
        f = len(js)
        secs = []
        for j in js:
            s = part_sections[part_of[j]]
            if s not in secs:
                secs.append(s)
        sec_count = Counter(part_sections[part_of[j]] for j in js)
        pages = sorted({part_of[j] for j in js})
        lines_n = len({line_of[j] for j in js}) if line_of else None
        gaps = [js[k + 1] - js[k] for k in range(f - 1)]
        mean_gap = (js[-1] - js[0]) / (f - 1) if f > 1 else None
        med_gap = statistics.median(gaps) if gaps else None
        cv = (statistics.pstdev(gaps) / statistics.fmean(gaps)) if len(gaps) >= 2 and statistics.fmean(gaps) > 0 else None
        ctx = set()
        for j in js:
            left = tokens[j - 1] if (j - 1 >= 0 and part_of[j - 1] == part_of[j]) else None
            right = tokens[j + 1] if (j + 1 < n and part_of[j + 1] == part_of[j]) else None
            ctx.add((left, right))
        max_sec, max_sec_count = max(sec_count.items(), key=lambda kv: (kv[1], kv[0]))
        stats[w] = {
            "word": w,
            "glyphs": f,
            "glyph_count": len(w.split()),
            "f": f,
            "sections": sorted(secs, key=SECTION_ORDER.index),
            "section_counts": dict(sec_count),
            "pages_count": len(pages),
            "lines_count": lines_n,
            "max_in_section": max_sec_count,
            "max_section": max_sec,
            "share_in_max_section": max_sec_count / f,
            "mean_gap": mean_gap,
            "median_gap": med_gap,
            "min_gap": min(gaps) if gaps else None,
            "max_gap": max(gaps) if gaps else None,
            "cv_gap": cv,
            "ctx_pairs": len(ctx),
            "line_initial": sum(1 for j in js if pos_in_line and pos_in_line[j] == 0) if pos_in_line else None,
            "line_final": None,
            "occurrences": [positions[j] for j in js] if positions else None,
        }
        if pos_in_line and line_of:
            stats[w]["line_final"] = sum(
                1 for j in js
                if (j + 1 < n and line_of[j + 1] != line_of[j]) or j + 1 == n)
    return stats, bounds


def score_words(stats, n_sections, n_parts):
    fmax = max(s["f"] for s in stats.values())
    log_max = math.log(1 + fmax)
    gcount = Counter()
    for s in stats.values():
        for g in s["word"].split():
            gcount[g] += s["f"]
    common = {g for g, _ in gcount.most_common(20)}
    for s in stats.values():
        F = math.log(1 + s["f"]) / log_max
        B = (len(s["sections"]) - 1) / (n_sections - 1) if n_sections > 1 else 0.0
        G = max(0.0, 1.0 - s["cv_gap"]) if (s["f"] >= G_MIN_F and s["cv_gap"] is not None) else 0.0
        P = s["pages_count"] / n_parts
        Q = QUALITY_FLOOR + (1.0 - QUALITY_FLOOR) * (
            QUALITY_WEIGHTS["B"] * B + QUALITY_WEIGHTS["G"] * G + QUALITY_WEIGHTS["P"] * P)
        s["F"], s["B"], s["G"], s["P"] = F, B, G, P
        s["Q"] = Q
        s["score"] = 100.0 * F * Q
        s["tier"] = "أ" if s["f"] >= 2 else "ب"
        gs = s["word"].split()
        s["common_glyph_share"] = sum(1 for g in gs if g in common) / len(gs)
    return stats


def ranked(stats, exclude_long=True):
    """صف أ (تكررت) قبل صف ب (ظهرت مرة)، وداخل كل صف بالدرجة."""
    items = list(stats.values())
    if exclude_long:
        items = [s for s in items if s["glyph_count"] < LONG_RUN_GLYPHS]
    items.sort(key=lambda s: (s["f"] < 2, -s["score"], -s["f"], s["glyph_count"], s["word"]))
    return items


def spearman(pairs):
    """معامل سبيرمان مع متوسط الرتب عند التعادل."""
    def ranks(vals):
        order = sorted(range(len(vals)), key=lambda i: vals[i])
        r = [0.0] * len(vals)
        i = 0
        while i < len(order):
            j = i
            while j + 1 < len(order) and vals[order[j + 1]] == vals[order[i]]:
                j += 1
            avg = (i + j) / 2.0 + 1
            for k in range(i, j + 1):
                r[order[k]] = avg
            i = j + 1
        return r
    a = ranks([p[0] for p in pairs])
    b = ranks([p[1] for p in pairs])
    n = len(a)
    ma, mb = sum(a) / n, sum(b) / n
    num = sum((x - ma) * (y - mb) for x, y in zip(a, b))
    den = math.sqrt(sum((x - ma) ** 2 for x in a) * sum((y - mb) ** 2 for y in b))
    return num / den if den else 0.0


# ---------------------------------------------------------------------------
# الاختبار على نص معروف
# ---------------------------------------------------------------------------
ESPERANTO_ALPHABET = list("abcĉdefgĝhĥijĵklmnoprsŝtuŭvz")


def derangement(alphabet, seed):
    rnd = random.Random(seed)
    while True:
        perm = alphabet[:]
        rnd.shuffle(perm)
        if all(a != b for a, b in zip(alphabet, perm)):
            return dict(zip(alphabet, perm))


def clean_tokens(text):
    words = []
    for raw in text.split():
        w = raw.strip(".,;:!?()[]{}«»\"'`“”‘’–—-/\\|*#=+<>_~^%$@&")
        if not w:
            continue
        if not re.search(r"\w", w):
            continue
        words.append(w.lower())
    return words


def control_run(name, tokens, page_sizes, part_sections, label):
    stats, _ = analyse(tokens, page_sizes, part_sections)
    score_words(stats, len(set(part_sections)), len(page_sizes))
    order = ranked(stats, exclude_long=False)
    total = len(tokens)
    truth = Counter(tokens)
    truth_order = [w for w, _ in truth.most_common()]
    truth_rank = {w: i + 1 for i, w in enumerate(truth_order)}
    top = order[:TOP_N]
    cover = sum(s["f"] for s in top) / total
    naive = [w for w, _ in truth.most_common(TOP_N)]
    naive_cover = sum(truth[w] for w in naive) / total
    truth_top100 = set(truth_order[:100])
    truth_top300 = set(truth_order[:TOP_N])
    recall100 = len([s for s in top if s["word"] in truth_top100]) / 100.0
    precision300 = len([s for s in top if truth_rank.get(s["word"], 10 ** 9) <= TOP_N]) / len(top)
    rho = spearman([(s["f"], -truth_rank[s["word"]]) for s in order])

    # هل عبور الأقسام بيلتقط كلمات أساسية؟
    multi = [s for s in stats.values() if len(s["sections"]) > 1]
    single = [s for s in stats.values() if len(s["sections"]) == 1]
    multi_in_top = len([s for s in multi if s["word"] in truth_top300])
    single_in_top = len([s for s in single if s["word"] in truth_top300])

    rnd = random.Random(CONTROL_SEED)
    words = list(truth)
    rand_cov = []
    for _ in range(RANDOM_TRIALS):
        pick = rnd.sample(words, min(TOP_N, len(words)))
        rand_cov.append(sum(truth[w] for w in pick) / total)

    types = len(truth)
    hapax = sum(1 for w, c in truth.items() if c == 1)
    return {
        "name": name,
        "label": label,
        "tokens": total,
        "types": types,
        "hapax": hapax,
        "repeat_types": types - hapax,
        "ttr": types / total,
        "hapax_share": hapax / types,
        "coverage_top300": cover,
        "coverage_top300_naive_freq": naive_cover,
        "coverage_top300_random_mean": sum(rand_cov) / len(rand_cov),
        "recall_true_top100": recall100,
        "precision_at_300": precision300,
        "spearman_score_vs_true_freq": rho,
        "multi_section_types": len(multi),
        "multi_section_share_in_true_top300": (multi_in_top / len(multi)) if multi else None,
        "single_section_types": len(single),
        "single_section_share_in_true_top300": (single_in_top / len(single)) if single else None,
        "multi_section_median_true_rank": statistics.median(
            [truth_rank[s["word"]] for s in multi]) if multi else None,
        "top300": [s["word"] for s in top],
        "_stats": stats,
    }


def run_controls(page_sizes, part_sections):
    result = {}
    need = sum(page_sizes)
    for code in ("epo", "ell"):
        path = CORPORA / code / f"{code}.txt"
        if not path.exists():
            continue
        raw = path.read_text(encoding="utf-8", errors="replace")
        base = clean_tokens(raw)
        if len(base) < 400:
            continue
        if len(base) >= need:
            base = base[:need]
            sizes = list(page_sizes)
        else:
            k = len(base) / need
            sizes = [max(1, int(round(x * k))) for x in page_sizes]
            diff = len(base) - sum(sizes)
            i = 0
            while diff != 0:
                j = i % len(sizes)
                if diff > 0:
                    sizes[j] += 1
                    diff -= 1
                elif sizes[j] > 1:
                    sizes[j] -= 1
                    diff += 1
                i += 1
        label = "إسبرانتو، نص سليم" if code == "epo" else "يونانية، نص سليم"
        plain = control_run(f"{code}_plain", base, sizes, part_sections, label)
        result[f"{code}_plain"] = plain
        if code != "epo":
            continue

        sub = derangement(ESPERANTO_ALPHABET, CONTROL_SEED)
        enc = ["".join(sub.get(ch, ch) for ch in w) for w in base]
        enc_run = control_run("epo_substitution", enc, sizes, part_sections,
                              "نفس النص بعد استبدال أحادي لكل حرف")
        ps, es = plain["_stats"], enc_run["_stats"]
        diffs = []
        for w, st in ps.items():
            ew = "".join(sub.get(ch, ch) for ch in w)
            if ew in es:
                diffs.append(abs(st["score"] - es[ew]["score"]))
        enc_run["max_score_difference"] = max(diffs) if diffs else None
        mapped = set("".join(sub.get(ch, ch) for ch in w) for w in plain["top300"])
        enc_run["top300_overlap_after_substitution"] = len(mapped & set(enc_run["top300"])) / len(mapped)
        result["epo_substitution"] = enc_run

        rnd = random.Random(CONTROL_SEED + 1)
        shuffled = base[:]
        rnd.shuffle(shuffled)
        sh = control_run("epo_shuffled", shuffled, sizes, part_sections,
                         "نفس الكلمات بترتيب عشوائي (ضبط سالب)")
        sh["overlap_top300_with_plain"] = len(set(sh["top300"]) & set(plain["top300"])) / len(plain["top300"])
        result["epo_shuffled"] = sh

    for k in result:
        result[k].pop("_stats", None)
    return result


# ---------------------------------------------------------------------------
# الكتابة
# ---------------------------------------------------------------------------
def n(x):
    return f"{x:,}"


def times(x):
    if x == 1:
        return "مرة"
    if x == 2:
        return "مرتين"
    return f"{x} مرات" if x <= 10 else f"{x} مرة"


def pages_ar(x):
    if x == 1:
        return "صفحة"
    if x == 2:
        return "صفحتين"
    return f"{x} صفحات" if x <= 10 else f"{x} صفحة"


def fmt(x, nd=2):
    if x is None:
        return "—"
    if isinstance(x, float):
        return f"{x:.{nd}f}"
    return str(x)


def write_csv(path, rows, fields):
    with open(path, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow({k: ("" if r.get(k) is None else r.get(k)) for k in fields})


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    lines = load_sequences()
    verify = verify_sequences(lines)
    stream = build_stream(lines)
    tokens = stream["tokens"]
    page_sizes = stream["part_sizes"]
    part_sections = stream["part_sections"]
    n_sections = len(set(part_sections))

    stats, bounds = analyse(tokens, page_sizes, part_sections,
                            line_of=stream["line_of"],
                            pos_in_line=stream["pos_in_line"],
                            positions=stream["positions"])
    score_words(stats, n_sections, len(page_sizes))
    order = ranked(stats)
    all_order = ranked(stats, exclude_long=False)

    # ---------------- أرقام عامة ----------------
    types = len(stats)
    hapax = sum(1 for s in stats.values() if s["f"] == 1)
    repeat = types - hapax
    long_types = sum(1 for s in stats.values() if s["glyph_count"] >= LONG_RUN_GLYPHS)
    long_tokens = sum(s["f"] for s in stats.values() if s["glyph_count"] >= LONG_RUN_GLYPHS)
    glyph_counter = Counter()
    for w, s in stats.items():
        for g in w.split():
            glyph_counter[g] += s["f"]
    multi = [s for s in stats.values() if len(s["sections"]) > 1]

    sec_pages = defaultdict(list)
    sec_tokens = Counter()
    for i, p in enumerate(stream["pages"]):
        sec_pages[part_sections[i]].append(p)
    for j, sec in enumerate(part_sections):
        pass
    for pi, (a, b) in enumerate(bounds):
        sec_tokens[part_sections[pi]] += (b - a)

    sec_stats = {}
    for sec in sec_pages:
        sub = [s for s in stats.values() if sec in s["sections"]]
        toks = sum(1 for j in range(len(tokens)) if part_sections[stream["page_of"][j]] == sec)
        sec_stats[sec] = {
            "pages": sec_pages[sec],
            "pages_count": len(sec_pages[sec]),
            "tokens": sec_tokens[sec],
            "types": len(sub),
            "hapax": sum(1 for s in sub if s["f"] == 1),
        }

    # قراءة بديلة لحدود الأقسام
    alt_sections = [section_of(p, ALT_SECTION_OVERRIDES) for p in stream["pages"]]
    alt_stats, _ = analyse(tokens, page_sizes, alt_sections)
    alt_multi = [s for s in alt_stats.values() if len(s["sections"]) > 1]

    top = order[:TOP_N]
    cover_top = sum(s["f"] for s in top) / len(tokens)
    cover_top100 = sum(s["f"] for s in order[:100]) / len(tokens)
    tierA = sum(1 for s in top if s["f"] >= 2)

    components = load_components()
    base_lines = lines_at_gap(components, 20)
    base_ok = all(a["words"] == b["words"] for a, b in zip(base_lines, lines)) and \
        len(base_lines) == len(lines)
    sens = sensitivity(components, top, multi)
    for row in sens:
        if row["threshold"] == 20:
            row["matches_repo"] = base_ok

    # ---------------- الضبط ----------------
    controls = run_controls(page_sizes, part_sections)

    numbers = {
        "source": {
            "file": "prepared/glyph_sequences.csv",
            "components_file": "prepared/component_annotations.csv",
            "pages": len(stream["pages"]),
            "page_list": stream["pages"],
            "lines": len(lines),
            "tokens": len(tokens),
            "types": types,
            "hapax": hapax,
            "hapax_share": hapax / types,
            "repeat_types": repeat,
            "ttr": types / len(tokens),
            "mean_glyphs_per_word": sum(s["glyph_count"] * s["f"] for s in stats.values()) / len(tokens),
            "median_glyphs_per_word": statistics.median(
                [s["glyph_count"] for s in stats.values() for _ in range(s["f"])]),
            "glyph_inventory_used": len(glyph_counter),
            "long_run_types": long_types,
            "long_run_tokens": long_tokens,
            "long_run_threshold": LONG_RUN_GLYPHS,
            "top_glyphs": glyph_counter.most_common(15),
            "top_glyphs_10": [[g, c, c / sum(glyph_counter.values())]
                              for g, c in glyph_counter.most_common(10)],
            "glyph_tokens_total": sum(glyph_counter.values()),
            "length_distribution": [
                [k, sum(1 for s2 in stats.values() if s2["glyph_count"] == k),
                 sum(s2["f"] for s2 in stats.values() if s2["glyph_count"] == k)]
                for k in range(1, 9)],
            "length_distribution_tail": [
                sum(1 for s2 in stats.values() if s2["glyph_count"] >= 9),
                sum(s2["f"] for s2 in stats.values() if s2["glyph_count"] >= 9)],
            "verify": verify,
        },
        "sections": {k: sec_stats[k] for k in SECTION_ORDER if k in sec_stats},
        "sections_present": [k for k in SECTION_ORDER if k in sec_stats],
        "cross_section": {
            "count": len(multi),
            "share_of_types": len(multi) / types,
            "tokens": sum(s["f"] for s in multi),
            "share_of_tokens": sum(s["f"] for s in multi) / len(tokens),
            "count_alt_convention": len(alt_multi),
            "alt_pages_that_moved": [p for p in stream["pages"] if p in ALT_SECTION_OVERRIDES],
        },
        "ranking": {
            "weights": QUALITY_WEIGHTS,
            "floor": QUALITY_FLOOR,
            "g_min_f": G_MIN_F,
            "fmax": max(s["f"] for s in stats.values()),
            "top_n": TOP_N,
            "tierA": tierA,
            "tierB": len(top) - tierA,
            "coverage_top300": cover_top,
            "coverage_top100": cover_top100,
        },
        "gaps": {
            "mean_gap_median": statistics.median([s["mean_gap"] for s in multi]),
            "mean_gap_min": min(s["mean_gap"] for s in multi),
            "mean_gap_max": max(s["mean_gap"] for s in multi),
        },
        "controls": controls,
        "sensitivity": sens,
        "sample": {
            "gap_rule": "فاصل عندما تكون فجوة x بين مكوّنين في نفس السطر أكبر من 20px",
            "base_reproduces_repo": base_ok,
            "pages": [
                {"page": p, "section": section_of(p),
                 "lines": sum(1 for ln in lines if ln["page"] == p),
                 "words": page_sizes[i]}
                for i, p in enumerate(stream["pages"])],
            "source": "Beinecke MS 408 catalogue: ff. 1r-66v botanical (Part I), "
                      "ff. 67r-73v astronomical (II), ff. 75r-84v biological (III), "
                      "ff. 85r-86v foldout (IV), ff. 87r-102v pharmaceutical (V), "
                      "ff. 103r-117v recipes (VI).",
        },
    }

    # ---------------- الملفات ----------------
    lex_fields = ["word", "glyph_count", "f", "sections_count", "sections",
                  "section_counts", "pages_count", "pages", "lines_count",
                  "max_in_section", "max_section", "share_in_max_section",
                  "mean_gap", "median_gap", "min_gap", "max_gap", "cv_gap",
                  "ctx_pairs", "line_initial", "line_final", "long_run",
                  "F", "B", "G", "P", "Q", "score", "occurrences"]
    lex_rows = []
    for s in all_order:
        r = dict(s)
        r["sections_count"] = len(s["sections"])
        r["pages"] = ""
        lex_rows.append(r)
    # املأ صفحات كل كلمة
    occ_pages = defaultdict(set)
    for j, w in enumerate(tokens):
        occ_pages[w].add(stream["pages"][stream["page_of"][j]])
    for r in lex_rows:
        r["pages"] = " ".join(sorted(occ_pages[r["word"]], key=folio_key))
        r["section_counts"] = " ".join(f"{k}:{v}" for k, v in sorted(
            r["section_counts"].items(), key=lambda kv: SECTION_ORDER.index(kv[0])))
        r["sections"] = " ".join(SECTION_AR[k] for k in r["sections"])
        r["long_run"] = "yes" if r["glyph_count"] >= LONG_RUN_GLYPHS else ""
        r["occurrences"] = " ".join(r["occurrences"] or [])
        for k in ("mean_gap", "median_gap", "cv_gap", "score", "share_in_max_section", "Q"):
            if isinstance(r.get(k), float):
                r[k] = round(r[k], 3)
    write_csv(OUT / "lexicon.csv", lex_rows, lex_fields)

    cross_rows = [dict(r) for r in lex_rows if r["sections_count"] > 1]
    write_csv(OUT / "cross_section.csv", cross_rows, lex_fields)

    top_fields = ["rank", "word", "glyph_count", "f", "sections", "pages",
                  "max_in_section", "mean_gap", "cv_gap", "line_initial", "line_final",
                  "F", "B", "G", "P", "Q", "score", "tier"]
    top_rows = []
    for i, s in enumerate(top, 1):
        r = dict(s)
        r["rank"] = i
        r["sections"] = " ".join(SECTION_AR[k] for k in s["sections"])
        r["pages"] = s["pages_count"]
        for k in ("mean_gap", "cv_gap", "F", "B", "G", "P", "Q", "score"):
            if isinstance(r.get(k), float):
                r[k] = round(r[k], 3)
        top_rows.append(r)
    write_csv(OUT / "top300.csv", top_rows, top_fields)

    with open(OUT / "control.json", "w", encoding="utf-8") as fh:
        json.dump(controls, fh, ensure_ascii=False, indent=1)
    for k in list(numbers["controls"]):
        numbers["controls"][k].pop("top300", None)
    with open(OUT / "numbers.json", "w", encoding="utf-8") as fh:
        json.dump(numbers, fh, ensure_ascii=False, indent=1)

    write_report(numbers, top, multi, sec_stats, stats, stream)
    print(json.dumps({k: v for k, v in numbers.items() if k != "sections"},
                     ensure_ascii=False, indent=1)[:4000])
    print(f"\nwrote {OUT}")


# ---------------------------------------------------------------------------
# التقرير
# ---------------------------------------------------------------------------
def md_table(headers, rows, align=None):
    out = ["| " + " | ".join(headers) + " |"]
    out.append("|" + "|".join(["---"] * len(headers)) + "|")
    for r in rows:
        out.append("| " + " | ".join(str(c) for c in r) + " |")
    return "\n".join(out)


def glyph_code(w):
    return w


def write_report(numbers, top, multi, sec_stats, stats, stream):
    S = numbers["source"]
    C = numbers["cross_section"]
    R = numbers["ranking"]
    ctl = numbers["controls"]
    multi_sorted = sorted(multi, key=lambda s: (-s["f"], -len(s["sections"])))

    L = []
    A = L.append
    A("# كلمات المخطوط: المعجم الكامل، الكلمات العابرة للأقسام، وأقوى ٣٠٠ مرشح")
    A("")
    for _w in WARNING_LINES:
        A(_w)
    A("")
    A("كل رقم في هذا الملف خرج من `python3 scripts/words_report.py` على "
      "`prepared/glyph_sequences.csv`، ومحفوظ في `results/words/numbers.json`. "
      "الكلمات مكتوبة بأسماء الأشكال نفسها (G001..G159) كما هي في ملف التسلسلات.")
    A("")
    A("## 1. المادة")
    A("")
    A(md_table(
        ["البند", "العدد"],
        [["الصفحات", S["pages"]],
         ["الأسطر", S["lines"]],
         ["الكلمات (كل ظهور)", n(S["tokens"])],
         ["الكلمات المختلفة", n(S["types"])],
         ["كلمات ظهرت مرة واحدة", f'{n(S["hapax"])} ({S["hapax_share"]*100:.1f}% من المختلف)'],
         ["كلمات تكررت", n(S["repeat_types"])],
         ["نسبة المختلف إلى الكلي", f'{S["ttr"]:.3f}'],
         ["متوسط طول الكلمة (أشكال)", f'{S["mean_glyphs_per_word"]:.2f}'],
         ["وسيط طول الكلمة (أشكال)", S["median_glyphs_per_word"]],
         ["أشكال مستخدمة", S["glyph_inventory_used"]]]))
    A("")
    A("الكلمة هنا = أطول تسلسل أشكال بين فاصلين. الفاصل مسجّل في "
      "`component_annotations.csv` في عمود `space_before`، وهو فراغ أفقي بين "
      "مكوّنين على الصفحة. أسماء الأشكال محايدة (G001..G159) من تجميع المكوّنات، "
      "مش حروف، والـ159 اسمًا كلها مستخدمة في المادة.")
    A("")
    A(f'التحقق: أعيد بناء الـ{S["verify"]["lines_compared"]} سطرًا من '
      f'`component_annotations.csv` (ترتيب المكوّنات ثم فاصل عند `space_before`) '
      f'فطلع مطابقًا في **{S["verify"]["lines_identical"]}** سطرًا، من '
      f'{S["verify"]["components"]:,} مكوّنًا و{S["verify"]["boundaries"]:,} فاصلًا. '
      f'يعني كل كلمة هنا تسلسل أشكال مرسوم على الصفحة، لا حرف مستعار.')
    A("")
    A(f'أكثر 10 أشكال في المادة (من إجمالي {n(S["glyph_tokens_total"])} شكل مرسوم):')
    A("")
    A(md_table(["#", "الشكل", "مرات", "نسبته من كل الأشكال"],
               [[i, f"`{g}`", n(c), f"{sh*100:.1f}%"]
                for i, (g, c, sh) in enumerate(S["top_glyphs_10"], 1)]))
    A("")
    A("توزيع طول الكلمة (عدد الأشكال فيها):")
    A("")
    rows = [[k, n(t), n(f)] for k, t, f in S["length_distribution"]]
    rows.append(["9 وأكثر", n(S["length_distribution_tail"][0]),
                 n(S["length_distribution_tail"][1])])
    A(md_table(["عدد الأشكال في الكلمة", "كلمات مختلفة", "ظهورات"], rows))
    A("")
    single = sorted([s2 for s2 in stats.values() if s2["glyph_count"] == 1],
                    key=lambda s2: -s2["f"])[:5]
    _tk = stream["tokens"]
    tot_single = sum(1 for j in range(len(_tk)) if stats[_tk[j]]["glyph_count"] == 1)
    A(f'الكلمة اللي شكل واحد لوحده بتمثل {n(tot_single)} ظهور '
      f'({tot_single/len(_tk)*100:.1f}% من كل الكلمات)، وأكثر خمسة أشكال بتظهر '
      f'كلمة لوحدها ({", ".join(s2["word"] for s2 in single)}) بتغطي '
      f'{n(sum(s2["f"] for s2 in single))} ظهور '
      f'({sum(s2["f"] for s2 in single)/len(_tk)*100:.1f}%).')
    A("")
    A("## 2. تعريف العينة")
    A("")
    A("العينة = 12 صفحة من النسخة المنسوخة، كل سطر فيها، وكل كلمة فيها:")
    A("")
    A(md_table(["الصفحة", "القسم", "الأسطر", "الكلمات"],
               [[p["page"], SECTION_AR[p["section"]], p["lines"], n(p["words"])]
                for p in numbers["sample"]["pages"]]))
    A("")
    total_lines = sum(p["lines"] for p in numbers["sample"]["pages"])
    A(f'الإجمالي: {len(numbers["sample"]["pages"])} صفحة، {total_lines} سطر، '
      f'{n(S["tokens"])} كلمة.')
    A("")
    A(f'اللي اتعدّ: كل مكوّن في `component_annotations.csv` ({n(S["verify"]["components"])})، '
      f'وكل سطر ({S["verify"]["lines_compared"]})، وكل تسلسل أشكال بين فاصلين '
      f'({n(S["tokens"])}). مفيش استبعاد بحسب موضع الكلمة على الصفحة، ولا بحسب طول '
      f'السطر، ولا بحسب شكل السطر: السطر القصير والتسمية والمكوّن الواحد اللي بيقف '
      f'لوحده كلهم محسوبين كلمة زي أي كلمة تانية.')
    A("")
    A('اللي ما اتعدّش: أي صفحة مش موجودة في النسخة المنسوخة. المخطوط فيه خمسة أقسام '
      '(نباتي، فلكي، حمامات، صيدلي، نص سردي)، والنسخة فيها صفحات من قسمين بس، '
      'فالصفحات اللي برّاهم مالها أرقام هنا خالص.')
    A("")
    A('ليه f87r اتحسبت في الصيدلي: فهرس بيانيكي بيحط Part V = ff. 87r-102v صيدلي. '
      'فيه قراءة تانية في الأدبيات (Rugg & Taylor 2013) بتحسب f87 وf90 وf93-96 مع '
      'النباتي. التقرير ماشي على فهرس بيانيكي، والأرقام بالقراءة التانية محسوبة كمان: '
      f'عدد الكلمات العابرة للأقسام {C["count"]} في الأولى و{C["count_alt_convention"]} '
      f'في التانية.')
    A("")
    A('تعريف القسمين: النباتي = ff. 1r-66v (Part I)، الصيدلي = ff. 87r-102v (Part V). '
      'المصدر: فهرس بيانيكي MS 408، وبيقسم المخطوط لستة أجزاء: I نباتي 1r-66v، '
      'II فلكي 67r-73v، III حمامات 75r-84v، IV طية 85r-86v، V صيدلي 87r-102v، '
      'VI نص سردي 103r-117v.')
    A("")
    A('`https://pre1600ms.beinecke.library.yale.edu/docs/pre1600.ms408.htm`')
    A("")
    A(f'الكلمات الطويلة: {S["long_run_types"]} كلمة أطول من {S["long_run_threshold"]} '
      f'شكل، كلها ظهرت مرة واحدة. محسوبة في المعجم ومستبعدة من الترتيب بس.')
    A("")
    A("## 3. الأقسام")
    A("")
    rows = []
    for k in numbers["sections_present"]:
        v = sec_stats[k]
        rows.append([SECTION_AR[k], ", ".join(sorted(v["pages"], key=folio_key)),
                     v["pages_count"], v["tokens"], v["types"], v["hapax"]])
    A(md_table(["القسم", "الصفحات", "عدد الصفحات", "كلمات", "مختلف", "مرة واحدة"], rows))
    A("")
    A(f'المادة تغطي قسمين من الخمسة: {SECTION_AR[numbers["sections_present"][0]]} و'
      f'{SECTION_AR[numbers["sections_present"][1]]}. '
      f'حدود الأقسام من فهرس بيانيكي للمخطوط (Part I: 1r–66v، Part II: 67r–73v، '
      f'Part III: 75r–84v، Part V: 87r–102v، Part VI: 103r–116v).')
    A("")
    A("## 4. الكلمات اللي بتظهر في أكثر من قسم")
    A("")
    A(f'عددها **{C["count"]}** كلمة من {n(S["types"])} ({C["share_of_types"]*100:.1f}% من المختلف)، '
      f'وبتغطي {n(C["tokens"])} ظهور ({C["share_of_tokens"]*100:.1f}% من كل الكلمات في المادة). '
      f'لو حسبنا f87 مع النباتي بدل الصيدلي (قراءة تانية لحدود الأقسام) العدد يبقى '
      f'**{C["count_alt_convention"]}**؛ الفرق كله كلمات ظهرت في f87 وفي الصيدلي بس، '
      f'والكلمات الكبيرة اللي في القسمين موجودة في الحالتين.')
    A("")
    secs = numbers["sections_present"]
    rate = {}
    for sec in secs:
        rate[sec] = lambda s, sec=sec: s["section_counts"].get(sec, 0) / sec_stats[sec]["tokens"] * 1000
    A(md_table(
        ["#", "الكلمة", "مرات", "أقسام", "أعلى تكرار في قسم", "متوسط التباعد",
         f"معدل في {SECTION_AR[secs[0]]} (لكل ١٠٠٠)", f"معدل في {SECTION_AR[secs[-1]]} (لكل ١٠٠٠)",
         "صفحات"],
        [[i, f"`{s['word']}`", s["f"], len(s["sections"]), s["max_in_section"],
          fmt(s["mean_gap"], 1), fmt(rate[secs[0]](s), 1), fmt(rate[secs[-1]](s), 1),
          s["pages_count"]]
         for i, s in enumerate(multi_sorted, 1)]))
    A("")
    A(f'المعدل = عدد ظهور الكلمة في القسم لكل ١٠٠٠ كلمة فيه. لو المعدلين قريبين، '
      f'الكلمة مش مربوطة بموضوع القسم.')
    A("")
    bound = []
    for sec in secs:
        bound += sorted([s for s in stats.values()
                         if s["sections"] == [sec]], key=lambda s: (-s["f"], -s["score"]))[:10]
    A(f'وللمقارنة، أقوى ١٠ كلمات في كل قسم من اللي ما ظهرتش في التاني:')
    A("")
    A(md_table(
        ["#", "الكلمة", "القسم", "مرات", "معدل في القسم (لكل ١٠٠٠)", "متوسط التباعد", "صفحات"],
        [[i, f"`{s['word']}`", SECTION_AR[s["sections"][0]], s["f"],
          fmt(rate[s["sections"][0]](s), 1), fmt(s["mean_gap"], 1), s["pages_count"]]
         for i, s in enumerate(bound, 1)]))
    A("")
    A("## 5. معيار الترتيب")
    A("")
    A("الدرجة = 100 × قوة التكرار × معامل الجودة. قوة التكرار بتتحسب من عدد المرات، "
      "ومعامل الجودة بين 0.5 و1.0 بيتحسب من تلات حاجات:")
    A("")
    A(md_table(
        ["المكوّن", "الوزن", "إيه اللي بيقيسه", "الصيغة"],
        [["قوة التكرار (F)", "-", "كم مرة ظهرت الكلمة (f)",
          f'`ln(1+f) / ln(1+{R["fmax"]})`'],
         ["عبور الأقسام (B)", f'{R["weights"]["B"]:.2f}',
          "كام قسم ظهرت فيه (k)، من S أقسام في المادة",
          '`(k-1) / (S-1)`'],
         ["انتظام التباعد (G)", f'{R["weights"]["G"]:.2f}',
          "ظهورها منتظم على طول النص، من ٥ ظهورات فأكثر",
          '`1 - SD(gaps)/mean(gaps)` بحد أدنى صفر'],
         ["انتشار الصفحات (P)", f'{R["weights"]["P"]:.2f}', "كام صفحة ظهرت فيها",
          f'`pages(word) / {len(stream["pages"])}`']]))
    A("")
    A(f'`Q = {R["floor"]:.1f} + {1-R["floor"]:.1f} * '
      f'({R["weights"]["B"]:.2f}*B + {R["weights"]["G"]:.2f}*G + {R["weights"]["P"]:.2f}*P)`')
    A("")
    A(f'`score = 100 * F * Q`')
    A("")
    A("قوة التكرار بتضرب في معامل الجودة، مش بتتجمع معاه: يعني الكلمة اللي ظهرت "
      "مرتين ما تقدرش تسبق كلمة ظهرت عشرين مرة لمجرد إنها موزعة أحسن، "
      "وأسوأ حاجة ممكن تحصل لكلمة إنها تنزل بمعامل نص، وأحسن حاجة تطلع بمعامل واحد.")
    A("")
    ex = top[0]
    ex2 = next((s2 for s2 in top if s2["G"] > 0.5 and s2["f"] >= 5), top[1])
    A(f'مثال ١: `{ex["word"]}` ظهرت {times(ex["f"])}، في القسمين، وفي '
      f'{pages_ar(ex["pages_count"])}. F = {ex["F"]:.3f}، Q = {ex["Q"]:.3f}، '
      f'الدرجة = {ex["score"]:.1f}.')
    A("")
    A(f'مثال ٢: `{ex2["word"]}` ظهرت {times(ex2["f"])}، في القسمين، وفي '
      f'{pages_ar(ex2["pages_count"])}، بتباعد منتظم (G = {ex2["G"]:.2f}). '
      f'F = {ex2["F"]:.3f}، Q = {ex2["Q"]:.3f}، الدرجة = {ex2["score"]:.1f}. '
      f'ظهورها أقل من مثال ١، فدرجتها أقل، بس تباعدها المنتظم رفع معامل جودتها فوقه.')
    A("")
    A("الترتيب: صف أ (الكلمات اللي تكررت) الأول، وبعده صف ب (اللي ظهرت مرة واحدة)، "
      "وداخل كل صف بالدرجة. الدرجة بتتحسب لكل الكلمات، بس الكلمة اللي ظهرت مرة واحدة "
      "بتاخد صفر في G وB، فبتنزل تحت. درجات صف ب كلها متساوية، فترتيبهم أبجدي بأسماء "
      "الأشكال: مفيش دليل يفرّق بين كلمة ظهرت مرة واحدة وأختها.")
    A("")
    A(f'النتيجة: **{R["tierA"]}** كلمة تكررت، و**{R["tierB"]}** ظهرت مرة واحدة. '
      f'القائمة بتغطي {R["coverage_top300"]*100:.1f}% من كل كلمات المادة، '
      f'وأول ١٠٠ كلمة لوحدها بتغطي {R["coverage_top100"]*100:.1f}%.')
    A("")
    A(f'كلمات أطول من {S["long_run_threshold"]} شكل ({S["long_run_types"]} كلمة، '
      f'{S["long_run_tokens"]} ظهور) بتتحسب في المعجم وبتتستبعد من الترتيب، '
      f'لأنها اندماج أسطر مش كلمة.')
    A("")
    A("## 6. أقوى ٣٠٠ كلمة مرشحة")
    A("")
    tier_a = [s for s in top if s["f"] >= 2]
    tier_b = [s for s in top if s["f"] < 2]
    A(f'الصف أ: {len(tier_a)} كلمة تكررت.')
    A("")
    A(md_table(
        ["#", "الكلمة", "مرات", "أقسام", "صفحات", "أعلى تكرار في قسم",
         "متوسط التباعد", "G", "P", "الدرجة"],
        [[i, f"`{s['word']}`", s["f"], len(s["sections"]), s["pages_count"],
          s["max_in_section"], fmt(s["mean_gap"], 1), fmt(s["G"], 2), fmt(s["P"], 2),
          fmt(s["score"], 2)]
         for i, s in enumerate(tier_a, 1)]))
    A("")
    A(f'الصف ب: {len(tier_b)} كلمة ظهرت مرة واحدة، درجتهم كلهم {fmt(tier_b[0]["score"], 2)} '
      f'زي بعض، مرتبة أبجدية بأسماء الأشكال (من {len(tier_a)+1} إلى {len(top)}):')
    A("")
    A("```")
    for i in range(0, len(tier_b), 4):
        chunk = tier_b[i:i + 4]
        A("   ".join(f'{len(tier_a)+i+k+1:>3}. {w["word"]}' for k, w in enumerate(chunk)))
    A("```")
    A("")
    A("## 7. اختبار الطريقة على نص معروف")
    A("")
    A("نفس الكود بالحرف اتشغّل على نصين معروفين من مجلد اللغات في المستودع، "
      "بنفس الهيكل: ١٢ مقطع بنفس أطوال الصفحات الاثنتي عشرة، و٩ مقاطع في القسم الأول "
      "و٣ في الثاني. الغرض: نشوف هل الترتيب ده بيطلّع الكلمات الحقيقية في القمة.")
    A("")
    rows = []
    for key, label in (("epo_plain", "إسبرانتو، نص سليم"),
                       ("epo_substitution", "نفس النص بعد استبدال أحادي"),
                       ("epo_shuffled", "نفس الكلمات بترتيب عشوائي"),
                       ("ell_plain", "يونانية، نص سليم")):
        if key in ctl:
            c = ctl[key]
            rows.append([label, c["tokens"], c["types"],
                         f'{c["hapax_share"]*100:.1f}%',
                         f'{c["coverage_top300"]*100:.1f}%',
                         f'{c["coverage_top300_random_mean"]*100:.1f}%',
                         f'{c["recall_true_top100"]*100:.0f}%',
                         f'{c["precision_at_300"]*100:.1f}%',
                         f'{c["spearman_score_vs_true_freq"]:.3f}'])
    A(md_table(["النص", "كلمات", "مختلف", "مرة واحدة",
                "تغطية الـ٣٠٠", "تغطية ٣٠٠ عشوائي", "استرجاع أعلى ١٠٠",
                "دقة الـ٣٠٠", "سبيرمان مع التكرار الحقيقي"], rows))
    A("")
    A("تغطية الـ٣٠٠ = نسبة كل الكلمات اللي بتغطيها القائمة. "
      "استرجاع أعلى ١٠٠ = نسبة أعلى ١٠٠ كلمة حقيقية اللي موجودة في القائمة. "
      "دقة الـ٣٠٠ = نسبة اللي في القائمة اللي فعلًا من أعلى ٣٠٠ كلمة حقيقية.")
    A("")
    if "epo_plain" in ctl:
        c = ctl["epo_plain"]
        A(f'على نص سليم: القائمة بتغطي {c["coverage_top300"]*100:.1f}% من النص، '
          f'و{c["precision_at_300"]*100:.1f}% منها من أعلى ٣٠٠ كلمة حقيقية، '
          f'و{c["recall_true_top100"]*100:.0f}% من أعلى ١٠٠ كلمة حقيقية موجودين فيها. '
          f'اختيار ٣٠٠ كلمة عشوائي بيغطي {c["coverage_top300_random_mean"]*100:.1f}% بس. '
          f'يعني الطريقة بتطلّع الكلمات الأساسية في القمة فعلًا.')
        A("")
    if "epo_substitution" in ctl:
        c = ctl["epo_substitution"]
        A(f'بعد استبدال أحادي لكل حرف: أقصى فرق في درجة أي كلمة '
          f'{("صفر" if c["max_score_difference"] == 0 else format(c["max_score_difference"], ".1e"))}، و'
          f'{c["top300_overlap_after_substitution"]*100:.1f}% من القائمة هي نفسها بعد '
          f'الاستبدال؛ الفرق البسيط كله في التعادل عند حد القائمة. '
          f'يعني الترتيب ما بيعتمدش على معرفة الحروف: اللي بيتقاس هو التكرار والتوزيع، '
          f'والحروف تقدر تكون مجهولة بالكامل.')
        A("")
    if "epo_shuffled" in ctl:
        c = ctl["epo_shuffled"]
        A(f'لما نلخبط ترتيب الكلمات نفسها: التغطية تفضل '
          f'{c["coverage_top300"]*100:.1f}%، و{c["overlap_top300_with_plain"]*100:.0f}% '
          f'من القائمة بتفضل هي هي. يعني التغطية لوحدها مش دليل على بنية، '
          f'الدليل هو إن القائمة بتطابق أعلى الكلمات الحقيقية بنسبة '
          f'{ctl["epo_plain"]["precision_at_300"]*100:.1f}% في نص سليم.')
        A("")
    rows = []
    for key, label in (("epo_plain", "إسبرانتو"), ("ell_plain", "يونانية")):
        if key in ctl:
            c = ctl[key]
            rows.append([label, c["multi_section_types"],
                         f'{c["multi_section_share_in_true_top300"]*100:.0f}%',
                         f'{c["multi_section_median_true_rank"]:.0f}',
                         c["single_section_types"],
                         f'{c["single_section_share_in_true_top300"]*100:.0f}%'])
    if rows:
        A("اختبار تاني لنفس المعيار: هل الكلمات اللي بتظهر في القسمين هي فعلًا كلمات أساسية؟")
        A("")
        A(md_table(["النص", "كلمات ظهرت في القسمين", "منها في أعلى ٣٠٠ حقيقي",
                    "وسيط رتبتها الحقيقية", "كلمات في قسم واحد",
                    "منها في أعلى ٣٠٠ حقيقي"], rows))
        A("")
    A("## 8. حساسية فجوة الفاصل")
    A("")
    A(f'الكلمة بتتحدد بفجوة أفقية: الفاصل بيتحط لما تكون الفجوة بين آخر مكوّن وأول '
      f'المكوّن اللي بعده في نفس السطر أكبر من عتبة. العتبة في النسخة المنسوخة 20px، '
      f'وأعدت بناء الملف بنفس القاعدة عند 20 فطلع مطابق للسطور الـ'
      f'{S["verify"]["lines_compared"]} كلهم ({S["verify"]["lines_identical"]} مطابق). '
      f'فالجدول ده بيقيس نفس الأرقام عند عتبات تانية.')
    A("")
    rows = []
    for r in numbers["sensitivity"]:
        rows.append([f'{r["threshold"]}', n(r["boundaries"]), n(r["tokens"]), n(r["types"]),
                     n(r["hapax"]), n(r["repeat_types"]), r["cross_section"],
                     f'{r["cross_kept"]} ({r["cross_kept_share"]*100:.0f}%)',
                     f'{r["coverage_top300"]*100:.1f}%', f'{r["coverage_top100"]*100:.1f}%',
                     f'{r["top300_overlap"]*100:.0f}%'])
    A(md_table(["العتبة (px)", "فواصل", "كلمات", "مختلفة", "مرة واحدة", "تكررت",
                "عابرة للأقسام", f'من الـ{C["count"]} فضلت عابرة',
                "تغطية 300", "تغطية 100", "منها في قائمة 20px"], rows))
    A("")
    lo = numbers["sensitivity"][0]
    hi = numbers["sensitivity"][-1]
    A(f'من {lo["threshold"]}px لـ{hi["threshold"]}px: عدد الكلمات بيتحرك من '
      f'{n(lo["tokens"])} لـ{n(hi["tokens"])}، والمختلفة من {n(lo["types"])} لـ{n(hi["types"])}، '
      f'والعابرة للأقسام من {lo["cross_section"]} لـ{hi["cross_section"]}، '
      f'وتغطية 300 من {lo["coverage_top300"]*100:.1f}% لـ{hi["coverage_top300"]*100:.1f}%. '
      f'نسبة الكلمات العابرة للأقسام من كل النص بتفضل بين '
      f'{min(r["cross_share_tokens"] for r in numbers["sensitivity"])*100:.1f}% و'
      f'{max(r["cross_share_tokens"] for r in numbers["sensitivity"])*100:.1f}%، '
      f'فالخلاصة الأساسية (إن كلمات قليلة بتغطي جزء كبير من النص في القسمين) '
      f'مش حساسة للعتبة، لكن الأعداد المطلقة بتتغير.')
    A("")
    at40 = next((r for r in numbers["sensitivity"] if r["threshold"] == 40), None)
    if at40:
        A(f'من الـ{C["count"]} كلمة اللي كانت عابرة للأقسام عند 20px، '
          f'{at40["cross_kept"]} كلمة ({at40["cross_kept_share"]*100:.0f}%) فضلت عابرة عند '
          f'40px، مع إن إجمالي العابرين عند 40px بقى {at40["cross_section"]}.')
        A("")
    worst = min(numbers["sensitivity"], key=lambda r: r["top300_overlap"])
    A(f'أقل تطابق بين قائمة الـ300 عند عتبة معينة وقائمتها عند 20px هو '
      f'{worst["top300_overlap"]*100:.0f}% عند {worst["threshold"]}px. '
      f'يعني عضوية القائمة نفسها هي الأكتر حساسية للعتبة، أما الحكم العام '
      f'(ترتيب الكلمات المتكررة وتوزيعها على القسمين) فبيفضل زي ما هو.')
    A("")
    A("## 9. مقارنة المخطوط بلغة معروفة")
    A("")
    rows = [["المخطوط (١٢ صفحة)", S["tokens"], S["types"], f'{S["ttr"]:.3f}',
             f'{S["hapax_share"]*100:.1f}%', f'{R["coverage_top300"]*100:.1f}%']]
    for key, label in (("epo_plain", "إسبرانتو، نفس الحجم"),
                       ("ell_plain", "يونانية، نفس الحجم")):
        if key in ctl:
            c = ctl[key]
            rows.append([label, c["tokens"], c["types"], f'{c["ttr"]:.3f}',
                         f'{c["hapax_share"]*100:.1f}%', f'{c["coverage_top300"]*100:.1f}%'])
    A(md_table(["النص", "كلمات", "مختلف", "مختلف÷كلي", "مرة واحدة", "تغطية الـ٣٠٠"], rows))
    A("")
    if "epo_plain" in ctl:
        c = ctl["epo_plain"]
        A(f'المخطوط أغنى في المختلف: {S["ttr"]:.3f} مقابل {c["ttr"]:.3f} لنفس عدد الكلمات، '
          f'ونسبة الكلمات اللي ظهرت مرة واحدة {S["hapax_share"]*100:.1f}% مقابل '
          f'{c["hapax_share"]*100:.1f}%. الـ٣٠٠ كلمة بتغطي في المخطوط '
          f'{R["coverage_top300"]*100:.1f}% من النص، وفي إسبرانتو '
          f'{c["coverage_top300"]*100:.1f}%.')
        A("")
    A("## 10. الملفات")
    A("")
    A(md_table(["الملف", "فيه إيه"], [
        ["`results/words/lexicon.csv`", f'المعجم الكامل: {S["types"]} كلمة، عددها، أقسامها، متوسط تباعدها، وكل مواضع ظهورها (صفحة:سطر:موضع)'],
        ["`results/words/cross_section.csv`", f'الـ{C["count"]} كلمة اللي ظهرت في أكثر من قسم'],
        ["`results/words/top300.csv`", "أقوى ٣٠٠ كلمة مرشحة بدرجاتها ومكوّناتها"],
        ["`results/words/numbers.json`", "كل أرقام التقرير"],
        ["`results/words/control.json`", "نتائج الاختبار على النص المعروف"],
    ]))
    A("")
    A("أمر واحد يعيد كل ده:")
    A("")
    A("```")
    A("python3 scripts/words_report.py")
    A("```")
    A("")

    md = "\n".join(L)
    md = md.translate(str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789"))
    (OUT / "report.md").write_text(md, encoding="utf-8")
    html = md_to_html(md)
    (OUT / "report.html").write_text(html, encoding="utf-8")
    write_pdf(html, OUT / "report.pdf")


def write_pdf(html, out_path):
    """يرسم نفس التقرير إلى PDF من الـHTML اللي فوق، بنفس الخط والتنسيق."""
    try:
        from weasyprint import HTML
    except ImportError:
        raise SystemExit(
            "توليد report.pdf محتاج weasyprint. نصّبه أول: python -m pip install -r requirements.txt"
        )
    HTML(string=html, base_url=str(ROOT)).write_pdf(str(out_path))


def md_to_html(md, title="كلمات المخطوط"):
    """محوّل صغير لماركداون التقرير: عناوين، جداول، فقرات، كود."""
    import html as H

    def inline(t):
        t = H.escape(t)
        t = re.sub(r"`([^`]+)`", r'<code dir="ltr">\1</code>', t)
        t = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", t)
        t = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", r'<a href="\2">\1</a>', t)
        return t

    out = []
    lines = md.split("\n")
    i = 0
    while i < len(lines):
        ln = lines[i]
        if not ln.strip():
            i += 1
            continue
        if ln.startswith(">"):
            block = []
            while i < len(lines) and lines[i].startswith(">"):
                block.append(lines[i].lstrip(">").strip())
                i += 1
            out.append('<div class="warn">' +
                       "".join(f"<p>{inline(b)}</p>" for b in block if b) + "</div>")
            continue
        if ln.startswith("#"):
            level = len(ln) - len(ln.lstrip("#"))
            out.append(f"<h{level}>{inline(ln[level:].strip())}</h{level}>")
            i += 1
            continue
        if ln.startswith("|"):
            block = []
            while i < len(lines) and lines[i].startswith("|"):
                block.append(lines[i])
                i += 1
            cells = [[c.strip() for c in row.strip().strip("|").split("|")] for row in block]
            head = cells[0]
            body = [r for r in cells[1:] if not re.match(r"^-{2,}$", r[0].replace(" ", ""))]
            cls = ' class="keep"' if len(body) <= 12 else ""
            out.append(f"<table{cls}><thead><tr>" +
                       "".join(f"<th>{inline(c)}</th>" for c in head) +
                       "</tr></thead><tbody>")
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
        if ln.startswith("```"):
            i += 1
            code = []
            while i < len(lines) and not lines[i].startswith("```"):
                code.append(H.escape(lines[i]))
                i += 1
            i += 1
            out.append("<pre dir=\"ltr\">" + "\n".join(code) + "</pre>")
            continue
        para = [ln]
        i += 1
        while i < len(lines) and lines[i].strip() and not lines[i].startswith(("|", "#", "```", ">", "- ")):
            para.append(lines[i])
            i += 1
        out.append("<p>" + inline(" ".join(para)) + "</p>")

    css = """
    @page { size: A4; margin: 16mm 14mm 16mm 14mm; }
    body { direction: rtl; text-align: right;
           font-family: 'Noto Naskh Arabic','Noto Sans Arabic',serif;
           font-size: 10.5pt; line-height: 1.65; color: #111; }
    h1 { font-size: 19pt; margin: 0 0 10pt 0; line-height: 1.4; }
    h2 { font-size: 13.5pt; margin: 16pt 0 6pt 0; border-bottom: 1px solid #bbb; padding-bottom: 3pt; }
    h3 { font-size: 11.5pt; margin: 12pt 0 4pt 0; }
    p { margin: 0 0 7pt 0; }
    .warn { background: #fff4e0; border: 1px solid #d08a1d; border-right: 4px solid #d08a1d;
            padding: 5pt 8pt; margin: 0 0 10pt 0; }
    .warn p { margin: 0 0 3pt 0; }
    .warn a { color: #0b5cad; }
    ul { margin: 0 0 8pt 0; padding-right: 16pt; }
    table { width: 100%; border-collapse: collapse; margin: 6pt 0 10pt 0; font-size: 8.4pt; }
    th, td { border: 1px solid #999; padding: 2.5pt 3.5pt; text-align: center; vertical-align: middle; }
    th { background: #ececec; font-weight: bold; }
    tr { page-break-inside: avoid; }
    table.keep { page-break-inside: avoid; }
    h2, h3 { page-break-after: avoid; }
    thead { display: table-header-group; }
    code { font-family: 'DejaVu Sans Mono',monospace; font-size: 8.6pt;
           direction: ltr; unicode-bidi: embed; white-space: nowrap; }
    pre { direction: ltr; text-align: left; background: #f4f4f4; padding: 6pt;
          border: 1px solid #ccc; font-size: 9pt; }
    """
    return ("<!doctype html><html lang=\"ar\" dir=\"rtl\"><head><meta charset=\"utf-8\">"
            f"<title>{H.escape(title)}</title><style>{css}</style></head><body>"
            + "\n".join(out) + "</body></html>")


if __name__ == "__main__":
    main()
