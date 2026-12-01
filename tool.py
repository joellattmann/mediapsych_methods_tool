import streamlit as st
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import re
import csv
import io
from pathlib import Path
from datetime import datetime

st.set_page_config(page_title="Grading & Automail", layout="wide", page_icon="🎓")

import base64 as _b64, os as _os

def _img_b64(path):
    if _os.path.exists(path):
        with open(path, "rb") as f:
            return _b64.b64encode(f.read()).decode()
    return None

_dept_b64 = _img_b64("images/dept_logo.png")
_uzh_b64  = _img_b64("images/uzh_logo.png")

st.markdown("""
<style>
/* ── Hide Streamlit chrome ───────────────────────────────────────────────── */
#MainMenu, header [data-testid="stToolbar"],
footer, [data-testid="stDeployButton"]          { display: none !important; }
header { background: transparent !important; height: 0 !important; min-height: 0 !important; }

/* ── Sidebar always expanded, hide collapse button ─────────────────────── */
[data-testid="collapsedControl"] { display: none !important; }
[data-testid="stSidebar"] [data-testid="stSidebarCollapsedControl"] { display: none !important; }
button[data-testid="baseButton-header"] { display: none !important; }
section[data-testid="stSidebar"] { min-width: 320px !important; width: 320px !important; transform: none !important; }

/* ── Global font & background ───────────────────────────────────────────── */
html, body, [class*="css"] { font-family: "Inter", "Segoe UI", sans-serif; }
.stApp, .stApp * { color-scheme: light !important; }
.stApp { background-color: #ffffff !important; color: #0f172a !important; }
.main, .main * { color: #0f172a !important; background-color: transparent !important; }
.main .block-container { padding-top: 1.6rem; padding-bottom: 2rem; max-width: 1200px; background-color: #ffffff !important; }
/* Dataframe light theme ─────────────────────────────────────────────────── */
[data-testid="stDataFrame"] { color-scheme: light !important; }
[data-testid="stDataFrame"] iframe { color-scheme: light !important; }

/* ── App title ───────────────────────────────────────────────────────────── */
h1 { font-size: 1.75rem !important; font-weight: 700 !important; letter-spacing: -0.5px; color: #0f172a !important; margin-bottom: 0.25rem !important; }

/* ── Sidebar ─────────────────────────────────────────────────────────────── */
[data-testid="stSidebar"] { background: #0f172a !important; border-right: none; }
[data-testid="stSidebar"], [data-testid="stSidebar"] *, [data-testid="stSidebar"] label, [data-testid="stSidebar"] p, [data-testid="stSidebar"] span, [data-testid="stSidebar"] div { color: #e2e8f0 !important; }
[data-testid="stSidebar"] h1,
[data-testid="stSidebar"] h2,
[data-testid="stSidebar"] h3 { color: #f8fafc !important; font-size: 0.75rem !important; font-weight: 600 !important; text-transform: uppercase; letter-spacing: 0.08em; margin-top: 1.2rem !important; }
[data-testid="stSidebar"] .stTextInput input,
[data-testid="stSidebar"] .stNumberInput input { background: #1e293b !important; border: 1px solid #334155 !important; color: #f1f5f9 !important; border-radius: 6px !important; }
[data-testid="stSidebar"] .stTextInput input::placeholder,
[data-testid="stSidebar"] .stNumberInput input::placeholder,
[data-testid="stSidebar"] input::placeholder { color: #94a3b8 !important; opacity: 1 !important; }
[data-testid="stSidebar"] .stRadio label span { color: #e2e8f0 !important; }
[data-testid="stSidebar"] .stCheckbox label span { color: #e2e8f0 !important; }
[data-testid="stSidebar"] input::placeholder,
[data-testid="stSidebar"] textarea::placeholder { color: #94a3b8 !important; opacity: 1 !important; }
[data-testid="stSidebar"] hr { border-color: #1e293b !important; }
[data-testid="stSidebar"] [data-testid="stFileUploader"] { background: #1e293b !important; border: 1px solid #334155 !important; border-radius: 8px !important; }
[data-testid="stSidebar"] [data-testid="stFileUploader"] * { color: #94a3b8 !important; background: transparent !important; }
[data-testid="stSidebar"] [data-testid="stFileUploaderDropzone"] { background: #1e293b !important; border: 1px dashed #334155 !important; }
[data-testid="stSidebar"] .stNumberInput button { background: #334155 !important; color: #e2e8f0 !important; border: 1px solid #475569 !important; }
[data-testid="stSidebar"] .stNumberInput button:hover { background: #475569 !important; }
[data-testid="stSidebar"] .stNumberInput input { background: #1e293b !important; color: #f1f5f9 !important; }
[data-testid="stSidebar"] .stAlert { background: #1e293b !important; border: 1px solid #334155 !important; font-size: 0.8rem !important; }
[data-testid="stSidebar"] .stButton > button { background: #1e293b !important; border-color: #334155 !important; color: #e2e8f0 !important; width: 100%; }
[data-testid="stSidebar"] .stButton > button:hover { background: #334155 !important; }

/* ── Tabs ────────────────────────────────────────────────────────────────── */
[data-testid="stTabs"] [role="tablist"] { gap: 4px; border-bottom: 2px solid #e2e8f0; }
[data-testid="stTabs"] button[role="tab"] { font-size: 0.82rem !important; font-weight: 500 !important; color: #64748b !important; background: transparent !important; border: none !important; border-radius: 6px 6px 0 0 !important; padding: 0.45rem 0.9rem !important; transition: all 0.15s; }
[data-testid="stTabs"] button[role="tab"]:hover { color: #0f172a !important; background: #f1f5f9 !important; }
[data-testid="stTabs"] button[role="tab"][aria-selected="true"] { color: #2563eb !important; background: #eff6ff !important; border-bottom: 2px solid #2563eb !important; font-weight: 600 !important; }

/* ── Buttons ─────────────────────────────────────────────────────────────── */
.stButton > button { border-radius: 7px !important; font-size: 0.83rem !important; font-weight: 500 !important; padding: 0.38rem 1rem !important; border: 1.5px solid #e2e8f0 !important; background: #ffffff !important; color: #0f172a !important; transition: all 0.15s !important; box-shadow: 0 1px 2px rgba(0,0,0,0.06) !important; }
.stButton > button:hover { background: #f8fafc !important; border-color: #94a3b8 !important; box-shadow: 0 2px 6px rgba(0,0,0,0.09) !important; }
[data-testid="stDownloadButton"] > button { background: #f0fdf4 !important; border-color: #86efac !important; color: #166534 !important; }
[data-testid="stDownloadButton"] > button:hover { background: #dcfce7 !important; }

/* ── Inputs ──────────────────────────────────────────────────────────────── */
.stTextInput input, .stNumberInput input, .stTextArea textarea { border-radius: 7px !important; border: 1.5px solid #e2e8f0 !important; font-size: 0.85rem !important; transition: border-color 0.15s !important; }
.stTextInput input:focus, .stNumberInput input:focus, .stTextArea textarea:focus { border-color: #2563eb !important; box-shadow: 0 0 0 3px rgba(37,99,235,0.1) !important; }

/* ── Metrics ─────────────────────────────────────────────────────────────── */
[data-testid="stMetric"] { background: #f8fafc; border: 1.5px solid #e2e8f0; border-radius: 10px; padding: 0.7rem 1rem; }
[data-testid="stMetricLabel"] { color: #64748b !important; font-size: 0.75rem !important; }
[data-testid="stMetricValue"] { color: #0f172a !important; font-size: 1.4rem !important; font-weight: 700 !important; }

/* ── Dataframes ──────────────────────────────────────────────────────────── */
[data-testid="stDataFrame"] { border: 1.5px solid #e2e8f0 !important; border-radius: 10px !important; overflow: hidden; }

/* ── Expanders ───────────────────────────────────────────────────────────── */
[data-testid="stExpander"] { border: 1.5px solid #e2e8f0 !important; border-radius: 10px !important; background: #fafafa !important; }
[data-testid="stExpander"] summary { font-size: 0.85rem !important; font-weight: 600 !important; color: #334155 !important; }

/* ── Alerts ──────────────────────────────────────────────────────────────── */
[data-testid="stAlert"] { border-radius: 8px !important; font-size: 0.83rem !important; }

/* ── Headings ────────────────────────────────────────────────────────────── */
.main h2 { font-size: 1.15rem !important; font-weight: 700 !important; color: #0f172a !important; }
.main h3 { font-size: 0.95rem !important; font-weight: 600 !important; color: #334155 !important; }
.main h4 { font-size: 0.88rem !important; font-weight: 600 !important; color: #475569 !important; }

/* ── Divider ─────────────────────────────────────────────────────────────── */
hr { border-color: #e2e8f0 !important; margin: 1rem 0 !important; }

/* ── Multiselect tags ────────────────────────────────────────────────────── */
[data-testid="stMultiSelect"] [data-baseweb="tag"] { background: #eff6ff !important; color: #1d4ed8 !important; border-radius: 5px !important; font-size: 0.78rem !important; }
</style>
""", unsafe_allow_html=True)

