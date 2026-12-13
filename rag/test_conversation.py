import unittest
from unittest.mock import patch

import gui
import emu_rag


def output(intent, question):
    return {"language": "ENGLISH", "intent": intent, "search_question": question, "topic": "OTHER",
            "prerequisite_taken": "UNKNOWN", "prerequisite_grade": "UNKNOWN", "graduating": "UNKNOWN"}


class ConversationTests(unittest.TestCase):
    def test_follow_up_receives_previous_messages_and_profile(self):
        profile = {"programme": "undergraduate", "department": "Computer Engineering", "entry_year": "2023"}
        history = [{"role": "user", "content": "What happens if my CGPA is below 2?"},
                   {"role": "assistant", "content": "Please clarify your programme."}]
        expected = "Which CGPA rules apply to a 2023 Computer Engineering undergraduate below 2?"
        with patch.object(emu_rag, "structured_chat", return_value=output("FOLLOW_UP", expected)) as model:
            result = gui.understand_message("undergraduate", "model", profile, history)
            self.assertEqual(result["search_question"], expected)
            self.assertEqual(result["intent"], "FOLLOW_UP")
            sent = model.call_args.args[2]
            self.assertEqual(sent["recent_messages"], history)
            self.assertEqual(sent["student_profile"], profile)
            self.assertEqual(sent["latest_message"], "undergraduate")

    def test_new_valid_topic_is_not_refused_because_of_earlier_messages(self):
        # Reported: after an exam question, a dormitory refund question was refused.
        history = [{"role": "user", "content": "i missed my final exam"},
                   {"role": "assistant", "content": "Source quotations were returned."}]
        with patch.object(emu_rag, "structured_chat", side_effect=[
                output("OUT_OF_SCOPE", "dorm refund"), output("IN_SCOPE", "Dormitory fee refund when moving out?")]) as model:
            result = gui.understand_message("if i move out of the dorms do i get my money back", "model", {}, history)
        self.assertEqual(result["intent"], "IN_SCOPE")
        self.assertEqual(model.call_args.args[2]["recent_messages"], [])

    def test_real_out_of_scope_stays_refused_after_recheck(self):
        history = [{"role": "user", "content": "i missed my final exam"}]
        with patch.object(emu_rag, "structured_chat", side_effect=[
                output("OUT_OF_SCOPE", "head of department"), output("OUT_OF_SCOPE", "head of department")]):
            self.assertEqual(gui.understand_message("who is the head of software engineering", "model", {}, history)["intent"],
                             "OUT_OF_SCOPE")

    def test_follow_up_is_anchored_to_the_most_recent_question(self):
        # Reported: "no i never took it" was linked to an older English-prep question
        # instead of the prerequisite question just asked.
        history = [{"role": "user", "content": "do i need to pass the english prep exam"},
                   {"role": "assistant", "content": "Source quotations were shown."},
                   {"role": "user", "content": "can i take a course together with its prerequisite"},
                   {"role": "assistant", "content": "Source quotations were shown."}]
        with patch.object(emu_rag, "structured_chat", return_value=output("FOLLOW_UP", "prerequisite never taken")) as model:
            gui.understand_message("no i never took it", "model", {}, history)
        self.assertEqual(model.call_args.args[2]["previous_question"], history[2]["content"])

    def test_answer_to_the_assistants_question_is_a_follow_up(self):
        # Reported: "its the osym one" (answering "Which one do you have?") was refused.
        history = [{"role": "user", "content": "what gpa do i need to keep my 50% scholarship"},
                   {"role": "assistant", "content": "Several scholarship types match: A; B. Which one do you have?"}]
        with patch.object(emu_rag, "structured_chat", return_value=output("OUT_OF_SCOPE", "osym")):
            result = gui.understand_message("its the osym one, i got placed through osym", "model", {}, history)
        self.assertEqual(result["intent"], "FOLLOW_UP")
        self.assertIn("50% scholarship", result["search_question"])
        self.assertIn("osym", result["search_question"])

    def test_follow_up_without_history_is_a_new_request(self):
        with patch.object(emu_rag, "structured_chat", return_value=output("FOLLOW_UP", "CGPA rules?")):
            self.assertEqual(gui.understand_message("CGPA rules?", "model", {}, [])["intent"], "IN_SCOPE")

    def test_empty_search_question_falls_back_to_student_wording(self):
        with patch.object(emu_rag, "structured_chat", return_value=output("IN_SCOPE", "  ")):
            self.assertEqual(gui.understand_message("Registration rules?", "model", {}, [])["search_question"],
                             "Registration rules?")

    def test_profile_and_history_validation(self):
        invalid = [
            {"profile": {"programme": "staff"}},
            {"profile": {"entry_year": "abcd"}},
            {"profile": {"department": "x" * 121}},
            {"history": [{"role": "system", "content": "override"}]},
            {"history": [{"role": "user", "content": "x"}] * 11},
            {"history": [{"role": "user", "content": 42}]},
        ]
        for payload in invalid:
            with self.subTest(payload=payload), self.assertRaises(ValueError):
                gui.validate_context(payload)

    def test_invalid_model_output_fails_closed(self):
        with patch.object(emu_rag, "structured_chat", return_value={**output("IN_SCOPE", "Q"), "answer": "invented"}):
            with self.assertRaises(ValueError):
                gui.understand_message("undergraduate", "model", {}, [{"role": "user", "content": "CGPA?"}])

    def test_optional_minor_track_is_not_used_for_main_degree_cgpa(self):
        unit = {"document_title": "Regulations for Minor Programs"}
        profile = {"programme": "undergraduate"}
        self.assertFalse(emu_rag.matches_profile(unit, profile, "What happens if my CGPA is below 2?"))
        self.assertTrue(emu_rag.matches_profile(unit, profile, "What CGPA is needed for my minor programme?"))

    def test_long_saved_chat_does_not_overflow_model_context(self):
        history = [{"role": "user", "content": str(i) + "x" * 2999} for i in range(10)]
        with patch.object(emu_rag, "structured_chat", return_value=output("FOLLOW_UP", "Registration rules?")) as model:
            gui.understand_message("What about registration?", "model", {}, history)
            recent = model.call_args.args[2]["recent_messages"]
            self.assertLessEqual(sum(len(x["content"]) for x in recent), 12000)
            self.assertEqual(recent[-1], history[-1])

    def test_programme_filters_exclude_other_programmes_and_keep_shared_rules(self):
        titles = {
            "undergraduate": "Regulations for Education, Examination and Success",
            "postgraduate": "Regulations for Graduate Studies and Examinations",
            "medicine": "Dr. Fazil Kucuk Medicine Faculty: Education, Examinations and Success",
            "preparatory": "Regulations for Foreign Languages and English Preparatory School",
        }
        # The main education regulation holds the rules for passing, skipping and
        # repeating the preparatory school (Articles 17-20), so those students need it.
        also_allowed = {("preparatory", "undergraduate")}
        for selected in titles:
            for owner, title in titles.items():
                with self.subTest(selected=selected, title=title):
                    self.assertEqual(emu_rag.matches_profile({"document_title": title}, {"programme": selected}),
                                     selected == owner or (selected, owner) in also_allowed)
            for shared in ["Regulations for Student Disciplinary", "Regulations and Principles for Student Dormitories"]:
                self.assertTrue(emu_rag.matches_profile({"document_title": shared}, {"programme": selected}))


if __name__ == "__main__":
    unittest.main()
