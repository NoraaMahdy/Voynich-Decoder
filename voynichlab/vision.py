from __future__ import annotations

import csv
import re
from pathlib import Path
from typing import Iterable

import cv2
import numpy as np
from PIL import Image, ImageDraw

from .auto_regions import detect_text_regions


def _open_gray(path: str | Path) -> np.ndarray:
    image = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
    if image is None:
        raise FileNotFoundError(f"تعذر فتح الصورة: {path}")
    return image



def _ink_binary(gray: np.ndarray) -> np.ndarray:
    """Local Sauvola threshold: parchment is not ink. Otsu on a page crop
    counts the parchment itself (measured 34% ink on f1v, zero lines)."""
    img = gray.astype(np.float64)
    win = 51
    mean = cv2.blur(img, (win, win))
    sqmean = cv2.blur(img * img, (win, win))
    std = np.sqrt(np.maximum(sqmean - mean * mean, 0.0))
    thresh = mean * (1.0 + 0.2 * (std / 128.0 - 1.0))
    return np.where(img < thresh, 255, 0).astype(np.uint8)

def _glyph_components(binary: np.ndarray) -> list[tuple[int,int,int,int]]:
    count, _, stats, _ = cv2.connectedComponentsWithStats(binary, 8)
    out=[]
    for i in range(1,count):
        x,y,w,h,a=[int(v) for v in stats[i]]
        if 30<=a<=2000 and 15<=h<=90 and 5<=w<=80:
            out.append((x,y,w,h))
    return out

def detect_line_boxes(gray: np.ndarray, region: tuple[int, int, int, int] | None = None,
                      min_height: int = 8, max_height: int = 180,
                      row_gap: int = 8, ink_fraction: float = 0.0035) -> list[tuple[int, int, int, int]]:
    """Line proposals from glyph-sized components clustered by vertical centre.
    Row projection fails on illustrated pages: the drawing bridges text rows."""
    h, w = gray.shape[:2]
    if region:
        x0, y0, rw, rh = region
        x0, y0 = max(0, x0), max(0, y0)
        x1, y1 = min(w, x0 + rw), min(h, y0 + rh)
    else:
        x0, x1 = int(w * 0.04), int(w * 0.96)
        y0, y1 = int(h * 0.05), int(h * 0.95)
    crop = gray[y0:y1, x0:x1]
    if crop.size == 0:
        return []
    comps = _glyph_components(_ink_binary(crop))
    comps.sort(key=lambda b: b[1] + b[3] / 2)
    lines: list[list[tuple[int,int,int,int]]] = []
    for box in comps:
        cy = box[1] + box[3] / 2
        placed = False
        for line in lines:
            mean_cy = sum(b[1] + b[3] / 2 for b in line) / len(line)
            if abs(cy - mean_cy) <= 25:
                line.append(box); placed = True; break
        if not placed:
            lines.append([box])
    boxes = []
    for line in lines:
        if len(line) < (8 if len(comps) >= 24 else 1):
            continue
        left = min(b[0] for b in line); top = min(b[1] for b in line)
        right = max(b[0] + b[2] for b in line); bottom = max(b[1] + b[3] for b in line)
        if bottom - top <= max_height:
            boxes.append((x0 + left, y0 + top, right - left, bottom - top))
    boxes.sort(key=lambda b: b[1])
    return boxes


def component_proposals(gray: np.ndarray, line_box: tuple[int, int, int, int],
                        min_area: int = 7, min_height_fraction: float = 0.14) -> list[tuple[int, int, int, int]]:
    """Connected-component proposals within a line. One component is NOT assumed to equal one glyph."""
    x, y, w, h = line_box
    line = gray[y:y + h, x:x + w]
    if line.size == 0:
        return []
    binary = _ink_binary(line)
    count, _, stats, _ = cv2.connectedComponentsWithStats(binary, 8)
    result = []
    for i in range(1, count):
        bx, by, bw, bh, area = [int(v) for v in stats[i]]
        if not (30 <= area <= 2000 and 15 <= bh <= 90 and 5 <= bw <= 80):
            continue
        result.append((x + bx, y + by, bw, bh))
    result.sort(key=lambda box: (box[0], box[1]))
    return result