tab_results, tab_students, tab_automail_tb, tab_archive, tab_examgen = st.tabs([
    " Overall Exam Results", "Student Results", "Automail & Thunderbird", "Exam Archive", "Exam Generator"
])

# ═══════════════════════════════════════════════════════════════════════════════
# HELPERS
# ═══════════════════════════════════════════════════════════════════════════════

def slugify(name):
    name = name.lower()
    name = re.sub(r'[^a-z0-9]+', '_', name)
    return name.strip('_')

def build_question_rename(EXAM):
    rename = {}
    for sec_name, questions in EXAM.items():
        slug = slugify(sec_name)
        for i, q in enumerate(questions, start=1):
            rename[q] = f"{slug}_{i}"
    return rename

def fmt(x):
    if x == '' or (isinstance(x, float) and np.isnan(x)):
        return ''
    try:
        f = float(x)
        if f == int(f):
            return str(int(f))
        return str(f)
    except (ValueError, TypeError):
        return str(x)

def validate_semester(s):
    return bool(re.fullmatch(r'(hs|fs)\d{2}', s.strip(), re.IGNORECASE))


ARCHIVE_FILE = "archive.xlsx"
ARCHIVE_COLS = [
    "exam_name", "semester", "exam_type", "source_file", "archived_at",
    "section", "question_index", "question_name", "question_type",
    "n_students", "mean_score", "max_score",
]
DEDUP_KEYS = ["question_name", "section", "exam_name", "semester"]

# The archive lives in session state (browser memory). It is loaded from an
# uploaded archive.xlsx and must be downloaded again to persist changes.
# `archive_dir` is kept in the signatures for compatibility but unused.
def load_archive(archive_dir=None):
    df = st.session_state.get("archive_df")
    if df is None:
        return pd.DataFrame(columns=ARCHIVE_COLS)
    return df.copy()

def save_archive(archive_dir, df):
    st.session_state["archive_df"] = df.reset_index(drop=True)
    st.session_state["archive_dirty"] = True

def archive_xlsx_bytes(df):
    buf = io.BytesIO()
    df.to_excel(buf, index=False)
    return buf.getvalue()

