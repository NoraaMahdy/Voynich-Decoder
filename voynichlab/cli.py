from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

from . import __version__
from . import corpora, gate, iiif, registry, render, vision
from .compare import fit_language_mapping


def _parse_region(value: str | None):
    if not value:
        return None
    try:
        parts = tuple(int(x.strip()) for x in value.split(","))
    except Exception as exc:
        raise argparse.ArgumentTypeError("الصيغة المطلوبة: x,y,width,height") from exc
    if len(parts) != 4:
        raise argparse.ArgumentTypeError("الصيغة المطلوبة: x,y,width,height")
    return parts


def _find_corpus_files(root: Path, language_id: str) -> list[Path]:
    folder_candidates = [language_id]
    folder_candidates.append(language_id.replace(":", "_"))
    for candidate in folder_candidates:
        path = root / candidate
        if path.exists():
            return sorted(p for p in path.rglob("*") if p.is_file() and p.suffix.lower() in corpora.TEXT_SUFFIXES)
    return []


def cmd_fetch_manifest(args):
    manifest = iiif.fetch_manifest(args.url)
    iiif.save_manifest(manifest, args.output)
    print(json.dumps({"canvases": len(manifest["canvases"]), "label": manifest["label"], "saved": args.output}, ensure_ascii=False, indent=2))


def cmd_download_pages(args):
    manifest = iiif.load_manifest(args.manifest)
    limit = None if args.all else args.limit
    labels = [x.strip() for x in args.labels.split(",") if x.strip()] or None
    pages = iiif.download_pages(manifest, args.output, limit=None if labels else limit, max_dimension=args.max_dimension, labels=labels)
    index_path = Path(args.output) / "downloaded_pages.csv"
    index_path.parent.mkdir(parents=True, exist_ok=True)
    with index_path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(pages[0].keys()) if pages else ["label", "local_path"])
        writer.writeheader()
        writer.writerows(pages)
    print(json.dumps({"downloaded": len(pages), "index": str(index_path)}, ensure_ascii=False, indent=2))


def cmd_propose(args):
    rectangles = vision.load_rectangles(args.rectangles) if args.rectangles else None
    lines, components, excluded = vision.propose_page(args.image, args.page_id, args.output, _parse_region(args.region),
                                                      text_regions=not args.no_text_regions,
                                                      rectangles=rectangles)
    out = Path(args.output)
    vision.write_csv(out / "line_proposals.csv", lines)
    vision.write_csv(out / "component_annotations.csv", components)
    vision.write_csv(out / "excluded_components.csv", excluded)
    print(json.dumps({"lines": len(lines), "components": len(components),
                      "excluded_components": len(excluded),
                      "excluded_reason": excluded[0]["reason"] if excluded else None,
                      "text_regions": "off" if args.no_text_regions else ("file" if rectangles and args.page_id in rectangles else "auto"),
                      "annotations_csv": str(out / "component_annotations.csv"),
                      "note": "المكونات مقترحات قصّ وليست رموزًا مؤكدة؛ راجعيها يدويًا."}, ensure_ascii=False, indent=2))


def cmd_propose_folder(args):
    root = Path(args.images)
    out = Path(args.output)
    rectangles = vision.load_rectangles(args.rectangles) if args.rectangles else None
    all_lines, all_components, all_excluded = [], [], []
    files = sorted([p for p in root.rglob("*") if p.suffix.lower() in {".jpg", ".jpeg", ".png", ".tif", ".tiff"}])
    if args.limit:
        files = files[:args.limit]
    for index, path in enumerate(files, start=1):
        page_id = path.stem
        try:
            lines, components, excluded = vision.propose_page(path, page_id, out,
                                                              text_regions=not args.no_text_regions,
                                                              rectangles=rectangles)
            all_lines.extend(lines)
            all_components.extend(components)
            all_excluded.extend(excluded)
        except Exception as exc:
            print(f"WARN {path}: {exc}")
        if index % 10 == 0:
            print(f"processed {index}/{len(files)} images")
    vision.write_csv(out / "line_proposals.csv", all_lines)
    vision.write_csv(out / "component_annotations.csv", all_components)
    vision.write_csv(out / "excluded_components.csv", all_excluded)
    print(json.dumps({"images": len(files), "lines": len(all_lines), "components": len(all_components),
                      "excluded_components": len(all_excluded),
                      "excluded_reasons": sorted({e["reason"] for e in all_excluded}) or None,
                      "text_regions": "off" if args.no_text_regions else ("file+auto" if rectangles else "auto"),
                      "annotations_csv": str(out / "component_annotations.csv")}, ensure_ascii=False, indent=2))


