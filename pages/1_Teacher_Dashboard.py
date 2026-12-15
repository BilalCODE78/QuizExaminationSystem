"""
Streamlit Teacher Dashboard (Week 2).
Allows teachers to upload PDF/TXT/DOCX question banks, extract MCQs, preview and
review valid/invalid items, edit or remove questions, configure the desired future
examination question count, and save validated banks to data/question_banks.json.
"""

from __future__ import annotations

from pathlib import Path
import sys
from typing import List, Optional

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import streamlit as st

from file_handlers.base_reader import (
    EmptyFileError,
    FileReadError,
    ScannedPDFError,
    UnsupportedFileFormatError,
)
from models.mcq import VALID_OPTION_LABELS
from services.bank_service import QuestionBankService
from services.mcq_parser import ParsedMCQItem
from services.validation import BankValidationReport, MCQValidator
from storage.json_storage import CorruptedStorageError, JSONStorage, StorageError


STORAGE_PATH = str(PROJECT_ROOT / "data" / "question_banks.json")


def _init_session_state() -> None:
    """Initialize Streamlit session state keys used by the dashboard."""
    defaults = {
        "extracted_items": [],
        "active_filename": None,
        "active_file_type": None,
        "active_page_count": None,
        "extraction_warnings": [],
        "extraction_status": None,
        "bank_title_input": "",
        "save_confirmation": None,
    }
    for key, default_value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = default_value


def _get_service() -> QuestionBankService:
    return QuestionBankService(storage=JSONStorage(STORAGE_PATH))


def _render_formatting_help() -> None:
    with st.expander("Supported MCQ Formatting Examples", expanded=False):
        st.markdown(
            """
            The flexible parser supports standard variations across teachers' documents:

            - **Question numbering:** `Q1.`, `1.`, `1)`, `(1)`, `Q.1`, `Question 1:`
            - **Option labels:** `A.`, `A)`, `(A)`, `a.`, `a)`, `(a)` (one per line or side-by-side)
            - **Answer markers:** `Answer: B`, `Correct Answer: B`, `Ans: B`, `Key: B`

            **Important Rules:**
            - Uploaded documents must contain **selectable text** (PDF OCR is not enabled).
            - The parser never guesses missing answers or invents missing options.
            - Incomplete, malformed, or duplicate questions are flagged for your review below.
            """
        )


def _render_upload_section(service: QuestionBankService) -> None:
    st.header("1. Upload & Extract Question Bank")
    st.write(
        "Supported file formats: **PDF** (selectable text only), **TXT** (UTF-8), "
        "and **DOCX** (Microsoft Word paragraphs)."
    )
    _render_formatting_help()

    uploaded_files = st.file_uploader(
        "Upload one or more question bank files",
        type=["pdf", "txt", "docx"],
        accept_multiple_files=True,
        help="Upload PDF, TXT, or DOCX files containing multiple-choice questions.",
    )

    if not uploaded_files:
        st.info("Upload a PDF, TXT, or DOCX question bank above to begin extraction.")
        return

    file_map = {f.name: f for f in uploaded_files}
    selected_name = st.selectbox(
        "Select an uploaded file to process",
        options=list(file_map.keys()),
    )
    selected_file = file_map[selected_name]
    file_size_kb = len(selected_file.getvalue()) / 1024.0

    info_col1, info_col2, info_col3 = st.columns(3)
    info_col1.write(f"**Selected File:** `{selected_file.name}`")
    info_col2.write(f"**Format:** `{Path(selected_file.name).suffix.upper().lstrip('.')}`")
    info_col3.write(f"**File Size:** `{file_size_kb:.1f} KB`")

    if st.button("Extract MCQs", type="primary"):
        st.session_state["save_confirmation"] = None
        try:
            outcome = service.extract_from_uploaded_bytes(
                file_bytes=selected_file.getvalue(),
                filename=selected_file.name,
            )
            st.session_state["extracted_items"] = outcome.items
            st.session_state["active_filename"] = outcome.read_result.filename
            st.session_state["active_file_type"] = outcome.read_result.file_type
            st.session_state["active_page_count"] = outcome.read_result.page_count
            st.session_state["extraction_warnings"] = outcome.warnings
            st.session_state["bank_title_input"] = (
                Path(selected_file.name).stem.replace("_", " ").replace("-", " ").title()
            )
            st.session_state["extraction_status"] = (
                "success",
                f"Extraction completed for '{selected_file.name}'. "
                f"Found {outcome.validation_report.total_count} question block(s): "
                f"{outcome.validation_report.valid_count} valid, "
                f"{outcome.validation_report.invalid_count} invalid.",
            )
        except ScannedPDFError as exc:
            st.session_state["extracted_items"] = []
            st.session_state["extraction_warnings"] = []
            st.session_state["extraction_status"] = ("warning", str(exc))
        except (EmptyFileError, UnsupportedFileFormatError, FileReadError) as exc:
            st.session_state["extracted_items"] = []
            st.session_state["extraction_warnings"] = []
            st.session_state["extraction_status"] = ("error", str(exc))

    # Show current extraction status & warnings
    status = st.session_state.get("extraction_status")
    if status:
        level, message = status
        if level == "success":
            st.success(message)
        elif level == "warning":
            st.warning(message)
        else:
            st.error(message)

    for warning_msg in st.session_state.get("extraction_warnings", []):
        st.warning(warning_msg)


