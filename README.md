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

## Workflow

1. **Your name** (optional): every archive change is stored with editor and timestamp.
2. **Archive** (section 1): upload your `archive.xlsx`, or start empty.
3. **Question file** (optional, section 3): an OLAT import-format file or an item pool. Its questions are added to the archive and duplicates are merged.
4. **Grading**: upload the OLAT results export and the e-mail list. Max points are detected per question (override possible); set cutoffs, optionally award the Kulanzpunkt.
5. **Add exam to archive**: with exam name and semester set, click **📚 Add exam to archive & download**. This records the results as *used* and downloads the updated `archive.xlsx` in one step; grading unlocks afterwards. Questions are matched to the uploaded question file (best-fitting sheet), to an Exam Generator exam with the same name, or by title with placeholder statements whose texts can be supplied later in the Exam Archive tab.
6. **Save**: after later changes (Archive tab, Exam Generator), click **💾 Save archive.xlsx** in the sidebar.

## Tabs

| Tab | What it does |
|-----|-------------|
| **Overall Exam Results** | *Grades*: distribution chart, failing students, Kulanzpunkt (old/new points and grade). *Item analysis*: difficulty and discrimination per question and per statement |
| **Student Results** | Full table of individual results |
| **Automail & Thunderbird** | Download mail-merge CSV; generate and copy Thunderbird template |
| **Exam Archive** | Browse/filter questions, edit question and statements, delete to bin, restore, add manually, usage history |
| **Exam Generator** | Pick whole questions or single statements, drag to reorder and mix, edit inline, export OLAT import file + Word (questions / solutions) |

## Archive file

`archive.xlsx` has five sheets: Questions · Parts · Usage · Bin_Questions · Bin_Parts.

- **Questions / Parts**: one row per question and per statement (KPrim `+`/`-`, SC/MC points, FIB gaps), with `created_by/at`, `edited_by/at`, `used_in`, `planned_in`.
- **Usage**: one row per question or statement and exam, with status `planned` (exported from the generator) or `used` (OLAT results recorded), plus n, mean, max, % correct.
- **Bin**: deleted questions; restorable from the Exam Archive tab.

Statements keep their identity (`origin_pid`) when mixed into new questions, so their history follows them.

Keep the master copy on the team's shared drive. Set your browser to ask where to save downloads, so the file lands there directly.

## Supported question types

KPrim, Single Choice, Multiple Choice, Essay (Freitext), Fill-in-the-blank (Lückentext). Other OLAT types are skipped on import (reported in the sidebar).

## Dependencies

See `requirements.txt`.
