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
import qbank as qb
import streamlit.components.v1 as components
from styles import _dept_b64, _uzh_b64

EXPORT = ['label', 'EXAM', 'archive_dir_input', 'archive_ok', 'bins', 'emails', 'files_loaded', 'full_points', 'grades', 'maxpoints', 'results', 'sections', '_show_arc_status']


def render():
    """Render the sidebar (call inside `with st.sidebar:`). Returns the values the tabs need."""
    # ── Logo row: dept left, UZH right ──────────────────────────────────────
    # dept logo artwork fills ~71% of its canvas, the UZH seal ~97% of its height:
    # 60px here makes both circles ~43px wide; negative margins keep the row height at 44px
    dept_html = f'<img src="data:image/png;base64,{_dept_b64}" style="height:60px;margin:-8px 0 -8px -9px;">' if _dept_b64 else ''
    uzh_html  = f'<img src="data:image/png;base64,{_uzh_b64}"  style="height:44px;">' if _uzh_b64  else ''
    st.markdown(
        f'<div style="display:flex;justify-content:space-between;align-items:center;padding:0.5rem 0 0.8rem 0;">' +
        dept_html + uzh_html + '</div>',
        unsafe_allow_html=True,
    )
    st.header("Setup")

    # ── 0. Editor ─────────────────────────────────────────────────────────────
    st.text_input("Your name", key="editor_name", placeholder="e.g. Joël Lattmann",
                  help="Stored with every archive edit (edited_by / created_by).")
    if not (st.session_state.get("editor_name") or "").strip():
        st.caption("⚠️ Enter your name so archive edits are attributed.")

    # ── 1. Archive ────────────────────────────────────────────────────────────
    st.subheader("1. Archive")
    archive_dir_input = ""  # no filesystem: the archive lives in this browser tab
    bank = qb.get_bank()
    archive_upload = st.file_uploader(
        "exam_archive.zip (optional)", type=["zip", "xlsx"], key="archive_upload",
        help="Upload your saved archive. Leave empty to start a new one. "
             "A bare archive.xlsx (also the old format) works too.",
    )
    if archive_upload is not None:
        _sig = (archive_upload.name, archive_upload.size)
        if st.session_state.get("archive_sig") != _sig:
            try:
                kind = qb.load_archive_file(archive_upload.name, archive_upload.getvalue())
                bank = st.session_state["bank"]
                st.session_state["archive_sig"] = _sig
                st.session_state["archive_dirty"] = kind == "legacy"
                if kind == "legacy":
                    st.info("Old archive format converted. Save to keep the new format.")
            except Exception as e:
                st.error(f"Could not read archive: {e}")

    qfiles = st.file_uploader(
        "Question files (optional)", type=["xlsx"], accept_multiple_files=True, key="qfiles",
        help="OLAT import-format sheets (wording) or an item pool. Everything is added to the archive; "
             "duplicates are merged.",
    )
    done = st.session_state.setdefault("imported_sigs", {})
    for f in qfiles or []:
        _sig = f"{f.name}:{f.size}"
        if _sig not in done:
            try:
                qs, rep = qb.parse_question_workbook(f.getvalue())
                added, merged = qb.import_questions(qb.get_bank(), qs, qb.editor_name(), f"file: {f.name}")
                qb.keep_original("questions_originals", f.name, f.getvalue())
                done[_sig] = (added, merged, rep)
            except Exception as e:
                done[_sig] = (0, 0, {"error": str(e)})
        added, merged, rep = done[_sig]
        if "error" in rep:
            st.error(f"{f.name}: {rep['error']}")
        else:
            msg = f"{f.name}: {added} new, {merged} already in archive"
            if rep.get("skipped_types"):
                msg += " · skipped unsupported types: " + ", ".join(f"{k} ({v})" for k, v in rep["skipped_types"].items())
            st.caption("✅ " + msg)

    archive_ok = True
    _arc_status = st.empty()  # filled at end of script so it reflects this run's edits

    def _show_arc_status():
        b = qb.get_bank()
        dirty = st.session_state.get("archive_dirty", False)
        with _arc_status.container():
            nq = len(b["Questions"])
            st.caption(f"{nq} question(s) · {len(b['Parts'])} statement(s) · {len(b['Bin_Questions'])} in bin"
                       if nq else "Archive is empty (new archive).")
            st.download_button("💾 Save exam_archive.zip" + (" (unsaved changes)" if dirty else ""),
                               data=qb.archive_zip_bytes(), file_name="exam_archive.zip",
                               type="primary" if dirty else "secondary", key="save_archive_sb",
                               mime="application/zip",
                               on_click=lambda: st.session_state.update(archive_dirty=False),
                               use_container_width=True)
        # warn before closing the tab with unsaved changes
        components.html(
            "<script>try{window.parent.onbeforeunload=%s;}catch(e){}</script>"
            % ("function(e){e.preventDefault();e.returnValue='';return '';}" if dirty else "null"),
            height=0)
    st.caption("The archive lives in this browser tab only. Save it before closing or reloading.")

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

            else:
                st.warning("Enter max points per section.")
                full_points = 0
                files_loaded = False

    # ── 7. Record results in archive (needs only the results file) ────────────
    label = qb.exam_label(sb_exam_name, sb_semester, sb_exam_type)
    if results_file is not None:
        st.subheader("7. Record in archive")
        wording_file = st.file_uploader("Question wording for this exam (optional)", type=["xlsx"],
                                        key="wording_file",
                                        help="OLAT import-format file with the question texts. "
                                             "Matched to the results by title and order.")
        wording = None
        if wording_file is not None:
            import openpyxl
            sheets = openpyxl.load_workbook(io.BytesIO(wording_file.getvalue()), read_only=True).sheetnames
            sheet = st.selectbox("Sheet with this exam", sheets, key="wording_sheet") if len(sheets) > 1 else sheets[0]
            wb_rows = [tuple(r) for r in openpyxl.load_workbook(io.BytesIO(wording_file.getvalue()),
                                                                data_only=True, read_only=True)[sheet].iter_rows(values_only=True)]
            wording, _ = qb.parse_import_rows(wb_rows)
            st.caption(f"{len(wording)} question(s) in sheet")
        plans = qb.planned_exams(qb.get_bank())
        planned = st.selectbox("Planned exam in archive (optional)", ["—"] + plans, key="planned_link",
                               help="If this exam was built with the generator, pick it to link questions exactly.")
        planned = None if planned == "—" else planned
        sem_ok = validate_semester(sb_semester) if sb_semester.strip() else False
        can_save = bool(sb_exam_name.strip()) and sem_ok
        if not can_save:
            st.caption("Fill in exam name and a valid semester (section 2) to enable.")
        if st.button("💾 Record results in archive", disabled=not can_save):
            try:
                rep = qb.record_results(qb.get_bank(), results_file.getvalue(), label, qb.editor_name(),
                                        wording=wording, planned=planned)
                qb.keep_original("results_originals", results_file.name, results_file.getvalue())
                if wording_file is not None:
                    qb.keep_original("questions_originals", wording_file.name, wording_file.getvalue())
                st.success(f"Recorded {rep['items']} question(s) as used in “{label}”: "
                           f"{rep['matched_wording']} via wording, {rep['matched_planned']} via planned exam, "
                           f"{rep['matched_title']} via title, {rep['created']} new (title only).")
            except Exception as e:
                st.error(f"Recording failed: {e}")

    _l = locals()
    return SimpleNamespace(**{k: _l.get(k) for k in EXPORT})
