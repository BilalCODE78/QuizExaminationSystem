"""Automated tests for flexible MCQ parsing and MCQ validation rules."""

from __future__ import annotations

import unittest
from pathlib import Path

from file_handlers.docx_reader import DOCXReader
from file_handlers.txt_reader import TXTReader
from models.mcq import MCQ
from services.mcq_parser import MCQParser
from services.validation import MCQValidator

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SAMPLE_DIR = PROJECT_ROOT / "sample_files"


class TestMCQParserAndValidator(unittest.TestCase):
    def setUp(self) -> None:
        self.parser = MCQParser()
        self.validator = MCQValidator()

    def test_parse_standard_sample_txt(self) -> None:
        text = TXTReader().read_file(str(SAMPLE_DIR / "sample_questions.txt")).text
        items = self.parser.parse(text)
        report = self.validator.validate_collection(
            [i.mcq for i in items],
            {i.mcq.id: i.parse_issues for i in items if i.parse_issues},
        )
        self.assertEqual(report.total_count, 6)
        self.assertEqual(report.valid_count, 6)
        self.assertEqual(report.invalid_count, 0)
        self.assertEqual(items[0].mcq.answer, "B")
        self.assertEqual(items[1].mcq.answer, "C")

    def test_parse_sample_docx_style(self) -> None:
        text = DOCXReader().read_file(str(SAMPLE_DIR / "sample_questions.docx")).text
        items = self.parser.parse(text)
        report = self.validator.validate_collection([i.mcq for i in items])
        self.assertEqual(report.total_count, 6)
        self.assertEqual(report.valid_count, 6)
        self.assertEqual(report.invalid_count, 0)

    def test_varied_numbering_options_and_answer_styles(self) -> None:
        varied_text = """
        Quiz Header To Ignore

        Q1. First style question?
        A. Alpha
        B. Beta
        C. Gamma
        D. Delta
        Answer: A

        2. Second style with parentheses?
        A) One
        B) Two
        C) Three
        D) Four
        Correct Answer: B) Two

        Question 3: Third style with wrapped letters and multi-line
        question continuation?
        (A) Red
        (B) Green
        (C) Blue
        (D) Yellow
        Ans: (C)

        Q.4 Lowercase options placed inline?
        a. East   b. West
        c. North   d. South
        Key: d
        """
        items = self.parser.parse(varied_text)
        report = self.validator.validate_collection(
            [i.mcq for i in items],
            {i.mcq.id: i.parse_issues for i in items if i.parse_issues},
        )
        self.assertEqual(report.total_count, 4)
        self.assertEqual(report.valid_count, 4)
        self.assertEqual([i.mcq.answer for i in items], ["A", "B", "C", "D"])
        self.assertIn("question continuation?", items[2].mcq.question)
        self.assertEqual(items[3].mcq.get_option("B"), "West")

    def test_missing_options_missing_answer_and_duplicates(self) -> None:
        text = TXTReader().read_file(str(SAMPLE_DIR / "sample_mixed_with_errors.txt")).text
        items = self.parser.parse(text)
        report = self.validator.validate_collection(
            [i.mcq for i in items],
            {i.mcq.id: i.parse_issues for i in items if i.parse_issues},
        )
        # Q1, Q2, Q3 valid; Q4 missing option D; Q5 missing answer; Q6 duplicate of Q1
        self.assertEqual(report.total_count, 6)
        self.assertEqual(report.valid_count, 3)
        self.assertEqual(report.invalid_count, 3)
        self.assertEqual(report.duplicate_count, 1)

        res_q4 = report.get_result_for_id(4)
        res_q5 = report.get_result_for_id(5)
        res_q6 = report.get_result_for_id(6)
        self.assertFalse(res_q4.is_valid)
        self.assertTrue(any("Missing required option" in e for e in res_q4.errors))
        self.assertFalse(res_q5.is_valid)
        self.assertTrue(any("Correct answer is missing" in e for e in res_q5.errors))
        self.assertFalse(res_q6.is_valid)
        self.assertTrue(res_q6.is_duplicate)
        self.assertEqual(res_q6.duplicate_of_id, 1)

    def test_parser_does_not_guess_ambiguous_answer(self) -> None:
        text = """
        Q1. Which planet is closest to the Sun?
        A. Venus
        B. Mercury
        C. Mars
        D. Earth
        Answer: Mercury
        """
        items = self.parser.parse(text)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].mcq.answer, "")
        self.assertTrue(len(items[0].parse_issues) > 0)

        report = self.validator.validate_collection(
            [items[0].mcq],
            {items[0].mcq.id: items[0].parse_issues},
        )
        self.assertEqual(report.valid_count, 0)
        self.assertEqual(report.invalid_count, 1)

    def test_malformed_question_and_invalid_option_label(self) -> None:
        bad_mcq = MCQ(
            question_id=1,
            question="???",
            options={"A": "One", "B": "", "C": "Three", "D": "Four", "E": "Extra"},
            answer="E",
        )
        result = self.validator.validate_mcq(bad_mcq)
        self.assertFalse(result.is_valid)
        self.assertTrue(any("malformed" in e for e in result.errors))
        self.assertTrue(any("Invalid option label" in e for e in result.errors))
        self.assertTrue(any("Empty text for option" in e for e in result.errors))
        self.assertTrue(any("Correct answer 'E' is invalid" in e for e in result.errors))

    def test_exam_question_count_validation(self) -> None:
        ok, _ = MCQValidator.validate_exam_question_count(3, 5)
        self.assertTrue(ok)

        ok, msg = MCQValidator.validate_exam_question_count(0, 5)
        self.assertFalse(ok)
        self.assertIn("greater than zero", msg)

        ok, msg = MCQValidator.validate_exam_question_count(-2, 5)
        self.assertFalse(ok)
        self.assertIn("greater than zero", msg)

        ok, msg = MCQValidator.validate_exam_question_count(6, 5)
        self.assertFalse(ok)
        self.assertIn("only 5 valid", msg)

        ok, msg = MCQValidator.validate_exam_question_count(1, 0)
        self.assertFalse(ok)
        self.assertIn("no valid questions", msg)


if __name__ == "__main__":
    unittest.main()
