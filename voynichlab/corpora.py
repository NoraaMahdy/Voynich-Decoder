from __future__ import annotations

import csv
import hashlib
import json
import re
import time
import zipfile
from pathlib import Path
from typing import Any

import requests

TEXT_SUFFIXES = {".txt", ".md", ".xml", ".tei", ".html", ".htm"}
UA = "VoynichVisualLanguageLab/0.3 (corpus fetcher)"


def download_configured_sources(source_csv: str | Path, corpus_root: str | Path) -> list[dict[str, str]]:
    """Download only explicitly listed corpus URLs and preserve per-source licence metadata."""
    source_csv = Path(source_csv)
    corpus_root = Path(corpus_root)
    corpus_root.mkdir(parents=True, exist_ok=True)
    results = []
    with source_csv.open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    for row in rows:
        language_id = (row.get("language_id") or "").strip()
        url = (row.get("url") or "").strip()
        license_name = (row.get("license") or "").strip()
        corpus_name = (row.get("corpus_name") or "corpus").strip()
        if not language_id or not url:
            continue
        if not license_name:
            results.append({"language_id": language_id, "corpus_name": corpus_name,
                            "status": "skipped_missing_license", "url": url})
            continue
        response = None
        last_error = None
        for attempt in range(5):
            try:
                response = requests.get(url, timeout=180, headers={"User-Agent": UA})
            except requests.RequestException as exc:
                last_error = str(exc)
                response = None
            if response is not None and response.status_code not in {429, 500, 502, 503, 504}:
                break
            if attempt == 4:
                break
            retry_after = response.headers.get("Retry-After") if response is not None else None
            try:
                delay = min(120.0, float(retry_after)) if retry_after else 2.0 ** attempt * 5
            except ValueError:
                delay = 2.0 ** attempt * 5
            time.sleep(delay)
        if response is None or response.status_code >= 400:
            status = response.status_code if response is not None else None
            results.append({"language_id": language_id, "corpus_name": corpus_name,
                            "status": f"failed_http_{status}" if status else "failed_network",
                            "url": url, "error": last_error or (response.text[:200] if response is not None else "")})
            continue
        try:
            target_dir = corpus_root / re.sub(r"[^A-Za-z0-9._:-]", "_", language_id)
            target_dir.mkdir(parents=True, exist_ok=True)
            content = response.content
            if url.lower().split("?")[0].endswith(".zip") or content[:4] == b"PK\x03\x04":
                archive_path = target_dir / f"{corpus_name}.zip"
                archive_path.write_bytes(content)
                extract_dir = target_dir / corpus_name
                extract_dir.mkdir(exist_ok=True)
                with zipfile.ZipFile(archive_path) as archive:
                    for member in archive.infolist():
                        safe_name = Path(member.filename)
                        if safe_name.is_absolute() or ".." in safe_name.parts:
                            continue
                        if safe_name.suffix.lower() not in TEXT_SUFFIXES:
                            continue
                        dest = extract_dir / safe_name
                        dest.parent.mkdir(parents=True, exist_ok=True)
                        dest.write_bytes(archive.read(member))
                saved = str(extract_dir)
            else:
                suffix = Path(url.split("?")[0]).suffix.lower()
                if suffix not in TEXT_SUFFIXES:
                    suffix = ".txt"
                dest = target_dir / f"{re.sub(r'[^A-Za-z0-9._-]', '_', corpus_name)}{suffix}"
                dest.write_bytes(content)
                saved = str(dest)
            results.append({"language_id": language_id, "corpus_name": corpus_name,
                            "status": "downloaded", "url": url, "license": license_name, "saved_to": saved})
        except (OSError, zipfile.BadZipFile) as exc:
            results.append({"language_id": language_id, "corpus_name": corpus_name,
                            "status": "failed_write", "url": url, "error": str(exc)})
    return results


def _count_text(path: Path) -> tuple[int, int, str]:
    try:
        raw = path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        raw = path.read_text(encoding="utf-8", errors="replace")
    words = len(re.findall(r"\S+", raw))
    chars = len(raw)
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    return words, chars, digest


def index_corpora(corpus_root: str | Path, registry_csv: str | Path | None, output_csv: str | Path) -> dict[str, Any]:
    root = Path(corpus_root)
    registry_path = Path(registry_csv) if registry_csv else None
    if registry_path is not None and registry_path.exists():
        with registry_path.open(encoding="utf-8-sig", newline="") as handle:
            registry = list(csv.DictReader(handle))
    else:
        registry = []
    folder_lookup: dict[str, list[dict[str, str]]] = {}
    for record in registry:
        for key in (record.get("record_id", ""), record.get("record_id", "").replace(":", "_"), record.get("iso639_3", ""), record.get("glottolog_id", "")):
            if key:
                folder_lookup.setdefault(key, []).append(record)

    files_by_language: dict[str, list[Path]] = {}
    if root.exists():
        for path in root.rglob("*"):
            if path.is_file() and path.suffix.lower() in TEXT_SUFFIXES:
                relative = path.relative_to(root)
                lang_folder = relative.parts[0] if len(relative.parts) > 1 else "unassigned"
                files_by_language.setdefault(lang_folder, []).append(path)

    rows = []
    for folder_id, files in sorted(files_by_language.items()):
        matched = folder_lookup.get(folder_id, [])
        if not matched:
            if registry:
                matched = [{"record_id": f"unmapped:{folder_id}", "name": "", "iso639_3": "", "glottolog_id": ""}]
            else:
                matched = [{"record_id": folder_id, "name": "", "iso639_3": folder_id, "glottolog_id": ""}]
        for record in matched:
            for path in files:
                words, chars, digest = _count_text(path)
                rows.append({"record_id": record.get("record_id", ""), "language_name": record.get("name", ""),
                             "iso639_3": record.get("iso639_3", ""), "glottolog_id": record.get("glottolog_id", ""),
                             "corpus_file": str(path), "words_approx": words, "characters": chars,
                             "sha256": digest, "status": "indexed"})

    output = Path(output_csv)
    output.parent.mkdir(parents=True, exist_ok=True)
    fields = ["record_id", "language_name", "iso639_3", "glottolog_id", "corpus_file", "words_approx", "characters", "sha256", "status"]
    with output.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)

    covered = {r["record_id"] for r in rows if r["status"] == "indexed"}
    coverage = [{"record_id": r.get("record_id", ""), "name": r.get("name", ""),
                 "iso639_3": r.get("iso639_3", ""),
                 "corpus_status": "indexed" if r.get("record_id") in covered else "not_yet_indexed"}
                for r in registry]
    coverage_path = output.with_name("language_corpus_coverage.csv")
    with coverage_path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(coverage[0].keys()) if coverage else ["record_id", "name", "iso639_3", "corpus_status"])
        writer.writeheader()
        writer.writerows(coverage)
    return {"indexed_files": len(rows), "languages_with_corpora": len(covered),
            "registry_languages_total": len(registry), "coverage_file": str(coverage_path)}
