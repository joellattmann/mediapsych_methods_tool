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
    """Student table: ID, name, points, percent, grade."""
    t = results.rename(columns={"student_total": "Points", "percent_round": "Percent", "grade": "Grade"})
    t = t[["Matrikelnummer", "Vorname", "Nachname", "Points", "Percent", "Grade"]].sort_values("Points", ascending=False)
    t = t.rename(columns={"Matrikelnummer": "Student ID"})
    t["Percent"] = t["Percent"].map(lambda v: f"{v}%")
    html_table(with_name(t), grade_cols=("Grade",), max_height=800, widths={"Student ID": "7rem"},
               cell_style=lambda c, v: "text-align:right;" if c == "Percent" else "")
