# MCQs Examination System

A Python, Object-Oriented Programming (OOP), and Streamlit web application developed as a 6-week university semester project by a team of three students.

This deliverable implements **Week 1 (Project Foundation)** and **Week 2 (File Handling, Flexible MCQ Extraction, Validation, JSON Storage, and Teacher Dashboard)** and prepares a clean modular architecture for Weeks 3–6.

---

## Project Scope & Finalized Decisions

| Requirement | Decision |
|---|---|
| Programming Language | Python 3.10+ |
| Paradigm | Object-Oriented Programming (Encapsulation, Inheritance, Polymorphism, Abstraction) |
| Web Framework | Streamlit |
| Supported Upload Formats | PDF (selectable text via PyMuPDF), TXT (UTF-8), DOCX (`python-docx`) |
| Persistent Storage | JSON (`data/question_banks.json`) |
| Teacher / Student Login | Not required (direct dashboard access) |
| Scanned PDF OCR | Not included (clear warning shown if no selectable text exists) |
| AI Question Generation | Not included (uploaded question banks are the sole question source) |
| Current Release Scope | Week 1 & Week 2 only (randomized exams & student views start in Week 3–4) |

---

## Folder Structure

```text
MCQs_Examination_System/
├── app.py                              # Streamlit home page & quick navigation
├── requirements.txt                    # Python dependencies
├── README.md                           # Project overview & setup guide
├── GITHUB_COLLABORATION.md             # Complete 3-member GitHub workflow & file ownership
├── .gitignore                          # Git ignore rules
├── models/
│   ├── __init__.py
│   ├── mcq.py                          # MCQ class (encapsulated data model)
│   └── question_bank.py                # QuestionBank class (collection & metadata)
├── file_handlers/
│   ├── __init__.py
│   ├── base_reader.py                  # Abstract FileReader base class & exceptions
│   ├── pdf_reader.py                   # PDFReader (PyMuPDF, page-by-page, scanned detection)
│   ├── txt_reader.py                   # TXTReader (built-in UTF-8 handling)
│   ├── docx_reader.py                  # DOCXReader (python-docx paragraphs)
│   └── reader_factory.py               # FileReaderFactory (polymorphic reader selection)
├── services/
│   ├── __init__.py
│   ├── mcq_parser.py                   # Flexible MCQParser preserving raw blocks
│   ├── validation.py                   # MCQValidator & exam question-count validator
│   └── bank_service.py                 # QuestionBankService coordinating backend workflow
├── storage/
│   ├── __init__.py
│   └── json_storage.py                 # JSONStorage with atomic writes & corruption safety
├── data/
│   └── question_banks.json             # Multi-bank persistent JSON store
├── pages/
│   └── 1_Teacher_Dashboard.py          # Streamlit Teacher Dashboard UI
├── tests/
│   ├── __init__.py
│   ├── test_mcq.py                     # MCQ & QuestionBank unit tests
│   ├── test_file_readers.py            # PDF, TXT, DOCX & unsupported format tests
│   ├── test_parser.py                  # Flexible parser & validation tests
│   ├── test_storage.py                 # JSON storage & corruption recovery tests
│   └── test_dashboard_workflow.py      # End-to-end teacher dashboard workflow tests
└── sample_files/
    ├── sample_questions.pdf            # Multi-page PDF sample (Question 1: / (A) / Ans:)
    ├── sample_questions.txt            # TXT sample (Q1. / A. / Answer:)
    ├── sample_questions.docx           # DOCX sample (1. / A) / Correct Answer:)
    └── sample_mixed_with_errors.txt    # Mixed styles + missing option/answer & duplicate demo
```

---

## Installation

1. **Clone the repository** (after setting it up on GitHub):
   ```bash
   git clone https://github.com/<owner-username>/MCQs_Examination_System.git
   cd MCQs_Examination_System
   ```

2. **Create and activate a virtual environment** (recommended):
   ```bash
   python -m venv venv

   # On Windows (PowerShell):
   venv\Scripts\Activate.ps1

   # On macOS / Linux:
   source venv/bin/activate
   ```

3. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

---

## Running the Application

Start the Streamlit web application from the project root directory:

```bash
streamlit run app.py
```

Open the local URL displayed in your terminal (typically `http://localhost:8501`).
Navigate directly to **Teacher Dashboard** — no login is required.

### Trying the Sample Files
Inside `sample_files/`, you can upload:
- `sample_questions.txt` — standard `Q1.` / `A.` / `Answer:` format.
- `sample_questions.docx` — Word document using `1.` / `A)` / `Correct Answer:` format.
- `sample_questions.pdf` — 2-page selectable-text PDF using `Question 1:` / `(A)` / `Ans:` and lowercase `a.` formats.
- `sample_mixed_with_errors.txt` — demonstrates mixed formatting styles alongside intentional errors (missing option, missing answer, and a duplicate question) to test validation and teacher editing.

---

## Running Automated Tests

Run all automated tests using Python's built-in `unittest` runner or `pytest`:

```bash
# Option 1: Using unittest (no extra plugins needed)
python -m unittest discover -s tests -v

# Option 2: Using pytest
pytest -v
```

---

## Team Collaboration (3 Members)

See **[GITHUB_COLLABORATION.md](GITHUB_COLLABORATION.md)** for full instructions covering:
- Repository creation and adding two collaborators
- Branching strategy (`week-1-foundation-member-a`, `week-1-2-backend-member-b`, `week-1-2-frontend-member-c`)
- Complete file ownership table to prevent merge conflicts
- Commit, Push, Pull Request, and Code Review instructions

---

## Architecture Readiness for Weeks 3 – 6

The Week 1–2 codebase separates models, file readers, parsing/validation services, JSON persistence, and the Streamlit UI so future weeks integrate cleanly without rewriting existing modules:
- **Week 3:** Add `models/exam.py`, `services/exam_manager.py`, and `data/exams.json` using `random.sample()` on saved `QuestionBank` objects and their `desired_exam_question_count`.
- **Week 4:** Add `models/student.py`, `models/result.py`, `services/evaluator.py`, and `pages/2_Student_Exam.py` using student name + unique examination code.
- **Week 5 & 6:** Integration testing across multiple devices and cloud deployment.