def append_to_archive(archive_dir, new_rows_df):
    """Merge new_rows_df into archive, skipping rows already present on DEDUP_KEYS."""
    existing = load_archive(archive_dir)
    if existing.empty:
        combined = new_rows_df
    else:
        merged = existing.merge(
            new_rows_df[DEDUP_KEYS].drop_duplicates(),
            on=DEDUP_KEYS, how="left", indicator=True
        )
        already = set(
            existing[merged["_merge"] == "both"]
            .apply(lambda r: tuple(r[k] for k in DEDUP_KEYS), axis=1)
        )
        truly_new = new_rows_df[
            new_rows_df.apply(lambda r: tuple(r[k] for k in DEDUP_KEYS), axis=1)
            .apply(lambda t: t not in already)
        ]
        combined = pd.concat([existing, truly_new], ignore_index=True)
    save_archive(archive_dir, combined)
    n_added = len(combined) - len(existing) if not existing.empty else len(combined)
    return n_added

@st.cache_data
def parse_olat(file_bytes):
    df_raw = pd.read_excel(io.BytesIO(file_bytes), header=None)
    row0 = df_raw.iloc[0]
    row1 = df_raw.iloc[1]

    section_total_cols = {}
    for i, (r0, r1) in enumerate(zip(row0, row1)):
        if r1 == 'Punkte' and isinstance(r0, str) and r0.startswith('Sektion'):
            name = r0.replace('Sektion ', '').strip('"').strip('\u201c').strip('\u201d')
            section_total_cols[name] = i

    question_cols = {}
    for i, r1 in enumerate(row1):
        if r1 == 'Pkt':
            for j in range(i, -1, -1):
                if isinstance(row0[j], str) and not row0[j].startswith('Sektion'):
                    question_cols[row0[j]] = i
                    break

    section_boundaries = sorted(section_total_cols.items(), key=lambda x: x[1])
    next_boundaries = [b[1] for b in section_boundaries[1:]] + [len(row0)]

    EXAM = {}
    for (sec_name, sec_col), next_col in zip(section_boundaries, next_boundaries):
        qs = [q for q, c in question_cols.items() if sec_col < c < next_col]
        EXAM[sec_name] = qs

    df = pd.read_excel(io.BytesIO(file_bytes), skiprows=1)
    rename_map = {df.columns[i]: sec for sec, i in section_total_cols.items()}
    df = df.rename(columns=rename_map)
    for q_name, col_idx in question_cols.items():
        orig = df.columns[col_idx]
        df = df.rename(columns={orig: q_name})
    if pd.isna(df['Matrikelnummer'].iloc[-1]):
        df = df.iloc[:-1]

    return df, EXAM

def build_archive_record(df_results, EXAM, exam_name, semester, exam_type, source_filename, question_types=None):
    rows = []
    qt = question_types or {}
    for sec, questions in EXAM.items():
        for i, q in enumerate(questions, start=1):
            if q not in df_results.columns:
                continue
            scores = df_results[q].dropna().tolist()
            rows.append({
                "exam_name":      exam_name,
                "semester":       semester.strip().lower(),
                "exam_type":      exam_type,
                "source_file":    source_filename,
                "archived_at":    datetime.now().isoformat(timespec='seconds'),
                "section":        sec,
                "question_index": i,
                "question_name":  q,
                "question_type":  qt.get(q, ""),
                "n_students":     len(scores),
                "mean_score":     round(np.mean(scores), 3) if scores else None,
                "max_score":      max(scores) if scores else None,
            })
    return pd.DataFrame(rows)

# ═══════════════════════════════════════════════════════════════════════════════
# SIDEBAR
# ═══════════════════════════════════════════════════════════════════════════════

