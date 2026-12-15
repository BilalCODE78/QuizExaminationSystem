"""
Plain text (.txt) document reader using Python's built-in file handling.
Supports UTF-8 text (including UTF-8 with BOM).
"""

from __future__ import annotations

from file_handlers.base_reader import (
    EmptyFileError,
    FileReader,
    FileReadError,
    FileReadResult,
)


class TXTReader(FileReader):
    """Concrete FileReader for UTF-8 plain text files."""

    supported_extensions = (".txt",)

    def read_file(self, file_path: str) -> FileReadResult:
        """Read UTF-8 text from a .txt file on disk."""
        path = self.validate_file_path(file_path)
        try:
            text = path.read_text(encoding="utf-8-sig")
        except UnicodeDecodeError as exc:
            raise FileReadError(
                f"Failed to decode '{path.name}' as UTF-8 text. "
                "Please save the file using UTF-8 encoding and try again."
            ) from exc
        except OSError as exc:
            raise FileReadError(f"Could not read TXT file '{path.name}': {exc}") from exc

        return self._build_result(text=text, filename=path.name)

    def read_bytes(self, file_bytes: bytes, filename: str) -> FileReadResult:
        """Decode UTF-8 text from in-memory bytes."""
        self.validate_extension(filename)
        if not file_bytes:
            raise EmptyFileError(f"The TXT file '{filename}' is empty (0 bytes).")

        try:
            text = file_bytes.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise FileReadError(
                f"Failed to decode '{filename}' as UTF-8 text. "
                "Please ensure the file is saved with UTF-8 encoding."
            ) from exc

        return self._build_result(text=text, filename=filename)

    @staticmethod
    def _build_result(text: str, filename: str) -> FileReadResult:
        normalized_text = text.replace("\r\n", "\n").replace("\r", "\n").strip()
        if not normalized_text:
            raise EmptyFileError(f"The TXT file '{filename}' contains no text.")

        return FileReadResult(
            text=normalized_text,
            filename=filename,
            file_type="TXT",
            page_count=None,
            warnings=[],
        )
