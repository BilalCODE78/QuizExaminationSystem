"""Automated tests for PDF, TXT, DOCX readers, factory polymorphism, and error handling."""

from __future__ import annotations

import importlib.util
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from docx import Document

from file_handlers.base_reader import (
    EmptyFileError,
    FileReadError,
    ScannedPDFError,
    UnsupportedFileFormatError,
)
from file_handlers.docx_reader import DOCXReader
from file_handlers.pdf_reader import PDFReader
from file_handlers.reader_factory import FileReaderFactory
from file_handlers.txt_reader import TXTReader

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SAMPLE_DIR = PROJECT_ROOT / "sample_files"
PYMUPDF_INSTALLED = importlib.util.find_spec("fitz") is not None


class _FakePage:
    """Minimal stand-in for a PyMuPDF page used in unit tests."""

    def __init__(self, text: str, images: list | None = None) -> None:
        self._text = text
        self._images = images or []

    def get_text(self, mode: str = "text") -> str:
        return self._text

    def get_images(self, full: bool = True) -> list:
        return self._images


class _FakePDFDocument:
    """Minimal context-manager stand-in for a PyMuPDF document."""

    def __init__(self, pages: list[_FakePage], is_encrypted: bool = False) -> None:
        self._pages = pages
        self.is_encrypted = is_encrypted

    def __len__(self) -> int:
        return len(self._pages)

    def __getitem__(self, index: int) -> _FakePage:
        return self._pages[index]

    def __enter__(self) -> "_FakePDFDocument":
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        return None


class _FakeFitzModule:
    def __init__(self, doc_to_return=None, error_to_raise=None) -> None:
        self._doc = doc_to_return
        self._error = error_to_raise

    def open(self, *args, **kwargs):
        if self._error:
            raise self._error
        return self._doc


class TestFileReaderFactory(unittest.TestCase):
    def test_factory_returns_correct_subclass(self) -> None:
        self.assertIsInstance(FileReaderFactory.get_reader("exam.pdf"), PDFReader)
        self.assertIsInstance(FileReaderFactory.get_reader("exam.TXT"), TXTReader)
        self.assertIsInstance(FileReaderFactory.get_reader("exam.docx"), DOCXReader)

    def test_factory_rejects_unsupported_formats(self) -> None:
        for bad_name in ["questions.csv", "slides.pptx", "image.png", "legacy.doc", "noext"]:
            with self.assertRaises(UnsupportedFileFormatError):
                FileReaderFactory.get_reader(bad_name)


class TestTXTReader(unittest.TestCase):
    def setUp(self) -> None:
        self.reader = TXTReader()

    def test_read_valid_sample_txt(self) -> None:
        result = self.reader.read_file(str(SAMPLE_DIR / "sample_questions.txt"))
        self.assertEqual(result.file_type, "TXT")
        self.assertFalse(result.is_empty)
        self.assertIn("Which language is commonly used for AI development?", result.text)

    def test_read_utf8_with_bom_and_unicode_bytes(self) -> None:
        payload = "\ufeffQ1. What is the value of π (pi)?\nA. 2.14\nB. 3.14\nC. 4.14\nD. 5.14\nAnswer: B"
        result = self.reader.read_bytes(payload.encode("utf-8"), "unicode.txt")
        self.assertIn("π (pi)", result.text)

    def test_empty_txt_raises_empty_file_error(self) -> None:
        with self.assertRaises(EmptyFileError):
            self.reader.read_bytes(b"", "empty.txt")
        with self.assertRaises(EmptyFileError):
            self.reader.read_bytes(b"   \n\t  ", "blank.txt")

    def test_invalid_utf8_raises_file_read_error(self) -> None:
        with self.assertRaises(FileReadError):
            self.reader.read_bytes(b"\xff\xfe\x00\x80", "broken.txt")

    def test_missing_file_raises_file_read_error(self) -> None:
        with self.assertRaises(FileReadError):
            self.reader.read_file("nonexistent_file.txt")


class TestDOCXReader(unittest.TestCase):
    def setUp(self) -> None:
        self.reader = DOCXReader()

    def test_read_valid_sample_docx_file_and_bytes(self) -> None:
        docx_path = SAMPLE_DIR / "sample_questions.docx"
        result_disk = self.reader.read_file(str(docx_path))
        self.assertEqual(result_disk.file_type, "DOCX")
        self.assertIn("Encapsulation", result_disk.text)

        result_mem = self.reader.read_bytes(docx_path.read_bytes(), docx_path.name)
        self.assertEqual(result_disk.text, result_mem.text)

    def test_empty_docx_raises_empty_file_error(self) -> None:
        buf = io.BytesIO()
        doc = Document()
        doc.add_paragraph("   ")
        doc.save(buf)

        with self.assertRaises(EmptyFileError):
            self.reader.read_bytes(buf.getvalue(), "empty.docx")

    def test_corrupted_docx_raises_file_read_error(self) -> None:
        with self.assertRaises(FileReadError):
            self.reader.read_bytes(b"this is not a valid zip/docx file", "corrupted.docx")


