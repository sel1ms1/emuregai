import hashlib
import json
from pathlib import Path
import tempfile
import unittest

import gui
import emu_rag as rag
from urllib.parse import unquote


class SourceFragmentTests(unittest.TestCase):
    def test_selected_clause_beats_similar_earlier_article_and_cell_intro(self):
        raw = b"""<table>
        <tr><td>20.</td><td>Performance of a student is based on a semester GPA.</td></tr>
        <tr><td>21.</td><td><p>Performance of a student is based on both averages.</p>
        <p>(5) Students enrolled in an <b>undergraduate</b> and/or 5-year program,
        whose CGPA is low &amp; whose grades vary.</p><p>Other rules apply.</p></td></tr>
        </table>"""
        cell = rag.raw_rows(raw)[1][-1]
        excerpt = "".join(cell.itertext()).split("(5)")[1]
        fragment = rag.source_fragment(cell, [excerpt])
        self.assertTrue(fragment.startswith("#:~:text=Students%20enrolled"))
        self.assertIn("5%2Dyear%20program%2C", fragment)
        self.assertIn("%26", fragment)
        self.assertNotIn("Other rules", unquote(fragment))
        self.assertNotIn("Performance", unquote(fragment))

    def test_no_unverified_or_ambiguous_target(self):
        phrase = "The identical requirement applies to both groups of students."
        raw = f"<table><tr><td>{phrase}</td><td>{phrase.upper()}</td></tr></table>".encode()
        cell = rag.raw_rows(raw)[0][1]
        self.assertEqual(rag.source_fragment(cell, [phrase.upper()]), "")
        self.assertEqual(rag.source_fragment(cell, ["This was not in the source at all."]), "")

    def test_one_paragraph_per_line_and_repeated_introduction(self):
        raw = b"""<table><tr><td>Identical opening line in these rules</td>
        <td><p>Identical opening line in these rules</p><p>Only this cohort has a special deadline</p>
        <p>The remaining terms are unchanged.</p></td></tr></table>"""
        cell = rag.raw_rows(raw)[0][-1]
        fragment = rag.source_fragment(cell, ["".join(cell.itertext())])
        self.assertEqual(unquote(fragment), "#:~:text=Only this cohort has a special deadline")


class CitationContextTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        self.kb = root / "rag" / "kb"
        self.kb.mkdir(parents=True)
        self.raw = root / "emu_data" / "raw"
        self.raw.mkdir(parents=True)
        self.source = b'<table><tr><td>Students registering after 2007-08</td><td>21</td><td>(5) Original rules. 1st EAT 2nd EAT 3rd EAT</td></tr></table>'
        (self.raw / "source.htm").write_bytes(self.source)
        quote = "(5) Original rules. 1st EAT 2nd EAT 3rd EAT"
        self.unit = {"id": "test:0", "quote": quote, "quote_sha256": hashlib.sha256(quote.encode()).hexdigest(),
                     "raw_file": "source.htm", "raw_sha256": hashlib.sha256(self.source).hexdigest(),
                     "row_zero_based": 0, "cell_zero_based": 2}
        self.write_index()

    def write_index(self):
        blob = (json.dumps(self.unit) + "\n").encode()
        (self.kb / "units.jsonl").write_bytes(blob)
        (self.kb / "index.json").write_text(json.dumps({"units_sha256": hashlib.sha256(blob).hexdigest()}))

    def test_source_heading_and_complete_passage_are_recovered(self):
        result = gui.citation_context(self.kb, "test:0")
        self.assertEqual(result["quote"], self.unit["quote"])
        self.assertIn("2007-08", result["source_heading"])
        self.assertIn("1st EAT 2nd EAT 3rd EAT", result["quote"])

    def test_changed_source_cannot_supply_unverified_context(self):
        (self.raw / "source.htm").write_bytes(self.source.replace(b"2007", b"2026"))
        with self.assertRaises(ValueError):
            gui.citation_context(self.kb, "test:0")

    def test_browser_cannot_request_an_arbitrary_file(self):
        with self.assertRaises(KeyError):
            gui.citation_context(self.kb, "../../source.htm")

    def test_changed_quote_mapping_is_rejected_even_when_index_hash_is_updated(self):
        self.unit["quote"] = "Different words"
        self.unit["quote_sha256"] = hashlib.sha256(b"Different words").hexdigest()
        self.write_index()
        with self.assertRaises(ValueError):
            gui.citation_context(self.kb, "test:0")

    def test_merged_article_labels_and_amendment_only_rows_keep_correct_heading(self):
        import emu_rag
        raw = b'''<table><tr><td>First rule SEN. 12.10.2020</td><td rowspan="3">8.</td><td>(1)</td><td>Rule one</td></tr>
            <tr><td></td><td>(2)</td><td>Rule two</td></tr>
            <tr><td>VYK 12.10.2021</td><td>(3)</td><td>Rule three</td></tr>
            <tr><td>Next rule</td><td>9.</td><td>Different article</td></tr></table>
            <table><tr><td></td><td>(1)</td><td>Separate table</td></tr></table>'''
        layout = emu_rag.source_layout(emu_rag.raw_rows(raw))
        self.assertEqual(layout[2][-1]['source_heading'], 'First rule · Article 8 · (3)')
        self.assertEqual(layout[3][-1]['source_heading'], 'Next rule · Article 9')
        # A following table that starts with a clause/blank column continues the article
        # (the official Word-exported pages split long articles across tables).
        self.assertEqual(layout[4][-1]['source_heading'], 'Next rule · Article 9 · (1)')

    def test_new_table_with_its_own_heading_does_not_inherit_an_article(self):
        import emu_rag
        raw = b'''<table><tr><td>First rule</td><td>8.</td><td>Rule one</td></tr></table>
            <table><tr><td>Annex heading</td><td></td><td>Annex text</td></tr></table>'''
        layout = emu_rag.source_layout(emu_rag.raw_rows(raw))
        self.assertEqual(layout[1][-1]['source_article'], '')

    def test_nested_clause_table_uses_the_article_of_its_enclosing_row(self):
        import emu_rag
        raw = b'''<table><tr><td>Fees</td><td>12.</td><td>Main text</td></tr>
            <tr><td>Cancelling Registration</td><td>13.</td><td><table>
              <tr><td>(1)</td><td>Applying before the period</td></tr>
              <tr><td>(2)</td><td>Applying during the period</td></tr></table></td></tr>
            <tr><td>Summer Fees</td><td>14.</td><td>Summer text</td></tr></table>'''
        layout = emu_rag.source_layout(emu_rag.raw_rows(raw))
        self.assertEqual(layout[2][-1]['source_heading'], 'Cancelling Registration · Article 13 · (2)')
        self.assertEqual(layout[3][-1]['source_heading'], 'Summer Fees · Article 14')

    def test_unnumbered_article_between_two_printed_numbers_gets_the_missing_number(self):
        import emu_rag
        raw = b'''<table><tr><td>Minor Programs</td><td>15.</td><td>Minor text</td></tr>
            <tr><td>Course Grades and Grade Points</td><td></td><td>(1) Performance of a student</td></tr>
            <tr><td>English Preparatory School</td><td>17.</td><td>(1) Students accepted</td></tr></table>'''
        layout = emu_rag.source_layout(emu_rag.raw_rows(raw))
        self.assertEqual(layout[1][-1]['source_heading'], 'Course Grades and Grade Points · Article 16 · (1)')

    def test_amendment_note_in_heading_column_is_not_a_heading(self):
        import emu_rag
        raw = b'''<table><tr><td>Pardoning of Penalties</td><td>28.</td><td>(1) First</td></tr>
            <tr><td>21.02.2024 R.G. 37 EK III A.E. 181</td><td></td><td>(2) Second</td></tr>
            <tr><td>Term Grade V YK 22.05.2015</td><td>29.</td><td>Third</td></tr></table>'''
        layout = emu_rag.source_layout(emu_rag.raw_rows(raw))
        self.assertEqual(layout[1][-1]['source_heading'], 'Pardoning of Penalties · Article 28 · (2)')
        self.assertEqual(layout[2][-1]['source_heading'], 'Term Grade · Article 29')


if __name__ == "__main__":
    unittest.main()
