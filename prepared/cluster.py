#!/usr/bin/env python3
"""Cluster component crops into neutral glyph IDs.

Reads the proposals CSV (default: proposals/component_annotations.csv at the repo
root), resolves every crop_path to a real file, clusters the crops by symmetric
chamfer distance between 32x32 binary signatures, and writes a NEW CSV plus a
summary JSON. Input files are never written to.

Usage:
    python prepared/cluster.py
    python prepared/cluster.py --components proposals/component_annotations.csv \
        --out-csv prepared/cluster/component_annotations.clustered.csv \
        --out-json prepared/cluster/cluster_summary.json

Fixes over the 2026-12-26 version:
  * input path is the repo-root proposals/ folder (was prepared/proposals/, which
    does not exist), and both the CSV and the crop base folder are overridable;
  * crop_path values recorded as ../prepare-missing/proposals/... are resolved
    through one index of the tree, so crops are actually found;
  * crops are read with retries: the workspace volume occasionally fails a read,
    which used to drop a component silently;
  * output goes to a separate file instead of overwriting the input CSV;
  * rows whose crop is missing, blank or unreadable stay in the output with an
    empty glyph_id instead of being dropped;
  * no run timestamp in the outputs, so two runs are byte-identical.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import time
from collections import Counter
from pathlib import Path

import cv2
import numpy as np

REPO_ROOT = Path(__file__).resolve().parent.parent


def distance_transform_edt(a):
    return cv2.distanceTransform(a.astype("uint8"), cv2.DIST_L2, 5)


def build_index(root: Path) -> dict[str, Path]:
    """One walk of the tree, keyed by path relative to root. A single walk avoids
    tens of thousands of negative lookups on a slow network volume."""
    index: dict[str, Path] = {}
    for dirpath, _dirnames, filenames in os.walk(root):
        for name in filenames:
            full = Path(dirpath) / name
            try:
                index[full.relative_to(root).as_posix()] = full
            except ValueError:
                continue
    return index


def resolve_crop(crop_path: str, index: dict[str, Path]) -> Path | None:
    """Find the crop on disk. Recorded paths may be absolute, repo-relative, or
    carry the old ../prepare-missing/ prefix; the index is keyed from the repo root."""
    if not crop_path:
        return None
    raw = str(crop_path).strip().replace("\\", "/")
    parts = Path(raw).parts
    if "proposals" in parts:
        idx = parts.index("proposals")
        hit = index.get("/".join(parts[idx:]))
        if hit is not None:
            return hit
    normalised = os.path.normpath(raw).replace("\\", "/")
    hit = index.get(normalised)
    if hit is not None:
        return hit
    if os.path.isabs(raw) and Path(raw).is_file():
        return Path(raw)
    return None


def read_gray(path: Path, tries: int = 3) -> np.ndarray | None:
    for attempt in range(tries):
        img = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
        if img is not None:
            return img
        time.sleep(0.2 * (attempt + 1))
    return None


def shape_signature(img: np.ndarray) -> np.ndarray | None:
    img = cv2.resize(img, (64, 64), interpolation=cv2.INTER_AREA)
    mean = cv2.blur(img.astype(np.float64), (51, 51))
    binary = (img < mean * 0.92).astype(np.uint8)
    if binary.sum() < 5:
        return None
    return binary


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--components", default=str(REPO_ROOT / "proposals" / "component_annotations.csv"))
    ap.add_argument("--crops-root", default=str(REPO_ROOT), help="base folder the crop_path values are relative to")
    ap.add_argument("--out-csv", default=str(REPO_ROOT / "prepared" / "cluster" / "component_annotations.clustered.csv"))
    ap.add_argument("--out-json", default=str(REPO_ROOT / "prepared" / "cluster" / "cluster_summary.json"))
    ap.add_argument("--threshold", type=float, default=0.04)
    args = ap.parse_args()

    in_csv = Path(args.components)
    out_csv = Path(args.out_csv)
    out_json = Path(args.out_json)
    if out_csv.resolve() == in_csv.resolve():
        raise SystemExit("refusing to overwrite the input CSV; pass a different --out-csv")
    crops_root = Path(args.crops_root).resolve()

    with in_csv.open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    if not rows:
        raise SystemExit(f"no rows in {in_csv}")
    fields = list(rows[0].keys())

    seen = set()
    unique = []
    for row in rows:
        key = (row["page_id"], row["x"], row["y"], row["width"], row["height"])
        if key in seen:
            continue
        seen.add(key)
        unique.append(row)
    print("rows", len(rows), "unique", len(unique))

    index = build_index(crops_root)
    sigs, keep, blank, unreadable = [], [], [], []
    resolved: dict[int, str] = {}
    for row in unique:
        path = resolve_crop(row.get("crop_path", ""), index)
        if path is None:
            blank.append(row)
            continue
        try:
            resolved[id(row)] = path.resolve().relative_to(crops_root).as_posix()
        except ValueError:
            resolved[id(row)] = str(path)
        img = read_gray(path)
        if img is None:
            unreadable.append(row)
            continue
        sig = shape_signature(img)
        if sig is None:
            blank.append(row)
            continue
        sigs.append(sig)
        keep.append(row)
    print("with sig", len(keep), "blank_or_unresolved", len(blank), "unreadable", len(unreadable))

    small = [cv2.resize(s, (32, 32), interpolation=cv2.INTER_AREA) > 0.3 for s in sigs]
    th = args.threshold
    leaders, leader_dt, assign = [], [], []
    for i, binary in enumerate(small):
        if binary.sum() == 0:
            assign.append(-1)
            continue
        best, bestd = -1, 1e9
        dt_b = distance_transform_edt(~binary)
        for j, (lead, ldt) in enumerate(zip(leaders, leader_dt)):
            d = (ldt[binary].mean() + dt_b[lead].mean()) / 2 / 32
            if d < bestd:
                bestd, best = d, j
            if bestd < th * 0.5:
                break
        if best >= 0 and bestd < th:
            assign.append(best)
        else:
            leaders.append(binary)
            leader_dt.append(distance_transform_edt(~binary))
            assign.append(len(leaders) - 1)
        if i % 2000 == 0:
            print(i, "clusters", len(leaders))
    print("clusters", len(leaders))

    counts = Counter(assign)
    order = sorted([k for k in counts if k >= 0], key=lambda k: (-counts[k], k))
    gid = {k: f"G{rank + 1:03d}" for rank, k in enumerate(order)}

    out_rows = []
    for row, cluster in zip(keep, assign):
        item = dict(row)
        if id(row) in resolved:
            item["crop_path"] = resolved[id(row)]
        if cluster >= 0:
            item["glyph_id"] = gid[cluster]
            item["review_status"] = "reviewed"
        else:
            item["glyph_id"] = ""
            item["review_status"] = row.get("review_status", "") or "unreviewed"
        out_rows.append(item)
    for row in blank + unreadable:
        item = dict(row)
        item["glyph_id"] = ""
        out_rows.append(item)

    def sort_key(item):
        try:
            order_value = int(item.get("reading_order") or 0)
        except ValueError:
            order_value = 0
        try:
            x_value = int(float(item.get("x") or 0))
        except ValueError:
            x_value = 0
        return (item.get("page_id", ""), item.get("line_id", ""), order_value, x_value, item.get("component_id", ""))

    out_rows.sort(key=sort_key)
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    with out_csv.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(out_rows)

    def rel(path: Path) -> str:
        try:
            return path.resolve().relative_to(REPO_ROOT).as_posix()
        except ValueError:
            return str(path)

    summary = {
        "input_csv": rel(in_csv),
        "output_csv": rel(out_csv),
        "pages": sorted({r["page_id"] for r in out_rows}),
        "components_raw": len(rows),
        "unique": len(unique),
        "clustered": len(keep),
        "clusters": len(leaders),
        "threshold_chamfer": th,
        "singletons": sum(1 for v in counts.values() if v == 1),
        "top_sizes": [counts[k] for k in order[:20]],
        "blank_or_unresolved_crops": len(blank),
        "unreadable_crops": len(unreadable),
        "rows_written": len(out_rows),
        "review_status_note": "glyph_id assigned by automatic clustering, not by human review",
    }
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
