"""
QuestionBank data model managing a collection of MCQ objects and metadata.
Designed to integrate cleanly with Week 3 examination creation modules.
"""

from __future__ import annotations

from datetime import datetime
from typing import Dict, List, Optional, Tuple, TYPE_CHECKING
import uuid

from models.mcq import MCQ

if TYPE_CHECKING:
    from services.validation import BankValidationReport, MCQValidator
    from storage.json_storage import JSONStorage


class QuestionBank:
    """Manages a collection of MCQs together with question-bank metadata."""

    def __init__(
        self,
        title: str,
        source_filename: str,
        questions: Optional[List[MCQ]] = None,
        bank_id: Optional[str] = None,
        upload_date: Optional[str] = None,
        desired_exam_question_count: Optional[int] = None,
    ) -> None:
        self.bank_id = bank_id or self._generate_bank_id()
        self.title = title
        self.source_filename = source_filename
        self.upload_date = upload_date or datetime.now().isoformat(timespec="seconds")
        self._questions: List[MCQ] = []
        self.desired_exam_question_count = desired_exam_question_count

        if questions:
            for mcq in questions:
                self.add_question(mcq, auto_assign_id=False)

    @staticmethod
    def _generate_bank_id() -> str:
        """Generate a unique, readable question bank identifier."""
        date_part = datetime.now().strftime("%Y%m%d")
        short_uid = uuid.uuid4().hex[:6].upper()
        return f"QB-{date_part}-{short_uid}"

    @property
    def bank_id(self) -> str:
        return self._bank_id

    @bank_id.setter
    def bank_id(self, value: str) -> None:
        if not isinstance(value, str) or not value.strip():
            raise ValueError("Question bank ID must be a non-empty string.")
        self._bank_id = value.strip()

    @property
    def title(self) -> str:
        return self._title

    @title.setter
    def title(self, value: str) -> None:
        if not isinstance(value, str) or not value.strip():
            raise ValueError("Question bank title must be a non-empty string.")
        self._title = value.strip()

    @property
    def source_filename(self) -> str:
        return self._source_filename

    @source_filename.setter
    def source_filename(self, value: str) -> None:
        if not isinstance(value, str) or not value.strip():
            raise ValueError("Source filename must be a non-empty string.")
        self._source_filename = value.strip()

    @property
    def upload_date(self) -> str:
        return self._upload_date

    @upload_date.setter
    def upload_date(self, value: str) -> None:
        if not isinstance(value, str) or not value.strip():
            raise ValueError("Upload date must be a non-empty string.")
        self._upload_date = value.strip()

    @property
    def desired_exam_question_count(self) -> Optional[int]:
        """Number of questions intended by the teacher for a future examination."""
        return self._desired_exam_question_count

    @desired_exam_question_count.setter
    def desired_exam_question_count(self, value: Optional[int]) -> None:
        if value is None:
            self._desired_exam_question_count = None
            return
        if not isinstance(value, int) or isinstance(value, bool) or value < 1:
            raise ValueError("Desired examination question count must be a positive integer.")
        self._desired_exam_question_count = value

    @property
    def total_questions(self) -> int:
        """Return total number of MCQs currently stored in this bank."""
        return len(self._questions)

    @property
    def total_valid_questions(self) -> int:
        """Return the count of valid MCQs in this bank."""
        return self.validate().valid_count

    def _next_id(self) -> int:
        """Compute the next available sequential question ID."""
        if not self._questions:
            return 1
        return max(q.id for q in self._questions) + 1

    def add_question(self, mcq: MCQ, auto_assign_id: bool = True) -> MCQ:
        """Add an MCQ to the question bank."""
        if not isinstance(mcq, MCQ):
            raise TypeError("Only MCQ instances can be added to a QuestionBank.")

        existing_ids = {q.id for q in self._questions}
        if auto_assign_id or mcq.id in existing_ids:
            mcq.id = self._next_id()

        self._questions.append(mcq)
        return mcq

    def get_question(self, question_id: int) -> Optional[MCQ]:
        """Retrieve an MCQ by its ID, or return None if not found."""
        for mcq in self._questions:
            if mcq.id == question_id:
                return mcq
        return None

    def get_all_questions(self) -> List[MCQ]:
        """Return a shallow copy of the list of MCQs."""
        return list(self._questions)

    def update_question(
        self,
        question_id: int,
        question: str,
        options: Dict[str, str],
        answer: str,
    ) -> bool:
        """Update an existing MCQ in place. Returns True if updated."""
        target = self.get_question(question_id)
        if target is None:
            return False
        target.question = question
        target.options = options
        target.answer = answer
        return True

    def remove_question(self, question_id: int) -> bool:
        """Remove an MCQ by ID. Returns True if removed, False if not found."""
        for index, mcq in enumerate(self._questions):
            if mcq.id == question_id:
                self._questions.pop(index)
                return True
        return False

    def reindex_questions(self) -> None:
        """Reassign sequential IDs (1..N) to all questions in order."""
        for index, mcq in enumerate(self._questions, start=1):
            mcq.id = index

    def validate(self, validator: Optional["MCQValidator"] = None) -> "BankValidationReport":
        """Validate all questions in the bank using MCQValidator."""
        if validator is None:
            from services.validation import MCQValidator
            validator = MCQValidator()
        return validator.validate_collection(self._questions)

    def remove_invalid_questions(
        self, validator: Optional["MCQValidator"] = None
    ) -> List[MCQ]:
        """
        Remove all invalid or duplicate questions from this bank.
        Returns the list of removed MCQ objects.
        """
        report = self.validate(validator=validator)
        valid_ids = {mcq.id for mcq in report.valid_mcqs}
        removed = [q for q in self._questions if q.id not in valid_ids]
        self._questions = [q for q in self._questions if q.id in valid_ids]
        return removed

    def validate_exam_question_count(self, requested_count: int) -> Tuple[bool, str]:
        """Validate whether requested_count is valid for a future examination."""
        from services.validation import MCQValidator
        return MCQValidator.validate_exam_question_count(
            requested_count=requested_count,
            available_valid_count=self.total_valid_questions,
        )

    def to_dict(self) -> Dict[str, object]:
        """Serialize the question bank and its MCQs to a JSON-compatible dictionary."""
        return {
            "bank_id": self._bank_id,
            "title": self._title,
            "source_filename": self._source_filename,
            "upload_date": self._upload_date,
            "total_valid_questions": self.total_valid_questions,
            "desired_exam_question_count": self._desired_exam_question_count,
            "questions": [mcq.to_dict() for mcq in self._questions],
        }

    @classmethod
    def from_dict(cls, data: Dict[str, object]) -> "QuestionBank":
        """Deserialize a QuestionBank from a stored dictionary."""
        if not isinstance(data, dict):
            raise ValueError("Question bank data must be a dictionary.")

        required_keys = {"bank_id", "title", "source_filename", "upload_date", "questions"}
        missing = required_keys - set(data.keys())
        if missing:
            raise ValueError(
                f"Question bank dictionary is missing required fields: {sorted(missing)}"
            )

        raw_questions = data["questions"]
        if not isinstance(raw_questions, list):
            raise ValueError("'questions' field must be a list.")

        mcqs = [MCQ.from_dict(item) for item in raw_questions]
        desired_count = data.get("desired_exam_question_count")
        if desired_count is not None:
            desired_count = int(desired_count)

        return cls(
            bank_id=str(data["bank_id"]),
            title=str(data["title"]),
            source_filename=str(data["source_filename"]),
            upload_date=str(data["upload_date"]),
            questions=mcqs,
            desired_exam_question_count=desired_count,
        )

    def save(self, storage: "JSONStorage") -> "QuestionBank":
        """Persist this question bank using the provided JSONStorage instance."""
        return storage.save_question_bank(self)

    @classmethod
    def load(cls, bank_id: str, storage: "JSONStorage") -> Optional["QuestionBank"]:
        """Load a QuestionBank by ID from the provided JSONStorage instance."""
        return storage.load_question_bank(bank_id)

    def __len__(self) -> int:
        return len(self._questions)

    def __repr__(self) -> str:
        return (
            f"QuestionBank(bank_id={self._bank_id!r}, title={self._title!r}, "
            f"total_questions={len(self._questions)})"
        )
