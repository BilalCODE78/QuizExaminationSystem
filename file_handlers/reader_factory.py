"""
Factory for selecting the appropriate FileReader subclass based on file extension.
Demonstrates Polymorphism: callers interact with the FileReader base interface.
"""

from __future__ import annotations

from pathlib import Path
from typing import Dict, Tuple, Type

from file_handlers.base_reader import FileReader, UnsupportedFileFormatError
from file_handlers.docx_reader import DOCXReader
from file_handlers.pdf_reader import PDFReader
from file_handlers.txt_reader import TXTReader


class FileReaderFactory:
    """Selects and instantiates the matching FileReader for supported file formats."""

    _READER_MAP: Dict[str, Type[FileReader]] = {
        ".pdf": PDFReader,
        ".txt": TXTReader,
        ".docx": DOCXReader,
    }

    @classmethod
    def supported_extensions(cls) -> Tuple[str, ...]:
        """Return all supported file extensions."""
        return tuple(cls._READER_MAP.keys())

    @classmethod
    def get_reader(cls, filename: str) -> FileReader:
        """Return an appropriate FileReader instance for the given filename."""
        ext = Path(filename).suffix.lower()
        reader_cls = cls._READER_MAP.get(ext)
        if reader_cls is None:
            supported = ", ".join(cls.supported_extensions())
            raise UnsupportedFileFormatError(
                f"Unsupported file type '{ext or 'unknown'}' for '{filename}'. "
                f"Supported formats are: {supported}."
            )
        return reader_cls()
