#!/usr/bin/env bash
# يعيد الجولتين من الصفر، من جذر المستودع:
#   bash results/units/textpages/run_all_textpages.sh
set -e
cd "$(dirname "$0")/../../.."
echo "== جولة أ: صفحتان (f103r, f111r)"
python3 results/units/textpages/units_textpage.py
python3 results/units/textpages/units_textlex2.py
python3 results/units/textpages/units_thr_sweep.py
echo "== جولة ب: تسع صفحات، وصف اتجاه الحدود"
python3 results/units/textpages/units_descriptors.py
python3 results/units/textpages/units_descriptor_novelty.py
python3 results/units/textpages/units_lexicon_v4.py 0.15 20
python3 results/units/textpages/units_height_sweep.py
python3 results/units/textpages/units_sheet_top10.py
