from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import requests

DEFAULT_MANIFEST = "https://collections.library.yale.edu/manifests/2002046"
USER_AGENT = "VoynichVisualLanguageLab/0.3 (research; image access via Yale IIIF)"


def _label_text(label: Any) -> str:
    if isinstance(label, str):
        return label
    if isinstance(label, dict):
        for key in ("none", "en", "@none", "@value"):
            value = label.get(key)
            if isinstance(value, list) and value:
                return str(value[0])
            if isinstance(value, str):
                return value
        for value in label.values():
            if isinstance(value, list) and value:
                return str(value[0])
    return "Unlabelled canvas"


def _first_image_from_v3(canvas: dict[str, Any]) -> tuple[str | None, str | None]:
    for page in canvas.get("items", []) or []:
        for ann in page.get("items", []) or []:
            body = ann.get("body", {})
            bodies = body if isinstance(body, list) else [body]
            for item in bodies:
                if not isinstance(item, dict):
                    continue
                services = item.get("service", []) or []
                services = services if isinstance(services, list) else [services]
                service_id = None
                for service in services:
                    if isinstance(service, dict):
                        service_id = service.get("id") or service.get("@id")
                        if service_id:
                            break
                image_id = item.get("id") or item.get("@id")
                if service_id or image_id:
                    return service_id, image_id
    return None, None


def _first_image_from_v2(canvas: dict[str, Any]) -> tuple[str | None, str | None]:
    for image in canvas.get("images", []) or []:
        resource = image.get("resource", {}) or {}
        services = resource.get("service", []) or []
        services = services if isinstance(services, list) else [services]
        service_id = None
        for service in services:
            if isinstance(service, dict):
                service_id = service.get("@id") or service.get("id")
                if service_id:
                    break
        image_id = resource.get("@id") or resource.get("id")
        if service_id or image_id:
            return service_id, image_id
    return None, None


def parse_manifest(payload: dict[str, Any]) -> list[dict[str, Any]]:
    """Parse IIIF Presentation 2 or 3 manifests into normalized canvas records."""
    canvases: list[dict[str, Any]] = []
    if isinstance(payload.get("items"), list):  # Presentation 3
        source_canvases = payload.get("items", [])
        parser = _first_image_from_v3
    else:  # Presentation 2
        sequences = payload.get("sequences", []) or []
        source_canvases = sequences[0].get("canvases", []) if sequences else []
        parser = _first_image_from_v2

    for index, canvas in enumerate(source_canvases):
        service_id, image_id = parser(canvas)
        if not service_id and not image_id:
            continue
        label = _label_text(canvas.get("label"))
        raw_width = canvas.get("width")
        raw_height = canvas.get("height")
        image_url = image_id
        if service_id:
            image_url = service_id.rstrip("/") + "/full/full/0/default.jpg"
        canvases.append({
            "index": index,
            "canvas_id": canvas.get("id") or canvas.get("@id"),
            "label": label,
            "width": raw_width,
            "height": raw_height,
            "service_id": service_id,
            "image_url": image_url,
        })
    return canvases


def fetch_manifest(url: str = DEFAULT_MANIFEST, timeout: int = 60) -> dict[str, Any]:
    response = requests.get(url, timeout=timeout, headers={"User-Agent": USER_AGENT})
    response.raise_for_status()
    payload = response.json()
    canvases = parse_manifest(payload)
    if not canvases:
        raise ValueError("لم أجد لوحات صور في بيان IIIF. راجعي رابط البيان أو بنيته.")
    return {"manifest_url": url, "label": _label_text(payload.get("label")), "canvases": canvases}


def save_manifest(manifest: dict[str, Any], path: str | Path) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")


def load_manifest(path: str | Path) -> dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _sized_url(record: dict[str, Any], max_dimension: int | None) -> str:
    service = record.get("service_id")
    if service:
        size = "full" if not max_dimension else f"!{int(max_dimension)},{int(max_dimension)}"
        return service.rstrip("/") + f"/full/{size}/0/default.jpg"
    return str(record["image_url"])


def download_pages(manifest: dict[str, Any], output_dir: str | Path,
                   limit: int | None = None, max_dimension: int | None = None,
                   labels: list[str] | None = None, timeout: int = 120) -> list[dict[str, Any]]:
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    rows = manifest["canvases"]
    if labels:
        wanted = {x.casefold() for x in labels}
        rows = [r for r in rows if r["label"].casefold() in wanted]
    if limit:
        rows = rows[:limit]
    saved = []
    for row in rows:
        safe_label = re.sub(r"[^A-Za-z0-9._-]+", "_", row["label"]).strip("_") or f"canvas_{row['index']}"
        filename = f"{row['index']:03d}_{safe_label}.jpg"
        target = out / filename
        if not target.exists():
            url = _sized_url(row, max_dimension)
            response = requests.get(url, timeout=timeout, headers={"User-Agent": USER_AGENT})
            response.raise_for_status()
            content_type = response.headers.get("content-type", "")
            if "image" not in content_type.lower() and not response.content.startswith(b"\xff\xd8"):
                raise ValueError(f"الخادم لم يُرجع صورة JPEG صالحة للوحة {row['label']}: {content_type}")
            target.write_bytes(response.content)
        saved.append({**row, "local_path": str(target.resolve())})
    return saved
