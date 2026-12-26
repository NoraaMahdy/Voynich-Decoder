#!/usr/bin/env bash
set -euo pipefail
python -m pip install -r requirements.txt
python -m voynichlab.cli fetch-manifest
python -m voynichlab.cli download-pages --limit 5
