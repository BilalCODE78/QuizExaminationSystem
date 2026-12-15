"""
End-to-end backend workflow tests mirroring every Streamlit Teacher Dashboard action:
upload -> extract -> preview -> edit -> remove -> validate count -> save -> reload.
"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from services.bank_service import QuestionBankService
from storage.json_storage import JSONStorage

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SAMPLE_DIR = PROJECT_ROOT / "sample_files"


class TestTeacherDashboardWorkflow(unittest.TestCase):
    def test_full_teacher_review_edit_remove_and_save_workflow(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            storage = JSONStorage(str(Path(tmpdir) / "question_banks.json"))
            service = QuestionBankService(storage=storage)

            # 1. Simulate uploading sample_mixed_with_errors.txt
            raw_bytes = (SAMPLE_DIR / "sample_mixed_with_errors.txt").read_bytes()
            outcome = service.extract_from_uploaded_bytes(
                file_bytes=raw_bytes,
                filename="sample_mixed_with_errors.txt",
            )
            items = outcome.items
            self.assertEqual(outcome.validation_report.valid_count, 3)
            self.assertEqual(outcome.validation_report.invalid_count, 3)

            # 2. Teacher edits Q4 (adds missing option D) -> valid count rises to 4
            report_after_edit_q4 = service.update_item(
                items=items,
                question_id=4,
                question=items[3].mcq.question,
                options={
                    "A": items[3].mcq.get_option("A") or "",
                    "B": items[3].mcq.get_option("B") or "",
                    "C": items[3].mcq.get_option("C") or "",
                    "D": "To compile bytecode manually",
                },
                answer="A",
            )
            self.assertEqual(report_after_edit_q4.valid_count, 4)
            self.assertEqual(report_after_edit_q4.invalid_count, 2)

            # 3. Teacher edits Q5 (sets missing correct answer to B) -> valid count rises to 5
            report_after_edit_q5 = service.update_item(
                items=items,
                question_id=5,
                question=items[4].mcq.question,
                options=items[4].mcq.options,
                answer="B",
            )
            self.assertEqual(report_after_edit_q5.valid_count, 5)
            self.assertEqual(report_after_edit_q5.invalid_count, 1)

            # 4. Teacher removes duplicate Q6 -> 5 valid, 0 invalid
            items, report_after_remove = service.remove_item(items, question_id=6)
            self.assertEqual(report_after_remove.total_count, 5)
            self.assertEqual(report_after_remove.valid_count, 5)
            self.assertEqual(report_after_remove.invalid_count, 0)

            # 5. Invalid desired exam counts must be rejected
            with self.assertRaises(ValueError):
                service.save_validated_question_bank(
                    title="Invalid Zero Exam",
                    source_filename="sample_mixed_with_errors.txt",
                    items=items,
                    desired_exam_question_count=0,
                )
            with self.assertRaises(ValueError):
                service.save_validated_question_bank(
                    title="Too Many Questions Exam",
                    source_filename="sample_mixed_with_errors.txt",
                    items=items,
                    desired_exam_question_count=10,
                )

            # 6. Valid desired exam count saves cleanly to JSON
            saved_bank, _ = service.save_validated_question_bank(
                title="Cleaned Software Engineering Bank",
                source_filename="sample_mixed_with_errors.txt",
                items=items,
                desired_exam_question_count=4,
            )
            self.assertEqual(saved_bank.total_questions, 5)
            self.assertEqual(saved_bank.desired_exam_question_count, 4)

            reloaded_banks = service.list_saved_banks()
            self.assertEqual(len(reloaded_banks), 1)
            self.assertEqual(reloaded_banks[0].bank_id, saved_bank.bank_id)
            self.assertEqual(reloaded_banks[0].total_valid_questions, 5)

    def test_docx_upload_and_save_preserves_existing_banks(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            storage = JSONStorage(str(Path(tmpdir) / "question_banks.json"))
            service = QuestionBankService(storage=storage)

            # Save bank 1 from TXT
            txt_outcome = service.extract_from_file_path(str(SAMPLE_DIR / "sample_questions.txt"))
            service.save_validated_question_bank(
                title="TXT Bank",
                source_filename="sample_questions.txt",
                items=txt_outcome.items,
                desired_exam_question_count=4,
            )

            # Save bank 2 from DOCX
            docx_bytes = (SAMPLE_DIR / "sample_questions.docx").read_bytes()
            docx_outcome = service.extract_from_uploaded_bytes(
                file_bytes=docx_bytes,
                filename="sample_questions.docx",
            )
            self.assertEqual(docx_outcome.validation_report.valid_count, 6)
            service.save_validated_question_bank(
                title="DOCX OOP Bank",
                source_filename="sample_questions.docx",
                items=docx_outcome.items,
                desired_exam_question_count=5,
            )

            all_banks = service.list_saved_banks()
            self.assertEqual(len(all_banks), 2)
            self.assertEqual([b.title for b in all_banks], ["TXT Bank", "DOCX OOP Bank"])


if __name__ == "__main__":
    unittest.main()
