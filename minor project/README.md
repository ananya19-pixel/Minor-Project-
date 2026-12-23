# ExamForge — AI Powered Paper Setter

An intelligent academic assessment and question paper generation web application built with **Python**, **Django**, **SQLite**, **scikit-learn (TF-IDF NLP)**, **ReportLab (PDF)**, **python-docx (Word)**, and **HTML / Tailwind CSS / JavaScript**.

## Features Implemented
- **Faculty Accounts & Free Trial Mode:** Try Free (2 papers) and isolated Professor Registration / Faculty Sign In workspaces backed by Django authentication and SQLite.
- **4-Step Paper Wizard:**
  1. **Exam Details & Structure:** Presets (`CS-401 Mid-Sem 50M`, `End-Sem 100M`), custom sections, Question Types (`MCQ`, `Short Answer`, `Long Answer`), Compulsory Attempt counts, negative marking, and College Logo upload.
  2. **Notes & PDF Ingestion:** Multi-file upload (`.pdf`, `.docx`, `.txt`), URL ingestion, and pasted syllabus text with Python TF-IDF topic extraction.
  3. **Difficulty & Bloom's Calibration:** Balance Easy/Medium/Hard percentages and Bloom's cognitive levels (`Remember`, `Understand`, `Apply`, `Analyze`, `Evaluate`).
  4. **Review & Refine:** Edit wording/marks, replace from Question Bank, or regenerate questions with AI.
- **Verified Question Bank & Semantic Duplicate Detection:** Filterable institutional question bank with TF-IDF n-gram cosine similarity duplicate detection.
- **A4 Preview, Set A/B Shuffle & Exports:** Print-ready A4 PDF generation (`reportlab`), editable Word `.docx` export (`python-docx`), optional Marking Scheme / Answer Key toggle, and post-download feedback capture.

## Setup & Run Locally

```powershell
# 1. Activate the virtual environment
.\.venv\Scripts\Activate.ps1

# 2. Apply SQLite migrations and seed sample Question Bank & presets
python manage.py migrate
python manage.py seed_examforge

# 3. Start the Django server
python manage.py runserver
```

Open `http://127.0.0.1:8000/` in your browser.

## Run Automated Tests

```powershell
.\.venv\Scripts\python.exe manage.py test
```
