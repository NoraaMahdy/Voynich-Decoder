#!/usr/bin/env bash
# Voynich Visual Language Lab: full pipeline, from a clean clone to the last comparison.
#
#   bash scripts/run_linux.sh            # full run (compare-all walks all 27761 registry records)
#   bash scripts/run_linux.sh --steps 50 # quick smoke test, fewer fitting steps (faster)
#
# Needs internet once, for "pip install". Everything after that reads files shipped in the repo.
# Output: data/language_registry/, results/, results/all_languages/
set -euo pipefail

cd "$(dirname "$0")/.."

STEPS_ARGS=()
if [ "$#" -gt 0 ]; then
  STEPS_ARGS=("$@")
fi

echo "== [1/5] python and virtualenv =="
python3 -V
if [ ! -d .venv ]; then
  python3 -m venv .venv
fi
# shellcheck disable=SC1091
. .venv/bin/activate

echo "== [2/5] install requirements (needs internet) =="
python -m pip install --upgrade pip
python -m pip install -r requirements.txt

echo "== [3/5] unit tests =="
python -m unittest discover -s tests -v

echo "== [4/5] index the shipped corpora against the language registry =="
python -m voynichlab.cli index-corpora

echo "== [5/5] compare: one language, then every language that ships text =="
python -m voynichlab.cli compare --language-id ell ${STEPS_ARGS[@]+"${STEPS_ARGS[@]}"}
python -m voynichlab.cli compare-all ${STEPS_ARGS[@]+"${STEPS_ARGS[@]}"}

echo "== done: see data/language_registry/corpus_index.csv and results/all_languages/all_language_comparison_status.csv =="