def _render_review_and_edit_section(
    service: QuestionBankService,
    items: List[ParsedMCQItem],
    report: BankValidationReport,
) -> None:
    st.header("2. Review, Validate & Edit Extracted MCQs")

    active_file = st.session_state.get("active_filename", "Unknown file")
    page_count = st.session_state.get("active_page_count")
    meta_text = f"Active File: `{active_file}` ({st.session_state.get('active_file_type', '')})"
    if page_count is not None:
        meta_text += f" | Pages: {page_count}"
    st.caption(meta_text)

    # Metrics row
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Total Extracted", report.total_count)
    m2.metric("Valid MCQs", report.valid_count)
    m3.metric("Invalid MCQs", report.invalid_count)
    m4.metric("Duplicates", report.duplicate_count)

    # Filter & bulk action bar
    filter_col, action_col = st.columns([3, 1])
    with filter_col:
        view_filter = st.radio(
            "Filter questions",
            options=["All", "Valid Only", "Invalid Only"],
            horizontal=True,
        )
    with action_col:
        if report.invalid_count > 0:
            if st.button("Remove All Invalid", use_container_width=True):
                remaining, _ = service.remove_all_invalid(items)
                st.session_state["extracted_items"] = remaining
                st.rerun()

    # Build filtered list while keeping original item references
    filtered_items: List[ParsedMCQItem] = []
    for item in items:
        res = report.get_result_for_id(item.mcq.id)
        if res is None:
            continue
        if view_filter == "Valid Only" and not res.is_valid:
            continue
        if view_filter == "Invalid Only" and res.is_valid:
            continue
        filtered_items.append(item)

    if not filtered_items:
        st.info(f"No questions match the '{view_filter}' filter.")
        return

    for item in filtered_items:
        mcq = item.mcq
        res = report.get_result_for_id(mcq.id)
        is_valid = res.is_valid if res else False
        status_label = "VALID" if is_valid else "INVALID"

        with st.container(border=True):
            header_left, header_right = st.columns([5, 1])
            with header_left:
                if is_valid:
                    st.markdown(f"**Question #{mcq.id}** — :green[{status_label}]")
                else:
                    st.markdown(f"**Question #{mcq.id}** — :red[{status_label}]")
            with header_right:
                if st.button(
                    "Remove",
                    key=f"remove_q_{mcq.id}",
                    use_container_width=True,
                ):
                    remaining, _ = service.remove_item(items, mcq.id)
                    st.session_state["extracted_items"] = remaining
                    st.rerun()

            # Clean read-only preview of extracted MCQ
            st.write(mcq.question if mcq.question else "_(Empty question statement)_")
            opts = mcq.options
            opt_col1, opt_col2 = st.columns(2)
            for idx, label in enumerate(VALID_OPTION_LABELS):
                opt_text = opts.get(label, "")
                display_val = opt_text if opt_text else "_(Missing)_"
                target_col = opt_col1 if idx % 2 == 0 else opt_col2
                if mcq.answer == label and opt_text:
                    target_col.markdown(f"- **{label}.** {display_val} **(Correct)**")
                else:
                    target_col.markdown(f"- **{label}.** {display_val}")

            # Show any unexpected option labels if the parser encountered them
            extra_labels = [k for k in opts if k not in VALID_OPTION_LABELS]
            if extra_labels:
                st.caption(
                    "Unexpected option label(s) detected: "
                    + ", ".join(f"{k}: {opts[k]}" for k in extra_labels)
                )

            st.caption(f"Identified Correct Answer: **{mcq.answer or 'Not Specified'}**")

            # Display validation errors & warnings
            if res and res.errors:
                for err in res.errors:
                    st.error(err)
            if res and res.warnings:
                for warn in res.warnings:
                    st.warning(warn)

            # Original extracted block text for transparency
            with st.expander("View Original Extracted Text", expanded=False):
                st.code(item.raw_text, language="text")

            # Editing controls
            with st.expander(
                "Edit Question",
                expanded=(not is_valid),
            ):
                with st.form(key=f"edit_form_{mcq.id}"):
                    new_question = st.text_area(
                        "Question Statement",
                        value=mcq.question,
                        height=80,
                    )
                    e_col1, e_col2 = st.columns(2)
                    new_opt_a = e_col1.text_input("Option A", value=opts.get("A", ""))
                    new_opt_b = e_col2.text_input("Option B", value=opts.get("B", ""))
                    new_opt_c = e_col1.text_input("Option C", value=opts.get("C", ""))
                    new_opt_d = e_col2.text_input("Option D", value=opts.get("D", ""))

                    answer_choices = ["", "A", "B", "C", "D"]
                    current_answer = mcq.answer if mcq.answer in answer_choices else ""
                    new_answer = st.selectbox(
                        "Correct Answer",
                        options=answer_choices,
                        index=answer_choices.index(current_answer),
                    )

                    submitted = st.form_submit_button("Update Question")
                    if submitted:
                        service.update_item(
                            items=items,
                            question_id=mcq.id,
                            question=new_question,
                            options={
                                "A": new_opt_a,
                                "B": new_opt_b,
                                "C": new_opt_c,
                                "D": new_opt_d,
                            },
                            answer=new_answer,
                        )
                        st.rerun()


