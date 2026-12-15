"""
Validation service for MCQs, question collections, and examination question counts.
Checks completeness, valid option labels, valid answers, malformed structures, and duplicates.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import re
from typing import Dict, List, Optional, Tuple

from models.mcq import MCQ, VALID_OPTION_LABELS


@dataclass
class QuestionValidationResult:
    """Validation result for a single MCQ."""

    question_id: int
    is_valid: bool
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    is_duplicate: bool = False
    duplicate_of_id: Optional[int] = None


@dataclass
class BankValidationReport:
    """Aggregated validation report across an entire collection of MCQs."""

    results: List[QuestionValidationResult]
    valid_mcqs: List[MCQ]
    invalid_mcqs: List[MCQ]

    @property
    def total_count(self) -> int:
        return len(self.results)

    @property
    def valid_count(self) -> int:
        return len(self.valid_mcqs)

    @property
    def invalid_count(self) -> int:
        return len(self.invalid_mcqs)

    @property
    def duplicate_count(self) -> int:
        return sum(1 for r in self.results if r.is_duplicate)

    def get_result_for_id(self, question_id: int) -> Optional[QuestionValidationResult]:
        for result in self.results:
            if result.question_id == question_id:
                return result
        return None


class MCQValidator:
    """Validates individual MCQ objects, MCQ collections, and exam question counts."""

    REQUIRED_OPTIONS = set(VALID_OPTION_LABELS)

    def validate_mcq(
        self,
        mcq: MCQ,
        extra_parse_issues: Optional[List[str]] = None,
    ) -> QuestionValidationResult:
        """Validate a single MCQ for completeness, option structure, and answer validity."""
        errors: List[str] = []
        warnings: List[str] = []

        # 1. Question statement must not be empty or meaningless punctuation
        question_text = mcq.question.strip()
        if not question_text:
            errors.append("Question statement is empty.")
        elif not re.search(r"[A-Za-z0-9]", question_text):
            errors.append("Question statement appears malformed (no alphanumeric characters).")

        # 2. Validate option labels and completeness
        options = mcq.options
        present_labels = set(options.keys())
        invalid_labels = sorted(present_labels - self.REQUIRED_OPTIONS)
        missing_labels = sorted(self.REQUIRED_OPTIONS - present_labels)

        if invalid_labels:
            errors.append(
                f"Invalid option label(s) found: {', '.join(invalid_labels)}. "
                "Only options A, B, C, and D are allowed."
            )

        if missing_labels:
            errors.append(
                f"Missing required option(s): {', '.join(missing_labels)}. "
                "Every MCQ must have four options (A, B, C, D)."
            )

        if len(options) != 4 and not invalid_labels and not missing_labels:
            errors.append(f"Expected 4 options, found {len(options)}.")

        # Check for empty option texts
        empty_option_labels = [
            label for label in VALID_OPTION_LABELS
            if label in options and not options[label].strip()
        ]
        if empty_option_labels:
            errors.append(
                f"Empty text for option(s): {', '.join(empty_option_labels)}."
            )

        # Warn if two options share identical text (non-blocking warning)
        non_empty_values = [
            options[label].strip().lower()
            for label in VALID_OPTION_LABELS
            if label in options and options[label].strip()
        ]
        if len(non_empty_values) != len(set(non_empty_values)):
            warnings.append("Two or more options contain identical text.")

        # 3. Validate correct answer
        answer = mcq.answer.strip().upper()
        if not answer:
            errors.append("Correct answer is missing.")
        elif answer not in self.REQUIRED_OPTIONS:
            errors.append(
                f"Correct answer '{answer}' is invalid. Must be one of: A, B, C, D."
            )
        elif answer not in options or not options[answer].strip():
            errors.append(
                f"Correct answer '{answer}' does not match an available non-empty option."
            )

        # 4. Surface parser diagnostics as warnings if not already captured by errors
        if extra_parse_issues:
            for issue in extra_parse_issues:
                if "No answer line found" in issue and any("Correct answer is missing" in e for e in errors):
                    continue
                if "Could not unambiguously identify" in issue:
                    if issue not in errors:
                        errors.append(issue)
                elif "Duplicate option label" in issue:
                    errors.append(issue)
                else:
                    warnings.append(issue)

        return QuestionValidationResult(
            question_id=mcq.id,
            is_valid=(len(errors) == 0),
            errors=errors,
            warnings=warnings,
        )

    def validate_collection(
        self,
        mcqs: List[MCQ],
        parse_issues_by_id: Optional[Dict[int, List[str]]] = None,
    ) -> BankValidationReport:
        """
        Validate a collection of MCQs, including cross-question duplicate detection.
        The first occurrence of a question is retained; subsequent duplicates are marked invalid.
        """
        results: List[QuestionValidationResult] = []
        valid_mcqs: List[MCQ] = []
        invalid_mcqs: List[MCQ] = []
        seen_normalized_questions: Dict[str, int] = {}

        for mcq in mcqs:
            extra_issues = (
                parse_issues_by_id.get(mcq.id) if parse_issues_by_id else None
            )
            result = self.validate_mcq(mcq, extra_parse_issues=extra_issues)

            normalized_q = mcq.normalized_question_text()
            if normalized_q:
                if normalized_q in seen_normalized_questions:
                    original_id = seen_normalized_questions[normalized_q]
                    result.is_duplicate = True
                    result.duplicate_of_id = original_id
                    result.errors.append(
                        f"Duplicate question detected (matches Question #{original_id})."
                    )
                    result.is_valid = False
                else:
                    seen_normalized_questions[normalized_q] = mcq.id

            results.append(result)
            if result.is_valid:
                valid_mcqs.append(mcq)
            else:
                invalid_mcqs.append(mcq)

        return BankValidationReport(
            results=results,
            valid_mcqs=valid_mcqs,
            invalid_mcqs=invalid_mcqs,
        )

    @staticmethod
    def validate_exam_question_count(
        requested_count: int, available_valid_count: int
    ) -> Tuple[bool, str]:
        """
        Validate the teacher's desired number of questions for a future examination.
        Rules:
        - Available valid questions must be > 0.
        - Requested count must be an integer > 0.
        - Requested count must not exceed available_valid_count.
        """
        if available_valid_count <= 0:
            return (
                False,
                "Cannot configure an examination because there are no valid questions available.",
            )

        if not isinstance(requested_count, int) or isinstance(requested_count, bool):
            return False, "Desired question count must be a whole number."

        if requested_count <= 0:
            return False, "Desired examination question count must be greater than zero."

        if requested_count > available_valid_count:
            return (
                False,
                f"Requested {requested_count} question(s), but only "
                f"{available_valid_count} valid question(s) are available.",
            )

        return (
            True,
            f"Valid examination configuration: {requested_count} of "
            f"{available_valid_count} valid question(s) selected for future randomization.",
        )