with st.sidebar:
    # ── Logo row: dept left, UZH right ──────────────────────────────────────
    dept_html = f'<img src="data:image/png;base64,{_dept_b64}" style="height:44px;">' if _dept_b64 else ''
    uzh_html  = f'<img src="data:image/png;base64,{_uzh_b64}"  style="height:44px;">' if _uzh_b64  else ''
    st.markdown(
        f'<div style="display:flex;justify-content:space-between;align-items:center;padding:0.5rem 0 0.8rem 0;">' +
        dept_html + uzh_html + '</div>',
        unsafe_allow_html=True,
    )
    st.header("Setup")

    # ── 1. Archive config (always shown) ─────────────────────────────────────
    st.subheader("1. Archive")

    archive_dir_input = ""  # no filesystem: archive is held in session state
    archive_upload = st.file_uploader(
        "archive.xlsx (optional)", type=["xlsx"], key="archive_upload",
        help="Upload your current archive. Leave empty to start a new one.",
    )
    if archive_upload is not None:
        _sig = (archive_upload.name, archive_upload.size)
        if st.session_state.get("archive_sig") != _sig:
            try:
                st.session_state["archive_df"] = pd.read_excel(archive_upload)
                st.session_state["archive_sig"] = _sig
                st.session_state["archive_dirty"] = False
            except Exception as e:
                st.error(f"Could not read archive: {e}")
    archive_ok = True
    _arc_status = st.empty()  # filled at end of script so the count reflects this run's edits
    def _show_arc_status():
        _n_arc = len(load_archive())
        _arc_status.caption(f"✅ {_n_arc} question(s) in archive" if _n_arc else "Archive is empty (new archive).")
    _show_arc_status()
    st.caption("⚠️ Changes live only in this browser tab. "
               "Download archive.xlsx (Exam Archive tab) before closing or reloading.")

    # ── 2. Exam metadata (always shown, used for archive save) ────────────────
    st.subheader("2. Exam metadata")
    sb_exam_name = st.text_input(
        "Exam name / title",
        placeholder="e.g. Digital Technology Use & Well-being",
        key="sb_exam_name",
    )
    sb_semester = st.text_input(
        "Semester",
        placeholder="e.g. fs26 or hs24",
        key="sb_semester",
    )
    if sb_semester.strip() and not validate_semester(sb_semester):
        st.warning("Must be hs/fs + 2-digit year, e.g. fs26.")
    sb_exam_type = st.radio("Exam type", ["Main", "Repeat"], horizontal=True, key="sb_exam_type")

    st.divider()

    # ── 3. Load files ─────────────────────────────────────────────────────────
    st.subheader("3. Load files")
    results_file = st.file_uploader("Results (OLAT export .xlsx)", type=["xlsx"])
    emails_file  = st.file_uploader("E-Mail list (.xlsx)", type=["xlsx"])

    files_loaded = bool(results_file and emails_file)
    if not files_loaded:
        st.info("Upload both files to continue.")
    else:
        @st.cache_data
        def load_emails(file_bytes):
            return pd.read_excel(io.BytesIO(file_bytes))

        @st.cache_data
        def parse_question_types(file_bytes):
            try:
                df2 = pd.read_excel(io.BytesIO(file_bytes), sheet_name=1)
                df2.columns = [str(c).strip() for c in df2.columns]
                titel_col = next((c for c in df2.columns if "Titel" in c and "Num" not in c), None)
                typ_col   = next((c for c in df2.columns if c.strip().lower() == "typ"), None)
                if titel_col and typ_col:
                    return dict(zip(df2[titel_col].astype(str), df2[typ_col].astype(str)))
            except Exception:
                pass
            return {}

        emails = load_emails(emails_file.getvalue())
        results_raw, EXAM = parse_olat(results_file.getvalue())
        question_types = parse_question_types(results_file.getvalue())

        sections = list(EXAM)
        ADMIN = ["Vorname", "Nachname", "Matrikelnummer"]
        cols = ADMIN + [c for s in sections for c in [s, *EXAM[s]]]

        missing = [c for c in cols if c not in results_raw.columns]
        if missing:
            st.error(f"Columns not found: {missing}")
            files_loaded = False
        else:
            results = results_raw[cols].copy()
            st.success(f"{len(results)} students, {len(sections)} sections")

            # ── 4. Max points per section ─────────────────────────────────────
            st.subheader("4. Max points per section")
            maxpoints = {}
            for s in sections:
                mp = st.number_input(f"{s}", min_value=0.0, step=0.5, key=f"mp_{s}")
                maxpoints[s] = mp

            full_points = sum(maxpoints.values())
            st.write(f"**Sum:** {full_points} pts")

            override = st.checkbox("Override grading max?")
            if override:
                grading_max = st.number_input(
                    "Grading max (pts)", min_value=1.0,
                    value=float(full_points) if full_points > 0 else 1.0, step=0.5
                )
            else:
                grading_max = full_points
            st.write(f"**Grading max:** {grading_max} pts")

            if full_points > 0:
                exclude_names = {"testuser", "res-user"}
                results[sections] = results[sections].fillna(0).astype(float)
                results['student_total'] = results[sections].sum(axis=1)
                results['percent'] = 100 / grading_max * results['student_total']
                results['percent_round'] = results['percent'].round().astype(int)
                results = results[~results['Vorname'].isin(exclude_names)].copy()

                # ── 5. Grade cutoffs ──────────────────────────────────────────
                st.subheader("5. Grade cutoffs")
                grades = [1, 1.5, 2, 2.5, 3, 3.5, 4, 4.5, 5, 5.5, 6]
                default_cuts = [5, 15, 25, 35, 45, 55, 65, 75, 85, 95]

                use_default = st.checkbox("Use default cutoffs?", value=True)
                if use_default:
                    cuts = default_cuts
                else:
                    cuts_dict = {}
                    for dv, g in zip(reversed(default_cuts), reversed(grades[1:])):
                        cuts_dict[g] = st.number_input(f"Grade {g}", value=float(dv), step=1.0, key=f"cut_{g}")
                    cuts = [cuts_dict[g] for g in grades[1:]]
                    if cuts != sorted(cuts):
                        st.error("Cutoffs must be ascending.")
                        cuts = default_cuts

                bins = [-np.inf] + cuts + [np.inf]

                def to_grade(points):
                    pct = (100 / grading_max * points).round().astype(int)
                    return pd.cut(pct, bins=bins, labels=grades, right=False).astype(float)

                results['grade'] = to_grade(results['student_total'])

                # ── 6. Kulanzpunkt ────────────────────────────────────────────
                st.subheader("6. Kulanzpunkt")
                grade_dp = to_grade(results['student_total'] + 1)
                results['disc_pt'] = ((results['grade'] < 4) & (grade_dp >= 4)).astype(int)
                n_eligible = int(results['disc_pt'].sum())
                st.write(f"{n_eligible} student(s) eligible")

                award_kp = st.checkbox(f"Award Kulanzpunkt ({n_eligible})?")
                if award_kp:
                    results.loc[results['disc_pt'] == 1, 'grade'] = 4.0
                    results['student_total_kp'] = results['student_total'] + results['disc_pt']
                    results['percent_kp'] = (100 / grading_max * results['student_total_kp']).round().astype(int)
                    st.success(f"Awarded to {n_eligible} student(s).")

                # ── 7. Save to archive ────────────────────────────────────────
                st.subheader("7. Save to archive")
                sem_ok = validate_semester(sb_semester) if sb_semester.strip() else False
                can_save = archive_ok and sb_exam_name.strip() and sem_ok
                if not can_save:
                    st.caption("Fill in exam name and valid semester above to enable.")
                if st.button("💾 Save current exam to archive", disabled=not can_save):
                    try:
                        record_df = build_archive_record(
                            results_raw, EXAM,
                            exam_name=sb_exam_name.strip(),
                            semester=sb_semester.strip().lower(),
                            exam_type=sb_exam_type,
                            source_filename=results_file.name,
                            question_types=question_types,
                        )
                        n_added = append_to_archive(archive_dir_input, record_df)
                        st.success(f"Added {n_added} new question(s) to archive.")
                    except Exception as e:
                        st.error(f"Save failed: {e}")
            else:
                st.warning("Enter max points per section.")
                full_points = 0
                files_loaded = False

# ═══════════════════════════════════════════════════════════════════════════════
# FILE-DEPENDENT TABS
# ═══════════════════════════════════════════════════════════════════════════════

