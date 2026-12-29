#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
compare29.py — يعيد توليد prepared/compare-all29 كله بأمر واحد.

    python3 scripts/compare29.py

اللي بيعمله: بيشغّل نفس دالة المقارنة (voynichlab.compare.fit_language_mapping) على
نفس الـ29 لغة المشحون نصها في prepared/corpora/، بنفس الوسائط اللي اتولدت بيها
الملفات المنشورة: steps=2000، max-source-symbols=128، seed=20261226.

المخرجات (لكل لغة):
    prepared/compare-all29/comparison_<lang>.json   تقرير المقارنة
    prepared/compare-all29/log_<lang>.txt           نفس التقرير كما بيطبعه الأمر
    prepared/compare-all29/mapping_<lang>.csv       خريطة العنقود الكتابي إلى الشكل

المسارات المسجّلة جوه الملفات نسبية (prepared/corpora/... وprepared/compare-all29/...)
عشان تفضل صالحة على أي مكنة. الأرقام بتتأثر بنسخة مكتبة regex، وهي مثبتة في
requirements.txt.

للتجربة على لغة أو أكتر من غير ما تشغّل الـ29 كلهم:
    python3 scripts/compare29.py --languages mya ell
"""

import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from voynichlab.compare import fit_language_mapping  # noqa: E402

LANGUAGES = (
    "bzi dzo div tir hye cop chr rus mvf kat ben aii guj kan tel brb san kor crk "
    "ell tam heb juy cmn kjg mya uig nqo epo"
).split()

STEPS = 2000
MAX_SOURCE_SYMBOLS = 128
SEED = 20261226
CORPORA = Path("prepared/corpora")
GLYPH_SEQUENCES = Path("prepared/glyph_sequences.csv")
OUT = Path("prepared/compare-all29")


def corpus_files(language_id):
    folder = CORPORA / language_id
    return sorted(p for p in folder.rglob("*") if p.is_file() and p.suffix.lower() in {".txt"})


def main():
    parser = argparse.ArgumentParser(description="يعيد توليد prepared/compare-all29")
    parser.add_argument("--languages", nargs="*", default=None,
                        help="لغات محددة للتجربة؛ الافتراضي الـ29 كلهم")
    args = parser.parse_args()
    languages = args.languages or LANGUAGES

    os.chdir(ROOT)
    OUT.mkdir(parents=True, exist_ok=True)
    for language_id in languages:
        paths = corpus_files(language_id)
        if not paths:
            raise SystemExit(f"مفيش نص في {CORPORA / language_id}")
        report = fit_language_mapping(
            language_id,
            paths,
            str(GLYPH_SEQUENCES),
            str(OUT),
            steps=STEPS,
            max_source_symbols=MAX_SOURCE_SYMBOLS,
            seed=SEED,
        )
        text = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
        (OUT / f"log_{language_id}.txt").write_text(text, encoding="utf-8")
        print(f"{language_id}: held_out_js_divergence={report['held_out_js_divergence']}")


if __name__ == "__main__":
    main()
