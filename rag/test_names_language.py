import unittest
from unittest.mock import patch

import emu_rag as app
import gui


def output(language='ENGLISH', intent='IN_SCOPE', **extra):
    result = {'language': language, 'intent': intent, 'search_question': 'Q', 'topic': 'OTHER',
              'prerequisite_taken': 'UNKNOWN', 'prerequisite_grade': 'UNKNOWN', 'graduating': 'UNKNOWN'}
    result.update(extra)
    return result


class NamesLanguageTests(unittest.TestCase):
    def classify(self, question, model_output, history=None, confirmation=None):
        outputs = [model_output] + ([{'language': confirmation}] if confirmation else [])
        with patch.object(app, 'structured_chat', side_effect=outputs) as model:
            result = gui.understand_message(question, 'model', {}, history or [])
        return result['intent'], model

    def test_english_question_with_turkish_name_uses_scope_not_language(self):
        question = 'who is ahmet ünveren'
        result, model = self.classify(question, output(intent='OUT_OF_SCOPE'))
        self.assertEqual(result, 'OUT_OF_SCOPE')
        self.assertEqual(model.call_count, 1)
        self.assertEqual(model.call_args.args[2]['latest_message'], question)

    def test_actual_non_english_request_gets_language_response(self):
        result, model = self.classify('Ahmet Ünveren kimdir?', output('NON_ENGLISH', 'OUT_OF_SCOPE'),
                                      confirmation='NON_ENGLISH')
        self.assertEqual(result, 'UNSUPPORTED_LANGUAGE')
        self.assertEqual(model.call_args.args[2], {'request': 'Ahmet Ünveren kimdir?'})

    def test_name_mistaken_for_foreign_language_is_confirmed_and_uses_meaning(self):
        # Reported: 'who is ahmet ünveren' got the language refusal instead of scope.
        result, model = self.classify('who is ahmet ünveren', output('NON_ENGLISH', 'OUT_OF_SCOPE'),
                                      confirmation='ENGLISH')
        self.assertEqual(result, 'OUT_OF_SCOPE')
        self.assertEqual(model.call_count, 2)

    def test_language_is_judged_after_meaning(self):
        order = list(app.UNDERSTAND_SCHEMA['properties'])
        self.assertEqual(order[0], 'intent')
        self.assertEqual(order[-1], 'language')

    def test_regulation_question_with_name_is_not_blanket_rejected(self):
        result, _ = self.classify('Can I appeal a grade from Professor Ünveren?', output())
        self.assertEqual(result, 'IN_SCOPE')

    def test_name_only_without_context_is_ambiguous(self):
        result, _ = self.classify('Çağrı Şahin', output('UNCERTAIN', 'IN_SCOPE'))
        self.assertEqual(result, 'AMBIGUOUS')

    def test_name_only_can_answer_a_previous_question(self):
        result, _ = self.classify('Computer Engineering', output('UNCERTAIN', 'FOLLOW_UP'),
                                  [{'role': 'user', 'content': 'What are the registration rules?'}])
        self.assertEqual(result, 'FOLLOW_UP')

    def test_invalid_or_extra_model_output_fails_closed(self):
        for bad in [output(intent='UNSUPPORTED_LANGUAGE'), {**output(), 'answer': 'invented'},
                    output(prerequisite_grade='E')]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.classify('who is ahmet ünveren', bad)

    def test_cli_route_uses_one_understanding_call(self):
        with patch.object(app, 'structured_chat', return_value=output(intent='OUT_OF_SCOPE')) as model:
            result = app.ask('unused-kb', 'who is ahmet ünveren', 'model', .6, preview=True)
        self.assertEqual(result['status'], 'OUT_OF_SCOPE')
        self.assertEqual(result['citations'], [])
        self.assertEqual(model.call_count, 1)


if __name__ == '__main__':
    unittest.main()
