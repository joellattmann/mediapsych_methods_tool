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

_msg = "Upload both files in the sidebar to use this tab."


def render(ctx):
    files_loaded = ctx.files_loaded
    results = ctx.results

    if not files_loaded:
        st.info(_msg)
    else:
        t = results.rename(columns={"student_total": "Points", "percent_round": "Percent", "grade": "Grade"})
        t = t[["Matrikelnummer", "Vorname", "Nachname", "Points", "Percent", "Grade"]].sort_values("Points", ascending=False)
        html_table(with_name(t), grade_cols=("Grade",), max_height=800)
