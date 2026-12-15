"""Unit tests for Week 1 OOP models: MCQ and QuestionBank."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from models.mcq import MCQ
from models.question_bank import QuestionBank
from storage.json_storage import JSONStorage


class TestMCQ(unittest.TestCase):
    def test_mcq_creation_and_encapsulation(self) -> None:
        raw_options = {"a": "HTML", "b": "Python", "c": "CSS", "d": "SQL"}
        mcq = MCQ(
            question_id=1,
            question="  Which language is commonly used for AI development?  ",
            options=raw_options,
            answer=" b ",
        )
        self.assertEqual(mcq.id, 1)
        self.assertEqual(mcq.question, "Which language is commonly used for AI development?")
        self.assertEqual(mcq.answer, "B")
        self.assertEqual(mcq.get_option("b"), "Python")
        self.assertEqual(mcq.get_correct_option_text(), "Python")

        # Mutating returned options dict must not mutate internal state
        returned_opts = mcq.options
        returned_opts["A"] = "Tampered"
        self.assertEqual(mcq.get_option("A"), "HTML")

    def test_mcq_invalid_id_raises(self) -> None:
        with self.assertRaises(ValueError):
            MCQ(0, "Question?", {"A": "1", "B": "2", "C": "3", "D": "4"}, "A")
        with self.assertRaises(ValueError):
            MCQ(-3, "Question?", {"A": "1", "B": "2", "C": "3", "D": "4"}, "A")

    def test_mcq_dict_serialization_matches_schema(self) -> None:
        expected = {
            "id": 1,
            "question": "Which language is commonly used for AI development?",
            "options": {"A": "HTML", "B": "Python", "C": "CSS", "D": "SQL"},
            "answer": "B",
        }
        mcq = MCQ.from_dict(expected)
        self.assertEqual(mcq.to_dict(), expected)
        self.assertIn("Q1.", mcq.format_display(include_answer=True))
        self.assertIn("Answer: B", mcq.format_display(include_answer=True))
        self.assertNotIn("Answer:", mcq.format_display(include_answer=False))


class TestQuestionBank(unittest.TestCase):
    def _sample_mcq(self, qid: int, question: str = "What is 2 + 2?", answer: str = "B") -> MCQ:
        return MCQ(
            question_id=qid,
            question=question,
            options={"A": "3", "B": "4", "C": "5", "D": "6"},
            answer=answer,
        )

    def test_add_retrieve_update_remove_questions(self) -> None:
        bank = QuestionBank(title="Math Basics", source_filename="math.txt")
        q1 = bank.add_question(self._sample_mcq(1, "What is 2 + 2?"))
        q2 = bank.add_question(self._sample_mcq(1, "What is 3 + 3?"))  # auto-assigned ID 2

        self.assertEqual(q1.id, 1)
        self.assertEqual(q2.id, 2)
        self.assertEqual(bank.total_questions, 2)
        self.assertEqual(bank.get_question(2).question, "What is 3 + 3?")

        updated = bank.update_question(
            question_id=2,
            question="What is 3 + 5?",
            options={"A": "6", "B": "8", "C": "9", "D": "10"},
            answer="B",
        )
        self.assertTrue(updated)
        self.assertEqual(bank.get_question(2).question, "What is 3 + 5?")

        self.assertTrue(bank.remove_question(1))
        self.assertFalse(bank.remove_question(99))
        self.assertEqual(bank.total_questions, 1)

        bank.reindex_questions()
        self.assertEqual(bank.get_all_questions()[0].id, 1)

    def test_remove_invalid_questions(self) -> None:
        bank = QuestionBank(title="Mixed Bank", source_filename="mixed.txt")
        bank.add_question(self._sample_mcq(1, "Valid question?"))
        bank.add_question(MCQ(2, "Missing answer?", {"A": "1", "B": "2", "C": "3", "D": "4"}, ""))
        bank.add_question(self._sample_mcq(3, "Valid question?"))  # duplicate

        removed = bank.remove_invalid_questions()
        self.assertEqual(len(removed), 2)
        self.assertEqual(bank.total_questions, 1)
        self.assertEqual(bank.total_valid_questions, 1)

    def test_question_bank_save_and_load(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            storage = JSONStorage(str(Path(tmpdir) / "banks.json"))
            bank = QuestionBank(
                title="Python Quiz",
                source_filename="python.txt",
                desired_exam_question_count=1,
            )
            bank.add_question(self._sample_mcq(1, "Which keyword defines a class?"))
            bank.save(storage)

            loaded = QuestionBank.load(bank.bank_id, storage)
            self.assertIsNotNone(loaded)
            self.assertEqual(loaded.title, "Python Quiz")
            self.assertEqual(loaded.desired_exam_question_count, 1)
            self.assertEqual(loaded.total_questions, 1)


if __name__ == "__main__":
    unittest.main()
