"""Checks for passages added by supplement.py and for the search changes around them."""
import hashlib
import json
from pathlib import Path
import unittest
from unittest.mock import patch

import numpy as np

import emu_rag

KB = Path(__file__).with_name("kb")
PAGE = """<table>
<tr><td>Offences</td><td>6.</td><td></td><td>The offences are as follows.</td></tr>
<tr><td></td><td></td><td></td><td>Long-Term Suspension - imposed for one of the following offences:</td></tr>
<tr><td></td><td></td><td></td><td>Cheating in any examination,</td></tr>
<tr><td></td><td></td><td></td><td>Committing theft.</td></tr>
<tr><td>Appeals</td><td>7.</td><td></td><td>Students may appeal.</td></tr>
</table><p>Contract of residence</p>""".encode()


class SupplementTests(unittest.TestCase):
    def test_list_items_carry_the_sentence_that_names_the_penalty(self):
        leads = emu_rag.list_leads(emu_rag.page_lines(PAGE))
        self.assertIn("Long-Term Suspension", leads[2])
        self.assertIn("Long-Term Suspension", leads[3])
        self.assertNotIn(4, leads)  # A new article ends the list.

    def test_lead_is_shown_once_before_its_items(self):
        result = {"results": [{"unit_id": "a", "excerpts": ["Cheating"]}, {"unit_id": "b", "excerpts": ["Theft"]}]}
        units = [{"id": "a", "_lead": "Penalty:"}, {"id": "b", "_lead": "Penalty:"}]
        shown = emu_rag.with_list_leads(result, units)["results"]
        self.assertEqual([x["excerpts"] for x in shown], [["Penalty:", "Cheating"], ["Theft"]])

    def test_paragraphs_outside_tables_are_lines(self):
        self.assertEqual(emu_rag.page_lines(PAGE)[-1]["text"], "Contract of residence")

    def test_every_indexed_passage_matches_its_official_page(self):
        blob = (KB / "units.jsonl").read_bytes()
        self.assertEqual(hashlib.sha256(blob).hexdigest(), json.loads((KB / "index.json").read_text())["units_sha256"])
        cache, units = {}, emu_rag.read_jsonl_bytes(blob)
        for unit in units:  # Raises when a quote differs from the hash-checked page.
            emu_rag.indexed_source_context(KB, unit, cache)
        self.assertGreater(sum("lines" in u for u in units), 40)
        self.assertEqual(len({u["id"] for u in units}), len(units))

    def test_search_overrules_out_of_scope_only_for_similar_questions(self):
        understanding = {"intent": "OUT_OF_SCOPE", "search_question": "UNKNOWN", "search_terms": "", "follow_up_context": "x"}
        data = {"meta": {"model": "bge-m3"}, "units": [{"document_title": "Student Disciplinary", "quote": "Rule"}],
                "matrix": np.array([[1.0, 0.0]]), "window_units": np.array([0])}
        with patch.object(emu_rag, "load_kb", return_value=data):
            for vector, intent in (([0.9, 0.1], "IN_SCOPE"), ([0.3, 0.9], "OUT_OF_SCOPE")):
                with patch.object(emu_rag, "embed", return_value=np.array([vector])):
                    result = emu_rag.reconsider_scope(KB, "a student hit a professor", understanding)
                    self.assertEqual(result["intent"], intent)
            with patch.object(emu_rag, "embed", return_value=np.array([[1.0, 0.0]])):
                self.assertEqual(emu_rag.reconsider_scope(KB, "who is ahmet", understanding)["intent"], "OUT_OF_SCOPE")


if __name__ == "__main__":
    unittest.main()
