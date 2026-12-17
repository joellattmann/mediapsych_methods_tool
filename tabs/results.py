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

_msg = "Upload the OLAT results export and the email list in the sidebar to use this tab."


INTRO_TABS = [
    ("Exam Results", "Grade distribution, failing students and Kulanzpunkt; an item analysis (share correct and "
                     "discrimination per question and statement); points, percent and grade for every student; "
                     "and the results email (German or English) with the files for Thunderbird's mail merge, "
                     "including test mails to yourself."),
    ("Item & Exam Archive", "All questions with their texts, answer keys and usage history, editable; and every "
                            "graded exam, ready to reopen with its full analysis."),
    ("Exam Generator", "Pick questions from the archive, arrange and edit them, and export an OLAT import file "
                       "and Word files (questions and solutions)."),
]


def _intro():
    """What the tool does, shown until an exam is loaded."""
    rows = "".join(f'<div style="margin:0 0 0.9rem 0;"><div style="font-weight:700;">{t}</div>'
                   f'<div style="color:#4b5563;">{d}</div></div>' for t, d in INTRO_TABS)
    st.markdown(
        '<div style="max-width:760px;margin:0.4rem 0 1.6rem 0;font-size:1rem;line-height:1.5;color:#111827;">'
        '<div style="font-size:1.45rem;font-weight:700;margin-bottom:0.3rem;">'
        '<a href="https://www.ikmz.uzh.ch/en/research/divisions/mediapsychology-and-methods.html" target="_blank" '
        'style="color:#2563eb;text-decoration:none;">Media Psychology &amp; Methods</a>: '
        'Exam Grading and Question Archive</div>'
        '<div style="color:#6b7280;margin-bottom:1.2rem;">Start in the sidebar: link an archive (optional), '
        'enter the exam details and upload the OLAT results export and the e-mail list.</div>'
        + rows + '</div>', unsafe_allow_html=True)


def render(ctx):
    bins = ctx.bins
    files_loaded = ctx.files_loaded
    grades = ctx.grades
    results = ctx.results

    if not files_loaded:
        _intro()
        st.info(_msg)
    else:
        from tabs import students, automail
        sub_grades, sub_items, sub_students, sub_mail = st.tabs(
            ["Grades", "Item analysis", "Student results", "Automail & Thunderbird"])
        with sub_grades:
            deans_list_block(ctx)
            grades_view(ctx)
        with sub_items:
            item_analysis_view(ctx, editable=True)
        with sub_students:
            students.students_view(ctx.results)
        with sub_mail:
            automail.render(ctx)