def _render_save_and_exam_config_section(
    service: QuestionBankService,
    items: List[ParsedMCQItem],
    report: BankValidationReport,
) -> None:
    st.header("3. Examination Question Count & Save Question Bank")

    if report.invalid_count > 0:
        st.info(
            f"Note: {report.invalid_count} invalid question(s) remain in the review list. "
            "Only valid questions will be saved into the question bank."
        )

    col_title, col_count = st.columns([2, 1])
    with col_title:
        bank_title = st.text_input(
            "Question Bank Title",
            value=st.session_state.get("bank_title_input", ""),
            placeholder="e.g., CS101 Midterm Question Bank",
        )
    with col_count:
        default_count = report.valid_count if report.valid_count > 0 else 0
        desired_count = st.number_input(
            "Desired Questions for Future Examination",
            min_value=0,
            value=default_count,
            step=1,
            help=(
                "Specify how many questions should be randomly selected in Week 3. "
                "Must be greater than 0 and not exceed the available valid question count."
            ),
        )

    is_count_valid, count_message = MCQValidator.validate_exam_question_count(
        requested_count=int(desired_count),
        available_valid_count=report.valid_count,
    )

    if is_count_valid:
        st.success(count_message)
    else:
        st.error(count_message)

    can_save = (
        report.valid_count > 0
        and is_count_valid
        and bool(bank_title.strip())
    )
    if not bank_title.strip():
        st.warning("Please enter a Question Bank Title before saving.")

    if st.button(
        "Save Validated Question Bank",
        type="primary",
        disabled=not can_save,
    ):
        try:
            saved_bank, _ = service.save_validated_question_bank(
                title=bank_title.strip(),
                source_filename=st.session_state.get("active_filename") or "uploaded_file",
                items=items,
                desired_exam_question_count=int(desired_count),
            )
            st.session_state["save_confirmation"] = (
                f"Question bank '{saved_bank.title}' saved successfully! "
                f"Bank ID: {saved_bank.bank_id} | "
                f"Valid Questions Stored: {saved_bank.total_questions} | "
                f"Planned Exam Questions: {saved_bank.desired_exam_question_count}."
            )
            st.rerun()
        except (ValueError, StorageError) as exc:
            st.error(f"Could not save question bank: {exc}")

    if st.session_state.get("save_confirmation"):
        st.success(st.session_state["save_confirmation"])