_msg = "Upload both files in the sidebar to use this tab."

with tab_results:
    if not files_loaded:
        st.info(_msg)
    else:
        counts = results['grade'].value_counts().reindex(grades, fill_value=0)
        def bin_label(i):
            lo, hi = bins[i], bins[i + 1]
            if lo == -np.inf: return f"<{int(hi)}%"
            if hi == np.inf:  return f"≥{int(lo)}%"
            return f"{int(lo)}–{int(hi)-1}%"
        xtick_labels = [f"{g}\n{bin_label(i)}" for i, g in enumerate(grades)]
        bar_colors = ['#c0392b' if g < 4 else '#2980b9' for g in grades]
        fig, ax = plt.subplots(figsize=(11, 5))
        ax.bar(range(len(grades)), counts.values, color=bar_colors, edgecolor='black', linewidth=0.5)
        for x, c in zip(range(len(grades)), counts.values):
            if c > 0:
                ax.text(x, c, str(int(c)), ha='center', va='bottom', fontsize=9)
        ax.set_xticks(range(len(grades)))
        ax.set_xticklabels(xtick_labels)
        ax.set_xlabel("Grade (and % range)")
        ax.set_ylabel("Number of students")
        ax.set_title(f"Grade distribution (n = {len(results)})")
        fail_count = int((results['grade'] < 4).sum())
        ax.axvline(grades.index(4) - 0.5, color='gray', ls='--', lw=1)
        pass_pct = round(100 * (len(results) - fail_count) / len(results), 1)
        fail_pct = round(100 * fail_count / len(results), 1)
        ax.text(grades.index(4) - 0.5, ax.get_ylim()[1] * 0.95, '  pass →', color='gray', va='top', fontsize=9)
        ax.text(grades.index(4) - 0.5, ax.get_ylim()[1] * 0.95, '← fail  ', color='gray', va='top', ha='right', fontsize=9)
        ax.text(0.01, 0.97,
                f'fail: n={fail_count} ({fail_pct}%)  |  pass: n={len(results)-fail_count} ({pass_pct}%)',
                transform=ax.transAxes, va='top', ha='left', fontsize=9, color='gray')
        plt.tight_layout()
        st.pyplot(fig)
        failing = results[results['grade'] < 4][['Vorname', 'Nachname', 'student_total', 'percent_round', 'grade']]
        st.write(f"**{len(failing)} student(s) currently failing:**")
        st.dataframe(failing.sort_values(['grade', 'student_total'], ascending=[False, False]),
                     use_container_width=True, hide_index=True)
        recipients = results.loc[results['disc_pt'] == 1, ['Vorname', 'Nachname']]
        st.write(f"**{len(recipients)} student(s) eligible for Kulanzpunkt:**")
        st.dataframe(recipients, use_container_width=True, hide_index=True)

with tab_students:
    if not files_loaded:
        st.info(_msg)
    else:
        student_table = results[['Matrikelnummer', 'Vorname', 'Nachname', 'student_total', 'percent_round', 'grade']].copy()
        student_table = student_table.rename(columns={'grade': 'Note', 'percent_round': 'Prozent', 'student_total': 'Punkte'})
        st.dataframe(student_table.sort_values('Punkte', ascending=False), use_container_width=True, hide_index=True)

