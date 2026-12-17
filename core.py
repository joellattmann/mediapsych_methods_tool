"""Shared helpers: formatting, OLAT parsing, archive (held in session state)."""
import streamlit as st
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import re
import csv
import io
from datetime import datetime

# ═══════════════════════════════════════════════════════════════════════════════
# HELPERS
# ═══════════════════════════════════════════════════════════════════════════════

def slugify(name):
    name = name.lower()
    for a, b in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss"), ("é", "e"), ("è", "e"), ("à", "a")):
        name = name.replace(a, b)  # "Lückentext" -> lueckentext, not l_ckentext
    name = re.sub(r'[^a-z0-9]+', '_', name)
    return name.strip('_')

def build_question_rename(EXAM):
    rename = {}
    for sec_name, questions in EXAM.items():
        slug = slugify(sec_name)
        for i, q in enumerate(questions, start=1):
            rename[q] = f"{slug}_{i}"
    return rename

def fmt(x):
    if x == '' or (isinstance(x, float) and np.isnan(x)):
        return ''
    try:
        f = float(x)
        if f == int(f):
            return str(int(f))
        return str(f)
    except (ValueError, TypeError):
        return str(x)

def validate_semester(s):
    return bool(re.fullmatch(r'(hs|fs)\d{2}', s.strip(), re.IGNORECASE))


@st.cache_data
def olat_points_col(row1, start, end):
    """Points column of one question block (columns start..end-1 of an OLAT results export).
    Normally headed "Pkt"; in exports graded further in Excel it may be renamed ("Pkt neu 1", the question
    title, …), so otherwise the column right before the block's first "Kommentar" column is used."""
    import re as _re
    hdr = [str(row1[j]).strip() if isinstance(row1[j], str) else "" for j in range(start, end)]
    for k, h in enumerate(hdr):
        if h == "Pkt" or h.startswith("Pkt "):
            return start + k
    for k, h in enumerate(hdr):
        if h.startswith("Kommentar") and k > 0:
            return start + k - 1
    return None


def olat_question_cols(row0, row1):
    """{question title: points column} for every question block (blocks without answer columns such as
    '1_KP1' / '21_FIB1' / '27_U1', e.g. added grade columns, are skipped)."""
    import re as _re
    starts = [i for i, v in enumerate(row0) if isinstance(v, str) and v.strip()]
    out, seen = {}, {}
    for n, i in enumerate(starts):
        name = row0[i]
        if name.startswith('Sektion') or name.strip() in ('Kurs', 'Test'):
            continue
        end = starts[n + 1] if n + 1 < len(starts) else len(row0)
        if not any(isinstance(row1[j], str) and _re.fullmatch(r"\d+_[A-Za-z]+\d+", row1[j].strip())
                   for j in range(i, end)):
            continue
        pc = olat_points_col(row1, i, end)
        if pc is not None:
            k = seen[name] = seen.get(name, 0) + 1
            out[name if k == 1 else f"{name} ({k})"] = pc  # same title twice → "Title (2)"
    return out


def parse_olat(file_bytes):
    df_raw = pd.read_excel(io.BytesIO(file_bytes), header=None)
    row0 = df_raw.iloc[0]
    row1 = df_raw.iloc[1]

    # section totals: the column of each 'Sektion "…"' header (row 2 says "Punkte", or a renamed header)
    section_total_cols = {}
    for i, r0 in enumerate(row0):
        if isinstance(r0, str) and r0.startswith('Sektion'):
            name = r0.replace('Sektion ', '').strip('"').strip('\u201c').strip('\u201d')
            section_total_cols[name] = i
    question_cols = olat_question_cols(row0, row1)
    section_boundaries = sorted(section_total_cols.items(), key=lambda x: x[1])
    next_boundaries = [b[1] for b in section_boundaries[1:]] + [len(row0)]

    EXAM = {}
    for (sec_name, sec_col), next_col in zip(section_boundaries, next_boundaries):
        qs = [q for q, c in question_cols.items() if sec_col < c < next_col]
        EXAM[sec_name] = qs

    df = pd.read_excel(io.BytesIO(file_bytes), skiprows=1)
    rename_map = {df.columns[i]: sec for sec, i in section_total_cols.items()}
    df = df.rename(columns=rename_map)
    for q_name, col_idx in question_cols.items():
        orig = df.columns[col_idx]
        df = df.rename(columns={orig: q_name})
    if pd.isna(df['Matrikelnummer'].iloc[-1]):
        df = df.iloc[:-1]
    if not EXAM and question_cols:  # test without sections: one section with all questions
        qs = list(question_cols)
        df = df.copy()
        df["Total"] = df[qs].apply(pd.to_numeric, errors="coerce").sum(axis=1, min_count=1)
        EXAM = {"Total": qs}

    return df, EXAM


