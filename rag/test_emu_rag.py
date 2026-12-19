"""Meaningful integrity/abstention tests; Ollama calls are explicitly mocked."""
from datetime import date
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import warnings
from zipfile import ZIP_DEFLATED, ZipFile

import numpy as np
import requests
import emu_rag as app



def understood(intent, language="ENGLISH", question="How do eligible students apply?"):
    """Mocked output of the single understanding model call."""
    return {"language": language, "intent": intent, "search_question": question, "topic": "OTHER",
            "prerequisite_taken": "UNKNOWN", "prerequisite_grade": "UNKNOWN", "graduating": "UNKNOWN"}


class RagTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.kb = self.root / "kb"
        raw = b'<html><body><table><tr><td>Duration</td><td>7.</td><td>Students  may\napply &amp; register.</td></tr></table></body></html>'
        doc = {"id": "example", "title": "Student Rules", "category": "Regulations for Students",
               "source_url": "https://mevzuat.emu.edu.tr/example.htm", "raw_file": "example.htm",
               "source_mapping_confidence": "sha256_url_verified", "format": ".htm",
               "raw_sha256": hashlib.sha256(raw).hexdigest(),
               "table_rows": [["Duration", "7.", "Students may apply & register."]]}
        item = {"id": "example:article:7-1", "document_id": "example", "source_url": doc["source_url"],
                "raw_file": "example.htm", "retrieval_unit": "article", "needs_review": False,
                "article_number": "7", "segments": [{"row": 0, "quote_text": "Students may apply & register.",
                "source_text_cells": ["Students may apply & register."], "clause": None}]}
        # Length cutoff is intentional; use a longer sentence for the fixture.
        raw = raw.replace(b'Students  may', b'Eligible students  may submit their application and')
        expected = "Eligible students may submit their application and apply & register."
        doc["raw_sha256"] = hashlib.sha256(raw).hexdigest()
        doc["table_rows"][0][-1] = expected
        item["segments"][0]["quote_text"] = expected
        item["segments"][0]["source_text_cells"] = [expected]
        self.doc, self.item, self.raw = doc, item, raw
        self.archive = self.root / "dataset.zip"

    def tearDown(self):
        self.temp.cleanup()

    def write_archive(self, raw=None):
        nested = io.BytesIO()
        with ZipFile(nested, "w") as z:
            z.writestr("example.htm", self.raw if raw is None else raw)
        with ZipFile(self.archive, "w") as z:
            z.writestr("emu_raw.zip", nested.getvalue())
            z.writestr("emu_documents.jsonl", json.dumps(self.doc) + "\n")
            z.writestr("emu_knowledge.jsonl", json.dumps(self.item) + "\n")

    def prepare(self):
        self.write_archive()
        app.prepare(self.archive, self.kb)
        return app.read_jsonl_bytes((self.kb / "units.jsonl").read_bytes())

    def approve(self):
        registry = app.json_read(self.kb / "review.template.json")
        registry["example"].update(approved=True, verified_at=date.today().isoformat(),
                                   version_label="Test fixture", applicability_note="Test fixture only")
        app.json_write(self.kb / "review.json", registry)
        return registry

    def test_literal_dom_text_preserves_spaces_newlines_and_decodes_entities(self):
        units = self.prepare()
        self.assertEqual(len(units), 1)
        self.assertEqual(units[0]["quote"], "Eligible students  may submit their application and\napply & register.")

    def test_raw_tamper_is_rejected(self):
        self.write_archive(raw=self.raw + b"changed")
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            app.prepare(self.archive, self.kb)

    def test_prepare_rejects_oversized_outer_member_before_reading(self):
        self.write_archive()
        with patch.object(app, "MAX_ZIP_MEMBER_BYTES", 100):
            with self.assertRaisesRegex(ValueError, "too large"):
                app.prepare(self.archive, self.kb)

    def test_prepare_rejects_duplicate_outer_members(self):
        nested = self.root / "compressed.zip"
        with ZipFile(nested, "w") as archive:
            archive.writestr("source.htm", b"A" * 4096)
        self.write_archive()
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", UserWarning)
            with ZipFile(self.archive, "a") as archive:
                archive.writestr("emu_raw.zip", nested.read_bytes())
        with self.assertRaisesRegex(ValueError, "duplicate member names"):
            app.prepare(self.archive, self.kb)

    def test_zip_validation_rejects_high_compression_ratio(self):
        compressed = self.root / "ratio.zip"
        with ZipFile(compressed, "w", compression=ZIP_DEFLATED) as archive:
            archive.writestr("large.txt", b"A" * 4096)
        with ZipFile(compressed) as archive, patch.object(app, "MAX_ZIP_COMPRESSION_RATIO", 2):
            with self.assertRaisesRegex(ValueError, "compression ratio"):
                app.validate_zip_archive(archive)

    def test_packaged_dataset_stays_within_zip_limits(self):
        packaged = Path(__file__).with_name("emu_dataset_ready(1).zip")
        with ZipFile(packaged) as outer:
            app.validate_zip_archive(outer)
            nested_bytes = app.read_zip_member(outer, "emu_raw.zip")
        with ZipFile(io.BytesIO(nested_bytes)) as nested:
            app.validate_zip_archive(nested)

    def test_quote_mismatch_is_quarantined(self):
        self.item["segments"][0]["quote_text"] = "Fabricated text that is not in the official source."
        self.assertEqual(self.prepare(), [])

    def test_scope_filter_excludes_staff_documents(self):
        self.doc["category"] = "Academic Staff"
        self.assertEqual(self.prepare(), [])

    def test_source_mapping_review_flag_blocks_answer_units(self):
        self.doc["source_mapping_confidence"] = "inferred_unmatched_pair_REVIEW"
        self.assertEqual(self.prepare(), [])

    def test_unverified_article_number_is_never_rendered(self):
        units = self.prepare()
        registry = self.approve()
        answer = app.render_selection({"status": "ANSWER", "ids": [units[0]["id"]]}, units, registry)
        self.assertIsNone(answer["citations"][0]["article_number"])
        self.assertEqual(answer["citations"][0]["quote"], units[0]["quote"])

    def test_unknown_id_or_free_text_output_is_rejected(self):
        units = self.prepare()
        registry = self.approve()
        with self.assertRaises(KeyError):
            app.render_selection({"status": "ANSWER", "ids": ["invented"]}, units, registry)
        with self.assertRaises(ValueError):
            app.render_selection({"status": "ANSWER", "ids": [units[0]["id"]], "quote": "invented"}, units, registry)

    def test_changed_approved_source_is_not_approved(self):
        units = self.prepare()
        registry = self.approve()
        registry["example"]["raw_sha256"] = "old version"
        with self.assertRaises(ValueError):
            app.render_selection({"status": "ANSWER", "ids": [units[0]["id"]]}, units, registry)

    def run_mock_query(self, cosine, approved=True, preview=False):
        units = self.prepare()
        if approved:
            self.approve()
        vectors = lambda model, texts: np.tile(np.array([[1., 0., 0.]], dtype=np.float32), (len(texts), 1))
        with patch.object(app, "digest", return_value="fixture-digest"), patch.object(app, "embed", side_effect=vectors):
            app.index(self.kb, "qwen3-embedding:0.6b")
        query_vector = np.array([[cosine, np.sqrt(1 - cosine ** 2), 0]], dtype=np.float32)
        with patch.object(app, "digest", return_value="fixture-digest"), patch.object(app, "embed", return_value=query_vector), patch.object(app, "structured_chat", side_effect=[
            understood("IN_SCOPE"), ({"ids": [units[0]["id"]]} if preview else {"status": "ANSWER", "ids": [units[0]["id"]]}),
        ]):
            return app.ask(self.kb, "How do eligible students apply?", "qwen3:4b", 0.6, preview=preview)

    def test_mock_full_flow_returns_only_stored_quote(self):
        answer = self.run_mock_query(0.9)
        self.assertEqual(answer["status"], "ANSWER")
        self.assertNotIn("answer", answer)

    def test_low_cosine_abstains_even_when_bm25_matches(self):
        self.assertEqual(self.run_mock_query(0.2)["status"], "NO_EVIDENCE")

    def test_unreviewed_registry_abstains(self):
        self.assertEqual(self.run_mock_query(0.9, approved=False)["status"], "UNVERIFIED_SOURCES")

    def test_preview_shows_unverified_sources_without_an_answer(self):
        result = self.run_mock_query(0.9, approved=False, preview=True)
        self.assertEqual(result["status"], "SEARCH_PREVIEW")
        self.assertFalse(result["results"][0]["source_verified"])
        self.assertEqual(result["results"][0]["cosine_similarity"], float(np.float32(0.9)))
        self.assertNotIn("citations", result)
        self.assertNotIn("answer", result)

    def test_preview_respects_similarity_threshold(self):
        result = self.run_mock_query(0.2, approved=False, preview=True)
        self.assertEqual(result["status"], "SEARCH_PREVIEW")
        self.assertEqual(result["results"], [])

    def test_preview_detects_modified_quote(self):
        units = self.prepare()
        units[0]["quote"] = "Modified quote"
        with self.assertRaisesRegex(ValueError, "integrity"):
            app.render_preview(units, {}, {units[0]["id"]: 0.9})

    def test_preview_still_rejects_out_of_scope_questions(self):
        with patch.object(app, "structured_chat", side_effect=[understood("OUT_OF_SCOPE")]):
            result = app.ask(self.kb, "Write my homework", "qwen3:4b-instruct", 0.6, preview=True)
        self.assertEqual(result["status"], "OUT_OF_SCOPE")

    def test_out_of_scope_skips_retrieval(self):
        with patch.object(app, "structured_chat", side_effect=[understood("OUT_OF_SCOPE")]):
            result = app.ask(self.kb, "Write my homework", "qwen3:4b", 0.6)
        self.assertEqual(result["status"], "OUT_OF_SCOPE")
        self.assertEqual(result["citations"], [])

    def test_unsupported_language_returns_english_message(self):
        with patch.object(app, "structured_chat", side_effect=[understood("IN_SCOPE", language="NON_ENGLISH"), {"language": "NON_ENGLISH"}]):
            result = app.ask(self.kb, "Ders kaydi nasil yapilir?", "qwen3:4b-instruct", 0.6)
        self.assertEqual(result["status"], "UNSUPPORTED_LANGUAGE")
        self.assertEqual(result["message"], "Please ask your question in English. Other languages are not supported yet.")

    def test_all_fixed_messages_are_english(self):
        for message in app.MESSAGES.values():
            self.assertTrue(message.isascii())

    def test_ollama_error_includes_server_explanation(self):
        response = requests.Response()
        response.status_code = 404
        response._content = b'{"error":"model qwen3:4b not found"}'
        response.headers["Content-Type"] = "application/json"
        with patch.object(app.SESSION, "post", return_value=response):
            with self.assertRaisesRegex(requests.HTTPError, "model qwen3:4b not found"):
                app.post("/api/chat", {})


class WarmUpTests(unittest.TestCase):
    def test_warm_up_loads_chat_model_with_request_context_size(self):
        with patch.object(app, "post", return_value={"done": True}) as post:
            message = app.warm_up("qwen3.5:9b")
        self.assertIn("qwen3.5:9b", message)
        endpoint, payload = post.call_args.args
        self.assertEqual(endpoint, "/api/chat")
        self.assertEqual(payload["messages"], [])
        self.assertEqual(payload["options"]["num_ctx"], app.CHAT_OPTIONS["num_ctx"])

    def test_warm_up_never_raises(self):
        with patch.object(app, "post", side_effect=OSError("offline")):
            self.assertIn("skipped", app.warm_up("model"))


if __name__ == "__main__":
    unittest.main()