with tab_automail_tb:
    if not files_loaded:
        st.info(_msg)
    else:
        # ── Build shared export df ────────────────────────────────────────────
        results_export = results.merge(emails[["Matrikelnummer", "E-Mail"]], on="Matrikelnummer", how="left")
        q_rename = build_question_rename(EXAM)
        results_export = results_export.rename(columns=q_rename)
        sec_rename = {sec: slugify(sec) for sec in sections}
        results_export = results_export.rename(columns=sec_rename)
        skip_cols = {'Vorname', 'Nachname', 'E-Mail'}
        for col in results_export.columns:
            if col not in skip_cols:
                results_export[col] = results_export[col].apply(fmt)
        results_export['disc_pt'] = results_export['disc_pt'].apply(lambda x: 'Yes' if x == '1' else 'No')

        # ── Automail ──────────────────────────────────────────────────────────
        st.subheader("Mail Merge CSV")
        st.write("**Test emails (first 3 students):**")
        test_emails = [st.text_input(f"Test email {i+1}", key=f"test_email_{i}") for i in range(3)]
        example_mails = results_export.head(3).copy()
        if all(test_emails):
            example_mails['E-Mail'] = test_emails
        def to_csv(df):
            return df.to_csv(index=False, encoding="utf-8-sig", quoting=csv.QUOTE_ALL).encode("utf-8-sig")
        col1, col2 = st.columns(2)
        with col1:
            st.download_button("📥 Download all results", data=to_csv(results_export),
                               file_name="pruefungseinsicht_tbl.csv", mime="text/csv")
        with col2:
            st.download_button("📥 Download example (3 test mails)", data=to_csv(example_mails),
                               file_name="pruefungseinsicht_tblexample.csv", mime="text/csv")

        st.divider()

        # ── Thunderbird ───────────────────────────────────────────────────────
        st.subheader("Thunderbird Mail-Merge Template Generator")
        st.caption("Configure the fields below, then copy the generated template into Thunderbird's Mail Merge template file.")
        with st.expander("⚙️ Template settings", expanded=True):
            col_a, col_b = st.columns(2)
            with col_a:
                tb_exam_name  = st.text_input("Exam name", value="Digital Technology Use & Well-being")
                tb_semester   = st.text_input("Semester", value="FS26")
                tb_team_name  = st.text_input("Sign-off team name", value="The Digital Technology Use & Well-being Team")
            with col_b:
                total_points = int(full_points)
                st.metric("Total points (from sidebar)", total_points)
                points_sentence = st.text_area(
                    "Points-per-question sentence",
                    value=(
                        "KPrim questions were worth 2 points each, short answer questions 1 point, "
                        "and essay questions 4 points. Half points were awarded for the short answer "
                        "and essay questions. Students who fell just one point short of passing were "
                        "granted a discretionary point (Kulanzpunkt)."
                    ),
                    height=120,
                )
                custom_para = st.text_area("Custom paragraph (optional)", value="", height=80,
                                           help="E.g. adjustment notice. Leave blank to omit.")
        with st.expander("✏️ Section display names (optional overrides)", expanded=False):
            st.caption("Override OLAT section names for the email template only.")
            section_labels = {s: st.text_input(s, value=s, key=f"tb_label_{s}") for s in sections}

        def build_section_block(exam_structure, maxpoints_dict, section_labels_dict):
            blocks = []
            for sec in exam_structure:
                slug = slugify(sec)
                label = section_labels_dict.get(sec, sec)
                mp = maxpoints_dict.get(sec, 0)
                q_lines = [(q, "{{" + f"{slug}_{i}" + "}}") for i, q in enumerate(exam_structure[sec], 1)]
                blocks.append((label, int(mp), "{{" + slug + "}}", q_lines))
            return blocks

        def assemble_template(exam_name, semester, custom_para, points_sentence, blocks, total_points, team_name):
            lines = [
                "Dear {{Vorname}} {{Nachname}},", "",
                f"Please find below your examination results for the {exam_name} exam in {semester} semester for review.", "",
                "N.B.: this email was generated automatically. Please reply only in an emergency. "
                "For general questions, please use the OLAT forum. "
                "This email replaces the OLAT exam review (Prüfungseinsicht).",
            ]
            if custom_para.strip():
                lines += ["", custom_para.strip()]
            intro = "Your points are listed below by section."
            if points_sentence.strip():
                intro += " " + points_sentence.strip()
            lines += ["", intro, ""]
            for label, mp_int, sec_ph, q_lines in blocks:
                lines.append(f"{label} (Total: {sec_ph}/{mp_int} Points)")
                lines.append("")
                for q_name, q_ph in q_lines:
                    lines.append(f"\u2022 {q_name}: {q_ph} Points")
                lines.append("")
            lines += [
                "Discretionary Point awarded?", "{{disc_pt}}", "",
                f"In total, you achieved {{student_total_kp}} of {total_points} points "
                f"corresponding to a score of {{percent_kp}} % and a final grade of {{grade}}. "
                f"Find attached the full grade distribution, including the (adjusted) percentage threshold for each grade.",
                "", "Kind regards,", team_name,
            ]
            return "\n".join(lines)

        blocks = build_section_block(EXAM, maxpoints, section_labels)
        raw_template = assemble_template(tb_exam_name, tb_semester, custom_para, points_sentence, blocks, total_points, tb_team_name)

        COLORS = {
            "personal": ("#1a6fb5", "#dbeafe"), "section": ("#7c3aed", "#ede9fe"),
            "question": ("#065f46", "#d1fae5"), "summary": ("#b45309", "#fef3c7"),
            "meta":     ("#be185d", "#fce7f3"),
        }
        def colorize(text):
            import html as htmllib
            personal_keys  = {"Vorname", "Nachname"}
            summary_keys   = {"student_total_kp", "percent_kp", "grade"}
            meta_keys      = {"disc_pt"}
            section_slugs  = {slugify(s) for s in sections}
            question_slugs = {f"{slugify(s)}_{i}" for s in sections for i in range(1, len(EXAM[s]) + 1)}
            escaped = htmllib.escape(text)
            def replacer(m):
                key = m.group(1)
                if key in personal_keys:    cat = "personal"
                elif key in summary_keys:   cat = "summary"
                elif key in meta_keys:      cat = "meta"
                elif key in question_slugs: cat = "question"
                elif key in section_slugs:  cat = "section"
                else:                       cat = None
                if cat:
                    fg, bg = COLORS[cat]
                    return f'<span style="background:{bg};color:{fg};border-radius:3px;padding:0 3px;font-weight:600;">{{{{{key}}}}}</span>'
                return m.group(0)
            return re.sub(r'\{\{([^}]+)\}\}', replacer, escaped).replace("\n", "<br>")

        legend_items = [
            ("personal", "Personal"), ("section", "Section totals"),
            ("question", "Question points"), ("summary", "Final total / grade / %"), ("meta", "Discretionary point"),
        ]
        legend_html = " &nbsp; ".join(
            f'<span style="background:{COLORS[k][1]};color:{COLORS[k][0]};border-radius:3px;padding:1px 6px;font-weight:600;font-size:0.85em;">{label}</span>'
            for k, label in legend_items
        )
        st.markdown("**Legend:** " + legend_html, unsafe_allow_html=True)
        col_preview, col_raw = st.columns([3, 2])
        with col_preview:
            st.markdown("**Preview (colour-coded)**")
            st.markdown(
                f'<div style="font-family:monospace;font-size:0.82em;background:#f8f9fa;border:1px solid #dee2e6;'
                f'border-radius:6px;padding:1rem;line-height:1.7;max-height:700px;overflow-y:auto;">'
                f'{colorize(raw_template)}</div>',
                unsafe_allow_html=True,
            )
        with col_raw:
            st.markdown("**Raw template (copy into Thunderbird)**")
            st.text_area("raw", value=raw_template, height=700, label_visibility="collapsed")
            st.download_button("📥 Download template.txt", data=raw_template.encode("utf-8"),
                               file_name="thunderbird_template.txt", mime="text/plain")

# ═══════════════════════════════════════════════════════════════════════════════
# ARCHIVE TAB (always accessible)
# ═══════════════════════════════════════════════════════════════════════════════