def make_contact_sheet(image_path: str | Path, boxes: list[tuple[int, int, int, int]],
                       output_path: str | Path, page_id: str, line_id: str,
                       crop_dir: str | Path, columns: int = 8) -> list[dict[str, str | int]]:
    source = Image.open(image_path).convert("RGB")
    crop_dir = Path(crop_dir)
    crop_dir.mkdir(parents=True, exist_ok=True)
    records = []
    tiles = []
    for index, (x, y, w, h) in enumerate(boxes, start=1):
        pad = 3
        crop = source.crop((max(0, x - pad), max(0, y - pad), min(source.width, x + w + pad), min(source.height, y + h + pad)))
        crop_path = crop_dir / f"{page_id}_{line_id}_C{index:04d}.png"
        crop.save(crop_path)
        records.append({"page_id": page_id, "line_id": line_id, "component_id": f"{line_id}_C{index:04d}",
                        "x": x, "y": y, "width": w, "height": h, "crop_path": str(crop_path),
                        "glyph_id": "", "reading_order": index, "space_before": "false", "review_status": "unreviewed"})
        thumb = crop.copy()
        thumb.thumbnail((100, 85))
        tile = Image.new("RGB", (120, 120), "white")
        tile.paste(thumb, ((120 - thumb.width) // 2, 5))
        ImageDraw.Draw(tile).text((5, 95), f"C{index:04d}", fill="black")
        tiles.append(tile)
    rows = (len(tiles) + columns - 1) // columns
    sheet = Image.new("RGB", (columns * 120, max(1, rows) * 120), "#dddddd")
    for i, tile in enumerate(tiles):
        sheet.paste(tile, ((i % columns) * 120, (i // columns) * 120))
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    sheet.save(output_path)
    return records


def load_rectangles(path: str | Path) -> dict[str, list[tuple[float, float, float, float]]]:
    """Load per-page text rectangles from CSV: page_id,x,y,width,height.

    A page may have several rows (several rectangles). Values in [0, 1] are
    fractions of the image size; larger values are pixels. Returns
    {page_id: [(x, y, width, height), ...]} in file order."""
    rects: dict[str, list[tuple[float, float, float, float]]] = {}
    with Path(path).open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        required = {"page_id", "x", "y", "width", "height"}
        if not required.issubset(reader.fieldnames or []):
            raise ValueError("rectangles CSV must contain page_id,x,y,width,height")
        for row in reader:
            page = (row.get("page_id") or "").strip()
            if not page:
                continue
            rects.setdefault(page, []).append(
                (float(row["x"]), float(row["y"]), float(row["width"]), float(row["height"])))
    return rects


def _rect_contains(rect: tuple[float, float, float, float], cx: float, cy: float,
                   img_w: int, img_h: int) -> bool:
    x, y, w, h = rect
    if max(abs(x), abs(y), abs(w), abs(h)) <= 1.0:  # fractions of image size
        x, w = x * img_w, w * img_w
        y, h = y * img_h, h * img_h
    return x <= cx <= x + w and y <= cy <= y + h


def propose_page(image_path: str | Path, page_id: str, output_dir: str | Path,
                 region: tuple[int, int, int, int] | None = None,
                 text_regions: bool = True,
                 rectangles: dict[str, list[tuple[float, float, float, float]]] | None = None
                 ) -> tuple[list[dict], list[dict], list[dict]]:
    """Propose lines/components, excluding components outside text regions.

    If `rectangles` (from load_rectangles) has rows for this page, those
    rectangles decide (reason outside_rectangle_file); pages without rows
    fall back to automatically detected regions (auto_regions, reason
    outside_auto_text_region). Excluded components are returned separately
    with their reason, never silently dropped. Pass text_regions=False
    (--no-text-regions) for the old unfiltered behaviour."""
    gray = _open_gray(image_path)
    line_boxes = detect_line_boxes(gray, region=region)
    file_rects = (rectangles or {}).get(page_id) if text_regions else None
    rects = []
    if text_regions and not file_rects:
        page_comps = [{"x": x, "y": y, "width": w, "height": h}
                      for x, y, w, h in _glyph_components(_ink_binary(gray))]
        rects = detect_text_regions(page_comps, gray.shape[1], gray.shape[0])
    all_lines, all_components, excluded = [], [], []
    out = Path(output_dir)
    for line_idx, box in enumerate(line_boxes, start=1):
        line_id = f"L{line_idx:03d}"
        x, y, w, h = box
        components = component_proposals(gray, box)
        if text_regions:
            kept = []
            for cx, cy, cw, ch in components:
                if file_rects:
                    inside = any(_rect_contains(r, cx + cw / 2, cy + ch / 2,
                                                 gray.shape[1], gray.shape[0]) for r in file_rects)
                    reason = "outside_rectangle_file"
                else:
                    inside = any(r.contains_centre(cx + cw / 2, cy + ch / 2) for r in rects)
                    reason = "outside_auto_text_region"
                if inside:
                    kept.append((cx, cy, cw, ch))
                else:
                    excluded.append({"page_id": page_id, "line_id": line_id,
                                     "x": cx, "y": cy, "width": cw, "height": ch,
                                     "reason": reason})
            components = kept
            if not components:
                continue
        all_lines.append({"page_id": page_id, "line_id": line_id, "x": x, "y": y, "width": w, "height": h,
                          "image_path": str(Path(image_path).resolve()), "review_status": "unreviewed",
                          "text_regions": (f"file:{len(file_rects)}" if file_rects else len(rects)) if text_regions else "off",
                          "excluded_components": sum(1 for e in excluded if e["line_id"] == line_id)})
        sheet_path = out / "contact_sheets" / f"{page_id}_{line_id}.jpg"
        crop_dir = out / "glyph_crops" / page_id / line_id
        all_components.extend(make_contact_sheet(image_path, components, sheet_path, page_id, line_id, crop_dir))
    return all_lines, all_components, excluded


def write_csv(path: str | Path, rows: list[dict]) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    with path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def assemble_glyph_sequences(components_csv: str | Path, output_csv: str | Path) -> int:
    """Assemble reviewed glyph IDs in coordinate order; human sets IDs and word-gap flags."""
    import csv as _csv
    from collections import defaultdict as _defaultdict
    groups = _defaultdict(list)
    with Path(components_csv).open(encoding="utf-8-sig", newline="") as handle:
        for row in _csv.DictReader(handle):
            glyph_id = (row.get("glyph_id") or "").strip()
            status = (row.get("review_status") or "").strip().lower()
            if not glyph_id or status not in {"reviewed", "verified", "checked"}:
                continue
            key = ((row.get("page_id") or "").strip(), (row.get("line_id") or "").strip())
            order = int(row.get("reading_order") or 0)
            space_before = str(row.get("space_before", "false")).strip().lower() in {"1", "true", "yes", "y"}
            groups[key].append((order, glyph_id, space_before))
    out = Path(output_csv)
    out.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    with out.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = _csv.DictWriter(handle, fieldnames=["page_id", "line_id", "sequence", "review_status"])
        writer.writeheader()
        for (page, line), items in sorted(groups.items()):
            tokens = []
            for order, glyph_id, space_before in sorted(items):
                if space_before and tokens:
                    tokens.append("<SPACE>")
                tokens.append(glyph_id)
            if tokens:
                writer.writerow({"page_id": page, "line_id": line, "sequence": " ".join(tokens),
                                 "review_status": "assembled_from_reviewed_components"})
                count += 1
    return count
