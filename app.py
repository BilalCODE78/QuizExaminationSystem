"""
Main Streamlit entry point for the MCQs Examination System (Week 1 & Week 2).
Provides direct access to the Teacher Dashboard without login.
"""

from __future__ import annotations

import streamlit as st

from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from storage.json_storage import CorruptedStorageError, JSONStorage, StorageError


def main() -> None:
    st.set_page_config(
        page_title="MCQs Examination System",
        page_icon="📝",
        layout="wide",
        initial_sidebar_state="expanded",
    )

    st.title("MCQs Examination System")
    st.caption(
        "University Semester Project — Week 1 & Week 2 Release "
        "(Foundation, Document Extraction, Validation, and JSON Storage)"
    )

    st.markdown(
        """
        Welcome to the **MCQs Examination System**. Teachers can directly upload
        multiple-choice question banks in **PDF** (selectable text), **TXT** (UTF-8),
        or **DOCX** format, preview and correct extracted questions, validate them,
        store them in JSON format, and configure the intended number of questions
        for future examinations.
        """
    )

    st.divider()

    # Load current storage summary
    storage = JSONStorage(str(PROJECT_ROOT / "data" / "question_banks.json"))
    try:
        saved_banks = storage.load_all_question_banks()
        total_banks = len(saved_banks)
        total_questions = sum(bank.total_questions for bank in saved_banks)

        col1, col2, col3 = st.columns(3)
        col1.metric("Saved Question Banks", total_banks)
        col2.metric("Stored Valid MCQs", total_questions)
        col3.metric("Supported Formats", "PDF, TXT, DOCX")
    except CorruptedStorageError as exc:
        st.error(f"Storage file error: {exc}")
        st.info("Open the Teacher Dashboard to back up and reset the corrupted JSON file.")
    except StorageError as exc:
        st.error(f"Could not access storage: {exc}")

    st.divider()

    st.subheader("Quick Navigation")
    st.write(
        "No login is required. Open the Teacher Dashboard below or use the sidebar menu."
    )
    st.page_link(
        "pages/1_Teacher_Dashboard.py",
        label="Open Teacher Dashboard",
        icon="📂",
    )

    st.divider()

    col_left, col_right = st.columns(2)
    with col_left:
        st.subheader("Current Capabilities (Weeks 1 & 2)")
        st.markdown(
            """
            - **Document Reading:** Extracts text from PDF (PyMuPDF, selectable text only),
              TXT (UTF-8), and DOCX (python-docx).
            - **Flexible MCQ Parsing:** Recognizes common numbering (`Q1.`, `1.`, `Question 1:`, `Q.1`),
              option labels (`A.`, `A)`, `(A)`, `a.`), and answer markers (`Answer:`, `Correct Answer:`, `Ans:`).
            - **Strict Validation:** Flags empty statements, missing/invalid options, missing or mismatched
              answers, malformed questions, and duplicates without guessing.
            - **Teacher Review & Editing:** Review raw extracted blocks, edit questions/options/answers,
              or remove unwanted items.
            - **Safe JSON Storage:** Saves multiple question banks in `data/question_banks.json`
              using atomic writes.
            - **Exam Question-Count Configuration:** Validates the desired number of questions
              against available valid MCQs.
            """
        )

    with col_right:
        st.subheader("Planned Roadmap (Weeks 3 – 6)")
        st.markdown(
            """
            - **Week 3:** Randomized examination creation (`Exam`, `ExamManager`), teacher exam
              settings, and unique examination codes.
            - **Week 4:** Student examination interface (name + exam code), answer submission,
              automated evaluation, and results dashboard.
            - **Week 5:** Full integration testing, multi-student testing, and bug fixing.
            - **Week 6:** Deployment, cross-device verification, final documentation, and presentation.
            """
        )
        st.info(
            "Scope note: OCR for scanned PDFs, AI question generation, and login systems "
            "are intentionally excluded by project design."
        )


if __name__ == "__main__":
    main()
