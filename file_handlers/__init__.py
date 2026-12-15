"""File handling package supporting PDF, TXT, and DOCX question banks."""

from file_handlers.base_reader import (
    EmptyFileError,
    FileReader,
    FileReadError,
    FileReadResult,
    ScannedPDFError,
    UnsupportedFileFormatError,
)
from file_handlers.docx_reader import DOCXReader
from file_handlers.pdf_reader import PDFReader
from file_handlers.reader_factory import FileReaderFactory
from file_handlers.txt_reader import TXTReader

__all__ = [
    "FileReader",
    "FileReadResult",
    "FileReadError",
    "EmptyFileError",
    "ScannedPDFError",
    "UnsupportedFileFormatError",
    "PDFReader",
    "TXTReader",
    "DOCXReader",
    "FileReaderFactory",
]
