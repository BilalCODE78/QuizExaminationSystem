"""Automated tests for JSONStorage persistence, multi-bank support, and corruption handling."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from models.mcq import MCQ
from models.question_bank import QuestionBank
from storage.json_storage import CorruptedStorageError, JSONStorage

PROJECT_ROOT = Path(__file__).resolve().parent.parent


class TestJSONStorage(unittest.TestCase):
    def _make_bank(self, title: str, filename: str, count: int = 2) -> QuestionBank:
        bank = QuestionBank(
            title=title,
            source_filename=filename,
            desired_exam_question_count=min(1, count),
        )
        for i in range(1, count + 1):
            bank.add_question(
                MCQ(
                    question_id=i,
                    question=f"{title} Question {i}?",
                    options={"A": "Opt1", "B": "Opt2", "C": "Opt3", "D": "Opt4"},
                    answer="A",
                )
            )
        return bank

    def test_missing_file_returns_empty_and_creates_on_save(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            json_path = Path(tmpdir) / "nested" / "question_banks.json"
            storage = JSONStorage(str(json_path))

            self.assertEqual(storage.load_all_question_banks(), [])
            self.assertFalse(json_path.exists())

            bank = self._make_bank("First Bank", "first.txt")
            storage.save_question_bank(bank)
            self.assertTrue(json_path.exists())

            loaded = storage.load_question_bank(bank.bank_id)
            self.assertIsNotNone(loaded)
            self.assertEqual(loaded.title, "First Bank")
            self.assertEqual(loaded.total_questions, 2)

    def test_multiple_question_banks_do_not_overwrite_each_other(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            storage = JSONStorage(str(Path(tmpdir) / "question_banks.json"))
            bank_a = self._make_bank("Bank A", "a.txt", count=2)
            bank_b = self._make_bank("Bank B", "b.docx", count=3)

            storage.save_question_bank(bank_a)
            storage.save_question_bank(bank_b)

            all_banks = storage.load_all_question_banks()
            self.assertEqual(len(all_banks), 2)
            self.assertEqual({b.bank_id for b in all_banks}, {bank_a.bank_id, bank_b.bank_id})

            # Updating Bank A in place must not remove Bank B
            bank_a.title = "Bank A Updated"
            storage.save_question_bank(bank_a)
            all_banks_after = storage.load_all_question_banks()
            self.assertEqual(len(all_banks_after), 2)
            self.assertEqual(storage.load_question_bank(bank_a.bank_id).title, "Bank A Updated")

            # Deleting Bank A preserves Bank B
            self.assertTrue(storage.delete_question_bank(bank_a.bank_id))
            self.assertEqual(len(storage.load_all_question_banks()), 1)
            self.assertIsNotNone(storage.load_question_bank(bank_b.bank_id))

    def test_corrupted_json_raises_and_backup_recovery_works(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            json_path = Path(tmpdir) / "question_banks.json"
            json_path.write_text("{ invalid json !!!", encoding="utf-8")
            storage = JSONStorage(str(json_path))

            with self.assertRaises(CorruptedStorageError):
                storage.load_all_question_banks()

            backup_path = storage.backup_and_reset_corrupted_file()
            self.assertTrue(backup_path.exists())
            self.assertEqual(storage.load_all_question_banks(), [])

    def test_invalid_schema_raises_corrupted_storage_error(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            json_path = Path(tmpdir) / "question_banks.json"
            json_path.write_text(json.dumps(["unexpected", "list"]), encoding="utf-8")
            storage = JSONStorage(str(json_path))

            with self.assertRaises(CorruptedStorageError):
                storage.load_all_question_banks()

    def test_project_default_sample_json_loads_cleanly(self) -> None:
        storage = JSONStorage(str(PROJECT_ROOT / "data" / "question_banks.json"))
        banks = storage.load_all_question_banks()
        self.assertGreaterEqual(len(banks), 1)
        sample_bank = banks[0]
        self.assertEqual(sample_bank.bank_id, "QB-SAMPLE-001")
        self.assertEqual(sample_bank.total_valid_questions, 5)


if __name__ == "__main__":
    unittest.main()