def cmd_assemble(args):
    count = vision.assemble_glyph_sequences(args.components, args.output)
    print(json.dumps({"assembled_lines": count, "output": args.output}, ensure_ascii=False, indent=2))


def cmd_atlas(args):
    counts = render.build_atlas(args.components, args.output, pages_dir=args.pages)
    print(json.dumps({"glyph_types": len(counts), "specimens": sum(counts.values()), "output": args.output}, ensure_ascii=False, indent=2))


def cmd_registry(args):
    report = registry.build_registry(args.output, include_retirements=not args.no_retirements, additions_csv=args.additions)
    print(json.dumps(report, ensure_ascii=False, indent=2))


def cmd_download_corpora(args):
    results = corpora.download_configured_sources(args.sources, args.output)
    Path(args.output).mkdir(parents=True, exist_ok=True)
    (Path(args.output) / "download_log.json").write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"sources": len(results), "downloaded": sum(r.get("status") == "downloaded" for r in results)}, ensure_ascii=False, indent=2))


def cmd_index_corpora(args):
    report = corpora.index_corpora(args.corpora, args.registry, args.output)
    print(json.dumps(report, ensure_ascii=False, indent=2))


def cmd_compare(args):
    root = Path(args.corpora)
    paths = _find_corpus_files(root, args.language_id)
    if not paths:
        raise SystemExit(f"لا توجد ملفات نصية داخل {root / args.language_id}; راجعي بنية corpora/<language_id>/")
    report = fit_language_mapping(args.language_id, paths, args.glyph_sequences, args.output,
                                  steps=args.steps, max_source_symbols=args.max_source_symbols, seed=args.seed)
    print(json.dumps(report, ensure_ascii=False, indent=2))


def cmd_compare_all(args):
    registry_path = Path(args.registry) if args.registry else None
    if registry_path is None or not registry_path.exists():
        raise SystemExit(f"سجل اللغات مطلوب لمقارنة كل اللغات ومش موجود: {args.registry}; استخدمي --registry")
    with registry_path.open(encoding="utf-8-sig", newline="") as handle:
        records = list(csv.DictReader(handle))
    root = Path(args.corpora)
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=True)
    results = []
    for idx, record in enumerate(records, start=1):
        if record.get("is_language_candidate", "true").lower() != "true":
            results.append({"record_id": record.get("record_id", ""), "name": record.get("name", ""), "status": "catalogued_non_language_record"})
            continue
        ids = [record.get("record_id", ""), record.get("iso639_3", ""), record.get("glottolog_id", "")]
        paths = []
        matched_id = ""
        for language_id in ids:
            if language_id and (paths := _find_corpus_files(root, language_id)):
                matched_id = language_id
                break
        if not paths:
            results.append({"record_id": record.get("record_id", ""), "name": record.get("name", ""), "status": "corpus_not_imported_yet"})
            continue
        try:
            report = fit_language_mapping(matched_id, paths, args.glyph_sequences, output,
                                          steps=args.steps, max_source_symbols=args.max_source_symbols, seed=args.seed + idx)
            results.append({"record_id": record.get("record_id", ""), "name": record.get("name", ""),
                            "status": "compared", "held_out_js_divergence": report.get("held_out_js_divergence"),
                            "report": str(output / f"comparison_{matched_id.replace(':', '_')}.json")})
        except Exception as exc:
            results.append({"record_id": record.get("record_id", ""), "name": record.get("name", ""), "status": "error", "error": str(exc)})
        if idx % 25 == 0:
            print(f"catalogue entries processed: {idx}/{len(records)}")
    result_path = output / "all_language_comparison_status.csv"
    fields = sorted({key for row in results for key in row})
    with result_path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(results)
    print(json.dumps({"catalogue_entries": len(records), "compared": sum(r["status"] == "compared" for r in results),
                      "corpus_not_imported_yet": sum(r["status"] == "corpus_not_imported_yet" for r in results),
                      "status_csv": str(result_path)}, ensure_ascii=False, indent=2))


