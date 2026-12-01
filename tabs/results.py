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
