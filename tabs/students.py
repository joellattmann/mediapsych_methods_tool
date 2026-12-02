"""Students tab."""
import streamlit as st
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import re
import csv
import io
from datetime import datetime

from core import *

_msg = "Upload the OLAT results export and the email list in the sidebar to use this tab."


def render(ctx):
    files_loaded = ctx.files_loaded
    results = ctx.results

    if not files_loaded:
        st.info(_msg)
    else:
        students_view(results)


def students_view(results):
    """Student table: ID, name, points, percent, grade. With the Kulanzpunkt awarded, its students show the
    new points / percent with the old values in brackets."""
    r = results.sort_values("student_total", ascending=False)
    kp = (r["student_total_kp"] != r["student_total"]) if "student_total_kp" in r else pd.Series(False, index=r.index)

    def pts(row, new, old, suffix=""):
        n, o = _f(row[new]), _f(row[old])
        return f"{n}{suffix} ({o}{suffix})" if kp[row.name] else f"{o}{suffix}"

    t = pd.DataFrame({
        "Student ID": r["Matrikelnummer"], "Vorname": r["Vorname"], "Nachname": r["Nachname"],
        "Points": [pts(row, "student_total_kp", "student_total") for _, row in r.iterrows()],
        "Percent": [pts(row, "percent_kp", "percent_round", "%") for _, row in r.iterrows()],
        "Grade": r["grade"],
    })
    html_table(with_name(t), grade_cols=("Grade",), max_height=800, widths={"Student ID": "7rem"},
               cell_style=lambda c, v: "text-align:right;" if c in ("Percent", "Points") else "")
    if kp.any():
        st.caption("Kulanzpunkt awarded: new points / percent, the values before it in brackets.")


def _f(v):
    v = float(v)
    return str(int(v)) if v.is_integer() else f"{v:g}"
