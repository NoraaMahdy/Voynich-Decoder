#!/usr/bin/env python3
"""Add the 1087 in_registry=no entries from the unified language list
to the Voynich-Decoder language corpus coverage registry.

Local preparation only: no Pachat publishing, no GitHub upload.

Inputs (relative to this script):
  ../../langlist-1632/all-languages-unified.csv
  ../../langfeed-1606/upload/data/language_registry/language_corpus_coverage.csv
  ../../langfeed-1606/upload/data/language_registry/corpus_index.csv

Outputs (in this script's directory):
  language_corpus_coverage.csv   original bytes verbatim + 1087 appended rows
  registry-additions-1087.csv    record_id + every unified-list column, verbatim
  summary-registry.json          counts, distributions, encoding notes, sha256

Record IDs: langlist:<slug>, slug = NFKD ASCII-folded, lowercased name with
non-[a-z0-9] runs collapsed to '-'; on collision with an existing coverage
record_id or an earlier addition, suffix -2, -3, ... is appended.
New rows get corpus_status=not_yet_indexed; iso639_3 is copied verbatim.

Encoding / line endings (measured from the inputs, preserved in outputs):
  coverage input : UTF-8 with BOM, CRLF line endings, final CRLF.
                   The updated file keeps the original byte prefix exactly
                   (BOM included) and appends UTF-8 CRLF rows.
  unified input  : UTF-8 without BOM, CRLF line endings.
                   registry-additions-1087.csv follows it: UTF-8, no BOM, CRLF.
CSV quoting: minimal (csv.QUOTE_MINIMAL), as in the inputs.
"""
import csv
import hashlib
import io
import json
import re
import sys
import unicodedata
from collections import Counter
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
BASE = SCRIPT_DIR.parents[1]  # muse-takeover-20261228/
UNIFIED = BASE / "langlist-1632" / "all-languages-unified.csv"
REGISTRY_IN = BASE / "langfeed-1606" / "upload" / "data" / "language_registry"
COVERAGE_IN = REGISTRY_IN / "language_corpus_coverage.csv"
CORPUS_INDEX = REGISTRY_IN / "corpus_index.csv"

COVERAGE_OUT = SCRIPT_DIR / "language_corpus_coverage.csv"
ADDITIONS_OUT = SCRIPT_DIR / "registry-additions-1087.csv"
SUMMARY_OUT = SCRIPT_DIR / "summary-registry.json"

EXPECTED = {
    "unified_rows": 23635,
    "additions": 1087,
    "coverage_before": 27761,
    "coverage_after": 28848,
    "corpus_index_indexed": 2106,
}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def file_info(path: Path, data: bytes) -> dict:
    return {
        "path": str(path),
        "bytes": len(data),
        "sha256": sha256_bytes(data),
        "utf8_bom": data.startswith(b"\xef\xbb\xbf"),
        "crlf_count": data.count(b"\r\n"),
        "lf_count": data.count(b"\n"),
        "ends_with_crlf": data.endswith(b"\r\n"),
    }


def read_csv_bytes(data: bytes):
    text = data.decode("utf-8-sig")
    reader = csv.DictReader(io.StringIO(text, newline=""))
    return reader.fieldnames, list(reader)


def slugify(name: str) -> str:
    folded = (
        unicodedata.normalize("NFKD", name)
        .encode("ascii", "ignore")
        .decode("ascii")
        .lower()
    )
    slug = re.sub(r"[^a-z0-9]+", "-", folded).strip("-")
    return slug or "unnamed"


def csv_bytes(fieldnames, rows, bom: bool) -> bytes:
    buf = io.StringIO(newline="")
    writer = csv.DictWriter(
        buf, fieldnames=fieldnames, lineterminator="\r\n",
        quoting=csv.QUOTE_MINIMAL,
    )
    writer.writeheader()
    writer.writerows(rows)
    data = buf.getvalue().encode("utf-8")
    return (b"\xef\xbb\xbf" + data) if bom else data


