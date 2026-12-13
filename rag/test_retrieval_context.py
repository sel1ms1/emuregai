import unittest
from unittest.mock import patch

import numpy as np

import emu_rag as app


class RetrievalContextTests(unittest.TestCase):
    def test_student_terms_reach_the_regulations_vocabulary(self):
        pairs = [
            ('Who checks my summer training?', 'Training and apprenticeship'),
            ('Can I take a course from a different department?', 'Taking courses outside the registered program'),
            ('Will I get money back after dropping out of university?', 'Cancelling registration'),
            ('Can I graduate with a 1.95 CGPA?', 'Graduation and diploma fees'),
        ]
        for question, heading in pairs:
            with self.subTest(question=question):
                self.assertTrue(any(query.startswith(heading) for query in app.regulation_queries(question)))
        self.assertEqual(app.regulation_queries('What if I withdraw from a course?'), [])

    def test_eligibility_conditions_stay_with_the_rule(self):
        quote = ('Applications are accepted in the Fall semester. Students who fall into the following '
                 'categories may apply: (a) first-year students; (b) visiting students.')
        self.assertEqual(app.evidence_spans(quote, quote, 'Can I apply?'), [quote])

    def test_lead_in_is_included_only_if_eligible_and_governing(self):
        header = {"id": "doc:article:1-1:segment:0", "document_id": "doc", "quote": "With approval:"}
        clause = {"id": "doc:article:1-1:segment:1", "document_id": "doc", "quote": "Students may apply."}
        self.assertEqual(app.with_governing_preambles([clause], [header, clause]), [header, clause])
        self.assertEqual(app.with_governing_preambles([clause], [clause]), [clause])
        self.assertEqual(app.with_governing_preambles([clause], [{**header, "clause": "(1)"}]), [clause])

    def test_prep_enrollment_does_not_retrieve_scholarships_without_a_financial_question(self):
        title = {"document_title": "Regulations for Student Scholarships and Discounted Tuition Fee Implementation"}
        self.assertFalse(app.matches_question_context(title, "Can I start degree classes if I fail English prep?"))
        self.assertTrue(app.matches_question_context(title, "Can I keep my scholarship if I fail English prep?"))

    def test_permanent_withdrawal_is_distinguished_from_leave(self):
        permanent = "I'm leaving the university permanently. Where should I apply?"
        temporary = "I'm leaving the university temporarily. Where should I apply?"
        self.assertIn("cancelling university registration", app.normalized_scope_question(permanent))
        self.assertEqual(app.normalized_scope_question(temporary), temporary)

    def test_general_cgpa_paraphrases_exclude_special_process_documents(self):
        titles = ['Regulations for Exemptions and Equivalency',
                  'Regulations for EMU Entrance Exam and Student Admission',
                  'Regulations for Summer Semester',
                  'Regulations for Taking Courses from Another Institution',
                  'Regulations for Minor Programs']
        for question in ['what would happen if my cgpa is under 2',
                         'my cgpa is less than 2', 'my GPA dropped below two',
                         'Which academic standing rules apply to me?']:
            for title in titles:
                with self.subTest(question=question, title=title):
                    self.assertFalse(app.matches_question_context({'document_title': title}, question))
            self.assertTrue(app.matches_question_context(
                {'document_title': 'Regulations for Education, Examination and Success'}, question))

    def test_explicit_special_process_requests_remain_eligible(self):
        pairs = [
            ('Regulations for Exemptions and Equivalency', 'How do converted grades affect my CGPA?'),
            ('Regulations for Exemptions and Equivalency', 'What happens when my GPA is under 2 during credit transfer?'),
            ('Regulations for EMU Entrance Exam and Student Admission', 'What CGPA is needed for admission?'),
            ('Regulations for Summer Semester', 'What happens if my CGPA is under 2 after summer?'),
            ('Regulations for Taking Courses from Another Institution', 'Can I take courses at another university with a CGPA under 2?'),
            ('Regulations for Minor Programs', 'What happens to my minor if my CGPA drops below 2?')]
        for title, question in pairs:
            with self.subTest(title=title, question=question):
                self.assertTrue(app.matches_question_context({'document_title': title}, question))

    def test_general_question_excludes_optional_process_rules(self):
        # Reported: "how can i withdraw from a course" returned the summer-semester rule.
        question = 'how can i withdraw from a course'
        for title in ['Regulations for Summer Semester', 'Regulations for Double Major Programs',
                      'Regulations for Minor Programs', 'Regulations for Taking Courses from Another Institution']:
            with self.subTest(title=title):
                self.assertFalse(app.matches_question_context({'document_title': title}, question))
        self.assertTrue(app.matches_question_context({'document_title': 'Regulations for Course Registration'}, question))
        self.assertTrue(app.matches_question_context({'document_title': 'Regulations for Summer Semester'},
                                                     'how can i withdraw from a summer course'))

    def test_title_and_executive_articles_never_answer_a_question(self):
        # Reported: "when is a student dismissed" returned title/repeal/executive articles.
        self.assertTrue(app.boilerplate({'quote': 'This regulation repeals the old regulation.'}, {}))
        self.assertTrue(app.boilerplate({'quote': 'x'}, {'heading_title': 'Executive Power'}))
        self.assertTrue(app.boilerplate({'quote': 'This regulation is titled as the EMU Regulation'}, {}))
        self.assertFalse(app.boilerplate({'quote': 'Students who have a CGPA below 1.00 are dismissed.'},
                                         {'heading_title': 'Success'}))

    def test_exemption_rules_need_an_explicit_cue(self):
        title = {'document_title': 'Regulations for Exemptions and Equivalency'}
        self.assertFalse(app.matches_question_context(title, 'will the new grade replace the old one'))
        self.assertTrue(app.matches_question_context(title, 'can i count a course from another uni here'))

    def test_long_article_gets_one_search_window_per_clause(self):
        title = 'Regulations for Education'
        body = ' '.join(f'({n}) Clause {n} text about topic {n} ' + 'x' * 120 + '.' for n in range(1, 8))
        windows = app.search_windows(title + '\n' + body, title)
        self.assertTrue(any(w.startswith(title + '\n(7) Clause 7') for w in windows))
        self.assertEqual(app.search_windows('Short\nshort text', 'Short'), ['Short\nshort text'])

    def test_lexical_match_in_one_clause_of_a_long_passage_is_found(self):
        windows = [{'unit_index': 0, 'text': 'students are dismissed from the program'},
                   {'unit_index': 0, 'text': 'grade point average ' * 50},
                   {'unit_index': 1, 'text': 'course registration rules'}]
        counts = [app.Counter(app.tokens(w['text'])) for w in windows]
        data = {'units': [{}, {}], 'window_units': app.np.array([0, 0, 1]), 'window_counts': counts,
                'window_lengths': app.np.array([sum(c.values()) for c in counts], dtype=app.np.float32)}
        scores = app.window_bm25(['when are students dismissed'], data, [0, 1])
        self.assertGreater(scores[0], scores[1])

    def test_scholarship_category_mentioned_by_student_is_respected(self):
        martyrs = {'quote': 'SCHOLARSHIPS FOR THE CHILDREN OF MARTYRS AND VETERANS (TRNC) Children of those '
                            'recognized as martyrs are entitled to 100% scholarship. To retain the scholarship, '
                            'students must maintain a minimum GPA of 2.00.'}
        placement = {'quote': 'OTHER SCHOLARSHIP AND DISCOUNTED PROGRAMS Programs in this category are the 25%, '
                              '50% or 75% scholarship programs specified by OSYM.'}
        untitled = {'quote': 'The duration of the scholarship is the standard period of study.'}
        question = 'What GPA is needed to keep a 50% scholarship?'
        self.assertFalse(app.matches_category(martyrs, question))
        self.assertTrue(app.matches_category(placement, question))
        self.assertTrue(app.matches_category(untitled, question))
        self.assertTrue(app.matches_category(martyrs, 'what gpa keeps my scholarship'))
        self.assertTrue(app.matches_category(martyrs, 'scholarship for children of martyrs gpa'))

    def test_category_named_earlier_in_the_chat_still_applies(self):
        martyrs = {'document_title': 'Regulations for Student Scholarships',
                   'quote': 'SCHOLARSHIPS FOR THE CHILDREN OF MARTYRS AND VETERANS (TRNC) Children of martyrs get 100%.'}
        self.assertTrue(app.matches_profile(martyrs, {}, 'what gpa do i need to keep it'))
        self.assertFalse(app.matches_profile(martyrs, {}, 'what gpa do i need to keep it',
                                             'i have a 50% scholarship, can i lose it'))

    def test_named_scholarship_type_selects_its_category_and_ambiguity_is_asked(self):
        cats = [{'quote': 'SCHOLARSHIPS GRANTED ACCORDING TO THE TRNC EMU ENTRANCE AND SCHOLARSHIP EXAM Students get 100%, 75% or 50%.'},
                {'quote': 'OTHER SCHOLARSHIP AND DISCOUNTED PROGRAMS Programs are the 25%, 50% or 75% scholarships of ÖSYM.'},
                {'quote': 'SCHOLARSHIPS FOR THE CHILDREN OF MARTYRS AND VETERANS (TRNC) Children of martyrs get 100%.'}]
        old = (set(app.CATEGORY_WORDS), set(app.CATEGORY_TITLES))
        self.addCleanup(lambda: (app.CATEGORY_WORDS.clear(), app.CATEGORY_WORDS.update(old[0]),
                                 app.CATEGORY_TITLES.clear(), app.CATEGORY_TITLES.update(old[1])))
        app.CATEGORY_WORDS.clear(); app.CATEGORY_TITLES.clear()
        for unit in cats:
            app.CATEGORY_TITLES.add(app.category_title(unit))
            app.CATEGORY_WORDS.update(app.title_words(app.category_title(unit)))
        self.assertEqual([app.matches_category(u, 'my 50% scholarship from the TRNC entrance exam') for u in cats],
                         [True, False, False])
        self.assertEqual([app.matches_category(u, 'my 50% osym scholarship') for u in cats], [False, True, False])
        question = 'what gpa keeps my 50% scholarship'
        self.assertIn('Which one do you have?', app.category_clarification(cats, question))
        self.assertEqual(app.category_clarification(cats, 'my 50% scholarship from the TRNC entrance exam'), '')

    def test_sub_items_inherit_their_clause_category(self):
        rows = [(27, '(12)', 'STUDENT WITH DISABILITY SCHOLARSHIP (TRNC) In line with the quota'),
                (28, '(12)(A)', 'their guardian has a disability degree of 40%'),
                (33, '(15)', 'POSTGRADUATE SCHOLARSHIP Awarded during the Fall and Spring Semesters'),
                (38, '(E)', 'For the scholarship to be renewed in the following semester'),
                (9, '(6)', 'scholarshIps awarded to INTERNATIONAL STUDENTS:'),
                (10, '(6)(A)', 'EXEMPTION SCHOLARSHIP In line with the criteria')]
        units = [{'id': f'u{r}', 'raw_file': 'x.htm', 'row_zero_based': r, 'quote': q} for r, _, q in rows]
        labels = {f'u{r}': {'source_clause': c, 'article_start': 1, 'source_article': '5',
                             'source_heading': f'Article 5 · {c}'} for r, c, _ in rows}
        with patch.object(app, 'indexed_source_context', side_effect=lambda kb, u, cache=None: labels[u['id']]):
            ctx = app.unit_contexts('kb', units)
        self.assertEqual(ctx['u28']['category'], 'STUDENT WITH DISABILITY SCHOLARSHIP (TRNC)')
        self.assertEqual(ctx['u38']['category'], 'POSTGRADUATE SCHOLARSHIP')
        self.assertEqual(ctx['u9']['category'], '')  # (6)(A)'s title does not belong to (6)
        self.assertEqual(ctx['u10']['category'], 'EXEMPTION SCHOLARSHIP')
        self.assertTrue(ctx['u9']['categorized_article'])
        self.assertEqual(app.with_context('text', ctx['u28']),
                         '[Article 5 · (12)(A) · STUDENT WITH DISABILITY SCHOLARSHIP (TRNC)]\ntext')

    def test_selector_receives_headings_and_compact_excerpts(self):
        unit = {'id': 'u1', 'document_title': 'Regulations', 'search_text': 'long ' * 500}
        with patch.object(app, 'structured_chat', return_value={'ids': ['u1']}) as model:
            app.preview_candidates('late registration', 'model', {}, [unit],
                                   {'u1': 'Late Registration · Article 13'}, {'u1': 'best window'})
        sent = model.call_args.args[2]['candidates'][0]
        self.assertEqual(sent['heading'], 'Late Registration · Article 13')
        self.assertEqual(sent['text'], 'best window')

    def test_wrong_process_cannot_be_selected_even_when_only_candidate(self):
        unit = {'id': 'exemptions:1', 'document_title': 'Regulations for Exemptions and Equivalency',
                'search_text': 'If the grade point average is less than 2.00 ...'}
        with patch.object(app, 'structured_chat') as model:
            self.assertEqual(app.preview_candidates('My CGPA is under 2', 'model', {}, [unit]), [])
            model.assert_not_called()

    def test_preview_cannot_invent_candidate_ids_or_text(self):
        unit = {'id': 'source:article:21-1', 'document_title': 'Regulations',
                'quote': 'Exact original table', 'search_text': 'Exact original table'}
        with patch.object(app, 'structured_chat', return_value={'ids': ['invented']}):
            with self.assertRaises(ValueError):
                app.preview_candidates('CGPA below 2?', 'model', {}, [unit])
        with patch.object(app, 'structured_chat', return_value={'ids': [unit['id']]}):
            self.assertIs(app.preview_candidates('CGPA below 2?', 'model', {}, [unit])[0], unit)
        # Reported: a repeated ID made the whole question fail with "service unavailable".
        with patch.object(app, 'structured_chat', return_value={'ids': [unit['id'], unit['id']]}):
            self.assertEqual(app.preview_candidates('CGPA below 2?', 'model', {}, [unit]), [unit])

    def test_preview_ranker_can_omit_irrelevant_similar_passage(self):
        units = [{'id': str(i), 'document_title': title, 'search_text': 'CGPA'}
                 for i, title in enumerate(['Success rules', 'Admission rules'])]
        with patch.object(app, 'structured_chat', return_value={'ids': ['0']}):
            self.assertEqual(app.preview_candidates('CGPA below 2?', 'model', {}, units), [units[0]])

    def test_original_wording_can_recover_evidence_lost_by_rewriting(self):
        from test_emu_rag import RagTests, understood
        fixture = RagTests('test_mock_full_flow_returns_only_stored_quote')
        fixture.setUp()
        self.addCleanup(fixture.tearDown)
        units = fixture.prepare()
        fixture.approve()
        with patch.object(app, 'digest', return_value='fixture-digest'), patch.object(
                app, 'embed', side_effect=lambda model, texts: np.tile([[1., 0., 0.]], (len(texts), 1))):
            app.index(fixture.kb, 'qwen3-embedding:0.6b')
        vectors = np.array([[0.2, np.sqrt(.96), 0.], [.9, np.sqrt(.19), 0.]], dtype=np.float32)
        with patch.object(app, 'digest', return_value='fixture-digest'), patch.object(
                app, 'embed', return_value=vectors) as embed, patch.object(app, 'structured_chat', side_effect=[
                    understood('IN_SCOPE'), {'status': 'ANSWER', 'ids': [units[0]['id']]}]):
            result = app.ask(fixture.kb, 'Expanded question with profile', 'model', .6,
                             retrieval_query='Original student question')
            self.assertEqual(result['status'], 'ANSWER')
            self.assertIn('Original student question', embed.call_args.args[1][1])
            self.assertEqual(result['citations'][0]['quote'], units[0]['quote'])

    def test_entry_year_excludes_explicitly_older_cohort(self):
        heading = 'Success for Students Registered before 2007-08'
        self.assertFalse(app.matches_entry_cohort(heading, {'entry_year': '2023'}))
        self.assertTrue(app.matches_entry_cohort(heading, {'entry_year': '2006'}))
        self.assertTrue(app.matches_entry_cohort(heading, {}))

    def test_entry_year_in_the_passage_text_is_checked(self):
        quote = 'Students registering before the 2017-18 Academic Year Fall Semester may transfer'
        self.assertFalse(app.matches_entry_cohort('Thesis · Article 18', {'entry_year': '2023'}, quote))
        self.assertTrue(app.matches_entry_cohort('Thesis · Article 18', {'entry_year': '2016'}, quote))
        self.assertTrue(app.matches_entry_cohort('Thesis · Article 18', {}, quote))

    def test_profile_reaches_both_model_calls(self):
        self.assertIn('student_profile', app.UNDERSTAND_PROMPT)
        self.assertIn('faculty', app.PREVIEW_SELECT_PROMPT)

    def test_later_cohort_and_boundary_do_not_guess_applicability(self):
        heading = 'Newly Registered Students Registering After Academic Year 2007-08'
        self.assertTrue(app.matches_entry_cohort(heading, {'entry_year': '2023'}))
        self.assertFalse(app.matches_entry_cohort(heading, {'entry_year': '2000'}))
        self.assertTrue(app.matches_entry_cohort(heading, {'entry_year': '2007'}))
        self.assertTrue(app.matches_entry_cohort('Unspecified cohort', {'entry_year': '2023'}))

    def test_explicit_target_articles_precede_cross_reference(self):
        title = 'Regulations for Education, Examination and Success'
        units = [
            {'id': 'summer:article:8-1:segment:0', 'document_title': 'Summer rules',
             'quote': 'Limits specified in Articles 20 and 21 of ' + title},
            {'id': 'main:article:21-1:segment:0', 'document_title': title, 'quote': 'CGPA table'},
            {'id': 'main:article:29-1:segment:0', 'document_title': title, 'quote': 'Graduation'}]
        self.assertEqual(app.prioritize_referenced_articles([0, 1, 2], units), [1, 0, 2])

    def test_cross_reference_cannot_introduce_unretrieved_candidates(self):
        title = 'Regulations for Education, Examination and Success'
        units = [
            {'id': 'summer:article:8-1', 'document_title': 'Summer rules',
             'quote': 'Article 21 of ' + title},
            {'id': 'main:article:21-1', 'document_title': title, 'quote': 'CGPA table'}]
        self.assertEqual(app.prioritize_referenced_articles([0], units), [0])
