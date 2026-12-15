"""
JSON persistent storage layer for question banks.
Provides safe atomic writes, multi-bank storage, missing-file initialization,
and protection against corrupted JSON data.
"""

from __future__ import annotations

from datetime import datetime
import json
import os
from pathlib import Path
import shutil
import tempfile
from typing import Any, Dict, List, Optional

from models.question_bank import QuestionBank


class StorageError(Exception):
    """Base exception for JSON storage operations."""


class CorruptedStorageError(StorageError):
    """Raised when the JSON storage file contains invalid or corrupted data."""


class JSONStorage:
    """Manages reading and safely writing multiple QuestionBank objects in JSON format."""

    SCHEMA_VERSION = "1.0"

    def __init__(self, file_path: str = "data/question_banks.json") -> None:
        self._file_path = Path(file_path)

    @property
    def file_path(self) -> Path:
        """Return the Path object pointing to the JSON storage file."""
        return self._file_path

    def _empty_payload(self) -> Dict[str, Any]:
        return {
            "schema_version": self.SCHEMA_VERSION,
            "question_banks": [],
        }

    def _ensure_storage_exists(self) -> None:
        """Create parent directories and initialize an empty JSON file if missing."""
        self._file_path.parent.mkdir(parents=True, exist_ok=True)
        if not self._file_path.exists():
            self._atomic_write(self._empty_payload())

    def _atomic_write(self, payload: Dict[str, Any]) -> None:
        """
        Write JSON safely using a temporary file in the same directory followed by
        os.replace() to avoid partial writes or data corruption.
        """
        self._file_path.parent.mkdir(parents=True, exist_ok=True)
        temp_path: Optional[str] = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                dir=str(self._file_path.parent),
                prefix=".tmp_question_banks_",
                suffix=".json",
                delete=False,
            ) as tmp_file:
                temp_path = tmp_file.name
                json.dump(payload, tmp_file, indent=2, ensure_ascii=False)
                tmp_file.flush()
                os.fsync(tmp_file.fileno())

            os.replace(temp_path, self._file_path)
        except Exception as exc:
            if temp_path and os.path.exists(temp_path):
                try:
                    os.remove(temp_path)
                except OSError:
                    pass
            raise StorageError(f"Failed to write JSON storage safely: {exc}") from exc

    def _load_payload(self) -> Dict[str, Any]:
        """Load and validate the root JSON structure from disk."""
        if not self._file_path.exists():
            return self._empty_payload()

        try:
            raw_text = self._file_path.read_text(encoding="utf-8")
        except OSError as exc:
            raise StorageError(f"Could not read storage file '{self._file_path}': {exc}") from exc

        if not raw_text.strip():
            raise CorruptedStorageError(
                f"Storage file '{self._file_path}' is empty and not valid JSON."
            )

        try:
            data = json.loads(raw_text)
        except json.JSONDecodeError as exc:
            raise CorruptedStorageError(
                f"Storage file '{self._file_path}' contains invalid JSON: {exc}"
            ) from exc

        if not isinstance(data, dict) or not isinstance(data.get("question_banks"), list):
            raise CorruptedStorageError(
                f"Storage file '{self._file_path}' does not match the expected "
                "question banks schema (missing 'question_banks' list)."
            )

        return data

    def load_all_question_banks(self) -> List[QuestionBank]:
        """Load and return all saved QuestionBank objects."""
        payload = self._load_payload()
        banks: List[QuestionBank] = []
        for idx, bank_data in enumerate(payload["question_banks"]):
            try:
                banks.append(QuestionBank.from_dict(bank_data))
            except (ValueError, TypeError, KeyError) as exc:
                raise CorruptedStorageError(
                    f"Question bank entry at index {idx} is malformed: {exc}"
                ) from exc
        return banks

    def load_question_bank(self, bank_id: str) -> Optional[QuestionBank]:
        """Load a specific QuestionBank by its unique bank_id, or return None."""
        for bank in self.load_all_question_banks():
            if bank.bank_id == bank_id:
                return bank
        return None

    def save_question_bank(self, bank: QuestionBank) -> QuestionBank:
        """
        Save a QuestionBank without overwriting other existing question banks.
        If a bank with the same bank_id already exists, it is updated in place;
        otherwise the new bank is appended.
        """
        if not isinstance(bank, QuestionBank):
            raise TypeError("Expected a QuestionBank instance.")

        self._ensure_storage_exists()
        payload = self._load_payload()
        existing_banks: List[Dict[str, Any]] = payload["question_banks"]

        bank_dict = bank.to_dict()
        updated = False
        for index, existing in enumerate(existing_banks):
            if existing.get("bank_id") == bank.bank_id:
                existing_banks[index] = bank_dict
                updated = True
                break

        if not updated:
            existing_banks.append(bank_dict)

        payload["schema_version"] = self.SCHEMA_VERSION
        payload["question_banks"] = existing_banks
        self._atomic_write(payload)
        return bank

    def delete_question_bank(self, bank_id: str) -> bool:
        """Delete a saved QuestionBank by its bank_id. Returns True if deleted."""
        if not self._file_path.exists():
            return False

        payload = self._load_payload()
        original_count = len(payload["question_banks"])
        payload["question_banks"] = [
            b for b in payload["question_banks"] if b.get("bank_id") != bank_id
        ]
        if len(payload["question_banks"]) == original_count:
            return False

        self._atomic_write(payload)
        return True

    def backup_and_reset_corrupted_file(self) -> Path:
        """
        Safely back up a corrupted JSON file with a timestamp suffix and
        re-initialize a clean empty storage file so the teacher can continue working.
        """
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_path = self._file_path.with_name(
            f"{self._file_path.stem}.corrupted_{timestamp}{self._file_path.suffix}.bak"
        )
        if self._file_path.exists():
            shutil.copy2(self._file_path, backup_path)
        self._atomic_write(self._empty_payload())
        return backup_path
