"""
Abstract base class and shared data structures for document file readers.
Demonstrates OOP Abstraction and provides a common interface for Polymorphism.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional, Tuple


class FileReadError(Exception):
    """Base exception raised when a document cannot be read."""


class UnsupportedFileFormatError(FileReadError):
    """Raised when an uploaded file has an unsupported file extension."""


class EmptyFileError(FileReadError):
    """Raised when a document exists but contains no extractable text."""


class ScannedPDFError(FileReadError):
    """
    Raised when a PDF contains pages (typically scanned images) with no
    selectable text. OCR is intentionally not implemented in this project.
    """


@dataclass
class FileReadResult:
    """Standardized result returned by all FileReader implementations."""

    text: str
    filename: str
    file_type: str
    page_count: Optional[int] = None
    warnings: List[str] = field(default_factory=list)

    @property
    def is_empty(self) -> bool:
        return not self.text or not self.text.strip()


class FileReader(ABC):
    """Abstract base class defining the contract for all question-bank file readers."""

    supported_extensions: Tuple[str, ...] = ()

    def validate_extension(self, filename: str) -> str:
        """Verify that the filename matches one of the reader's supported extensions."""
        ext = Path(filename).suffix.lower()
        if ext not in self.supported_extensions:
            allowed = ", ".join(self.supported_extensions)
            raise UnsupportedFileFormatError(
                f"Unsupported file format '{ext or 'none'}' for {self.__class__.__name__}. "
                f"Expected: {allowed}."
            )
        return ext

    def validate_file_path(self, file_path: str) -> Path:
        """Verify that a file exists on disk and has a supported extension."""
        path = Path(file_path)
        if not path.exists():
            raise FileReadError(f"File not found: '{file_path}'.")
        if not path.is_file():
            raise FileReadError(f"Path is not a readable file: '{file_path}'.")
        self.validate_extension(path.name)
        return path

    @abstractmethod
    def read_file(self, file_path: str) -> FileReadResult:
        """Read and extract text from a file stored on disk."""

    @abstractmethod
    def read_bytes(self, file_bytes: bytes, filename: str) -> FileReadResult:
        """Read and extract text directly from in-memory bytes (e.g., Streamlit upload)."""
