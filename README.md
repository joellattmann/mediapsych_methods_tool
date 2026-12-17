<picture>
  <source media="(prefers-color-scheme: dark)" srcset="images/dept_logo_white.png">
  <img src="images/dept_logo.png" width="50" alt="Department logo">
</picture> 

# Media Psychology & Methods: Exam Grading and Question Archive

A Streamlit app of the Media Psychology & Methods division (IKMZ, UZH) for grading OLAT exams, writing the results emails (Thunderbird mail merge), keeping an archive of questions and graded exams, and generating new exams.

**Online:** https://joellattmann.github.io/mediapsych_methods_tool/

The online version runs entirely in your browser via [stlite](https://github.com/whitphx/stlite) (Pyodide). Uploaded files never leave your device; nothing is sent to a server. The first load takes ~15–30 s while Python starts in the browser.

## Run locally (optional)

**Requirements:** Python 3.10+

```bash
git clone https://github.com/joellattmann/mediapsych_methods_tool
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
├── core.py           # shared helpers (OLAT parsing, tables)
├── qbank.py          # archive data model, import/export (OLAT, Word), versions, exam archive
├── sidebar.py        # setup panel; returns context for the tabs
├── tabs/             # one module per tab, each with render(ctx)
│   ├── results.py
│   ├── students.py
│   ├── automail.py
│   ├── archive.py
│   └── examgen.py
├── templates/        # Word template for the exam export
├── index.html          # stlite entry point for GitHub Pages
├── requirements.txt
├── images/
│   ├── dept_logo.png
│   └── uzh_logo.png
└── .streamlit/
    └── config.toml
```

## Workflow

1. **Archive** (section 1, optional): link your `archive.xlsx`, or start with an empty archive.
2. **Exam metadata** (section 2): exam title, semester (e.g. `fs26`) and Main / Repeat.
3. **Load files** (section 3): the OLAT results export, the e-mail list and, optionally, a question file (OLAT import format or item pool). New questions are added to the archive; duplicates are merged. The sidebar shows how many exam questions were linked to question texts.
4. **Add exam to archive & download**: records the results as *used*, stores the graded exam (default settings) and downloads the updated `archive.xlsx` in one step. Grading unlocks afterwards. Questions are matched to the uploaded question file (best-fitting sheet), to an Exam Generator exam with the same name, or by title (texts can be supplied later in the archive).
5. **Grading** (sections 4–6): max points are detected per question (override possible, incl. a separate grading max), set the grade cutoffs and optionally award the Kulanzpunkt. The stored exam follows these settings.
6. **Save**: every later change (grading settings, archive edits, Exam Generator) turns the round download button at the bottom right blue. Click it to download the current `archive.xlsx`; the archive lives only in the browser tab until then.
7. **Your name** (optional, sidebar): stored with every archive change; empty = "unknown".

## Tabs

| Tab | What it does |
|-----|-------------|
| **Exam Results** | Start screen with a short overview until an exam is loaded. *Grades*: if a dean's list (Bewertungsliste) was uploaded, a banner shows how many grades were filled into its *Modulbewertung* column (matched by Matrikelnummer; students without a result are listed) with a download of the filled list; interactive grade distribution (PNG download), failing students, Kulanzpunkt eligibility. *Item analysis*: n, Ø points, max, share correct (%) and discrimination per question and per statement; tick *Exclude* to leave a question out of the grading (its points are removed from the students' scores, by default they are also removed from the max points (sidebar option); stored in the archive and shown as "(excluded from grading)" in *Used in*). *Student results*: points, percent and grade per student; with the Kulanzpunkt awarded, the new points / percent with the old values in brackets. *Automail & Thunderbird*: results email in German or English, generated from the exam, sections, points and grading, fully editable, with Thunderbird `{{placeholders}}`; test mails to up to 3 addresses, template (.txt) and results CSV for the mail merge |
| **Item & Exam Archive** | *Item archive*: all questions with full question text, statements, type, points, version and usage; search and filter by type / exam; click a row to edit. Edits are saved with **Overwrite** or **Save as new version** (v1, v2, …); usage history covers all versions with a version filter. Delete to bin, restore, add questions manually. *Exam archive*: every graded exam, newest first; click one to reopen its grades, item analysis and student results, or switch on *Side by side* and tick two exams to compare them (in the item analysis, *Sort right exam by matches* lines the right exam up with the left one and highlights questions / statements with the same wording in green) |
| **Exam Generator** | Pick questions from the archive (click rows, header box selects all), arrange them by drag & drop, optionally mix statements between questions, edit inline. Section headings and instructions (Bearbeitungshinweis) in German or English above each section. Export an OLAT import file and a Word zip (questions + solutions) |

## Archive file

`archive.xlsx` has seven sheets: Questions · Parts · Usage · Bin_Questions · Bin_Parts · Exams · Exam_Data.

- **Questions / Parts**: one row per question and per statement (KPrim `+`/`-`, SC/MC points, Lückentext text pieces and gaps), with `created_by/at`, `edited_by/at`, `used_in`, `planned_in`. `version` and `family` link the versions of an item.
- **Usage**: one row per question or statement and exam, with status `planned` (exported from the generator) or `used` (OLAT results recorded), plus n, mean, max, share correct and discrimination.
- **Bin**: deleted questions; restorable from the Item archive.
- **Exams**: one row per graded exam: date, students, Ø grade, pass rate, total points, grading max, cutoffs (min. % per grade), Kulanzpunkt yes/no, saved by/at.
- **Exam_Data**: the full graded results of each exam (incl. student names), stored as JSON in chunks, so the analysis can be reopened later. The file therefore contains personal data; keep it on the team's shared drive.

Statements keep their identity (`origin_pid`) when mixed into new questions or saved as a new version, so their history follows them.

Set your browser to ask where to save downloads, so the file lands on the shared drive directly.

## Question types

KPrim, Single Choice, Multiple Choice, Freitext (essay) and Lückentext. A Lückentext can have several gaps: mark each one with `{gap}` in the question text; each gap has its accepted answers (separated by `;`), points and gap length. Without a marker there is one gap at the end. Other OLAT types are skipped on import (reported in the sidebar).

## Layout

Works on desktop; on narrow windows and phones the sidebar moves above the content.

## Dependencies

See `requirements.txt`.
