"""Archive tab."""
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

    st.subheader("Exam Archive")
    st.caption(
        "All exams saved via the sidebar appear here. "
        "You can also add individual questions manually. "
        "The archive is held in this browser tab only: download `archive.xlsx` to keep your changes."
    )

    if not archive_ok:
        st.warning("Archive folder not set or not found. Configure it in the sidebar.")
        return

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
