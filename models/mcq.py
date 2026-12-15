"""
MCQ data model representing a single multiple-choice question.
Demonstrates encapsulation through properties and clean serialization helpers.
"""

from __future__ import annotations

import re
from typing import Dict, Optional


VALID_OPTION_LABELS = ("A", "B", "C", "D")


class MCQ:
    """Represents a single Multiple-Choice Question (MCQ)."""

    def __init__(
        self,
        question_id: int,
        question: str,
        options: Dict[str, str],
        answer: str,
    ) -> None:
        self.id = question_id
        self.question = question
        self.options = options
        self.answer = answer

    @property
    def id(self) -> int:
        """Return the unique integer ID of the question within a bank."""
        return self._id

    @id.setter
    def id(self, value: int) -> None:
        if not isinstance(value, int) or isinstance(value, bool) or value < 1:
            raise ValueError("Question ID must be a positive integer.")
        self._id = value

    @property
    def question(self) -> str:
        """Return the question statement."""
        return self._question

    @question.setter
    def question(self, value: str) -> None:
        if value is None:
            self._question = ""
        elif isinstance(value, str):
            self._question = value.strip()
        else:
            raise TypeError("Question statement must be a string.")

    @property
    def options(self) -> Dict[str, str]:
        """Return a shallow copy of the options dictionary to protect internal state."""
        return dict(self._options)

    @options.setter
    def options(self, value: Dict[str, str]) -> None:
        if not isinstance(value, dict):
            raise TypeError("Options must be provided as a dictionary.")
        cleaned: Dict[str, str] = {}
        for key, text in value.items():
            normalized_key = str(key).strip().upper()
            normalized_text = "" if text is None else str(text).strip()
            cleaned[normalized_key] = normalized_text
        self._options = cleaned

    @property
    def answer(self) -> str:
        """Return the correct option label (e.g., 'A', 'B', 'C', or 'D')."""
        return self._answer

    @answer.setter
    def answer(self, value: Optional[str]) -> None:
        if value is None:
            self._answer = ""
        elif isinstance(value, str):
            self._answer = value.strip().upper()
        else:
            raise TypeError("Answer must be a string.")

    def get_option(self, label: str) -> Optional[str]:
        """Retrieve the text for a specific option label."""
        if not isinstance(label, str):
            return None
        return self._options.get(label.strip().upper())

    def get_correct_option_text(self) -> Optional[str]:
        """Retrieve the text corresponding to the correct answer label."""
        return self.get_option(self._answer)

    def normalized_question_text(self) -> str:
        """
        Return a lowercase, punctuation-free, single-spaced version of the
        question text for reliable duplicate detection.
        """
        collapsed = re.sub(r"[^a-z0-9\s]", " ", self._question.lower())
        return re.sub(r"\s+", " ", collapsed).strip()

    def format_display(self, include_answer: bool = True) -> str:
        """Return a clean human-readable representation of the MCQ."""
        lines = [f"Q{self._id}. {self._question}"]
        for label in VALID_OPTION_LABELS:
            if label in self._options:
                lines.append(f"  {label}. {self._options[label]}")
        # Include any unexpected labels if present (helpful during teacher review)
        for label, text in self._options.items():
            if label not in VALID_OPTION_LABELS:
                lines.append(f"  {label}. {text}")
        if include_answer:
            lines.append(f"Answer: {self._answer or 'N/A'}")
        return "\n".join(lines)

    def to_dict(self) -> Dict[str, object]:
        """Serialize the MCQ into the standardized project dictionary format."""
        ordered_options: Dict[str, str] = {}
        for label in VALID_OPTION_LABELS:
            if label in self._options:
                ordered_options[label] = self._options[label]
        for label, text in self._options.items():
            if label not in ordered_options:
                ordered_options[label] = text

        return {
            "id": self._id,
            "question": self._question,
            "options": ordered_options,
            "answer": self._answer,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, object]) -> "MCQ":
        """Create an MCQ instance from a standardized dictionary."""
        if not isinstance(data, dict):
            raise ValueError("MCQ data must be a dictionary.")
        required_keys = {"id", "question", "options", "answer"}
        missing = required_keys - set(data.keys())
        if missing:
            raise ValueError(f"MCQ dictionary is missing required fields: {sorted(missing)}")

        return cls(
            question_id=int(data["id"]),
            question=str(data["question"]),
            options=dict(data["options"]),
            answer=str(data["answer"]),
        )

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, MCQ):
            return NotImplemented
        return (
            self._id == other._id
            and self._question == other._question
            and self._options == other._options
            and self._answer == other._answer
        )

    def __repr__(self) -> str:
        return (
            f"MCQ(id={self._id!r}, question={self._question!r}, "
            f"options={self._options!r}, answer={self._answer!r})"
        )

    def __str__(self) -> str:
        return self.format_display(include_answer=True)
