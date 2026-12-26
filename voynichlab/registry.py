from __future__ import annotations

import csv
import io
import json
import zipfile
from collections import Counter
from pathlib import Path
from typing import Any

import requests

GLOTTOLOG_CSV_URL = "https://zenodo.org/records/24104033/files/glottolog_languoid.csv.zip?download=1"
ISO6393_TAB_URL = "https://iso639-3.sil.org/sites/iso639-3/files/downloads/iso-639-3.tab"
ISO6393_RETIREMENTS_URL = "https://iso639-3.sil.org/sites/iso639-3/files/downloads/iso-639-3_Retirements.tab"
UA = "VoynichVisualLanguageLab/0.3 (language registry builder)"


def _download(url: str, timeout: int = 90) -> bytes:
    response = requests.get(url, timeout=timeout, headers={"User-Agent": UA})
    response.raise_for_status()
    return response.content


def _read_tsv_bytes(data: bytes) -> list[dict[str, str]]:
    text = data.decode("utf-8-sig", errors="replace")
    return list(csv.DictReader(io.StringIO(text), delimiter="\t"))


def _read_glottolog_zip(data: bytes) -> list[dict[str, str]]:
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        names = archive.namelist()
        candidates = [n for n in names if Path(n).name.lower() in {"languoid.csv", "languoids.csv"}]
        if not candidates:
            candidates = [n for n in names if n.lower().endswith(".csv") and "languoid" in n.lower()]
        if not candidates:
            raise ValueError("لم أجد جدول languoid CSV داخل ملف Glottolog المضغوط")
        raw = archive.read(candidates[0]).decode("utf-8-sig", errors="replace")
        return list(csv.DictReader(io.StringIO(raw)))


def _first(row: dict[str, str], *keys: str) -> str:
    for key in keys:
        value = row.get(key)
        if value is not None and str(value).strip():
            return str(value).strip()
    return ""


