"""Examgen tab."""
import streamlit as st
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import re
import csv
import io
from datetime import datetime

from core import *


def render(ctx):
    archive_dir_input = ctx.archive_dir_input
    archive_ok = ctx.archive_ok

    st.subheader("Exam Generator")
    st.caption("Build a new exam by selecting questions from the archive. Filter, reorder, then download as Excel.")

    if not archive_ok:
        st.info("Set up the archive in the sidebar first.")
        return

    archive_df_gen = load_archive(archive_dir_input)
    if archive_df_gen.empty:
        st.info("Archive is empty. Save at least one exam via the sidebar or add items manually in the Archive tab.")
        return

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
