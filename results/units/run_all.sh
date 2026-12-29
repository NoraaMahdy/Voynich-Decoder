#!/usr/bin/env bash
# One command: regenerates numbers/ from data/units images and prepared/.
# أمر واحد: يعيد أرقام numbers/ من الصور في data/units ومن prepared/
set -euo pipefail
PKG="$(cd "$(dirname "$0")" && pwd)"
cd "$PKG/../.."   # repo root / جذر الريبو
for s in units_pages units_learned units_chamfer units_missing units_calib \
         units_gaprule units_gaprule2 units_merge units_close units_split \
         units_minima units_oldregions; do
  echo "== $s"
  python3 "$PKG/scripts/$s.py"
done
cp results/units/{pages,learned,chamfer_shapes,missing,calib,gaprule,gaprule2,merge,close_sweep,split_sweep,minima,oldregions}.json "$PKG/numbers/"
echo "done: numbers/ regenerated"
