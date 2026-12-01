"""Sidebar: archive upload, exam metadata, file upload, grading setup."""
import streamlit as st
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import re
import csv
import io
from datetime import datetime
from types import SimpleNamespace

from core import *
from styles import _dept_b64, _uzh_b64

EXPORT = ['EXAM', 'archive_dir_input', 'archive_ok', 'bins', 'emails', 'files_loaded', 'full_points', 'grades', 'maxpoints', 'results', 'sections', '_show_arc_status']


def render():
    """Render the sidebar (call inside `with st.sidebar:`). Returns the values the tabs need."""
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

    _l = locals()
    return SimpleNamespace(**{k: _l.get(k) for k in EXPORT})