def _render_saved_banks_section(service: QuestionBankService) -> None:
    st.header("4. Saved Question Banks (JSON Storage)")
    st.caption(f"Storage file: `{STORAGE_PATH}`")

    try:
        saved_banks = service.list_saved_banks()
    except CorruptedStorageError as exc:
        st.error(f"Corrupted JSON storage detected: {exc}")
        if st.button("Back Up Corrupted File & Reset Storage"):
            backup_path = service.storage.backup_and_reset_corrupted_file()
            st.success(f"Backup created at '{backup_path}'. Storage has been reset cleanly.")
            st.rerun()
        return
    except StorageError as exc:
        st.error(f"Error reading JSON storage: {exc}")
        return

    if not saved_banks:
        st.info("No question banks have been saved yet.")
        return

    for bank in reversed(saved_banks):
        header = (
            f"{bank.title}  |  ID: {bank.bank_id}  |  "
            f"Valid MCQs: {bank.total_questions}  |  "
            f"Planned Exam Count: {bank.desired_exam_question_count or 'Not set'}"
        )
        with st.expander(header, expanded=False):
            meta_col1, meta_col2, meta_col3 = st.columns(3)
            meta_col1.write(f"**Original File:** `{bank.source_filename}`")
            meta_col2.write(f"**Upload Date:** `{bank.upload_date}`")
            meta_col3.write(f"**Total Valid Questions:** `{bank.total_questions}`")

            for mcq in bank.get_all_questions():
                st.markdown(f"**Q{mcq.id}. {mcq.question}**")
                opts = mcq.options
                st.write(
                    f"A) {opts.get('A', '')}  |  "
                    f"B) {opts.get('B', '')}  |  "
                    f"C) {opts.get('C', '')}  |  "
                    f"D) {opts.get('D', '')}  —  "
                    f"**Answer: {mcq.answer}**"
                )

            if st.button(
                "Delete Question Bank",
                key=f"delete_bank_{bank.bank_id}",
            ):
                service.delete_saved_bank(bank.bank_id)
                st.rerun()


def main() -> None:
    st.set_page_config(
        page_title="Teacher Dashboard — MCQs Examination System",
        page_icon="📂",
        layout="wide",
    )
    _init_session_state()

    st.title("Teacher Dashboard — Question Bank Manager")
    st.caption(
        "Upload question banks (PDF, TXT, DOCX), review and fix extracted MCQs, "
        "save validated banks in JSON format, and set the future examination question count."
    )

    service = _get_service()

    _render_upload_section(service)

    items: List[ParsedMCQItem] = st.session_state.get("extracted_items", [])
    if items:
        st.divider()
        report = service.revalidate_items(items)
        _render_review_and_edit_section(service, items, report)
        st.divider()
        _render_save_and_exam_config_section(service, items, report)

    st.divider()
    _render_saved_banks_section(service)


if __name__ == "__main__":
    main()