# ═══════════════════════════════════════════════════════════════════════════════
# HTML TABLES (bold headers, combined name column, grade shading)
# ═══════════════════════════════════════════════════════════════════════════════
import html as _html

# one shade per grade: reds below 4, greens from 4 upwards
GRADE_COLORS = {1.0: "#fecaca", 1.5: "#fecaca", 2.0: "#fcd5d5", 2.5: "#fcd5d5", 3.0: "#fde2e2", 3.5: "#feeeee",
                4.0: "#ecfdf5", 4.5: "#d1fae5", 5.0: "#a7f3d0", 5.5: "#6ee7b7", 6.0: "#34d399"}


def with_name(df, first="Vorname", last="Nachname", col="Name"):
    """Replace first/last name columns by one HTML 'Name' column with the last name in bold."""
    df = df.copy()
    df.insert(list(df.columns).index(first), col,
              [f"{_html.escape(str(f))} <b>{_html.escape(str(l))}</b>" for f, l in zip(df[first], df[last])])
    return df.drop(columns=[first, last])


def _fmt_cell(v):
    if v is None or (isinstance(v, float) and np.isnan(v)):
        return ""
    if isinstance(v, (float, np.floating)):
        return str(int(v)) if float(v).is_integer() else f"{v:.2f}".rstrip("0").rstrip(".")
    return str(v)


def html_table(df, html_cols=("Name",), grade_cols=(), cell_style=None, max_height=520, widths=None,
               merge_by=None, merge_cols=(), click_key=None, row_ids=None, row_classes=None):
    """Render a read-only table: bold sticky headers, optional grade shading.
    cell_style(col, value) -> css string, for custom colouring.
    merge_by / merge_cols: consecutive rows with the same merge_by value share one cell in merge_cols."""
    widths = {"Matrikelnummer": "9rem", **(widths or {})}
    head = "".join(f'<th style="{"width:" + widths[c] + ";" if c in widths else ""}">{_html.escape(str(c))}</th>'
                   for c in df.columns)
    body = []
    keys = list(df[merge_by]) if merge_by else []
    span = {}
    if merge_by:
        i = 0
        while i < len(keys):
            j = i
            while j + 1 < len(keys) and keys[j + 1] == keys[i]:
                j += 1
            span[i] = j - i + 1
            i = j + 1
    for ri, (_, r) in enumerate(df.iterrows()):
        tds = []
        for c in df.columns:
            v = r[c]
            rowspan = ""
            if merge_by and c in merge_cols:
                if ri not in span:
                    continue  # covered by the merged cell above
                rowspan = f' rowspan="{span[ri]}"'
                if span[ri] > 1:
                    rowspan += ' class="merged"' 
            txt = str(v) if c in html_cols else _html.escape(_fmt_cell(v))
            style = ""
            if c in grade_cols and v in GRADE_COLORS:
                style = f"background:{GRADE_COLORS[v]};font-weight:600;"
            elif cell_style:
                style = cell_style(c, v) or ""
            num = isinstance(v, (int, float, np.integer, np.floating)) and not isinstance(v, bool)
            tds.append(f'<td{rowspan} style="{style}{"text-align:right;" if num else ""}">{txt}</td>')
        rid = f' data-rowid="{_html.escape(str(row_ids[ri]), quote=True)}"' if row_ids is not None else ""
        rcls = f' class="{row_classes[ri]}"' if row_classes is not None and row_classes[ri] else ""
        body.append(f"<tr{rid}{rcls}>" + "".join(tds) + "</tr>")
    st.markdown(
        f"""<div style="max-height:{max_height}px;overflow:auto;border:1.5px solid #e2e8f0;border-radius:10px;margin-bottom:1.6rem;">
<table style="width:100%;border-collapse:collapse;font-size:0.85rem;"{(' class="iatbl"' if click_key or row_classes is not None else "") + (f' data-tbl="{click_key}" data-mode="ckonly"' if click_key else "")}>
<thead><tr style="position:sticky;top:0;background:#f8fafc;">{head}</tr></thead>
<tbody>{''.join(body)}</tbody></table></div>
<style>
div[data-testid="stMarkdownContainer"] table th {{ font-weight:700; color:#0f172a; text-align:left;
  padding:0.45rem 0.7rem; border-bottom:1.5px solid #e2e8f0; white-space:nowrap; }}
div[data-testid="stMarkdownContainer"] table td {{ padding:0.38rem 0.7rem; border-bottom:1px solid #f1f5f9; }}
div[data-testid="stMarkdownContainer"] table td.merged {{ vertical-align:top; border-bottom:1.5px solid #e2e8f0;
  background:#fafafa; }}
</style>""", unsafe_allow_html=True)


