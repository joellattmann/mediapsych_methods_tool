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
        t = results.rename(columns={"student_total": "Punkte", "percent_round": "Prozent", "grade": "Note"})
        t = t[["Matrikelnummer", "Vorname", "Nachname", "Punkte", "Prozent", "Note"]].sort_values("Punkte", ascending=False)
        html_table(with_name(t), grade_cols=("Note",), max_height=800)
