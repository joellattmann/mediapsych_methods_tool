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