def main() -> int:
    unified_bytes = UNIFIED.read_bytes()
    coverage_bytes = COVERAGE_IN.read_bytes()
    index_bytes = CORPUS_INDEX.read_bytes()

    unified_fields, unified = read_csv_bytes(unified_bytes)
    coverage_fields, coverage = read_csv_bytes(coverage_bytes)
    index_fields, corpus_index = read_csv_bytes(index_bytes)

    assert coverage_fields == ["record_id", "name", "iso639_3", "corpus_status"], coverage_fields
    assert "in_registry" in unified_fields and "name" in unified_fields

    additions_src = [r for r in unified if r["in_registry"] == "no"]

    # --- verification of inputs / non-overlap -------------------------------
    existing_ids = [r["record_id"] for r in coverage]
    existing_id_set = set(existing_ids)
    existing_names = {r["name"] for r in coverage}
    existing_names_lower = {r["name"].strip().lower() for r in coverage}
    checks = {
        "unified_rows": len(unified),
        "additions_extracted": len(additions_src),
        "coverage_rows_before": len(coverage),
        "coverage_duplicate_record_ids_before": len(existing_ids) - len(existing_id_set),
        "additions_duplicate_names_internal": (
            len(additions_src) - len({r["name"] for r in additions_src})
        ),
        "additions_name_exact_overlap_with_coverage": sum(
            1 for r in additions_src if r["name"] in existing_names
        ),
        "additions_name_casefold_overlap_with_coverage": sum(
            1 for r in additions_src
            if r["name"].strip().lower() in existing_names_lower
        ),
        "corpus_index_rows": len(corpus_index),
        "corpus_index_indexed": sum(
            1 for r in corpus_index if r["status"] == "indexed"
        ),
    }
    assert checks["unified_rows"] == EXPECTED["unified_rows"], checks
    assert checks["additions_extracted"] == EXPECTED["additions"], checks
    assert checks["coverage_rows_before"] == EXPECTED["coverage_before"], checks
    assert checks["corpus_index_indexed"] == EXPECTED["corpus_index_indexed"], checks
    assert checks["coverage_duplicate_record_ids_before"] == 0, checks
    assert checks["additions_duplicate_names_internal"] == 0, checks
    assert checks["additions_name_exact_overlap_with_coverage"] == 0, checks
    assert checks["additions_name_casefold_overlap_with_coverage"] == 0, checks

    # --- assign stable unique record_ids ------------------------------------
    used_ids = set(existing_id_set)
    slug_collisions = 0
    new_ids = []
    for row in additions_src:
        base_id = "langlist:" + slugify(row["name"])
        record_id, n = base_id, 2
        while record_id in used_ids:
            slug_collisions += 1
            record_id = f"{base_id}-{n}"
            n += 1
        used_ids.add(record_id)
        new_ids.append(record_id)
    assert len(set(new_ids)) == len(new_ids)
    assert not (set(new_ids) & existing_id_set)

    # --- build outputs --------------------------------------------------------
    new_coverage_rows = [
        {
            "record_id": record_id,
            "name": row["name"],
            "iso639_3": row["iso639_3"],
            "corpus_status": "not_yet_indexed",
        }
        for record_id, row in zip(new_ids, additions_src)
    ]
    # Preserve the original coverage bytes verbatim as the file prefix.
    prefix = coverage_bytes
    if not prefix.endswith(b"\r\n"):
        prefix += b"\r\n"
    appended = csv_bytes(coverage_fields, new_coverage_rows, bom=False)
    # Drop the repeated header line from the appended block.
    appended_rows_only = appended.split(b"\r\n", 1)[1]
    coverage_out_bytes = prefix + appended_rows_only

    additions_fields = ["record_id"] + unified_fields
    additions_rows = [
        {"record_id": record_id, **row}
        for record_id, row in zip(new_ids, additions_src)
    ]
    additions_out_bytes = csv_bytes(additions_fields, additions_rows, bom=False)

    COVERAGE_OUT.write_bytes(coverage_out_bytes)
    ADDITIONS_OUT.write_bytes(additions_out_bytes)

    # --- re-read and verify outputs ------------------------------------------
    _, coverage_after = read_csv_bytes(COVERAGE_OUT.read_bytes())
    add_fields_after, additions_after = read_csv_bytes(ADDITIONS_OUT.read_bytes())
    assert coverage_out_bytes.startswith(coverage_bytes), "original prefix changed"
    assert len(coverage_after) == EXPECTED["coverage_after"], len(coverage_after)
    assert coverage_after[: len(coverage)] == coverage, "existing rows changed"
    assert coverage_after[len(coverage):] == new_coverage_rows
    assert add_fields_after == additions_fields
    assert additions_after == additions_rows
    for src, out in zip(additions_src, additions_after):
        for field in unified_fields:
            assert out[field] == src[field], (field, src, out)

    status_before = Counter(r["corpus_status"] for r in coverage)
    status_after = Counter(r["corpus_status"] for r in coverage_after)

    summary = {
        "task": "add 1087 in_registry=no unified-list entries to coverage registry (local only, no Pachat, no GitHub)",
        "inputs": {
            "unified": file_info(UNIFIED, unified_bytes),
            "coverage_before": file_info(COVERAGE_IN, coverage_bytes),
            "corpus_index": file_info(CORPUS_INDEX, index_bytes),
        },
        "checks": checks,
        "record_id_rule": "langlist:<slug>; slug=NFKD ascii-fold, lower, non-[a-z0-9]->'-', trimmed; collision suffix -2,-3,...",
        "slug_collisions_numbered": slug_collisions,
        "counts": {
            "coverage_rows_before": len(coverage),
            "additions": len(additions_src),
            "coverage_rows_after": len(coverage_after),
            "coverage_corpus_status_before": dict(sorted(status_before.items())),
            "coverage_corpus_status_after": dict(sorted(status_after.items())),
            "corpus_index_rows": len(corpus_index),
            "corpus_index_indexed_unchanged": checks["corpus_index_indexed"],
        },
        "additions_distribution": {
            "status": dict(sorted(Counter(r["status"] for r in additions_src).items())),
            "level": dict(sorted(Counter(r["level"] for r in additions_src).items())),
            "source": dict(sorted(Counter(r["source"] for r in additions_src).items())),
            "macroarea": dict(sorted(Counter(r["macroarea"] for r in additions_src).items())),
            "corpus_status_in_unified": dict(sorted(
                Counter(r["corpus_status"] for r in additions_src).items())),
            "assigned_corpus_status": "not_yet_indexed",
        },
        "encoding_and_line_endings": {
            "coverage_input": "UTF-8 with BOM, CRLF, final CRLF",
            "coverage_output": "original bytes verbatim as prefix (BOM kept) + appended UTF-8 CRLF rows, final CRLF",
            "unified_input": "UTF-8 without BOM, CRLF",
            "additions_output": "UTF-8 without BOM, CRLF, final CRLF",
            "csv_quoting": "minimal",
        },
        "outputs": {
            "language_corpus_coverage.csv": {
                **file_info(COVERAGE_OUT, coverage_out_bytes),
                "rows": len(coverage_after),
                "original_prefix_byte_identical": coverage_out_bytes.startswith(coverage_bytes),
            },
            "registry-additions-1087.csv": {
                **file_info(ADDITIONS_OUT, additions_out_bytes),
                "rows": len(additions_after),
                "columns": additions_fields,
            },
            "build_registry.py": file_info(
                Path(__file__).resolve(), Path(__file__).resolve().read_bytes()
            ),
        },
        "verification": {
            "outputs_reread_and_asserted": True,
            "existing_coverage_rows_unchanged": True,
            "additions_fields_verbatim_vs_unified": True,
            "new_record_ids_unique_and_not_in_existing": True,
            "published_or_uploaded": False,
        },
    }
    SUMMARY_OUT.write_text(
        json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=False) + "\n",
        encoding="utf-8",
    )
    print(json.dumps({
        "coverage": f"{len(coverage)} -> {len(coverage_after)}",
        "corpus_status_before": dict(sorted(status_before.items())),
        "corpus_status_after": dict(sorted(status_after.items())),
        "corpus_index_indexed": checks["corpus_index_indexed"],
        "additions_distribution": summary["additions_distribution"],
        "slug_collisions_numbered": slug_collisions,
        "outputs": {
            name: {"bytes": info["bytes"], "sha256": info["sha256"]}
            for name, info in summary["outputs"].items()
        },
        "summary": str(SUMMARY_OUT),
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
