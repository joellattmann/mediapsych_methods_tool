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

        # ── Automail ──────────────────────────────────────────────────────────
        st.subheader("Mail Merge CSV")
        st.write("**Test emails (first 3 students):**")
        test_emails = [st.text_input(f"Test email {i+1}", key=f"test_email_{i}") for i in range(3)]
        example_mails = results_export.head(3).copy()
        if all(test_emails):
            example_mails['E-Mail'] = test_emails
        def to_csv(df):
            return df.to_csv(index=False, encoding="utf-8-sig", quoting=csv.QUOTE_ALL).encode("utf-8-sig")
        col1, col2 = st.columns(2)
        with col1:
            st.download_button("📥 Download all results", data=to_csv(results_export),
                               file_name="pruefungseinsicht_tbl.csv", mime="text/csv")
        with col2:
            st.download_button("📥 Download example (3 test mails)", data=to_csv(example_mails),
                               file_name="pruefungseinsicht_tblexample.csv", mime="text/csv")

        st.divider()

        # ── Thunderbird ───────────────────────────────────────────────────────
        st.subheader("Thunderbird Mail-Merge Template Generator")
        st.caption("Configure the fields below, then copy the generated template into Thunderbird's Mail Merge template file.")
        with st.expander("⚙️ Template settings", expanded=True):
            col_a, col_b = st.columns(2)
            with col_a:
                ex_name = (ctx.sb_exam_name or "").strip()
                tb_exam_name  = st.text_input("Exam name", value=ex_name)
                tb_semester   = st.text_input("Semester", value=(ctx.sb_semester or "").strip().upper())
                tb_team_name  = st.text_input("Sign-off team name", value=f"The {ex_name} Team" if ex_name else "")
            with col_b:
                total_points = full_points
                st.metric("Total points (from sidebar)", f"{total_points:g}")
                parts_txt = []
                for sec in sections:
                    n = len(EXAM[sec])
                    mp = maxpoints.get(sec, 0)
                    each = mp / n if n else 0
                    parts_txt.append(f"{sec} were worth {each:g} point{'s' if each != 1 else ''} each"
                                     if n and float(each * 2).is_integer() else f"{sec} were worth {mp:g} points in total")
                auto_sentence = "; ".join(parts_txt) + "."
                if ctx.award_kp:
                    auto_sentence += (" Students who fell just one point short of passing were granted a "
                                      "discretionary point (Kulanzpunkt).")
                points_sentence = st.text_area(
                    "Points-per-question sentence (generated from the exam)",
                    value=auto_sentence[0].upper() + auto_sentence[1:],
                    height=120,
                )
                custom_para = st.text_area("Custom paragraph (optional)", value="", height=80,
                                           help="E.g. adjustment notice. Leave blank to omit.")
        with st.expander("✏️ Section display names (optional overrides)", expanded=False):
            st.caption("Override OLAT section names for the email template only.")
            section_labels = {s: st.text_input(s, value=s, key=f"tb_label_{s}") for s in sections}

        def build_section_block(exam_structure, maxpoints_dict, section_labels_dict):
            blocks = []
            for sec in exam_structure:
                slug = slugify(sec)
                label = section_labels_dict.get(sec, sec)
                mp = maxpoints_dict.get(sec, 0)
                q_lines = [(q, "{{" + f"{slug}_{i}" + "}}") for i, q in enumerate(exam_structure[sec], 1)]
                blocks.append((label, int(mp), "{{" + slug + "}}", q_lines))
            return blocks

        def assemble_template(exam_name, semester, custom_para, points_sentence, blocks, total_points, team_name):
            lines = [
                "Dear {{Vorname}} {{Nachname}},", "",
                f"Please find below your examination results for the {exam_name} exam in {semester} semester for review.", "",
                "N.B.: this email was generated automatically. Please reply only in an emergency. "
                "For general questions, please use the OLAT forum. "
                "This email replaces the OLAT exam review (Prüfungseinsicht).",
            ]
            if custom_para.strip():
                lines += ["", custom_para.strip()]
            intro = "Your points are listed below by section."
            if points_sentence.strip():
                intro += " " + points_sentence.strip()
            lines += ["", intro, ""]
            for label, mp_int, sec_ph, q_lines in blocks:
                lines.append(f"{label} (Total: {sec_ph}/{mp_int} Points)")
                lines.append("")
                for q_name, q_ph in q_lines:
                    lines.append(f"\u2022 {q_name}: {q_ph} Points")
                lines.append("")
            lines += [
                "Discretionary Point awarded?", "{{disc_pt}}", "",
                f"In total, you achieved {{student_total_kp}} of {total_points} points "
                f"corresponding to a score of {{percent_kp}} % and a final grade of {{grade}}. "
                f"Find attached the full grade distribution, including the (adjusted) percentage threshold for each grade.",
                "", "Kind regards,", team_name,
            ]
            return "\n".join(lines)

        blocks = build_section_block(EXAM, maxpoints, section_labels)
        raw_template = assemble_template(tb_exam_name, tb_semester, custom_para, points_sentence, blocks, total_points, tb_team_name)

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
        col_preview, col_raw = st.columns([3, 2])
        with col_preview:
            st.markdown("**Preview (colour-coded)**")
            st.markdown(
                f'<div style="font-family:monospace;font-size:0.82em;background:#f8f9fa;border:1px solid #dee2e6;'
                f'border-radius:6px;padding:1rem;line-height:1.7;max-height:700px;overflow-y:auto;">'
                f'{colorize(raw_template)}</div>',
                unsafe_allow_html=True,
            )
        with col_raw:
            st.markdown("**Raw template (copy into Thunderbird)**")
            st.text_area("raw", value=raw_template, height=700, label_visibility="collapsed")
            st.download_button("📥 Download template.txt", data=raw_template.encode("utf-8"),
                               file_name="thunderbird_template.txt", mime="text/plain")
