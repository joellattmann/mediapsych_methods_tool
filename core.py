"""Shared helpers: formatting, OLAT parsing, archive (held in session state)."""
import streamlit as st
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import re
import csv
import io
from datetime import datetime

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
