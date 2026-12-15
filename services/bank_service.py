"""
Application service layer coordinating FileReaderFactory, MCQParser,
MCQValidator, QuestionBank, and JSONStorage.
Keeps the Streamlit frontend cleanly decoupled from backend logic.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from file_handlers.base_reader import FileReadResult
from file_handlers.reader_factory import FileReaderFactory
from models.question_bank import QuestionBank
from services.mcq_parser import MCQParser, ParsedMCQItem
from services.validation import BankValidationReport, MCQValidator
from storage.json_storage import JSONStorage


@dataclass
class ExtractionOutcome:
    """Complete result of reading a file, parsing MCQs, and validating them."""

    read_result: FileReadResult
    items: List[ParsedMCQItem]
    validation_report: BankValidationReport
    warnings: List[str] = field(default_factory=list)


class QuestionBankService:
    """High-level coordinator used by the Teacher Dashboard and automated tests."""

    def __init__(
        self,
        storage: Optional[JSONStorage] = None,
        parser: Optional[MCQParser] = None,
        validator: Optional[MCQValidator] = None,
    ) -> None:
        self.storage = storage or JSONStorage()
        self.parser = parser or MCQParser()
        self.validator = validator or MCQValidator()

    def extract_from_uploaded_bytes(
        self, file_bytes: bytes, filename: str
    ) -> ExtractionOutcome:
        """Read uploaded bytes using the matching FileReader, parse MCQs, and validate."""
        reader = FileReaderFactory.get_reader(filename)
        read_result = reader.read_bytes(file_bytes=file_bytes, filename=filename)
        return self._parse_and_validate(read_result)

    def extract_from_file_path(self, file_path: str) -> ExtractionOutcome:
        """Read a file from disk using the matching FileReader, parse MCQs, and validate."""
        reader = FileReaderFactory.get_reader(file_path)
        read_result = reader.read_file(file_path)
        return self._parse_and_validate(read_result)

    def _parse_and_validate(self, read_result: FileReadResult) -> ExtractionOutcome:
        items = self.parser.parse(read_result.text)
        warnings = list(read_result.warnings)
        if not items:
            warnings.append(
                "Text was extracted from the file, but no recognizable MCQ structure was detected."
            )
        report = self.revalidate_items(items)
        return ExtractionOutcome(
            read_result=read_result,
            items=items,
            validation_report=report,
            warnings=warnings,
        )

    def revalidate_items(self, items: List[ParsedMCQItem]) -> BankValidationReport:
        """Re-run validation on a list of ParsedMCQItem objects (e.g., after teacher edits)."""
        mcqs = [item.mcq for item in items]
        issues_map: Dict[int, List[str]] = {
            item.mcq.id: list(item.parse_issues) for item in items if item.parse_issues
        }
        return self.validator.validate_collection(mcqs=mcqs, parse_issues_by_id=issues_map)

    def update_item(
        self,
        items: List[ParsedMCQItem],
        question_id: int,
        question: str,
        options: Dict[str, str],
        answer: str,
    ) -> BankValidationReport:
        """Update an extracted item after teacher review and clear stale parse issues."""
        for item in items:
            if item.mcq.id == question_id:
                item.mcq.question = question
                item.mcq.options = options
                item.mcq.answer = answer
                # Clear parse issues once the teacher has manually edited the question
                item.parse_issues = []
                break
        return self.revalidate_items(items)

    def remove_item(
        self, items: List[ParsedMCQItem], question_id: int
    ) -> Tuple[List[ParsedMCQItem], BankValidationReport]:
        """Remove an item by ID and re-validate the remaining collection."""
        remaining = [item for item in items if item.mcq.id != question_id]
        return remaining, self.revalidate_items(remaining)

    def remove_all_invalid(
        self, items: List[ParsedMCQItem]
    ) -> Tuple[List[ParsedMCQItem], BankValidationReport]:
        """Remove all invalid/duplicate items and return the remaining valid items."""
        report = self.revalidate_items(items)
        valid_ids = {mcq.id for mcq in report.valid_mcqs}
        remaining = [item for item in items if item.mcq.id in valid_ids]
        return remaining, self.revalidate_items(remaining)

    def save_validated_question_bank(
        self,
        title: str,
        source_filename: str,
        items: List[ParsedMCQItem],
        desired_exam_question_count: int,
    ) -> Tuple[QuestionBank, BankValidationReport]:
        """
        Validate items and desired exam question count, then save ONLY valid MCQs
        as a new QuestionBank in JSON storage.
        """
        report = self.revalidate_items(items)
        is_count_valid, message = self.validator.validate_exam_question_count(
            requested_count=desired_exam_question_count,
            available_valid_count=report.valid_count,
        )
        if not is_count_valid:
            raise ValueError(message)

        bank = QuestionBank(
            title=title.strip() or Path(source_filename).stem,
            source_filename=source_filename,
            desired_exam_question_count=desired_exam_question_count,
        )
        for valid_mcq in report.valid_mcqs:
            # Clone each MCQ so reindexing the saved bank does not mutate review items
            cloned_mcq = valid_mcq.__class__.from_dict(valid_mcq.to_dict())
            bank.add_question(cloned_mcq, auto_assign_id=True)

        bank.reindex_questions()
        self.storage.save_question_bank(bank)
        return bank, report

    def list_saved_banks(self) -> List[QuestionBank]:
        """Retrieve all question banks persisted in JSON storage."""
        return self.storage.load_all_question_banks()

    def delete_saved_bank(self, bank_id: str) -> bool:
        """Delete a persisted question bank by its ID."""
        return self.storage.delete_question_bank(bank_id)
