"""Automail tab."""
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
    EXAM = ctx.EXAM
    emails = ctx.emails
    files_loaded = ctx.files_loaded
    full_points = ctx.full_points
    maxpoints = ctx.maxpoints
    results = ctx.results
    sections = ctx.sections

    if not files_loaded:
        st.info(_msg)
    else:
        # ── Build shared export df ────────────────────────────────────────────
        results_export = results.merge(emails[["Matrikelnummer", "E-Mail"]], on="Matrikelnummer", how="left")
        q_rename = build_question_rename(EXAM)
        results_export = results_export.rename(columns=q_rename)
        sec_rename = {sec: slugify(sec) for sec in sections}
        results_export = results_export.rename(columns=sec_rename)
        skip_cols = {'Vorname', 'Nachname', 'E-Mail'}
        for col in results_export.columns:
            if col not in skip_cols:
                results_export[col] = results_export[col].apply(fmt)
        results_export['disc_pt'] = results_export['disc_pt'].apply(lambda x: 'Yes' if x == '1' else 'No')

        def to_csv(df):
            return df.to_csv(index=False, encoding="utf-8-sig", quoting=csv.QUOTE_ALL).encode("utf-8-sig")

        # ── Test emails ───────────────────────────────────────────────────────
        st.markdown("#### Test emails")
        st.caption("Up to 3 addresses. The example CSV sends the first students' results to these addresses, "
                   "so you can check the mail before sending it to everyone.")
        tcols = st.columns(3)
        test_emails = [c.text_input(f"Test email {i+1}", key=f"test_email_{i}", placeholder="name@uzh.ch",
                                    label_visibility="collapsed").strip() for i, c in enumerate(tcols)]
        test_emails = [e for e in test_emails if e]
        example_mails = results_export.head(len(test_emails)).copy()
        example_mails["E-Mail"] = test_emails[:len(example_mails)]

        # ── Email text (generated from the sidebar, fully editable) ──────────
        ex_name = (ctx.sb_exam_name or "").strip()
        semester = (ctx.sb_semester or "").strip().upper()
        total_points = full_points
        parts_txt = []
        for sec in sections:
            n = len(EXAM[sec])
            mp = maxpoints.get(sec, 0)
            each = mp / n if n else 0
            parts_txt.append(f"{sec} were worth {each:g} point{'s' if each != 1 else ''} each"
                             if n and float(each * 2).is_integer() else f"{sec} were worth {mp:g} points in total")
        points_sentence = "; ".join(parts_txt) + "."
        points_sentence = points_sentence[0].upper() + points_sentence[1:]
        if ctx.award_kp:
            points_sentence += (" Students who fell just one point short of passing were granted a "
                                "discretionary point (Kulanzpunkt).")

        lines = [
            "Dear {{Vorname}} {{Nachname}},", "",
            f"Please find below your examination results for the {ex_name} exam in {semester} semester for review.", "",
            "N.B.: this email was generated automatically. Please reply only in an emergency. "
            "For general questions, please use the OLAT forum. "
            "This email replaces the OLAT exam review (Prüfungseinsicht).", "",
            "Your points are listed below by section. " + points_sentence, "",
        ]
        for sec in EXAM:
            slug = slugify(sec)
            lines += [f"{sec} (Total: {{{{{slug}}}}}/{maxpoints.get(sec, 0):g} Points)", ""]
            lines += [f"\u2022 {q}: {{{{{slug}_{i}}}}} Points" for i, q in enumerate(EXAM[sec], 1)]
            lines.append("")
        lines += [
            "Discretionary Point awarded?", "{{disc_pt}}", "",
            f"In total, you achieved {{{{student_total_kp}}}} of {total_points:g} points "
            "corresponding to a score of {{percent_kp}} % and a final grade of {{grade}}. "
            "Find attached the full grade distribution, including the (adjusted) percentage threshold for each grade.",
            "", "Kind regards,", f"The {ex_name} Team",
        ]
        generated = "\n".join(lines)
        # follow the sidebar until the text is edited by hand
        if "tb_text" not in st.session_state or st.session_state["tb_text"] == st.session_state.get("tb_gen_prev"):
            st.session_state["tb_text"] = generated
        st.session_state["tb_gen_prev"] = generated

        h_l, h_r = st.columns([5, 1], vertical_alignment="center")
        h_l.markdown("#### Email text")
        h_r.button("↺ Regenerate", key="tb_reset", use_container_width=True,
                   help="Discard your edits and rebuild the text from the sidebar settings.",
                   on_click=lambda: st.session_state.update(tb_text=generated))
        st.caption("Generated from the exam, sections, points and grading in the sidebar. Edit freely; "
                   "keep the {{placeholders}}, Thunderbird fills them in per student.")
        raw_template = st.session_state["tb_text"]

        COLORS = {
            "personal": ("#1a6fb5", "#dbeafe"), "section": ("#7c3aed", "#ede9fe"),
            "question": ("#065f46", "#d1fae5"), "summary": ("#b45309", "#fef3c7"),
            "meta":     ("#be185d", "#fce7f3"),
        }
        def colorize(text):
            import html as htmllib
            personal_keys  = {"Vorname", "Nachname"}
            summary_keys   = {"student_total_kp", "percent_kp", "grade"}
            meta_keys      = {"disc_pt"}
            section_slugs  = {slugify(s) for s in sections}
            question_slugs = {f"{slugify(s)}_{i}" for s in sections for i in range(1, len(EXAM[s]) + 1)}
            escaped = htmllib.escape(text)
            def replacer(m):
                key = m.group(1)
                if key in personal_keys:    cat = "personal"
                elif key in summary_keys:   cat = "summary"
                elif key in meta_keys:      cat = "meta"
                elif key in question_slugs: cat = "question"
                elif key in section_slugs:  cat = "section"
                else:                       cat = None
                if cat:
                    fg, bg = COLORS[cat]
                    return f'<span style="background:{bg};color:{fg};border-radius:3px;padding:0 3px;font-weight:600;">{{{{{key}}}}}</span>'
                return m.group(0)
            return re.sub(r'\{\{([^}]+)\}\}', replacer, escaped).replace("\n", "<br>")

        legend_items = [
            ("personal", "Personal"), ("section", "Section totals"),
            ("question", "Question points"), ("summary", "Final total / grade / %"), ("meta", "Discretionary point"),
        ]
        legend_html = " &nbsp; ".join(
            f'<span style="background:{COLORS[k][1]};color:{COLORS[k][0]};border-radius:3px;padding:1px 6px;font-weight:600;font-size:0.85em;">{label}</span>'
            for k, label in legend_items
        )
        st.markdown("**Legend:** " + legend_html, unsafe_allow_html=True)
        col_raw, col_preview = st.columns(2)
        with col_raw:
            raw_template = st.text_area("Email text", key="tb_text", height=700, label_visibility="collapsed")
        with col_preview:
            st.markdown(
                f'<div style="font-size:0.85em;background:#f8f9fa;border:1px solid #dee2e6;'
                f'border-radius:8px;padding:0.8rem 1rem;line-height:1.6;height:700px;overflow-y:auto;">'
                f'{colorize(raw_template)}</div>',
                unsafe_allow_html=True,
            )

        # ── Downloads ─────────────────────────────────────────────────────────
        d1, d2, d3 = st.columns(3)
        d1.download_button("📥 Email template (.txt)", data=raw_template.encode("utf-8"),
                           file_name="thunderbird_template.txt", mime="text/plain", use_container_width=True)
        d2.download_button("📥 All results (.csv)", data=to_csv(results_export),
                           file_name="pruefungseinsicht_tbl.csv", mime="text/csv", use_container_width=True)
        d3.download_button(f"📥 Test mails ({len(example_mails)}) (.csv)", data=to_csv(example_mails),
                           file_name="pruefungseinsicht_tblexample.csv", mime="text/csv",
                           use_container_width=True, disabled=not test_emails,
                           help=None if test_emails else "Enter at least one test email above.")