class TestPDFReaderUnit(unittest.TestCase):
    """Unit tests verifying PDFReader page-by-page extraction and edge cases."""

    def setUp(self) -> None:
        self.reader = PDFReader()

    def test_valid_multipage_pdf_extraction(self) -> None:
        fake_doc = _FakePDFDocument([
            _FakePage("Question 1: First page text\n(A) 1\n(B) 2\n(C) 3\n(D) 4\nAns: A"),
            _FakePage("Question 2: Second page text\n(A) 1\n(B) 2\n(C) 3\n(D) 4\nAns: B"),
        ])
        with patch("file_handlers.pdf_reader._import_pymupdf", return_value=_FakeFitzModule(fake_doc)):
            result = self.reader.read_bytes(b"%PDF-1.4 mock", "sample.pdf")

        self.assertEqual(result.file_type, "PDF")
        self.assertEqual(result.page_count, 2)
        self.assertEqual(result.warnings, [])
        self.assertIn("First page text", result.text)
        self.assertIn("Second page text", result.text)

    def test_scanned_pdf_with_images_and_no_text_raises_scanned_error(self) -> None:
        scanned_doc = _FakePDFDocument([
            _FakePage("", images=[("img1",)]),
            _FakePage("   ", images=[("img2",)]),
        ])
        with patch("file_handlers.pdf_reader._import_pymupdf", return_value=_FakeFitzModule(scanned_doc)):
            with self.assertRaises(ScannedPDFError) as ctx:
                self.reader.read_bytes(b"%PDF-1.4 scanned", "scanned.pdf")
        self.assertIn("OCR is not supported", str(ctx.exception))

    def test_partial_blank_page_adds_warning(self) -> None:
        mixed_doc = _FakePDFDocument([
            _FakePage("", images=[("cover_img",)]),
            _FakePage("Q1. Selectable text on page 2"),
        ])
        with patch("file_handlers.pdf_reader._import_pymupdf", return_value=_FakeFitzModule(mixed_doc)):
            result = self.reader.read_bytes(b"%PDF-1.4 mixed", "mixed.pdf")

        self.assertIn("Selectable text on page 2", result.text)
        self.assertEqual(len(result.warnings), 1)
        self.assertIn("page(s): 1", result.warnings[0])

    def test_empty_pdf_bytes_and_zero_pages(self) -> None:
        with self.assertRaises(EmptyFileError):
            self.reader.read_bytes(b"", "empty.pdf")

        zero_page_doc = _FakePDFDocument([])
        with patch("file_handlers.pdf_reader._import_pymupdf", return_value=_FakeFitzModule(zero_page_doc)):
            with self.assertRaises(EmptyFileError):
                self.reader.read_bytes(b"%PDF-1.4 empty", "empty_pages.pdf")

    def test_encrypted_and_corrupted_pdf_raise_file_read_error(self) -> None:
        encrypted_doc = _FakePDFDocument([_FakePage("secret")], is_encrypted=True)
        with patch("file_handlers.pdf_reader._import_pymupdf", return_value=_FakeFitzModule(encrypted_doc)):
            with self.assertRaises(FileReadError):
                self.reader.read_bytes(b"%PDF-1.4 encrypted", "locked.pdf")

        with patch(
            "file_handlers.pdf_reader._import_pymupdf",
            return_value=_FakeFitzModule(error_to_raise=RuntimeError("corrupt xref")),
        ):
            with self.assertRaises(FileReadError):
                self.reader.read_bytes(b"not a pdf", "broken.pdf")

    @unittest.skipUnless(PYMUPDF_INSTALLED, "PyMuPDF (fitz) is not installed in this environment.")
    def test_real_pymupdf_sample_pdf_integration(self) -> None:
        result = self.reader.read_file(str(SAMPLE_DIR / "sample_questions.pdf"))
        self.assertEqual(result.file_type, "PDF")
        self.assertEqual(result.page_count, 2)
        self.assertIn("Question 1:", result.text)
        self.assertIn("Question 8:", result.text)


if __name__ == "__main__":
    unittest.main()
