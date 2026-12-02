"""Grading & Automail. Entry point: `streamlit run tool.py`.

Layout:
  styles.py      global CSS + logos
  core.py        shared helpers (OLAT parsing, grading utils, archive in session state)
  sidebar.py     setup panel; returns a context object used by the tabs
  tabs/*.py      one module per tab, each with render(ctx)
"""
import streamlit as st

st.set_page_config(page_title="Grading & Automail", layout="wide", page_icon="🎓")

import styles
import sidebar
from tabs import results, students, automail, archive, examgen

styles.inject_css()

tab_results, tab_students, tab_automail_tb, tab_archive, tab_examgen = st.tabs([
    "Overall Exam Results", "Student Results", "Automail & Thunderbird", "Exam & Item Archive", "Exam Generator"
])

with st.sidebar:
    ctx = sidebar.render()

for tab, mod in [(tab_results, results), (tab_students, students), (tab_automail_tb, automail),
                 (tab_archive, archive), (tab_examgen, examgen)]:
    with tab:
        try:
            mod.render(ctx)
        except Exception as e:  # keep the other tabs usable if one fails
            st.error(f"This tab hit an error: {e}")
            st.exception(e)

ctx._show_arc_status()

# floating "download archive" button (bottom right), always the latest state of the archive
import qbank as qb
if len(qb.get_bank()["Questions"]):
    dirty = st.session_state.get("archive_dirty", False)
    with st.container(key="float_save" + ("_dirty" if dirty else "")):
        st.download_button("⬇", data=qb.cached_xlsx(), file_name="archive.xlsx", key="float_save_btn",
                           help="Download the updated archive.xlsx" + (" (unsaved changes)" if dirty else ""),
                           mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                           on_click=lambda: st.session_state.update(archive_dirty=False))
