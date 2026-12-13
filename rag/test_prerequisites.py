import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import emu_rag as app
import gui


class PrerequisiteTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        self.kb = root / 'rag' / 'kb'
        self.kb.mkdir(parents=True)
        raw_dir = root / 'emu_data' / 'raw'
        raw_dir.mkdir(parents=True)
        raw = Path(__file__).with_name('fixtures').joinpath('prerequisite_source.htm').read_bytes()
        (raw_dir / 'source.htm').write_bytes(raw)
        rows = app.raw_rows(raw)
        self.units = []
        for i, row in enumerate(rows):
            quote = ''.join(row[-1].itertext())
            self.units.append({'id': f'doc:article:999:segment:{i}', 'document_id': 'doc',
                'document_title': 'Regulations for Course Registration', 'raw_file': 'source.htm',
                'source_url': 'https://mevzuat.emu.edu.tr/5-1-5-Rules-Course_Registration.htm',
                'raw_sha256': hashlib.sha256(raw).hexdigest(), 'row_zero_based': i,
                'cell_zero_based': len(row)-1, 'quote': quote,
                'quote_sha256': hashlib.sha256(quote.encode()).hexdigest()})

    def evidence(self, question, grade='', taken=None, graduating=None, topic='PREREQUISITE', chosen=None):
        # Only the prohibition was retrieved, as in the user's reported failure.
        facts = {'grade': grade, 'taken': taken, 'graduating': graduating}
        return app.prerequisite_evidence(self.kb, question, [self.units[2]] if chosen is None else chosen,
                                         self.units, {}, facts=facts, topic=topic)

    def understand(self, latest, history=None, **fields):
        output = {'language': 'ENGLISH', 'intent': 'FOLLOW_UP' if history else 'IN_SCOPE',
                  'search_question': 'Can I take a course together with its prerequisite?',
                  'topic': 'PREREQUISITE', 'prerequisite_taken': 'UNKNOWN',
                  'prerequisite_grade': 'UNKNOWN', 'graduating': 'UNKNOWN', **fields}
        with patch.object(app, 'structured_chat', return_value=output):
            return gui.understand_message(latest, 'model', {}, history or [])

    def test_merged_heading_and_article_are_recovered_for_every_clause(self):
        for i, unit in enumerate(self.units):
            meta = app.indexed_source_context(self.kb, unit)
            self.assertEqual(meta['source_heading'], f'Prerequisite Courses \u00b7 Article 8 \u00b7 ({i+1})')
            self.assertNotIn('999', meta['source_heading'])
            self.assertNotIn('SEN', meta['source_heading'])

    def test_actual_grade_changes_primary_evidence(self):
        for facts, clauses in [({'grade': 'D-', 'taken': True}, [0]), ({'grade': 'NG', 'taken': True}, [2]),
                               ({'grade': 'W', 'taken': True}, [2]), ({'grade': 'NOT_TAKEN', 'taken': False}, [2]),
                               ({'grade': 'F', 'taken': True}, [0, 1]),
                               ({'grade': 'F', 'taken': True, 'graduating': True}, [1])]:
            with self.subTest(facts=facts):
                primary, context, _ = self.evidence('Can I take a course with its prerequisite?', **facts)
                self.assertEqual(primary, [self.units[i] for i in clauses])
                self.assertEqual(context, self.units)
                self.assertTrue(all(u['quote_sha256'] == hashlib.sha256(u['quote'].encode()).hexdigest() for u in context))

    def test_reported_case_graduation_term_given_asks_nothing(self):
        # 'can i take a course together with it's prerequisite if it is my graduation term'
        understanding = self.understand("can i take a course together with it's prerequisite if it is my graduation term",
                                        graduating='YES')
        self.assertIs(understanding['facts']['graduating'], True)
        primary, _, clarification = self.evidence(understanding['search_question'], **understanding['facts'])
        self.assertEqual(primary, [self.units[1], self.units[2]])
        self.assertEqual(clarification, '')

    def test_only_missing_facts_are_asked(self):
        _, _, clarification = self.evidence('Prerequisite?', grade='F', taken=True)
        self.assertEqual(clarification, 'Are you in your graduating semester?')
        _, _, clarification = self.evidence('Prerequisite?', taken=True)
        self.assertIn('What grade', clarification)
        _, _, clarification = self.evidence('Prerequisite?')
        self.assertIn('Have you taken the prerequisite before', clarification)
        self.assertIn('graduating semester', clarification)
        for graduating in (True, False):
            self.assertEqual(self.evidence('Prerequisite?', graduating=graduating)[2], '')

    def test_not_graduating_is_not_treated_as_graduating(self):
        primary, _, _ = self.evidence('Prerequisite rules?', grade='F', taken=True, graduating=False)
        self.assertEqual(primary, self.units[:2])

    def test_model_facts_are_normalized(self):
        self.assertEqual(self.understand('no i didnt take it', [{'role': 'user', 'content': 'Prerequisite?'}],
                                         prerequisite_taken='NO', graduating='YES')['facts'],
                         {'grade': 'NOT_TAKEN', 'taken': False, 'graduating': True})
        self.assertEqual(self.understand('I got F', prerequisite_grade='F')['facts'],
                         {'grade': 'F', 'taken': True, 'graduating': None})
        # Contradictory output never becomes an F that would allow registration.
        self.assertEqual(self.understand('never took it, got F', prerequisite_taken='NO',
                                         prerequisite_grade='F')['facts'],
                         {'grade': '', 'taken': None, 'graduating': None})

    def test_new_prerequisite_question_mid_chat_keeps_its_own_facts(self):
        # Reported: after two unrelated questions, "...if it is my graduation term" got
        # the full clarification because the model missed the graduating fact.
        history = [{'role': 'user', 'content': 'whats the max years as undergrad'},
                   {'role': 'assistant', 'content': 'Source quotations were shown.'}]
        base = {'language': 'ENGLISH', 'intent': 'IN_SCOPE', 'search_question': 'prerequisite same semester',
                'topic': 'PREREQUISITE', 'prerequisite_taken': 'UNKNOWN', 'prerequisite_grade': 'UNKNOWN'}
        facts = {'prerequisite_taken': 'UNKNOWN', 'prerequisite_grade': 'UNKNOWN', 'graduating': 'YES'}
        with patch.object(app, 'structured_chat', side_effect=[{**base, 'graduating': 'UNKNOWN'}, facts]) as model:
            result = gui.understand_message('can i take a course together with its prerequisite if it is my graduation term',
                                            'model', {}, history)
        self.assertIs(result['facts']['graduating'], True)
        # New question: only its own text goes to the facts call, not the unrelated history.
        self.assertEqual(model.call_args.args[2]['messages_in_order'],
                         ['can i take a course together with its prerequisite if it is my graduation term'])

    def test_correction_two_replies_later_keeps_graduating_fact(self):
        # Reported: "actually i did take it before and got an F" asked "Are you in your
        # graduating semester?" although the first message said "graduation term".
        history = [{'role': 'user', 'content': 'can i take a course together with its prerequisite if it is my graduation term'},
                   {'role': 'assistant', 'content': 'Source quotations were shown.'},
                   {'role': 'user', 'content': 'no i never took it'},
                   {'role': 'assistant', 'content': 'Source quotations were shown.'}]
        base = {'language': 'ENGLISH', 'intent': 'FOLLOW_UP', 'search_question': 'prerequisite F graduating',
                'topic': 'PREREQUISITE', 'prerequisite_taken': 'YES', 'prerequisite_grade': 'F'}
        facts = {'prerequisite_taken': 'YES', 'prerequisite_grade': 'F', 'graduating': 'YES'}
        with patch.object(app, 'structured_chat', side_effect=[{**base, 'graduating': 'UNKNOWN'}, facts]) as model:
            result = gui.understand_message('actually i did take it before and got an F', 'model', {}, history)
        self.assertEqual(result['facts'], {'grade': 'F', 'taken': True, 'graduating': True})
        sent = ' | '.join(model.call_args.args[2]['messages_in_order'])
        self.assertIn('graduation term', sent)
        self.assertIn('got an F', sent)
        primary, _, clarification = self.evidence('prerequisite', **result['facts'])
        self.assertEqual(primary, [self.units[1]])
        self.assertEqual(clarification, '')

    def test_follow_up_stops_repeating_the_question(self):
        history = [{'role': 'user', 'content': "am i able to take a course together with it's prerequisite if i am a graduating student"},
                   {'role': 'assistant', 'content': 'Have you taken the prerequisite before, and what grade did you receive?'}]
        understanding = self.understand('no i didnt take it but i am on my graduation term', history,
                                        prerequisite_taken='NO', graduating='YES')
        self.assertEqual(understanding['intent'], 'FOLLOW_UP')
        primary, _, clarification = self.evidence(understanding['search_question'], **understanding['facts'])
        self.assertEqual(primary, [self.units[2]])
        self.assertEqual(clarification, '')

    def test_model_topic_recovers_rule_missed_by_retrieval_only_when_asked(self):
        result = self.evidence('Can I take a course with its prerequisite in one semester?', graduating=True, chosen=[])
        self.assertEqual(result[0], [self.units[1], self.units[2]])
        # Reported: "pass the english prep exam before starting my department courses"
        # was labelled PREREQUISITE and received the prerequisite rules and question.
        self.assertIsNone(self.evidence('do i need to pass the english prep exam before starting my department courses',
                                        chosen=[]))
        self.assertIsNone(self.evidence('Can I register for both courses in one semester?', topic='OTHER', chosen=[]))

    def test_no_topic_leak_to_unrelated_request(self):
        self.assertIsNone(app.prerequisite_evidence(self.kb, 'CGPA below 2?', self.units, self.units, {}, topic='OTHER'))

    def test_missing_sibling_cannot_be_invented_or_bypass_eligibility(self):
        self.assertIsNone(app.prerequisite_evidence(self.kb, 'Prerequisite rules?', [self.units[2]], self.units[:3], {}, topic='PREREQUISITE'))

    def test_changed_raw_cannot_supply_sibling_conditions(self):
        raw = self.kb.parent.parent / 'emu_data/raw/source.htm'
        raw.write_bytes(raw.read_bytes() + b'changed')
        with self.assertRaisesRegex(ValueError, 'integrity'):
            self.evidence('Prerequisite rules?')


if __name__ == '__main__':
    unittest.main()
