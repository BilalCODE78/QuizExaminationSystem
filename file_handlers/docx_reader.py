"""
Microsoft Word (.docx) document reader using python-docx.
Extracts paragraph text cleanly and handles empty or corrupted documents.
"""

from __future__ import annotations

import io
from typing import List

from docx import Document

from file_handlers.base_reader import (
    EmptyFileError,
    FileReader,
    FileReadError,
    FileReadResult,
)


class DOCXReader(FileReader):
    """Concrete FileReader for Word (.docx) files using python-docx."""

    supported_extensions = (".docx",)

    def read_file(self, file_path: str) -> FileReadResult:
        """Extract paragraph text from a .docx file on disk."""
        path = self.validate_file_path(file_path)
        if path.stat().st_size == 0:
            raise EmptyFileError(f"The DOCX file '{path.name}' is empty (0 bytes).")

        try:
            document = Document(str(path))
        except Exception as exc:
            raise FileReadError(
                f"Failed to open DOCX file '{path.name}'. Ensure it is a valid .docx document: {exc}"
            ) from exc

        return self._extract_paragraphs(document, filename=path.name)

    def read_bytes(self, file_bytes: bytes, filename: str) -> FileReadResult:
        """Extract paragraph text from in-memory .docx bytes."""
        self.validate_extension(filename)
        if not file_bytes:
            raise EmptyFileError(f"The DOCX file '{filename}' is empty (0 bytes).")

        try:
            document = Document(io.BytesIO(file_bytes))
        except Exception as exc:
            raise FileReadError(
                f"Failed to open uploaded DOCX '{filename}'. Ensure it is a valid .docx document: {exc}"
            ) from exc

        return self._extract_paragraphs(document, filename=filename)

    @staticmethod
    def _extract_paragraphs(document: Document, filename: str) -> FileReadResult:
        """Extract all non-empty paragraphs while preserving blank line breaks."""
        lines: List[str] = []
        non_empty_count = 0

        for paragraph in document.paragraphs:
            text = paragraph.text.strip()
            if text:
                lines.append(text)
                non_empty_count += 1
            elif lines and lines[-1] != "":
                # Preserve a single blank line between question blocks
                lines.append("")

        if non_empty_count == 0:
            raise EmptyFileError(
                f"The DOCX file '{filename}' contains no readable paragraph text."
            )

        combined_text = "\n".join(lines).strip()
        return FileReadResult(
            text=combined_text,
            filename=filename,
            file_type="DOCX",
            page_count=None,
            warnings=[],
        )