# ═══════════════════════════════════════════════════════════════════════════════
# DEAN'S OFFICE LIST (Bewertungsliste): fill in the grades
# ═══════════════════════════════════════════════════════════════════════════════
def fill_deans_list(file_bytes, results, grade_col="grade"):
    """Write each student's grade into the 'Modulbewertung' column of the dean's office list, matched by
    Matrikelnummer (digits only, so '24-742-959' = '24742959'). Only those cells change; layout, protection
    and drop-downs stay. Grades are written as text with two decimals ('4.50'), as in the list's drop-down.
    Returns (xlsx bytes, report dict)."""
    import openpyxl
    digits = lambda v: re.sub(r"\D", "", str(v)) if v is not None and not (isinstance(v, float) and pd.isna(v)) else ""
    wb = openpyxl.load_workbook(io.BytesIO(file_bytes))
    ws, hdr, mcol, gcol = None, None, None, None
    for sh in wb.worksheets:
        for row in sh.iter_rows(min_row=1, max_row=min(sh.max_row, 40)):
            vals = {str(c.value).strip(): c.column for c in row if c.value is not None}
            if "Modulbewertung" in vals:
                m = [col for v, col in vals.items() if v.lower().startswith("matrikel")]
                if m:
                    ws, hdr, gcol, mcol = sh, row[0].row, vals["Modulbewertung"], m[0]
                    break
        if ws is not None:
            break
    if ws is None:
        raise ValueError("No 'Modulbewertung' / 'Matrikel…' header found in the dean's list.")
    ncol = next((c.column for c in ws[hdr] if str(c.value).strip() == "Nachname"), None)
    vcol = next((c.column for c in ws[hdr] if str(c.value).strip() == "Vorname"), None)
    grade_of = {digits(m): g for m, g in zip(results["Matrikelnummer"], results[grade_col]) if digits(m)}
    filled, no_result, seen = 0, [], set()
    for r in range(hdr + 1, ws.max_row + 1):
        mk = digits(ws.cell(r, mcol).value)
        if not mk:
            continue
        g = grade_of.get(mk)
        if g is None or pd.isna(g):
            no_result.append({"Vorname": str(ws.cell(r, vcol).value or "") if vcol else "",
                              "Nachname": str(ws.cell(r, ncol).value or "") if ncol else "",
                              "Matrikelnummer": str(ws.cell(r, mcol).value or "")})
            continue
        ws.cell(r, gcol).value = f"{float(g):.2f}"
        filled += 1
        seen.add(mk)
    not_on_list = [m for m in grade_of if m not in seen]
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue(), {"filled": filled, "no_result": no_result, "not_on_list": not_on_list,
                            "total": filled + len(no_result)}
