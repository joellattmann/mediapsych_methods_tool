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
        _mk = lambda c: c.map(lambda v: "" if pd.isna(v) else str(v).strip().removesuffix(".0"))
        _em = emails[["Matrikelnummer", "E-Mail"]].assign(_mk=lambda d: _mk(d["Matrikelnummer"]))
        results_export = (results.assign(_mk=_mk(results["Matrikelnummer"]))
                          .merge(_em[_em["_mk"] != ""].drop(columns="Matrikelnummer").drop_duplicates("_mk"),
                                 on="_mk", how="left").drop(columns="_mk"))
        q_rename = build_question_rename(EXAM)
        results_export = results_export.rename(columns=q_rename)
        sec_rename = {sec: slugify(sec) for sec in sections}
        results_export = results_export.rename(columns=sec_rename)
        skip_cols = {'Vorname', 'Nachname', 'E-Mail'}
        for col in results_export.columns:
            if col not in skip_cols:
                results_export[col] = results_export[col].apply(fmt)
        de = st.session_state.get("tb_lang", "Deutsch") == "Deutsch"
        yes, no = ("Ja", "Nein") if de else ("Yes", "No")
        results_export['disc_pt'] = results_export['disc_pt'].apply(lambda x: yes if x == '1' else no)

        def to_csv(df):
            return df.to_csv(index=False, encoding="utf-8-sig", quoting=csv.QUOTE_ALL).encode("utf-8-sig")

        # ── Email text (generated from the sidebar, fully editable) ──────────
        ex_name = (ctx.sb_exam_name or "").strip()
        semester = (ctx.sb_semester or "").strip().upper()
        total_points = ctx.grading_max or full_points  # the points that count as 100 % (override in the sidebar)
        def sec_de(sec):
            """German section name for the common OLAT section types (others unchanged)."""
            low = sec.lower()
            for keys, name in ((("kprim",), "KPrim-Fragen"), (("short answer", "lückentext", "fill"), "Lückentexte"),
                               (("essay", "freitext", "offene"), "Essayfragen"),
                               (("single choice",), "Single-Choice-Fragen"),
                               (("multiple choice",), "Multiple-Choice-Fragen")):
                if any(k in low for k in keys):
                    return name
            return sec

        def num(v):
            return f"{v:g}"

        parts_txt = []
        for sec in sections:
            n = len(EXAM[sec])
            mp = maxpoints.get(sec, 0)
            each = mp / n if n else 0
            per_q = bool(n) and float(each * 2).is_integer()
            if de:
                parts_txt.append(f"die {sec_de(sec)} ergaben je {num(each)} Punkt{'e' if each != 1 else ''}"
                                 if per_q else f"die {sec_de(sec)} ergaben insgesamt {num(mp)} Punkte")
            else:
                parts_txt.append(f"{sec} were worth {num(each)} point{'s' if each != 1 else ''} each"
                                 if per_q else f"{sec} were worth {num(mp)} points in total")
        points_sentence = "; ".join(parts_txt) + "."
        points_sentence = points_sentence[0].upper() + points_sentence[1:]
        if ctx.award_kp:
            points_sentence += (" Studierenden, denen nur ein Punkt zum Bestehen fehlte, wurde ein Kulanzpunkt "
                                "gewährt." if de else
                                " Students who fell just one point short of passing were granted a "
                                "discretionary point (Kulanzpunkt).")

        no_sections = list(EXAM) == ["Total"]  # export without sections: no "listed by section" line
        kp_only = points_sentence.split(". ", 1)[1] if ctx.award_kp and ". " in points_sentence else ""
        if de:
            lines = [
                "Guten Tag {{Vorname}} {{Nachname}}", "",
                f"Nachfolgend finden Sie Ihre Resultate der Prüfung {ex_name} im {semester} zur Einsicht.", "",
                "Hinweis: Diese E-Mail wurde automatisch generiert. Bitte antworten Sie nur in dringenden Fällen. "
                "Für allgemeine Fragen nutzen Sie bitte das OLAT-Forum. "
                "Diese E-Mail ersetzt die Prüfungseinsicht auf OLAT.", "",
                ("Ihre Punkte sind unten nach Sektionen aufgelistet. " + points_sentence) if not no_sections else kp_only, "",
            ]
        else:
            lines = [
                "Dear {{Vorname}} {{Nachname}},", "",
                f"Please find below your examination results for the {ex_name} exam in {semester} semester for review.", "",
                "N.B.: this email was generated automatically. Please reply only in an emergency. "
                "For general questions, please use the OLAT forum. "
                "This email replaces the OLAT exam review (Prüfungseinsicht).", "",
                ("Your points are listed below by section. " + points_sentence) if not no_sections else kp_only, "",
            ]
        if no_sections and not kp_only:
            lines = lines[:-2]
        P = "Punkte" if de else "Points"
        for sec in EXAM:
            slug = slugify(sec)
            lines += [f"{sec_de(sec) if de else sec} (Total: {{{{{slug}}}}}/{num(maxpoints.get(sec, 0))} {P})", ""]
            xq = getattr(ctx, "excluded_q", None) or set()
            nx = " (nicht gewertet)" if de else " (not graded)"
            lines += [f"    \u2013 {q}: {{{{{slug}_{i}}}}} {P}" + (nx if q in xq else "") for i, q in enumerate(EXAM[sec], 1)]
            lines.append("")
        if de:
            lines += [
                "Kulanzpunkt erhalten?", "{{disc_pt}}", "",
                f"Insgesamt haben Sie {{{{student_total_kp}}}} von {num(total_points)} Punkten erreicht. "
                "Dies entspricht {{percent_kp}} % und der Note {{grade}}. Im Anhang finden Sie die vollständige "
                "Notenverteilung inklusive der (angepassten) Prozentgrenzen für jede Note.",
                "", "Freundliche Grüsse", f"Das {ex_name.replace(' ', '-')}-Team",
            ]
        else:
            lines += [
                "Discretionary Point awarded?", "{{disc_pt}}", "",
                f"In total, you achieved {{{{student_total_kp}}}} of {num(total_points)} points "
                "corresponding to a score of {{percent_kp}} % and a final grade of {{grade}}. "
                "Find attached the full grade distribution, including the (adjusted) percentage threshold for each grade.",
                "", "Kind regards,", f"The {ex_name} Team",
            ]
        generated = "\n".join(lines)
        # follow the sidebar until the text is edited by hand
        # (a language switch always rebuilds the text)
        lang_now = "de" if de else "en"
        if ("tb_text" not in st.session_state or st.session_state["tb_text"] == st.session_state.get("tb_gen_prev")
                or st.session_state.get("tb_lang_prev", lang_now) != lang_now):
            st.session_state["tb_text"] = generated
        st.session_state["tb_gen_prev"] = generated
        st.session_state["tb_lang_prev"] = lang_now

        h_l, h_m, h_r = st.columns([4, 1, 1], vertical_alignment="center")
        h_l.markdown("#### Email text")
        h_m.selectbox("Language", ["Deutsch", "English"], key="tb_lang", label_visibility="collapsed")
        h_r.button("Regenerate", key="tb_reset", use_container_width=True,
                   help="Discard your edits and rebuild the text from the sidebar settings.",
                   on_click=lambda: st.session_state.update(tb_text=generated))
        st.caption("Generated from the exam, sections, points and grading in the sidebar. Edit freely; "
                   "keep the {{placeholders}}, Thunderbird fills them in per student.")
        raw_template = st.text_area("Email text", key="tb_text", height=700, label_visibility="collapsed")

        # ── Test emails: a few real mails to yourself before sending to everyone ──
        st.markdown("#### Test emails")
        t1, t2 = st.columns([3, 1], vertical_alignment="bottom")
        raw = t1.text_input("Test emails", key="test_emails", label_visibility="collapsed",
                            placeholder="name@uzh.ch, other@uzh.ch, third@uzh.ch")
        test_emails = [e.strip() for e in re.split(r"[,;\s]+", raw) if e.strip()][:3]
        example_mails = results_export.head(len(test_emails)).copy()
        example_mails["E-Mail"] = test_emails[:len(example_mails)]
        t2.download_button("Test mails (.csv)", data=to_csv(example_mails),
                           file_name="pruefungseinsicht_tblexample.csv", mime="text/csv",
                           use_container_width=True, disabled=not test_emails,
                           help=None if test_emails else "Enter at least one test email.")
        st.caption("Up to 3 addresses, separated by commas. The test CSV sends the first students' results to "
                   "these addresses, so you can check the mail before sending it to everyone.")

        # ── Downloads ─────────────────────────────────────────────────────────
        st.markdown("#### Download")
        d1, d2 = st.columns(2)
        d1.download_button("Email template (.txt)", data=raw_template.encode("utf-8"),
                           file_name="thunderbird_template.txt", mime="text/plain", use_container_width=True)
        d2.download_button("All results (.csv)", data=to_csv(results_export),
                           file_name="pruefungseinsicht_tbl.csv", mime="text/csv", use_container_width=True)
