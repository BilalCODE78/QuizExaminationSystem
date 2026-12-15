"""
Flexible MCQ Parser capable of extracting multiple-choice questions from
varied teacher document layouts without guessing missing answers or inventing options.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import re
from typing import Dict, List, Optional, Tuple

from models.mcq import MCQ


@dataclass
class ParsedMCQItem:
    """
    Wraps a parsed MCQ together with its original raw text and parser diagnostics.
    Preserves malformed or incomplete questions so teachers can review and fix them.
    """

    mcq: MCQ
    raw_text: str
    block_index: int
    parse_issues: List[str] = field(default_factory=list)


class MCQParser:
    """
    Parses extracted plain text from PDF, TXT, or DOCX documents into ParsedMCQItem objects.

    Supported formatting variations include:
    - Question numbering: 'Q1.', 'Q.1', 'Q1)', 'Q 1:', '1.', '1)', '(1)', 'Question 1:', 'Question 1.'
    - Option labels: 'A.', 'A)', '(A)', 'a.', 'a)', '(a)', 'A:', 'A -' (single-line or multi-column)
    - Answer labels: 'Answer: B', 'Correct Answer: B', 'Ans: B', 'Ans. B', 'Correct Option: B', 'Key: B'
    """

    # Matches the beginning of a numbered question on its own line.
    QUESTION_START_PATTERN = re.compile(
        r"^\s*(?:"
        r"(?:question|ques)\s*#?\s*(\d+)\s*[:.\)\-]\s*"
        r"|q\s*\.?\s*(\d+)\s*[:.\)\-]?\s+"
        r"|q\s*\.?\s*(\d+)\s*[:.\)\-]\s*"
        r"|\((\d+)\)\s+"
        r"|(\d+)\s*[.\)]\s+"
        r")(.*)$",
        re.IGNORECASE,
    )

    # Matches an option line such as 'A. text', 'A) text', '(A) text', 'a. text', 'A: text', 'A - text'.
    # Captures A-F so extra invalid options (e.g., E) are detected rather than merged into D.
    OPTION_LINE_PATTERN = re.compile(
        r"^\s*(?:"
        r"\(([A-Fa-f])\)"
        r"|([A-Fa-f])\s*[.\):]"
        r"|([A-Fa-f])\s+-\s+"
        r")\s*(.*)$"
    )

    # Splits multiple options placed on the same line separated by 2+ spaces or a tab.
    INLINE_OPTION_SPLIT_PATTERN = re.compile(
        r"(?:\t|\s{2,})(?=(?:\([A-Fa-f]\)|[A-Fa-f][.\):])\s+\S)"
    )

    # Matches answer indicator lines.
    ANSWER_LINE_PATTERN = re.compile(
        r"^\s*(?:correct\s+answer|correct\s+ans(?:wer)?|correct\s+option|answer\s+key|answer|ans|key)"
        r"\s*[:.\)\-=]?\s*(.*)$",
        re.IGNORECASE,
    )

    # Extracts an explicit single option letter from the answer value (e.g., 'B', '(B)', 'B) Python', 'B. Python').
    ANSWER_LETTER_PATTERN = re.compile(
        r"^\s*\(?([A-Za-z])\)?(?:\s*$|\s*[.\):\-]\s*.*$)"
    )

    def parse(self, raw_text: str) -> List[ParsedMCQItem]:
        """
        Parse raw document text into a list of ParsedMCQItem objects.
        Never invents missing options or guesses missing answers.
        """
        if not raw_text or not raw_text.strip():
            return []

        normalized = raw_text.replace("\r\n", "\n").replace("\r", "\n")
        blocks = self._split_into_question_blocks(normalized)

        parsed_items: List[ParsedMCQItem] = []
        for idx, block_lines in enumerate(blocks, start=1):
            item = self._parse_block(block_lines=block_lines, block_index=idx)
            if item is not None:
                parsed_items.append(item)

        return parsed_items

    def _split_into_question_blocks(self, text: str) -> List[List[str]]:
        """
        Split document text into candidate question blocks.
        Prefers explicit question numbering; falls back to blank-line splitting
        only when no numbered questions exist at all.
        """
        lines = text.split("\n")
        question_start_indices: List[int] = []

        for idx, line in enumerate(lines):
            stripped = line.strip()
            if not stripped:
                continue
            # Do not mistake an answer line or option line for a question header.
            if self.ANSWER_LINE_PATTERN.match(stripped) or self.OPTION_LINE_PATTERN.match(stripped):
                continue
            if self.QUESTION_START_PATTERN.match(stripped):
                question_start_indices.append(idx)

        if question_start_indices:
            blocks: List[List[str]] = []
            for pos, start_idx in enumerate(question_start_indices):
                end_idx = (
                    question_start_indices[pos + 1]
                    if pos + 1 < len(question_start_indices)
                    else len(lines)
                )
                block = [ln for ln in lines[start_idx:end_idx] if ln.strip() != ""]
                if block:
                    blocks.append(block)
            return blocks

        # Fallback: split by blank lines if a teacher omitted question numbers
        raw_paragraphs = re.split(r"\n\s*\n+", text.strip())
        fallback_blocks: List[List[str]] = []
        for para in raw_paragraphs:
            para_lines = [ln for ln in para.split("\n") if ln.strip()]
            if not para_lines:
                continue
            has_options_or_answer = any(
                self.OPTION_LINE_PATTERN.match(ln) or self.ANSWER_LINE_PATTERN.match(ln)
                for ln in para_lines
            )
            if has_options_or_answer or len(para_lines) >= 2:
                fallback_blocks.append(para_lines)
        return fallback_blocks

    def _parse_block(self, block_lines: List[str], block_index: int) -> Optional[ParsedMCQItem]:
        """Parse a single question block into a ParsedMCQItem."""
        raw_block = "\n".join(block_lines).strip()
        if not raw_block:
            return None

        question_parts: List[str] = []
        options: Dict[str, str] = {}
        answer_value: str = ""
        parse_issues: List[str] = []

        current_option_label: Optional[str] = None
        seen_options = False
        seen_answer = False

        # Expand any lines that contain inline multi-column options (e.g., "A) foo   B) bar")
        expanded_lines = self._expand_inline_options(block_lines)

        for line_idx, line in enumerate(expanded_lines):
            stripped = line.strip()
            if not stripped:
                continue

            # 1. First line: strip question number prefix if present
            if line_idx == 0:
                q_match = self.QUESTION_START_PATTERN.match(stripped)
                if q_match:
                    remainder = (q_match.group(6) or "").strip()
                    if remainder:
                        question_parts.append(remainder)
                    continue

            # 2. Check for an answer line
            ans_match = self.ANSWER_LINE_PATTERN.match(stripped)
            if ans_match:
                raw_answer_field = ans_match.group(1).strip()
                extracted_ans, ans_issue = self._extract_answer_label(raw_answer_field, stripped)
                if seen_answer:
                    parse_issues.append(
                        f"Multiple answer lines detected in question block #{block_index}."
                    )
                answer_value = extracted_ans
                if ans_issue:
                    parse_issues.append(ans_issue)
                seen_answer = True
                current_option_label = None
                continue

            # 3. Check for an option line
            opt_match = self.OPTION_LINE_PATTERN.match(stripped)
            if opt_match and not seen_answer:
                label = (opt_match.group(1) or opt_match.group(2) or opt_match.group(3)).upper()
                opt_text = (opt_match.group(4) or "").strip()

                if label in options:
                    parse_issues.append(
                        f"Duplicate option label '{label}' encountered in question block #{block_index}."
                    )
                options[label] = opt_text
                current_option_label = label
                seen_options = True
                continue

            # 4. Continuation line handling
            if not seen_options and not seen_answer:
                question_parts.append(stripped)
            elif current_option_label is not None and not seen_answer:
                existing = options.get(current_option_label, "")
                options[current_option_label] = f"{existing} {stripped}".strip()
            else:
                parse_issues.append(
                    f"Unrecognized trailing text after answer line: '{stripped}'."
                )

        question_text = " ".join(question_parts).strip()

        if not seen_answer:
            parse_issues.append(
                "No answer line found. Please review and specify the correct answer."
            )

        mcq = MCQ(
            question_id=block_index,
            question=question_text,
            options=options,
            answer=answer_value,
        )

        return ParsedMCQItem(
            mcq=mcq,
            raw_text=raw_block,
            block_index=block_index,
            parse_issues=parse_issues,
        )

    def _expand_inline_options(self, lines: List[str]) -> List[str]:
        """Split lines that pack multiple options side-by-side (e.g., 'A. X   B. Y')."""
        expanded: List[str] = []
        for line in lines:
            stripped = line.strip()
            if self.OPTION_LINE_PATTERN.match(stripped):
                parts = self.INLINE_OPTION_SPLIT_PATTERN.split(stripped)
                expanded.extend(part.strip() for part in parts if part.strip())
            else:
                expanded.append(stripped)
        return expanded

    def _extract_answer_label(
        self, raw_answer_field: str, full_line: str
    ) -> Tuple[str, Optional[str]]:
        """
        Extract an explicit option letter from an answer line without guessing.
        Returns (extracted_label, optional_issue_message).
        """
        if not raw_answer_field:
            return "", f"Answer line is empty: '{full_line}'."

        match = self.ANSWER_LETTER_PATTERN.match(raw_answer_field)
        if match:
            return match.group(1).upper(), None

        # Do not guess answers when the line doesn't clearly specify an option letter.
        return "", (
            f"Could not unambiguously identify an option letter (A-D) from '{full_line}'. "
            "Please select the correct answer manually during review."
        )
