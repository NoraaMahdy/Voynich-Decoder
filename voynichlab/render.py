from __future__ import annotations

import csv
import os
import shutil
from collections import defaultdict
from pathlib import Path

from PIL import Image, ImageDraw


def index_tree(root: str | Path) -> dict[str, Path]:
    """One walk of a tree, keyed by path relative to root (no per-file stats)."""
    base = Path(root)
    index: dict[str, Path] = {}
    if not base.is_dir():
        return index
    for dirpath, _dirnames, filenames in os.walk(base):
        for name in filenames:
            full = Path(dirpath) / name
            try:
                index[full.relative_to(base).as_posix()] = full
            except ValueError:
                continue
    return index


def _resolve_crop(crop_path: str, index: dict[str, Path]) -> Path | None:
    """Resolve a recorded crop_path against an index keyed from the crop base.

    Recorded paths carry prefixes from the machine that produced them
    (../prepare-missing/proposals/...), so a bare Path(...).exists() check drops
    every row and the atlas comes out empty without saying so.
    """
    raw = (crop_path or "").strip().replace("\\", "/")
    if not raw:
        return None
    direct = Path(raw)
    if direct.is_absolute():
        return direct if direct.is_file() else None
    parts = Path(raw).parts
    if "proposals" in parts:
        idx = parts.index("proposals")
        hit = index.get("/".join(parts[idx:]))
        if hit is not None:
            return hit
    return index.get(os.path.normpath(raw))


def build_atlas(components_csv: str | Path, atlas_dir: str | Path,
                crops_root: str | Path | None = None) -> dict[str, int]:
    """Copy one real, reviewed crop per neutral glyph ID into the visual glyph atlas."""
    csv_path = Path(components_csv)
    bases = []
    if crops_root:
        bases.append(Path(crops_root))
    bases.extend([Path.cwd(), csv_path.resolve().parent, csv_path.resolve().parent.parent])
    index: dict[str, Path] = {}
    for base in bases:
        for key, value in index_tree(base).items():
            index.setdefault(key, value)
    candidates: dict[str, list[tuple[int, Path]]] = defaultdict(list)
    skipped = 0
    with csv_path.open(encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            glyph_id = (row.get("glyph_id") or "").strip()
            status = (row.get("review_status") or "").strip().lower()
            if not glyph_id or status not in {"reviewed", "verified", "checked"}:
                continue
            crop = _resolve_crop(row.get("crop_path") or "", index)
            if crop is None:
                skipped += 1
                continue
            area = int(row.get("width") or 1) * int(row.get("height") or 1)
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
    if skipped:
        print(f"WARN {skipped} reviewed rows had no crop on disk and were skipped")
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
