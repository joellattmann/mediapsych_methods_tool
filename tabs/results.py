"""Results tab."""
import streamlit as st
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import re
import csv
import io
from datetime import datetime

from core import *

_msg = "Upload both files in the sidebar to use this tab."


def render(ctx):
    bins = ctx.bins
    files_loaded = ctx.files_loaded
    grades = ctx.grades
    results = ctx.results

    if not files_loaded:
        st.info(_msg)
    else:
        sub_grades, sub_items = st.tabs(["Grades", "Item analysis"])
        with sub_grades:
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
            names = results.rename(columns={"student_total": "Points", "percent_round": "Percent", "grade": "Grade"})
            failing = names[names["Grade"] < 4].sort_values(["Grade", "Points"], ascending=[False, False])
            st.write(f"**{len(failing)} student(s) currently failing:**")
            html_table(with_name(failing[["Vorname", "Nachname", "Points", "Percent", "Grade"]]), grade_cols=("Grade",))

            kp = results[results["disc_pt"] == 1].copy()
            awarded = bool(ctx.award_kp)
            cls, status = ("kp-ok", "Awarded") if awarded else ("kp-no", "Not awarded yet")
            st.markdown(
                '<style>div[data-testid="stMarkdownContainer"] span.kp-ok { color:#16a34a !important; }'
                'div[data-testid="stMarkdownContainer"] span.kp-no { color:#dc2626 !important; }</style>'
                f'<div style="display:flex;justify-content:space-between;align-items:baseline;">'
                f'<span style="font-weight:700;">Kulanzpunkt Eligibility · {len(kp)} student(s)</span>'
                f'<span class="{cls}" style="font-weight:700;">{status}</span></div>',
                unsafe_allow_html=True)
            if len(kp):
                kp_tbl = pd.DataFrame({
                    "Vorname": kp["Vorname"], "Nachname": kp["Nachname"],
                    "Points before": kp["student_total"], "Points after": kp["student_total"] + 1,
                    "Grade before": kp["grade_before"], "Grade after": 4.0,
                })
                html_table(with_name(kp_tbl), grade_cols=("Grade before", "Grade after"))
        with sub_items:
            item_analysis_view(ctx)


def item_analysis_view(ctx):
    import qbank as qb
    if not ctx.olat_items:
        st.info("Upload the OLAT results export in the sidebar.")
        return
    ia = qb.item_analysis(ctx.olat_items, ctx.olat_data, ctx.matches)
    st.caption("**Difficulty** = share of points achieved (questions) or share answered correctly (statements). "
               "**Discrimination** = correlation of the question/statement with the rest of the exam "
               "(total score without that question). Low or negative values mean strong students did not do "
               "better on it than weak students, so check the item. "
               "Statement answer keys come from the question texts; without them they are inferred from the scores.")
    only_flagged = st.checkbox("Only items with discrimination < 0.2", key="ia_flag")
    df = ia
    if only_flagged:
        df = df[df["r_it"].fillna(1) < 0.2]
    tbl = pd.DataFrame({
        "#": df["no"], "Section": df["section"],
        "Item": [(f"<b>{_e(t)}</b>" if lv == "question" else f"&nbsp;&nbsp;&nbsp;↳ {_e(t)}")
                                 for t, lv in zip(df["item"], df["level"])],
        "Type": df["type"], "n": df["n"],
        "Avg points": df["mean"], "Max": df["max"],
        "Difficulty": df["p"], "Discrimination": df["r_it"],
    })

    def style(col, v):
        if col == "Discrimination" and v is not None and not pd.isna(v):
            return ("background:#fecaca;" if v < 0.1 else "background:#fef3c7;" if v < 0.2
                    else "background:#d1fae5;")
        if col == "Difficulty" and v is not None and not pd.isna(v):
            return "background:#fef3c7;" if (v < 0.2 or v > 0.95) else ""
        return ""
    html_table(tbl, html_cols=("Item",), cell_style=style, max_height=700)
    st.caption("Colours: discrimination 🟥 < 0.1 · 🟨 < 0.2 · 🟩 ≥ 0.2; difficulty 🟨 very hard (< 0.2) or very easy (> 0.95).")


def _e(t):
    import html
    return html.escape(str(t))