with tab_archive:
    st.subheader("Exam Archive")
    st.caption(
        "All exams saved via the sidebar appear here. "
        "You can also add individual questions manually. "
        "The archive is held in this browser tab only: download `archive.xlsx` to keep your changes."
    )

    if not archive_ok:
        st.warning("Archive folder not set or not found. Configure it in the sidebar.")
        st.stop()

    # ── Manual add ───────────────────────────────────────────────────────────
    with st.expander("➕ Add question manually", expanded=False):
        st.caption("Manually added items get semester = `manual`, exam = `none`, type = `NA`.")
        mc1, mc2, mc3 = st.columns(3)
        with mc1:
            man_section = st.text_input("Section / question type", key="man_section",
                                         placeholder="e.g. KPrim Questions")
        with mc2:
            man_qname = st.text_input("Question name / text", key="man_qname",
                                       placeholder="e.g. What is the effect of...")
        with mc3:
            man_notes = st.text_input("Notes (optional)", key="man_notes")

        if st.button("➕ Add to archive"):
            if not man_section.strip() or not man_qname.strip():
                st.warning("Section and question name are required.")
            else:
                manual_row = pd.DataFrame([{
                    "exam_name":      "none",
                    "semester":       "manual",
                    "exam_type":      "NA",
                    "source_file":    "manual",
                    "archived_at":    datetime.now().isoformat(timespec='seconds'),
                    "section":        man_section.strip(),
                    "question_index": None,
                    "question_name":  man_qname.strip(),
                    "n_students":     None,
                    "mean_score":     None,
                    "max_score":      None,
                    "notes":          man_notes.strip() if man_notes.strip() else None,
                }])
                try:
                    n = append_to_archive(archive_dir_input, manual_row)
                    if n > 0:
                        st.success(f'Added: \u201c{man_qname.strip()}\u201d')
                    else:
                        st.info("This question is already in the archive (matched on name + section).")
                except Exception as e:
                    st.error(f"Failed: {e}")

    st.divider()

    # ── View archive ──────────────────────────────────────────────────────────
    archive_df = load_archive(archive_dir_input)

    if archive_df.empty:
        st.info("Archive is empty. Save an exam via the sidebar or add items manually above.")
    else:
        # Summary by exam
        st.markdown("#### Summary")
        grp_cols = [c for c in ["exam_name", "semester", "exam_type", "source_file", "archived_at"] if c in archive_df.columns]
        summary = (
            archive_df.groupby(grp_cols)
            .agg(n_questions=("question_name", "count"))
            .reset_index()
            .sort_values(["semester", "exam_name"])
        )
        st.dataframe(summary, use_container_width=True, hide_index=True)

        # Full list
        st.markdown("#### All questions")
        show_cols = [c for c in
                     ["exam_name", "semester", "exam_type", "section", "question_index",
                      "question_name", "question_type", "notes", "n_students", "mean_score", "max_score"]
                     if c in archive_df.columns]
        sort_cols = [c for c in ["semester", "exam_name", "section", "question_index"] if c in archive_df.columns]
        st.dataframe(archive_df[show_cols].sort_values(sort_cols), use_container_width=True, hide_index=True)

        # Download archive
        if st.session_state.get("archive_dirty"):
            st.warning("Archive has unsaved changes. Download it to keep them.")
        st.download_button("📥 Download archive.xlsx", data=archive_xlsx_bytes(archive_df),
                           file_name="archive.xlsx", type="primary",
                           mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                           on_click=lambda: st.session_state.update(archive_dirty=False))

        # Delete a row
        st.markdown("#### Delete a question from archive")
        st.caption("Select by row number (as shown in the table above, 0-indexed).")
        row_idx = st.number_input("Row index to delete", min_value=0,
                                   max_value=max(0, len(archive_df) - 1), step=1, key="arc_del_idx")
        if len(archive_df) > 0:
            st.write("Selected:", archive_df.iloc[int(row_idx)][["exam_name", "section", "question_name"]].to_dict())
            if st.button("🗑️ Delete this row", type="secondary"):
                new_df = archive_df.drop(index=archive_df.index[int(row_idx)]).reset_index(drop=True)
                save_archive(archive_dir_input, new_df)
                st.rerun()

# ═══════════════════════════════════════════════════════════════════════════════
# EXAM GENERATOR TAB
# ═══════════════════════════════════════════════════════════════════════════════

