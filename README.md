<picture>
  <source media="(prefers-color-scheme: dark)" srcset="images/dept_logo.png">
  <img src="images/dept_logo_black.png" width="50" alt="Department logo">
</picture> 

# Grading & Automail 

A Streamlit app for grading OLAT exams, generating mail-merge CSVs, building Thunderbird email templates, and managing a question archive.

**Online:** https://joellattmann.github.io/mediapsych_methods_tool/

The online version runs entirely in your browser via [stlite](https://github.com/whitphx/stlite) (Pyodide). Uploaded files never leave your device; nothing is sent to a server. The first load takes ~15–30 s while Python starts in the browser.

## Run locally (optional)

**Requirements:** Python 3.10+

```bash
git clone https://github.com/YOUR_USERNAME/mediapsych_methods_tool
cd mediapsych_methods_tool
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run tool.py
```

The app opens automatically at `http://localhost:8501`.

## Folder structure

```
mediapsych_methods_tool/
├── tool.py           # entry point: page setup, tabs
├── styles.py         # global CSS + logos
├── core.py           # shared helpers (OLAT parsing, grading, archive)
├── sidebar.py        # setup panel; returns context for the tabs
├── tabs/             # one module per tab, each with render(ctx)
│   ├── results.py
│   ├── students.py
│   ├── automail.py
│   ├── archive.py
│   └── examgen.py
├── index.html          # stlite entry point for GitHub Pages
├── requirements.txt
├── images/
│   ├── dept_logo.png
│   └── uzh_logo.png
└── .streamlit/
    └── config.toml
```

## First-time use

1. In the sidebar, upload your current **archive.xlsx** (or leave empty to start a new archive)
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

The archive is a single `archive.xlsx` file. Upload it at the start of a session; all edits (saving an exam, manual adds, deletions) are held in the browser tab only. **Download `archive.xlsx` from the Exam Archive tab before closing or reloading**, and keep the master copy on the team's shared drive.

## Dependencies

```
streamlit
pandas
numpy
matplotlib
openpyxl
```