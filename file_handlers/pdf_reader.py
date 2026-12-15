"""
PDF document reader powered by PyMuPDF (fitz).
Extracts selectable text page-by-page without OCR.
"""

from __future__ import annotations

from typing import Any, List

from file_handlers.base_reader import (
    EmptyFileError,
    FileReader,
    FileReadError,
    FileReadResult,
    ScannedPDFError,
)


def _import_pymupdf() -> Any:
    """Import PyMuPDF (fitz) lazily with a clear installation message if missing."""
    try:
        import fitz  # type: ignore
        return fitz
    except ImportError as exc:
        raise FileReadError(
            "PyMuPDF (fitz) is required to read PDF files. "
            "Install dependencies with: pip install -r requirements.txt"
        ) from exc


class PDFReader(FileReader):
    """Concrete FileReader for PDF files with selectable text using PyMuPDF."""

    supported_extensions = (".pdf",)

    def read_file(self, file_path: str) -> FileReadResult:
        """Extract selectable text page-by-page from a PDF file on disk."""
        path = self.validate_file_path(file_path)
        if path.stat().st_size == 0:
            raise EmptyFileError(f"The PDF file '{path.name}' is empty (0 bytes).")

        fitz = _import_pymupdf()
        try:
            with fitz.open(str(path)) as doc:
                return self._extract_from_document(doc, filename=path.name)
        except (EmptyFileError, ScannedPDFError, FileReadError):
            raise
        except Exception as exc:
            raise FileReadError(
                f"Failed to read PDF file '{path.name}': {exc}"
            ) from exc

    def read_bytes(self, file_bytes: bytes, filename: str) -> FileReadResult:
        """Extract selectable text page-by-page from PDF bytes."""
        self.validate_extension(filename)
        if not file_bytes:
            raise EmptyFileError(f"The uploaded PDF file '{filename}' is empty (0 bytes).")

        fitz = _import_pymupdf()
        try:
            with fitz.open(stream=file_bytes, filetype="pdf") as doc:
                return self._extract_from_document(doc, filename=filename)
        except (EmptyFileError, ScannedPDFError, FileReadError):
            raise
        except Exception as exc:
            raise FileReadError(
                f"Failed to read uploaded PDF '{filename}': {exc}"
            ) from exc

    def _extract_from_document(self, doc: Any, filename: str) -> FileReadResult:
        """Shared page-by-page extraction logic for an open PyMuPDF document."""
        if getattr(doc, "is_encrypted", False):
            raise FileReadError(
                f"The PDF file '{filename}' is password-protected and cannot be read."
            )

        page_count = len(doc)
        if page_count == 0:
            raise EmptyFileError(f"The PDF file '{filename}' contains no pages.")

        extracted_pages: List[str] = []
        pages_without_text: List[int] = []
        has_embedded_images = False

        for page_index in range(page_count):
            page = doc[page_index]
            page_text = (page.get_text("text") or "").strip()

            # Check whether this page has embedded images (useful to detect scanned PDFs)
            if not page_text and hasattr(page, "get_images"):
                try:
                    if page.get_images(full=True):
                        has_embedded_images = True
                except Exception:
                    pass

            if page_text:
                extracted_pages.append(page_text)
            else:
                pages_without_text.append(page_index + 1)

        if not extracted_pages:
            if has_embedded_images:
                raise ScannedPDFError(
                    f"No selectable text was found in '{filename}'. This PDF appears to be "
                    "a scanned or image-based document. OCR is not supported; please upload "
                    "a PDF with selectable text, or convert it to TXT/DOCX."
                )
            raise ScannedPDFError(
                f"No selectable text could be extracted from '{filename}' "
                f"({page_count} page(s) checked). Please verify that the PDF is not blank "
                "or scanned (OCR is not supported)."
            )

        warnings: List[str] = []
        if pages_without_text:
            page_list = ", ".join(str(p) for p in pages_without_text)
            warnings.append(
                f"No selectable text was found on page(s): {page_list}. "
                "Those page(s) may be blank or scanned images (OCR is not enabled)."
            )

        combined_text = "\n\n".join(extracted_pages)
        return FileReadResult(
            text=combined_text,
            filename=filename,
            file_type="PDF",
            page_count=page_count,
            warnings=warnings,
        )