def cmd_render(args):
    path = render.render_from_files(args.text, args.mapping, args.atlas, args.output)
    print(json.dumps({"rendered_image": str(path)}, ensure_ascii=False, indent=2))


def build_parser():
    parser = argparse.ArgumentParser(prog="voynichlab", description="Image-first Voynich research workflow; no transliteration dependency.")
    parser.add_argument("--version", action="version", version=__version__)
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("fetch-manifest", help="جلب بيان صور Yale IIIF")
    p.add_argument("--url", default=iiif.DEFAULT_MANIFEST)
    p.add_argument("--output", default="data/yale_manifest.json")
    p.set_defaults(func=cmd_fetch_manifest)

    p = sub.add_parser("download-pages", help="تنزيل صور الصفحات من بيان IIIF")
    p.add_argument("--manifest", default="data/yale_manifest.json")
    p.add_argument("--output", default="data/pages")
    p.add_argument("--limit", type=int, default=5)
    p.add_argument("--all", action="store_true", help="تنزيل كل اللوحات بدل الحد الافتراضي")
    p.add_argument("--max-dimension", type=int, default=0, help="0 = native/full resolution")
    p.add_argument("--labels", default="", help="قائمة صفحات مفصولة بفواصل مثل 1v,2r,5v؛ لو اتحددت يتلغي --limit")
    p.set_defaults(func=cmd_download_pages)

    p = sub.add_parser("propose", help="اقتراح أسطر ومكونات مرئية من صورة واحدة")
    p.add_argument("--image", required=True)
    p.add_argument("--page-id", required=True)
    p.add_argument("--output", default="data/annotations")
    p.add_argument("--region", help="اختياري: x,y,width,height")
    p.add_argument("--no-text-regions", action="store_true",
                   help="إيقاف استبعاد المكونات خارج مناطق النص المكتشفة آليًا (الافتراضي: الاستبعاد شغال)")
    p.add_argument("--rectangles", help="ملف CSV بمستطيلات نص لكل صفحة: page_id,x,y,width,height "
                                         "(أكتر من مستطيل للصفحة مسموح؛ القيم 0-1 كسور من حجم الصورة، الأكبر بكسل؛ "
                                         "الصفحة اللي مالهاش صفوف يفضل الكشف الآلي لها)")
    p.set_defaults(func=cmd_propose)

    p = sub.add_parser("propose-folder", help="معالجة كل الصور الموجودة في مجلد")
    p.add_argument("--images", default="data/pages")
    p.add_argument("--output", default="data/annotations")
    p.add_argument("--limit", type=int)
    p.add_argument("--no-text-regions", action="store_true",
                   help="إيقاف استبعاد المكونات خارج مناطق النص المكتشفة آليًا (الافتراضي: الاستبعاد شغال)")
    p.add_argument("--rectangles", help="ملف CSV بمستطيلات نص لكل صفحة: page_id,x,y,width,height "
                                         "(أكتر من مستطيل للصفحة مسموح؛ القيم 0-1 كسور من حجم الصورة، الأكبر بكسل؛ "
                                         "الصفحة اللي مالهاش صفوف يفضل الكشف الآلي لها)")
    p.set_defaults(func=cmd_propose_folder)

    p = sub.add_parser("assemble-sequences", help="بناء تسلسل الرموز المحايدة بعد المراجعة اليدوية")
    p.add_argument("--components", default="prepared/component_annotations.csv")
    p.add_argument("--output", default="data/glyph_sequences.csv")
    p.set_defaults(func=cmd_assemble)

    p = sub.add_parser("build-atlas", help="إنشاء أطلس قصاصات من الرموز المراجعة")
    p.add_argument("--components", default="prepared/component_annotations.csv")
    p.add_argument("--pages", default="data/pages", help="مجلد صور الصفحات المنزلة؛ يستخدم لقص الرموز لو صور القصاصات مش موجودة")
    p.add_argument("--output", default="data/glyph_atlas")
    p.set_defaults(func=cmd_atlas)

    p = sub.add_parser("build-registry", help="بناء سجل اللغات Glottolog + ISO 639-3")
    p.add_argument("--output", default="data/language_registry")
    p.add_argument("--no-retirements", action="store_true")
    p.add_argument("--additions", default="data/manual_language_additions.csv")
    p.set_defaults(func=cmd_registry)

    p = sub.add_parser("download-corpora", help="تنزيل نصوص من قائمة مصادر موثقة")
    p.add_argument("--sources", default="prepared/data/corpus_sources.csv")
    p.add_argument("--output", default="data/corpora")
    p.set_defaults(func=cmd_download_corpora)

    p = sub.add_parser("index-corpora", help="فهرسة النصوص وإظهار تغطية جميع اللغات")
    p.add_argument("--corpora", default="prepared/corpora")
    p.add_argument("--registry", default="data/language_registry/language_registry.csv",
                   help="سجل اللغات Glottolog/ISO؛ لو الملف مش موجود يتم الفهرس بمعرّفات المجلدات (iso639-3)")
    p.add_argument("--output", default="data/language_registry/corpus_index.csv")
    p.set_defaults(func=cmd_index_corpora)

    p = sub.add_parser("compare", help="تجربة نموذج إحلال للغة واحدة ضمن أداة حل المخطوطة واللغة")
    p.add_argument("--language-id", required=True)
    p.add_argument("--corpora", default="prepared/corpora")
    p.add_argument("--glyph-sequences", default="prepared/glyph_sequences.csv")
    p.add_argument("--output", default="results")
    p.add_argument("--steps", type=int, default=600)
    p.add_argument("--max-source-symbols", type=int, default=128)
    p.add_argument("--seed", type=int, default=20261226)
    p.set_defaults(func=cmd_compare)

    p = sub.add_parser("compare-all", help="تشغيل المقارنة لكل سجل لغة له نص مستورد")
    p.add_argument("--registry", default="data/language_registry/language_registry.csv",
                   help="سجل اللغات؛ مطلوب لهذا الأمر")
    p.add_argument("--corpora", default="prepared/corpora")
    p.add_argument("--glyph-sequences", default="prepared/glyph_sequences.csv")
    p.add_argument("--output", default="results/all_languages")
    p.add_argument("--steps", type=int, default=300)
    p.add_argument("--max-source-symbols", type=int, default=128)
    p.add_argument("--seed", type=int, default=20261226)
    p.set_defaults(func=cmd_compare_all)

    p = sub.add_parser("gate", help="بوابة الجواب المعروف: حلال مقلوب مقابل الحلال الحالي على شفرات معروفة")
    p.add_argument("--current", action="store_true", help="تشغيل الحلال الحالي متعدد-إلى-واحد بدل المقلوب")
    p.add_argument("--output-dir", default="results")
    p.set_defaults(func=lambda args: gate.main(
        (["--current"] if args.current else []) + ["--output-dir", args.output_dir]))

    p = sub.add_parser("render", help="تمثيل نص لغوي بصور الرموز الفعلية وفق خريطة مرشحة")
    p.add_argument("--text", required=True)
    p.add_argument("--mapping", required=True)
    p.add_argument("--atlas", default="data/glyph_atlas")
    p.add_argument("--output", default="results/visual_comparison.png")
    p.set_defaults(func=cmd_render)

    return parser


def main():
    args = build_parser().parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
