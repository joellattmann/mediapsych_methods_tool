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
        student_table = results[['Matrikelnummer', 'Vorname', 'Nachname', 'student_total', 'percent_round', 'grade']].copy()
        student_table = student_table.rename(columns={'grade': 'Note', 'percent_round': 'Prozent', 'student_total': 'Punkte'})
        st.dataframe(student_table.sort_values('Punkte', ascending=False), use_container_width=True, hide_index=True)
