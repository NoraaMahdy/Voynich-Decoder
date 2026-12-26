import csv
import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageDraw

from voynichlab.iiif import parse_manifest
from voynichlab.compare import graphemes, source_tokens, read_glyph_sequences
from voynichlab.vision import assemble_glyph_sequences, component_proposals, detect_line_boxes
from voynichlab.render import build_atlas, render_text
from voynichlab.compare import fit_language_mapping
from voynichlab import registry as registry_module
from voynichlab.corpora import index_corpora
from unittest.mock import patch
import io, zipfile


class IIIFTests(unittest.TestCase):
    def test_parse_v3(self):
        payload = {"items": [{"id": "canvas-1", "label": {"none": ["1r"]}, "width": 1000, "height": 1400,
                    "items": [{"items": [{"body": {"id": "https://img/full/full/0/default.jpg", "service": [{"id": "https://img"}]}}]}]}]}
        records = parse_manifest(payload)
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["label"], "1r")
        self.assertIn("/full/full/0/default.jpg", records[0]["image_url"])

    def test_parse_v2(self):
        payload = {"sequences": [{"canvases": [{"@id": "canvas-2", "label": {"@value": "1v"},
                    "images": [{"resource": {"@id": "https://img2/full/full/0/default.jpg",
                    "service": {"@id": "https://img2"}}}]}]}]}
        records = parse_manifest(payload)
        self.assertEqual(records[0]["label"], "1v")
        self.assertEqual(records[0]["service_id"], "https://img2")


class UnicodeTests(unittest.TestCase):
    def test_graphemes_keep_combining_marks(self):
        self.assertEqual(graphemes("أب"), ["أ", "ب"])

    def test_spaces_are_preserved_as_boundaries(self):
        self.assertEqual(source_tokens("ab  cd"), ["a", "b", "<SPACE>", "c", "d"])


class VisionTests(unittest.TestCase):
    def test_line_and_component_proposals(self):
        image = Image.new("L", (420, 160), 255)
        draw = ImageDraw.Draw(image)
        draw.rectangle((20, 30, 60, 55), fill=0)
        draw.rectangle((85, 30, 125, 55), fill=0)
        draw.rectangle((20, 90, 60, 115), fill=0)
        import numpy as np
        gray = np.array(image)
        lines = detect_line_boxes(gray, min_height=5, max_height=60, ink_fraction=0.001)
        self.assertGreaterEqual(len(lines), 2)
        components = component_proposals(gray, lines[0], min_area=2)
        self.assertGreaterEqual(len(components), 1)

    def test_assemble_reviewed_glyphs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root / "components.csv"
            with src.open("w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=["page_id", "line_id", "glyph_id", "reading_order", "space_before", "review_status"])
                w.writeheader()
                w.writerow({"page_id": "1r", "line_id": "L1", "glyph_id": "G001", "reading_order": 1, "space_before": "false", "review_status": "reviewed"})
                w.writerow({"page_id": "1r", "line_id": "L1", "glyph_id": "G002", "reading_order": 2, "space_before": "true", "review_status": "reviewed"})
            out = root / "seq.csv"
            self.assertEqual(assemble_glyph_sequences(src, out), 1)
            data = read_glyph_sequences(out)
            self.assertEqual(data["1r"][0], ["G001", "<SPACE>", "G002"])


class RenderTests(unittest.TestCase):
    def test_atlas_and_render(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            crop = root / "crop.png"
            Image.new("RGBA", (12, 20), "black").save(crop)
            components = root / "components.csv"
            with components.open("w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=["glyph_id", "crop_path", "width", "height", "review_status"])
                w.writeheader(); w.writerow({"glyph_id": "G001", "crop_path": str(crop), "width": 12, "height": 20, "review_status": "reviewed"})
            atlas = root / "atlas"
            self.assertIn("G001", build_atlas(components, atlas))
            output = root / "render.png"
            render_text("a", {"a": "G001"}, atlas, output)
            self.assertTrue(output.exists())

    def test_mapping_fit_runs_with_page_holdout(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            corpus_dir = root / "corpora" / "testlang"
            corpus_dir.mkdir(parents=True)
            (corpus_dir / "sample.txt").write_text("abab baba abba baba " * 20, encoding="utf-8")
            seq = root / "glyph_sequences.csv"
            with seq.open("w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=["page_id", "line_id", "sequence"])
                w.writeheader()
                for i in range(1, 6):
                    w.writerow({"page_id": f"p{i}", "line_id": "L1",
                                "sequence": "G001 G002 G001 G002 G002 G001 G001 G002"})
            report = fit_language_mapping("testlang", [corpus_dir / "sample.txt"], seq, root / "results",
                                          steps=15, max_source_symbols=8, seed=7)
            self.assertIn("held_out_js_divergence", report)
            self.assertTrue((root / "results" / "mapping_testlang.csv").exists())


class RegistryTests(unittest.TestCase):
    def test_build_registry_merges_by_iso_crosswalk_and_preserves_unmatched(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            zip_buffer = io.BytesIO()
            with zipfile.ZipFile(zip_buffer, "w") as zf:
                zf.writestr("cldf/languoid.csv",
                            "ID,Name,Level,ISO639P3code,Family_ID,Macroarea\n"
                            "anci1244,Ancient Hebrew,language,hbo,afroasiatic,\n")
            iso = ("Id\tScope\tLanguage_Type\tRef_Name\n"
                   "hbo\tI\tA\tAncient Hebrew\n"
                   "eng\tI\tL\tEnglish\n"
                   "und\tS\tS\tUndetermined\n").encode()
            def fake_download(url, timeout=90):
                if "glottolog" in url or "zenodo" in url:
                    return zip_buffer.getvalue()
                if "Retirements" in url:
                    raise OSError("not published")
                return iso
            with patch.object(registry_module, "_download", side_effect=fake_download):
                report = registry_module.build_registry(root, include_retirements=True)
            self.assertEqual(report["glottolog_languoids_loaded"], 1)
            with (root / "language_registry.csv").open(encoding="utf-8-sig", newline="") as f:
                records = list(csv.DictReader(f))
            ids = {r["record_id"] for r in records}
            self.assertIn("glottolog:anci1244", ids)
            self.assertIn("iso639-3:eng", ids)
            self.assertIn("iso639-3:und", ids)

    def test_corpus_index_keeps_language_without_imported_text(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            registry_csv = root / "registry.csv"
            with registry_csv.open("w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=["record_id", "name", "iso639_3", "glottolog_id"])
                w.writeheader()
                w.writerow({"record_id": "iso639-3:eng", "name": "English", "iso639_3": "eng"})
                w.writerow({"record_id": "glottolog:anci1244", "name": "Ancient Hebrew", "glottolog_id": "anci1244"})
            corpora_root = root / "corpora"
            lang_dir = corpora_root / "iso639-3_eng"
            lang_dir.mkdir(parents=True)
            (lang_dir / "sample.txt").write_text("lorem ipsum", encoding="utf-8")
            out = root / "index.csv"
            report = index_corpora(corpora_root, registry_csv, out)
            self.assertEqual(report["registry_languages_total"], 2)
            with (root / "language_corpus_coverage.csv").open(encoding="utf-8-sig") as f:
                coverage = list(csv.DictReader(f))
            statuses = {row["record_id"]: row["corpus_status"] for row in coverage}
            self.assertEqual(statuses["glottolog:anci1244"], "not_yet_indexed")


if __name__ == "__main__":
    unittest.main()