with tab_examgen:
    st.subheader("Exam Generator")
    st.caption("Build a new exam by selecting questions from the archive. Filter, reorder, then download as Excel.")

    if not archive_ok:
        st.info("Set up the archive in the sidebar first.")
        st.stop()

    archive_df_gen = load_archive(archive_dir_input)
    if archive_df_gen.empty:
        st.info("Archive is empty. Save at least one exam via the sidebar or add items manually in the Archive tab.")
        st.stop()

    # ── Filters ───────────────────────────────────────────────────────────────
    st.markdown("#### Filter questions")
    fc1, fc2, fc3, fc4, fc5 = st.columns(5)
    with fc1:
        all_exams = sorted(archive_df_gen["exam_name"].unique())
        sel_exams = st.multiselect("Exam name", all_exams, default=all_exams, key="gen_exams")
    with fc2:
        all_sems = sorted(archive_df_gen["semester"].unique())
        sel_sems = st.multiselect("Semester", all_sems, default=all_sems, key="gen_sems")
    with fc3:
        all_types = sorted(archive_df_gen["exam_type"].unique())
        sel_types = st.multiselect("Exam type", all_types, default=all_types, key="gen_types")
    with fc4:
        all_sections = sorted(archive_df_gen["section"].unique())
        sel_sections = st.multiselect("Section", all_sections, default=all_sections, key="gen_sections")
    with fc5:
        all_qtypes = sorted(archive_df_gen["question_type"].dropna().unique()) if "question_type" in archive_df_gen.columns else []
        sel_qtypes = st.multiselect("Question type (Typ)", all_qtypes, default=all_qtypes, key="gen_qtypes")

    mask = (
        archive_df_gen["exam_name"].isin(sel_exams) &
        archive_df_gen["semester"].isin(sel_sems) &
        archive_df_gen["exam_type"].isin(sel_types) &
        archive_df_gen["section"].isin(sel_sections)
    )
    if sel_qtypes and "question_type" in archive_df_gen.columns:
        mask &= archive_df_gen["question_type"].isin(sel_qtypes)
    filtered = archive_df_gen[mask].copy().reset_index(drop=True)

    filtered["display"] = (
        "[" + filtered["semester"].str.upper() + " " + filtered["exam_type"] + "] " +
        filtered["section"] + " Q" + filtered["question_index"].astype(str) + ": " +
        filtered["question_name"]
    )

    st.markdown(f"**{len(filtered)} questions match the filter.**")
    show_cols_gen = [c for c in ["display", "exam_name", "semester", "exam_type",
                                  "section", "question_index", "question_name", "mean_score", "max_score"]
                     if c in filtered.columns]
    st.dataframe(filtered[show_cols_gen], use_container_width=True, hide_index=True)

    st.divider()

    # ── Basket ────────────────────────────────────────────────────────────────
    st.markdown("#### Build exam — select & order questions")

    if "exam_basket" not in st.session_state:
        st.session_state.exam_basket = []  # list of dicts with display + row data

    all_displays = filtered["display"].tolist()
    basket_displays = [item["display"] for item in st.session_state.exam_basket]

    # Add from archive
    to_add = st.multiselect(
        "Add from archive",
        [q for q in all_displays if q not in basket_displays],
        key="gen_add",
    )
    c_add1, c_add2 = st.columns(2)
    with c_add1:
        if st.button("➕ Add selected"):
            for d in to_add:
                match = filtered[filtered["display"] == d]
                if not match.empty:
                    st.session_state.exam_basket.append({"display": d, **match.iloc[0].to_dict()})
            st.rerun()
    with c_add2:
        if st.button("➕ Add all filtered"):
            for _, row in filtered.iterrows():
                if row["display"] not in [i["display"] for i in st.session_state.exam_basket]:
                    st.session_state.exam_basket.append({"display": row["display"], **row.to_dict()})
            st.rerun()

    # Add manually (goes to basket AND to archive)
    with st.expander("➕ Add question manually to this exam", expanded=False):
        st.caption("Adds the question to the archive (semester=manual, exam=none, type=NA) and to the current exam basket.")
        gm1, gm2 = st.columns(2)
        with gm1:
            gen_man_section = st.text_input("Section", key="gen_man_section", placeholder="e.g. KPrim Questions")
            gen_man_qname   = st.text_input("Question name", key="gen_man_qname", placeholder="e.g. What is...")
        with gm2:
            gen_man_notes = st.text_input("Notes (optional)", key="gen_man_notes")
        if st.button("➕ Add manual question"):
            if not gen_man_section.strip() or not gen_man_qname.strip():
                st.warning("Section and question name required.")
            else:
                manual_row = pd.DataFrame([{
                    "exam_name": "none", "semester": "manual", "exam_type": "NA",
                    "source_file": "manual",
                    "archived_at": datetime.now().isoformat(timespec='seconds'),
                    "section": gen_man_section.strip(),
                    "question_index": None,
                    "question_name": gen_man_qname.strip(),
                    "n_students": None, "mean_score": None, "max_score": None,
                    "notes": gen_man_notes.strip() or None,
                }])
                try:
                    append_to_archive(archive_dir_input, manual_row)
                except Exception:
                    pass
                disp = f"[MANUAL] {gen_man_section.strip()}: {gen_man_qname.strip()}"
                st.session_state.exam_basket.append({
                    "display": disp,
                    "exam_name": "none", "semester": "manual", "exam_type": "NA",
                    "section": gen_man_section.strip(), "question_index": None,
                    "question_name": gen_man_qname.strip(),
                    "mean_score": None, "max_score": None, "n_students": None,
                })
                st.rerun()

    # ── Ordered list ──────────────────────────────────────────────────────────
    if st.session_state.exam_basket:
        st.markdown("**Current exam order:**")
        for idx, item in enumerate(st.session_state.exam_basket):
            row = st.columns([6, 1, 1, 1])
            row[0].markdown(f"`{idx+1}.` {item['display']}")
            if row[1].button("▲", key=f"up_{idx}") and idx > 0:
                b = st.session_state.exam_basket
                b[idx-1], b[idx] = b[idx], b[idx-1]
                st.rerun()
            if row[2].button("▼", key=f"dn_{idx}") and idx < len(st.session_state.exam_basket) - 1:
                b = st.session_state.exam_basket
                b[idx], b[idx+1] = b[idx+1], b[idx]
                st.rerun()
            if row[3].button("✕", key=f"rm_{idx}"):
                st.session_state.exam_basket.pop(idx)
                st.rerun()

        if st.button("🗑️ Clear all"):
            st.session_state.exam_basket = []
            st.rerun()

        st.divider()
        st.markdown("#### Download new exam")

        ordered_rows = []
        for i, item in enumerate(st.session_state.exam_basket, start=1):
            ordered_rows.append({
                "exam_order":     i,
                "section":        item.get("section"),
                "question_index": item.get("question_index"),
                "question_name":  item.get("question_name"),
                "exam_name":      item.get("exam_name"),
                "semester":       item.get("semester"),
                "exam_type":      item.get("exam_type"),
                "mean_score":     item.get("mean_score"),
                "max_score":      item.get("max_score"),
                "n_students":     item.get("n_students"),
            })

        exam_out = pd.DataFrame(ordered_rows)
        buf = io.BytesIO()
        with pd.ExcelWriter(buf, engine="openpyxl") as writer:
            exam_out.to_excel(writer, index=False, sheet_name="New Exam")
        buf.seek(0)
        st.download_button(
            "📥 Download exam as Excel",
            data=buf.getvalue(),
            file_name="new_exam.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
    else:
        st.info("Add questions above to build the exam.")

_show_arc_status()