def deans_list_block(ctx):
    """Blue banner + download of the dean's office list with the grades filled in (if one was uploaded)."""
    f = getattr(ctx, "deans_file", None)
    if f is None:
        return
    try:
        data, rep = fill_deans_list(f.getvalue(), ctx.results)
    except Exception as e:
        st.error(f"Dean's list: {e}")
        return
    msg = f"Dean's list: grades filled in for {rep['filled']} of {rep['total']} student(s)."
    if rep["no_result"]:
        msg += f" {len(rep['no_result'])} on the list without a result (left empty)."
    if rep["not_on_list"]:
        msg += f" {len(rep['not_on_list'])} graded student(s) are not on the list."
    with st.container(key="deans_box"):
        c1, c2 = st.columns([4, 1], vertical_alignment="center")
        c1.markdown(msg)
        c2.download_button("Download Dean's list", data=data, file_name=f.name, use_container_width=True,
                           mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", key="deans_dl")
        if rep["no_result"]:
            with st.expander(f"Students without a result ({len(rep['no_result'])})"):
                html_table(with_name(pd.DataFrame(rep["no_result"])), max_height=320)


def grades_view(ctx, key="", final=False):
    """Grade distribution plot, failing students and Kulanzpunkt table."""
    bins, grades, results = ctx.bins, ctx.grades, ctx.results
    counts = results['grade'].value_counts().reindex(grades, fill_value=0)
    def bin_label(i):
        lo, hi = bins[i], bins[i + 1]
        if lo == -np.inf: return f"<{int(hi)}%"
        if hi == np.inf:  return f"≥{int(lo)}%"
        return f"{int(lo)}–{int(hi)-1}%"
    import plotly.graph_objects as go
    n = len(results)
    fail_count = int((results['grade'] < 4).sum())
    pass_pct = round(100 * (n - fail_count) / n, 1) if n else 0
    fail_pct = round(100 * fail_count / n, 1) if n else 0
    x = list(range(len(grades)))
    ticks = [f"<b>{g:g}</b><br><span style='color:#666666;font-size:11px'>{bin_label(i)}</span>"
             for i, g in enumerate(grades)]
    share = [round(100 * c / n, 1) if n else 0 for c in counts.values]
    fig = go.Figure(go.Bar(
        x=x, y=counts.values,
        marker=dict(color=["#dc3c3d" if g < 4 else "#257de0" for g in grades], cornerradius=4,
                    line=dict(width=0)),
        text=[str(int(c)) if c else "" for c in counts.values], textposition="outside",
        textfont=dict(color="#111827", size=12), cliponaxis=False,
        customdata=[[f"{g:g}", bin_label(i), share[i]] for i, g in enumerate(grades)],
        hovertemplate="<b>Grade %{customdata[0]}</b> (%{customdata[1]})<br>"
                      "%{y} student(s) · %{customdata[2]}%<extra></extra>"))
    cut = grades.index(4) - 0.5
    fig.add_vline(x=cut, line=dict(color="#c2c2c2", width=1.5, dash="dash"))
    top = max(counts.values.max(), 1) * 1.18
    fig.add_annotation(x=cut, y=top, text=f"← fail · {fail_count} ({fail_pct}%)", xanchor="right",
                       showarrow=False, font=dict(color="#dc3c3d", size=12), xshift=-6)
    fig.add_annotation(x=cut, y=top, text=f"pass · {n - fail_count} ({pass_pct}%) →", xanchor="left",
                       showarrow=False, font=dict(color="#257de0", size=12), xshift=6)
    fig.update_layout(
        title=dict(text=f"Grade distribution (n = {n})", x=0, font=dict(size=16, color="#111827")),
        plot_bgcolor="#ffffff", paper_bgcolor="#ffffff", bargap=0.28, height=430, showlegend=False,
        margin=dict(l=10, r=10, t=60, b=10), font=dict(family="Inter, Segoe UI, sans-serif", color="#111827"),
        hoverlabel=dict(bgcolor="#ffffff", bordercolor="#c2c2c2", font=dict(color="#111827")))
    fig.update_xaxes(tickvals=x, ticktext=ticks, title=dict(text="Grade (% range)", font=dict(color="#666666")),
                     showgrid=False, linecolor="#c2c2c2", fixedrange=True)
    fig.update_yaxes(title=dict(text="Students", font=dict(color="#666666")), gridcolor="#e7e7e7",
                     zeroline=False, rangemode="tozero", range=[0, top * 1.08], fixedrange=True,
                     tickfont=dict(color="#666666"))
    st.plotly_chart(fig, use_container_width=True, key=f"{key}grade_plot", config={
        "displaylogo": False, "displayModeBar": True,
        "modeBarButtonsToRemove": ["zoom2d", "pan2d", "select2d", "lasso2d", "zoomIn2d", "zoomOut2d",
                                   "autoScale2d", "resetScale2d"],
        "toImageButtonOptions": {"format": "png", "filename": "grade_distribution", "scale": 3}})
    names = results.rename(columns={"student_total": "Points", "percent_round": "Percent", "grade": "Grade"})
    failing = names[names["Grade"] < 4].sort_values(["Grade", "Points"], ascending=[False, False])
    st.write(f"**{len(failing)} student(s) currently failing:**")
    ft = failing[["Vorname", "Nachname", "Points", "Percent", "Grade"]].copy()
    ft["Percent"] = ft["Percent"].map(lambda v: f"{v}%")
    html_table(with_name(ft), grade_cols=("Grade",),
               cell_style=lambda c, v: "text-align:right;" if c == "Percent" else "")

    kp = results[results["disc_pt"] == 1].copy()
    awarded = bool(ctx.award_kp)
    cls, status = ("kp-ok", "Awarded") if awarded else ("kp-no", "Not awarded" if final else "Not awarded yet")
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


IA_NOTES = ("**Share correct** = share of points achieved (questions) or share answered correctly (statements). "
            "KPrim statements earn no points of their own (the question is scored as a whole), so they have "
            "no average points.",
            "**Discrimination** = correlation of the question/statement with the rest of the exam "
            "(total score without that question). Low or negative values mean strong students did not do "
            "better on it than weak students, so check the item. "
            "Statement answer keys come from the question texts; without them they are inferred from the scores.")
IA_LEGEND = ("Colours: discrimination 🟥 < 0.1 · 🟨 < 0.2 · 🟩 ≥ 0.2; share correct 🟨 very hard (< 20%) or "
             "very easy (> 95%).  \n– = everyone answered the same, so discrimination can't be calculated.")


def ia_with_keys(ctx):
    """Item analysis plus comparison keys: qkey = normalised question text, skey = normalised statement text
    (None where the wording is unknown, e.g. title-only questions with placeholder statements)."""
    import qbank as qb
    ia = qb.item_analysis(ctx.olat_items, ctx.olat_data, ctx.matches)
    qk = {}
    for i, m in enumerate(ctx.matches or [], start=1):
        q = (m or {}).get("q") if isinstance(m, dict) else None
        if q and qb.has_text(q):
            txt = qb.join_text([q.get("stem")] + [p.get("text") for p in q.get("parts") or [] if p.get("key") == "TEXT"])
            qk[i] = qb.norm(txt) or None
        else:
            qk[i] = None
    ia = ia.copy()
    ia["qkey"] = ia["no"].map(qk)
    ia["skey"] = [(qb.norm(t) or None) if lv != "question" and pd.notna(q) else None
                  for t, lv, q in zip(ia["item"], ia["level"], ia["qkey"])]
    return ia


def _align(ia, ref):
    """Reorder ia's questions to follow ref (best match first: same question text, then most shared statements);
    inside a matched question, statements shared with it come first in ref's order. Unmatched ones follow."""
    blocks = {n: g for n, g in ia.groupby("no", sort=False)}
    rblocks = [(n, g) for n, g in ref.groupby("no", sort=False)]
    used, out = set(), []
    for rn, rg in rblocks:
        rq = rg["qkey"].iloc[0]
        rs = [k for k in rg["skey"] if k]
        best, score = None, 0
        for n, g in blocks.items():
            if n in used:
                continue
            sc = (100 if rq and g["qkey"].iloc[0] == rq else 0) + len(set(k for k in g["skey"] if k) & set(rs))
            if sc > score:
                best, score = n, sc
        if best is None:
            continue
        used.add(best)
        g = blocks[best]
        head, st_ = g[g["level"] == "question"], g[g["level"] != "question"]
        order = {k: i for i, k in enumerate(rs)}
        st_ = st_.assign(_o=[order.get(k, 10_000 + j) for j, k in enumerate(st_["skey"])]).sort_values("_o")
        out.append(pd.concat([head, st_.drop(columns="_o")]))
    out += [g for n, g in blocks.items() if n not in used]
    return pd.concat(out) if out else ia


EXCL_NOTE = ("{n} question(s) excluded from grading: their points no longer count for the students' scores "
             "and are {m} the maximum points. Change this in the sidebar (section 4).")


def item_analysis_view(ctx, key="", compact=False, only_flagged=None, ref=None, align=False, editable=False):
    """Item analysis table. compact=True (side by side): no notes / filter / legend (shown once by the caller),
    no Section / Type / Max columns, and statements cut to two lines (full text on hover)."""
    import qbank as qb
    if not ctx.olat_items:
        st.info("Upload the OLAT results export in the sidebar.")
        return
    ia = ia_with_keys(ctx)
    hit = pd.Series(False, index=ia.index)
    if ref is not None:  # compare with another exam: same question / statement text -> highlighted
        rq, rs = set(ref["qkey"].dropna()), set(ref["skey"].dropna())
        hit = ((ia["level"] == "question") & ia["qkey"].isin(rq)) | ((ia["level"] != "question") & ia["skey"].isin(rs))
        if align:
            ia = _align(ia, ref)
            hit = hit.reindex(ia.index)
    excl = {int(n) for n in (getattr(ctx, "excluded", None) or [])}
    if not compact:
        for n in IA_NOTES:
            st.caption(n)
        if editable:
            st.caption("Tick a question in the Exclude column to leave it out of the grading.")
        only_flagged = st.checkbox("Only items with discrimination < 0.2", key=f"{key}ia_flag")
    if excl:
        st.info(EXCL_NOTE.format(n=len(excl), m="also removed from" if getattr(ctx, "excl_from_max", False)
                                 else "still included in") if editable else
                f"{len(excl)} question(s) were excluded from grading (#{', #'.join(map(str, sorted(excl)))}).")
    df = ia
    if only_flagged:
        df = df[df["r_it"].fillna(1) < 0.2]
    hit = hit.reindex(df.index).fillna(False)

    def item_html(t, lv, h=False):
        if lv == "question":
            html_ = f"<b>{_e(t)}</b>"
        else:
            txt = _e(str(t).replace(";", "; "))
            if compact:
                html_ = (f'<div title="{txt}" style="padding-left:1.4em;text-indent:-1.1em;overflow:hidden;'
                         f'display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;">↳ {txt}</div>')
            else:
                html_ = f'<div style="padding-left:1.4em;text-indent:-1.1em;overflow-wrap:anywhere;">↳ {txt}</div>'
        if h:  # same wording as in the other exam
            html_ = f'<div style="background:#bbf7d0;margin:-0.38rem -0.7rem;padding:0.38rem 0.7rem;">{html_}</div>'
        return html_

    ro = "" if editable else " ro"
    cols = {"Exclude": [(f'<span class="ckcell{ro}"><span class="ck{" on" if int(n) in excl else ""}"></span></span>'
                         if lv == "question" else "") for n, lv in zip(df["no"], df["level"])]} if (editable or excl) else {}
    cols["#"] = df["no"]
    if not compact:
        cols["Section"] = df["section"]
        cols["Type"] = df["no"].map(ia[ia["level"] == "question"].set_index("no")["type"])
    cols["Item"] = [item_html(t, lv, h) for t, lv, h in zip(df["item"], df["level"], hit)]
    cols["n"] = df["n"]
    cols["Ø"] = df["mean"]
    if not compact:
        cols["Max"] = df["max"]
    cols["Share correct" if not compact else "Correct"] = df["p"].map(lambda v: "" if pd.isna(v) else f"{round(100 * v)}%")
    cols["Discrimination" if not compact else "Discr."] = df["r_it"].round(2).astype(object).where(df["r_it"].notna(), "–")
    tbl = pd.DataFrame(cols)

    def style(col, v):
        if col in ("Discrimination", "Discr.") and isinstance(v, (int, float)) and not pd.isna(v):
            return ("background:#fecaca;" if v < 0.1 else "background:#fef3c7;" if v < 0.2
                    else "background:#d1fae5;")
        if col in ("Share correct", "Correct") and v:
            pct = float(str(v).rstrip("%"))
            return "background:#fef3c7;text-align:right;" if (pct < 20 or pct > 95) else "text-align:right;"
        return ""
    html_table(tbl, html_cols=("Item", "Exclude"), cell_style=style, max_height=700,
               merge_by="#", merge_cols=("Exclude", "#", "Section", "Type"),
               click_key="ia_excl" if editable else None, row_ids=list(df["no"]),
               row_classes=["excl" if int(n) in excl else "" for n in df["no"]] if (editable or excl) else None,
               widths={"Ø": "3.5rem", "n": "3rem", "Max": "3.5rem", "Section": "6rem", "Type": "4.5rem",
                       "Share correct": "6.5rem", "Discrimination": "7.5rem", "#": "2.2rem",
                       "Correct": "4.6rem", "Discr.": "4.2rem", "Exclude": "4.2rem"})
    if editable:  # hidden input that receives the tick-box clicks (processed in the sidebar, before grading)
        import json
        import streamlit.components.v1 as components
        from tabs.archive import _CLICK_JS
        with st.container(key="ia_excl_clickwrap"):
            st.text_input("click", key="ia_excl_click", label_visibility="collapsed")
        components.html("<script>(function(){const w=window.parent;if(w.__clickTbl)return;"
                        "const s=w.document.createElement('script');s.textContent=" + json.dumps(_CLICK_JS) +
                        ";w.document.head.appendChild(s);})();</script>", height=0)
    if not compact:
        st.caption(IA_LEGEND)


def _e(t):
    import html
    return html.escape(str(t))
