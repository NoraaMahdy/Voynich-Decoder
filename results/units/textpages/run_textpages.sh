#!/usr/bin/env bash
# أمر واحد: يبني كل أرقام الصفحات النصية من جذر المستودع.
#   bash results/units/textpages/run_textpages.sh
set -e
cd "$(dirname "$0")/../../.."
python3 results/units/textpages/units_textpage.py
python3 results/units/textpages/units_textlex2.py
python3 results/units/textpages/units_thr_sweep.py