def build_registry(output_dir: str | Path, glottolog_url: str = GLOTTOLOG_CSV_URL,
                   iso_url: str = ISO6393_TAB_URL, include_retirements: bool = True,
                   additions_csv: str | Path | None = None) -> dict[str, Any]:
    """Build a union catalogue. Records remain source-distinct; joins are explicit and reversible."""
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)

    glottolog_raw = _download(glottolog_url)
    iso_raw = _download(iso_url)
    glottolog = _read_glottolog_zip(glottolog_raw)
    iso_rows = _read_tsv_bytes(iso_raw)

    iso_by_code = {r.get("Id", "").strip().lower(): r for r in iso_rows if r.get("Id", "").strip()}
    matched_iso: set[str] = set()
    records: list[dict[str, str]] = []

    for row in glottolog:
        gid = _first(row, "ID", "id", "Glottocode")
        name = _first(row, "Name", "name")
        level = _first(row, "Level", "level").lower()
        iso_code = _first(row, "ISO639P3code", "ISO639-3", "iso639p3code", "iso639P3code").lower()
        iso = iso_by_code.get(iso_code, {})
        if iso_code:
            matched_iso.add(iso_code)
        candidate = bool(name) and level not in {"family", "familygroup", "subfamily"}
        records.append({
            "record_id": f"glottolog:{gid}" if gid else f"glottolog:unkeyed:{len(records)+1}",
            "name": name,
            "glottolog_id": gid,
            "iso639_3": iso_code,
            "iso639_scope": iso.get("Scope", ""),
            "iso639_language_type": iso.get("Language_Type", ""),
            "glottolog_level": level,
            "family_id": _first(row, "Family_ID", "family_id"),
            "macroarea": _first(row, "Macroarea", "macroarea"),
            "writing_system": "",
            "notes": "",
            "source": "Glottolog 5.4",
            "is_language_candidate": "true" if candidate else "false",
            "corpus_status": "not_indexed",
        })

    # Keep every ISO record that has no Glottolog crosswalk as an independent entry.
    for code, row in iso_by_code.items():
        if code in matched_iso:
            continue
        scope = row.get("Scope", "")
        kind = row.get("Language_Type", "")
        is_candidate = scope in {"I", "M"} and kind != "S"
        records.append({
            "record_id": f"iso639-3:{code}",
            "name": row.get("Ref_Name", ""),
            "glottolog_id": "",
            "iso639_3": code,
            "iso639_scope": scope,
            "iso639_language_type": kind,
            "glottolog_level": "",
            "family_id": "",
            "macroarea": "",
            "writing_system": "",
            "notes": "",
            "source": "ISO 639-3 (SIL)",
            "is_language_candidate": "true" if is_candidate else "false",
            "corpus_status": "not_indexed",
        })

    # Retired identifiers are preserved as historical references, never silently remapped.
    retired_rows: list[dict[str, str]] = []
    if include_retirements:
        try:
            retired_rows = _read_tsv_bytes(_download(ISO6393_RETIREMENTS_URL))
        except Exception:
            retired_rows = []  # Some SIL deployments publish the table only inside the dated ZIP.

    retired_records = []
    for row in retired_rows:
        old = _first(row, "Id", "Ret_Entry", "Retired_Code").lower()
        if not old:
            continue
        retired_records.append({
            "record_id": f"iso639-3-retired:{old}",
            "name": _first(row, "Ref_Name", "Ret_Reason", "Change_To"),
            "glottolog_id": "",
            "iso639_3": old,
            "iso639_scope": "R",
            "iso639_language_type": "retired",
            "glottolog_level": "",
            "family_id": "",
            "macroarea": "",
            "writing_system": "",
            "notes": _first(row, "Ret_Reason", "Change_To"),
            "source": "ISO 639-3 retired-code table",
            "is_language_candidate": "false",
            "corpus_status": "not_indexed",
        })
    records.extend(retired_records)

    manual_additions = []
    if additions_csv and Path(additions_csv).exists():
        with Path(additions_csv).open(encoding="utf-8-sig", newline="") as handle:
            for row in csv.DictReader(handle):
                rid = _first(row, "record_id", "language_id")
                name = _first(row, "name", "language_name")
                if not rid or not name:
                    continue
                manual_additions.append({
                    "record_id": rid if ":" in rid else f"manual:{rid}",
                    "name": name,
                    "glottolog_id": _first(row, "glottolog_id"),
                    "iso639_3": _first(row, "iso639_3"),
                    "iso639_scope": "",
                    "iso639_language_type": _first(row, "language_type", "classification"),
                    "glottolog_level": _first(row, "level") or "language",
                    "family_id": "",
                    "macroarea": "",
                    "writing_system": _first(row, "writing_system", "script"),
                    "notes": _first(row, "notes"),
                    "source": _first(row, "source_reference", "source") or "manual addition; verify before analysis",
                    "is_language_candidate": "false" if _first(row, "level").lower() == "family" else "true",
                    "corpus_status": "not_indexed",
                })
    records.extend(manual_additions)

    fields = ["record_id", "name", "glottolog_id", "iso639_3", "iso639_scope", "iso639_language_type",
              "glottolog_level", "family_id", "macroarea", "writing_system", "notes", "source", "is_language_candidate", "corpus_status"]
    with (output / "language_registry.csv").open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(records)

    by_type = Counter(r["iso639_language_type"] or "not_classified" for r in records)
    by_level = Counter(r["glottolog_level"] or "not_classified" for r in records)
    report = {
        "registry_records": len(records),
        "glottolog_languoids_loaded": len(glottolog),
        "iso6393_current_rows_loaded": len(iso_rows),
        "iso6393_matched_to_glottolog": len(matched_iso & set(iso_by_code)),
        "iso6393_unmatched_rows_added": len(set(iso_by_code) - matched_iso),
        "retired_codes_loaded": len(retired_records),
        "manual_additions_loaded": len(manual_additions),
        "iso_language_types": dict(by_type),
        "glottolog_levels": dict(by_level),
        "sources": {"glottolog": glottolog_url, "iso6393": iso_url,
                    "retirements": ISO6393_RETIREMENTS_URL if retired_rows else "not retrieved"},
        "limitations": [
            "هذا سجل فهرسة واسع مبني على مصدرين معياريين، وليس برهانًا على أن أي تصنيف لغوي عالمي مكتمل نهائيًا.",
            "العائلات اللغوية محفوظة بسجل Glottolog لكن is_language_candidate=false لها.",
            "الرموز المتقاعدة محفوظة كمعرّفات تاريخية منفصلة ولا تُدمج تلقائيًا مع رمز بديل.",
            "لا يحتوي سجل اللغات وحده على نصوص كل لغة؛ فهرس النصوص يُبنى في خطوة منفصلة من الملفات ومصادر corpora الموثقة.",
        ],
    }
    (output / "registry_audit.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report
