<img src="images/dept_logo_black.png" width="100"> 

# Grading & Automail 

A local Streamlit app for grading OLAT exams, generating mail-merge CSVs, building Thunderbird email templates, and managing a question archive.

## Setup

**Requirements:** Python 3.10+

```bash
git clone https://github.com/YOUR_USERNAME/mediapsych_methods_tool
cd mediapsych_methods_tool
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run grading_automail.py
```

The app opens automatically at `http://localhost:8501`.

## Folder structure

```
mediapsych_methods_tool/
├── grading_automail.py
├── requirements.txt
├── images/
│   ├── dept_logo.png
│   └── uzh_logo.png
└── .streamlit/
    └── config.toml
```

## First-time use

1. In the sidebar, enter an **archive folder path** (e.g. `/Users/you/Documents/exam_archive`) and click **Create if missing**
2. Fill in **exam metadata** (name, semester, type) before uploading files
3. Upload your **OLAT results export** (.xlsx) and **email list** (.xlsx)
4. Set **max points per section**, configure grade cutoffs, and optionally award the Kulanzpunkt
5. Click **Save current exam to archive** to store the questions

## Tabs

| Tab | What it does |
|-----|-------------|
| **Overall Exam Results** | Grade distribution chart, failing students, Kulanzpunkt eligibility |
| **Student Results** | Full table of individual results |
| **Automail & Thunderbird** | Download mail-merge CSV; generate and copy Thunderbird template |
| **Exam Archive** | Browse all saved questions, add questions manually, delete entries |
| **Exam Generator** | Filter and select questions from the archive to build a new exam, download as Excel |

## Files needed

| File | Description |
|------|-------------|
| OLAT results export | Downloaded from OLAT as `.xlsx` — the main exam results file |
| Email list | An `.xlsx` file with columns `Matrikelnummer` and `E-Mail` |

## Archive

The archive is a single `archive.xlsx` file stored in the folder you specify. It persists across sessions and accumulates questions from every exam you save. Each user maintains their own archive on their own machine.

## Dependencies

```
streamlit
pandas
numpy
matplotlib
openpyxl
```