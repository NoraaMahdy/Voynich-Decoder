from __future__ import annotations

import csv
import shutil
from collections import defaultdict
from pathlib import Path

from PIL import Image, ImageDraw


def build_atlas(components_csv: str | Path, atlas_dir: str | Path) -> dict[str, int]:
    """Copy one real, reviewed crop per neutral glyph ID into the visual glyph atlas."""
    candidates: dict[str, list[tuple[int, Path]]] = defaultdict(list)
    with Path(components_csv).open(encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            glyph_id = (row.get("glyph_id") or "").strip()
            status = (row.get("review_status") or "").strip().lower()
            crop = Path((row.get("crop_path") or "").strip())
            if glyph_id and status in {"reviewed", "verified", "checked"} and crop.exists():
                area = int(row.get("width", 1)) * int(row.get("height", 1))
                candidates[glyph_id].append((area, crop))
    out = Path(atlas_dir)
    out.mkdir(parents=True, exist_ok=True)
    counts = {}
    for glyph_id, items in candidates.items():
        # Choose a median-area specimen to avoid choosing the largest incidental crop.
        items.sort(key=lambda x: x[0])
        source = items[len(items) // 2][1]
        destination = out / f"{glyph_id}.png"
        shutil.copyfile(source, destination)
        counts[glyph_id] = len(items)
    return counts


def load_mapping(mapping_csv: str | Path) -> dict[str, str]:
    mapping = {}
    with Path(mapping_csv).open(encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            source = row.get("source_grapheme", "")
            target = row.get("target_glyph_id", "")
            if source and target:
                mapping[source] = target
    return mapping


def render_text(text: str, mapping: dict[str, str], atlas_dir: str | Path,
                output_path: str | Path, target_height: int = 48, gap: int = 5,
                line_width: int = 1600) -> Path:
    import regex
    import unicodedata
    atlas_dir = Path(atlas_dir)
    glyph_cache = {}
    tokens = regex.findall(r"\X", unicodedata.normalize("NFC", text))
    rows: list[list[Image.Image | None]] = [[]]
    current_width = 0
    for token in tokens:
        if token.isspace():
            piece = None
            width = 16
        else:
            glyph_id = mapping.get(token)
            path = atlas_dir / f"{glyph_id}.png" if glyph_id else None
            if path and path.exists():
                if glyph_id not in glyph_cache:
                    glyph = Image.open(path).convert("RGBA")
                    ratio = target_height / max(1, glyph.height)
                    glyph_cache[glyph_id] = glyph.resize((max(1, round(glyph.width * ratio)), target_height))
                piece = glyph_cache[glyph_id]
                width = piece.width
            else:
                piece = None
                width = 24
        if current_width + width + gap > line_width and rows[-1]:
            rows.append([])
            current_width = 0
        rows[-1].append(piece)
        current_width += width + gap
    line_height = target_height + 18
    canvas = Image.new("RGB", (line_width, max(1, len(rows)) * line_height), "white")
    draw = ImageDraw.Draw(canvas)
    for row_idx, row in enumerate(rows):
        x = 8
        y = row_idx * line_height + 5
        for piece in row:
            if piece is None:
                draw.line((x, y + target_height - 5, x + 16, y + target_height - 5), fill="#777777", width=1)
                x += 16 + gap
            else:
                canvas.paste(piece, (x, y), piece)
                x += piece.width + gap
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out)
    return out


def render_from_files(text_path: str | Path, mapping_csv: str | Path, atlas_dir: str | Path,
                      output_path: str | Path) -> Path:
    text = Path(text_path).read_text(encoding="utf-8", errors="replace")
    mapping = load_mapping(mapping_csv)
    return render_text(text, mapping, atlas_dir, output_path)
