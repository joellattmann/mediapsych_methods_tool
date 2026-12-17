"""Sidebar: archive upload, exam metadata, file upload, grading setup."""
import streamlit as st
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import re
import csv
import io
from datetime import datetime
from types import SimpleNamespace

from core import *
import qbank as qb
import streamlit.components.v1 as components
from styles import _dept_b64, _uzh_b64

EXPORT = ['label', 'olat_items', 'olat_data', 'matches', 'award_kp', 'sb_exam_name', 'sb_semester', 'EXAM', 'archive_dir_input', 'archive_ok', 'bins', 'emails', 'files_loaded', 'full_points', 'grading_max', 'grades', 'maxpoints', 'results', 'sections', '_show_arc_status', 'excluded', 'excluded_q', 'excl_from_max', 'deans_file']


GRADES = [1, 1.5, 2, 2.5, 3, 3.5, 4, 4.5, 5, 5.5, 6]
DEFAULT_CUTS = [5, 15, 25, 35, 45, 55, 65, 75, 85, 95]
TEST_USERS = {"testuser", "res-user"}


def match_emails(emails, results_raw):
    """Give the e-mail list a Matrikelnummer column (needed for the mail merge). E-mail lists without one
    are matched by Anmeldename, else by first + last name. Returns (emails, warning or None)."""
    emails = emails.copy()
    if "Matrikelnummer" in emails:
        return emails, None
    def key(d, cols):
        return pd.Series(["|".join(str(v).strip().lower() for v in r) for r in d[cols].itertuples(index=False)],
                         index=d.index)
    emails["Matrikelnummer"] = None
    for cols in (["Anmeldename"], ["Vorname", "Nachname"]):  # user name first, then name for the rest
        if all(c in emails and c in results_raw and results_raw[c].notna().any() for c in cols):
            r = results_raw.dropna(subset=cols)
            found = key(emails, cols).map(dict(zip(key(r, cols), r["Matrikelnummer"])))
            emails["Matrikelnummer"] = emails["Matrikelnummer"].where(emails["Matrikelnummer"].notna(), found)
    if emails["Matrikelnummer"].notna().any():
        return emails, None
    return emails, ("E-mails can't be matched to students: the results export has no names or user names "
                    "(anonymised export) and the e-mail list has no Matrikelnummer. Use a results export with "
                    "names, or an e-mail list with Matrikelnummer.")


def _detect_max(olat_items, olat_data, matches, sections, EXAM):
    """Max points per section, detected from archive question points or the best score per question."""
    per_item = qb.detect_max_points(olat_items, olat_data, matches)
    detected = {s: 0.0 for s in sections}
    counts = {s: 0 for s in sections}
    for it, (p, _src) in zip(olat_items, per_item):
        sec = it["section"] if it["section"] in detected else next(
            (s for s in sections if it["title"] in EXAM[s]), None)
        if sec:
            detected[sec] += p
            counts[sec] += 1
    from_q = sum(1 for _, src in per_item if src == "question")
    return detected, counts, from_q, len(per_item)


def _grade(results, sections, grading_max, cuts, award_kp):
    """Totals, percent, grade, Kulanzpunkt columns. `results` = OLAT rows (admin + section columns)."""
    results = results.copy()
    results[sections] = results[sections].fillna(0).astype(float)
    results['student_total'] = results[sections].sum(axis=1)
    results['percent'] = 100 / grading_max * results['student_total']
    results['percent_round'] = results['percent'].round().astype(int)
    results = results[~results['Vorname'].isin(TEST_USERS)].copy()
    bins = [-np.inf] + list(cuts) + [np.inf]

    def to_grade(points):
        pct = (100 / grading_max * points).round().astype(int)
        return pd.cut(pct, bins=bins, labels=GRADES, right=False).astype(float)

    results['grade'] = to_grade(results['student_total'])
    results['grade_before'] = results['grade']
    results['disc_pt'] = ((results['grade'] < 4) & (to_grade(results['student_total'] + 1) >= 4)).astype(int)
    results['student_total_kp'] = results['student_total']
    if award_kp:
        results.loc[results['disc_pt'] == 1, 'grade'] = 4.0
        results['student_total_kp'] = results['student_total'] + results['disc_pt']
    results['percent_kp'] = (100 / grading_max * results['student_total_kp']).round().astype(int)
    return results, bins


def _payload(results, olat_items, olat_data, matches, bins, award_kp, grading_max, sections, full_points,
             excluded=()):
    return {"results": results, "olat_items": olat_items, "olat_data": olat_data, "matches": matches,
            "bins": bins, "grades": GRADES, "award_kp": bool(award_kp), "grading_max": grading_max,
            "full_points": full_points, "sections": sections, "excluded": sorted(excluded)}


def _exclusions(label, n_items):
    """Question numbers (1-based, exam order) excluded from grading; updated from the Item analysis tick boxes."""
    from tabs.archive import table_clicks
    k = f"excl::{label}"
    if k not in st.session_state:  # start from what the archive stored for this exam
        E = qb.get_bank().get("Exams")
        row = E[E["exam"] == label] if E is not None and not E.empty else None
        st.session_state[k] = ({int(x) for x in re.findall(r"\d+", qb.clean(row["excluded"].iloc[0]))}
                               if row is not None and len(row) else set())
    ex = set(st.session_state[k])
    for c in table_clicks("ia_excl"):
        try:
            n = int(c)
        except ValueError:
            continue
        ex ^= {n}
    ex = {n for n in ex if 1 <= n <= n_items}
    st.session_state[k] = ex
    return ex


def _apply_exclusions(results, EXAM, excluded):
    """Remove the points of excluded questions from their section totals (max points stay the same).
    Returns (results, names of the excluded question columns)."""
    flat = [(s, q) for s in EXAM for q in EXAM[s]]
    names = set()
    results = results.copy()
    for n in excluded:
        if n <= len(flat):
            sec, q = flat[n - 1]
            names.add(q)
            results[sec] = (pd.to_numeric(results[sec], errors="coerce").fillna(0)
                            - pd.to_numeric(results[q], errors="coerce").fillna(0))
    return results, names


def _exam_date(name):
    d = re.search(r"\d{4}-\d{2}-\d{2}", name)
    return d.group(0) if d else qb.now()[:10]


def _default_graded(results_bytes, olat_items, olat_data, matches):
    """The graded exam with the default settings (detected max points, default cutoffs, no Kulanzpunkt),
    so 'Add exam to archive' already stores it. None if it cannot be graded yet."""
    results_raw, EXAM = parse_olat(results_bytes)
    sections = list(EXAM)
    cols = ["Vorname", "Nachname", "Matrikelnummer"] + [c for s in sections for c in [s, *EXAM[s]]]
    if any(c not in results_raw.columns for c in cols):
        return None
    detected, *_ = _detect_max(olat_items, olat_data, matches, sections, EXAM)
    full = sum(detected.values())
    if full <= 0:
        return None
    results, bins = _grade(results_raw[cols], sections, full, DEFAULT_CUTS, False)
    return _payload(results, olat_items, olat_data, matches, bins, False, full, sections, full)


def render():
    """Render the sidebar (call inside `with st.sidebar:`). Returns the values the tabs need."""
    # ── Logo row: dept left, UZH right ──────────────────────────────────────
    # dept logo artwork fills ~71% of its canvas, the UZH seal ~97% of its height:
    # 60px here makes both circles ~43px wide; negative margins keep the row height at 44px
    dept_html = f'<img src="data:image/png;base64,{_dept_b64}" style="height:68px;margin:-12px 0 -12px -10px;">' if _dept_b64 else ''
    uzh_html  = f'<img src="data:image/png;base64,{_uzh_b64}"  style="height:44px;">' if _uzh_b64  else ''
    st.markdown(
        f'<div style="display:flex;justify-content:space-between;align-items:center;padding:0.5rem 0 0.8rem 0;">' +
        dept_html + uzh_html + '</div>',
        unsafe_allow_html=True,
    )
    st.header("Setup")
    st.caption("Provide all files as .xlsx, max. 200 MB each. No data is stored.")

    # ── 1. Archive ────────────────────────────────────────────────────────────
    st.subheader("1. Archive")
    archive_dir_input = ""  # no filesystem: the archive lives in this browser tab
    bank = qb.get_bank()
    archive_upload = st.file_uploader(
        "Link archive (optional)", type=["xlsx"], key="archive_upload",
        help="Upload your saved archive. Leave empty to start a new one. Old-format archives are converted.",
    )
    if archive_upload is not None:
        _sig = (archive_upload.name, archive_upload.size)
        if st.session_state.get("archive_sig") != _sig:
            try:
                kind = qb.load_archive_file(archive_upload.name, archive_upload.getvalue())
                bank = st.session_state["bank"]
                st.session_state["archive_sig"] = _sig
                pruned = st.session_state.get("pruned_on_load", 0)
                st.session_state["archive_dirty"] = kind == "legacy" or bool(pruned)
                if kind == "legacy":
                    st.info("Old archive format converted. Save to keep the new format.")
                st.session_state["pruned_note"] = pruned
            except Exception as e:
                st.error(f"Could not read archive: {e}")
        if st.session_state.get("pruned_note"):
            st.caption(f"Removed {st.session_state['pruned_note']} unused title-only question(s) left over from "
                       "re-adding an exam. Save the archive to keep the cleaned version.")

    archive_ok = True

    # ── 2. Exam metadata (always shown, used for archive save) ────────────────
    st.subheader("2. Exam metadata")
    sb_exam_name = st.text_input(
        "Exam title",
        placeholder="e.g. Digital Technology Use & Well-being",
        key="sb_exam_name",
    )
    c_sem, c_type = st.columns([1, 1.3], vertical_alignment="top")
    sb_semester = c_sem.text_input("Semester", placeholder="e.g. fs26", key="sb_semester")
    with c_type.container(key="sb_type_wrap"):  # pushed down so "Main" lines up with the top of the box
        sb_exam_type = st.radio("Exam type", ["Main", "Repeat"], horizontal=True, key="sb_exam_type",
                                label_visibility="collapsed")
    if sb_semester.strip() and not validate_semester(sb_semester):
        st.warning("Must be hs/fs + 2-digit year, e.g. fs26.")

    st.divider()

    # ── 3. Load files ─────────────────────────────────────────────────────────
    st.subheader("3. Load files")
    results_file = st.file_uploader("Results (OLAT export)", type=["xlsx"])
    emails_file  = st.file_uploader("E-Mail list", type=["xlsx"])
    deans_file = st.file_uploader("Dean's list (optional)", type=["xlsx"], key="deans_file",
                                  help="Bewertungsliste from the dean's office. The grades are filled into its "
                                       "'Modulbewertung' column; download it under Exam Results › Grades.")
    qfile = st.file_uploader(
        "Question file (optional)", type=["xlsx"], key="qfile",
        help="OLAT import-format file (question wording) or an item pool. Its questions are added to the "
             "archive; duplicates are merged.",
    )
    qfiles = [qfile] if qfile is not None else []
    done = st.session_state.setdefault("imported_sigs", {})
    wording_sheets = {}  # "file › sheet" -> question dicts, used to link results to wording
    for f in qfiles or []:
        _sig = f"{f.name}:{f.size}"
        if _sig not in done:
            try:
                qs, rep = qb.parse_question_workbook(f.getvalue())
                added, merged = qb.import_questions(qb.get_bank(), qs, qb.editor_name(), f"file: {f.name}")
                done[_sig] = (added, merged, rep, qs)
            except Exception as e:
                done[_sig] = (0, 0, {"error": str(e)}, [])
        added, merged, rep, qs = done[_sig]
        if "error" in rep:
            st.error(f"{f.name}: {rep['error']}")
            continue
        if rep.get("skipped_types"):
            st.caption(f"{f.name}: skipped unsupported types: "
                       + ", ".join(f"{k} ({v})" for k, v in rep["skipped_types"].items()))
        for q in qs:
            if q.get("_sheet"):
                wording_sheets.setdefault(f"{f.name} › {q['_sheet']}", []).append(q)

    # link the results export to archive questions
    label = qb.exam_label(sb_exam_name, sb_semester, sb_exam_type)
    wording, planned, matches, olat_items, olat_data = None, None, [], [], None
    is_added = False
    add_pending = False  # the Add-exam button is showing (it saves everything, so no separate save button)
    if results_file is not None:
        olat_items, olat_data = qb.students_data(results_file.getvalue())
        link = "title"
        best = qb.best_sheet(wording_sheets, [it["title"] for it in olat_items])
        if best:  # question file uploaded: use the sheet whose titles fit these results best
            wording, link = wording_sheets[best], f"file:{best}"
        prev = st.session_state.get("recorded")
        was_planned = bool(prev and prev["sig"][:3] == (results_file.name, results_file.size, label)
                           and str(prev["sig"][3]).startswith("planned:"))
        if not wording and (was_planned or label in qb.planned_exams(qb.get_bank())):  # built with the Generator
            planned, link = label, f"planned:{label}"
        matches = qb.match_items(qb.get_bank(), olat_items, wording, planned)
        n_linked = sum(1 for m in matches if qb.has_text(m["q"]))
        st.caption(f"{n_linked} of {len(olat_items)} question(s) linked to question texts.")

        # add to archive: one click records the exam and downloads the updated archive
        sem_ok = validate_semester(sb_semester) if sb_semester.strip() else False
        if sb_exam_name.strip() and sem_ok:
            sig = (results_file.name, results_file.size, label, link)
            prev = st.session_state.get("recorded")
            is_added = bool(prev and prev["sig"] == sig)
            if is_added:
                rep = prev["rep"]
                st.success(f"Added to archive as used in “{label}” ({rep['items']} questions"
                           + (f", {rep['created']} title only" if rep["created"] else "") + ").")
            else:
                pkey = (sig, st.session_state.get("bank_rev", 0), qb.editor_name())
                pv = st.session_state.get("_preview")
                if not pv or pv["key"] != pkey:
                    nb = {k: v.copy() for k, v in qb.get_bank().items()}
                    if prev and prev["sig"][:2] == sig[:2]:  # same file, new name/link: replace old record
                        qb.unrecord(nb, prev["label"], prev["created"], dirty=False)
                    rep = qb.record_results(nb, results_file.getvalue(), label, qb.editor_name(),
                                            wording=wording, planned=planned, dirty=False)
                    try:
                        _pl = _default_graded(results_file.getvalue(), olat_items, olat_data, matches)
                        if _pl:
                            qb.save_exam(nb, label, _exam_date(results_file.name), _pl, qb.editor_name())
                    except Exception:
                        pass  # grading is stored later from the sidebar settings
                    pv = {"key": pkey, "bank": nb, "rep": rep, "xlsx": qb.bank_to_xlsx(nb),
                          "sig": sig, "label": label}
                    st.session_state["_preview"] = pv

                def _commit():
                    p_ = st.session_state["_preview"]
                    st.session_state["bank"] = p_["bank"]
                    st.session_state["recorded"] = {"sig": p_["sig"], "label": p_["label"],
                                                    "created": p_["rep"]["created_qids"], "rep": p_["rep"]}
                    qb.bump_rev()
                    st.session_state["archive_dirty"] = False

                add_pending = True
                st.download_button("Add exam to archive & download", data=pv["xlsx"], file_name="archive.xlsx",
                                   type="primary", on_click=_commit, use_container_width=True, key="add_exam",
                                   mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
                st.caption(f"Adds “{label}” to the archive and downloads the updated archive.xlsx. "
                           "Grading starts after this.")
        else:
            st.caption("Enter exam name and semester (section 2) to add this exam to the archive.")

    _arc_status = st.empty()  # filled at end of script so it reflects this run's edits

    def _show_arc_status():
        b = qb.get_bank()
        dirty = st.session_state.get("archive_dirty", False)
        with _arc_status.container():
            nq = len(b["Questions"])
            st.caption(f"{nq} question(s) · {len(b['Parts'])} statement(s) · {len(b['Bin_Questions'])} in bin"
                       if nq else "Archive is empty (new archive).")
            if dirty and not add_pending:  # later edits are saved with the round button (bottom right)
                st.caption("Unsaved changes: download with the round button at the bottom right.")
            elif nq and not dirty:
                st.caption("Archive saved.")
        # warn before closing the tab with unsaved changes
        components.html(
            "<script>try{window.parent.onbeforeunload=%s;}catch(e){}</script>"
            % ("function(e){e.preventDefault();e.returnValue='';return '';}" if dirty else "null"),
            height=0)
    if not add_pending:
        st.caption("The archive lives in this browser tab only. Save changes with the round download button "
                   "at the bottom right (blue = unsaved changes).")
    st.text_input("Your name (optional)", key="editor_name", placeholder="e.g. Max Mustermann",
                  help="Stored with every archive change (created_by / edited_by). Empty = unknown.")

    files_loaded = bool(results_file and emails_file and is_added)
    if not (results_file and emails_file):
        st.info("Upload results and e-mail list to grade.")
    elif not is_added:
        st.info("Add the exam to the archive (above) to start grading.")
    else:
        @st.cache_data
        def load_emails(file_bytes):
            return pd.read_excel(io.BytesIO(file_bytes))

        emails = load_emails(emails_file.getvalue())
        results_raw, EXAM = parse_olat(results_file.getvalue())
        emails, _email_note = match_emails(emails, results_raw)
        if _email_note:
            st.warning(_email_note)

        sections = list(EXAM)
        ADMIN = ["Vorname", "Nachname", "Matrikelnummer"]
        cols = ADMIN + [c for s in sections for c in [s, *EXAM[s]]]

        missing = [c for c in cols if c not in results_raw.columns]
        if missing:
            st.error(f"Columns not found: {missing}")
            files_loaded = False
        else:
            results = results_raw[cols].copy()
            excluded = _exclusions(label, len(olat_items))
            results, excluded_q = _apply_exclusions(results, EXAM, excluded)
            _test = results["Vorname"].astype(str).isin({"testuser", "res-user"})
            st.success(f"{int((~_test).sum())} students, {len(sections)} sections"
                       + (f" ({int(_test.sum())} test user(s) excluded)" if _test.any() else ""))

            # ── 4. Max points (detected) ──────────────────────────────────────
            st.subheader("4. Max points")
            detected, counts, from_q, n_items = _detect_max(olat_items, olat_data, matches, sections, EXAM)
            for s in sections:
                st.caption(f"{s}: {counts[s]} question(s) · {detected[s]:g} pts")
            st.caption("Detected from " + ("question points in the archive" if from_q == n_items
                                           else "the highest score achieved per question"
                                           + (f" ({from_q} from archive)" if from_q else "")) + ".")
            excl_from_max = False
            if excluded:  # excluded questions: by default their points also leave the max
                excl_from_max = st.checkbox(f"Remove excluded questions from max points ({len(excluded)})",
                                            value=True, key="excl_from_max",
                                            help="Unticked, the max stays the same and the excluded points are "
                                                 "simply lost for every student.")
                if excl_from_max:
                    per_item = qb.detect_max_points(olat_items, olat_data, matches)
                    flat = [s_ for s_ in EXAM for _ in EXAM[s_]]
                    for n in excluded:
                        if n <= len(flat) and n <= len(per_item):
                            detected[flat[n - 1]] = max(0.0, detected[flat[n - 1]] - per_item[n - 1][0])
                    st.caption("Max after removing excluded questions: "
                               + " · ".join(f"{s_}: {detected[s_]:g} pts" for s_ in sections))
            override = st.checkbox("Override max points?", key="mp_override")
            maxpoints = {}
            for s in sections:
                maxpoints[s] = (st.number_input(f"{s} (pts)", min_value=0.0, value=float(detected[s]), step=0.5,
                                                key=f"mp_{s}") if override else detected[s])
            full_points = sum(maxpoints.values())
            grading_max = (st.number_input("Grading max (pts)", min_value=1.0,
                                           value=float(full_points) if full_points > 0 else 1.0, step=0.5,
                                           key="grading_max", help="Points that count as 100 %.")
                           if override else full_points)
            st.write(f"**Total:** {full_points:g} pts · **Grading max:** {grading_max:g} pts")

            if full_points > 0:
                # ── 5. Grade cutoffs ──────────────────────────────────────────
                st.subheader("5. Grade cutoffs")
                grades = GRADES
                use_default = st.checkbox("Use default cutoffs?", value=True)
                if use_default:
                    cuts = DEFAULT_CUTS
                else:
                    st.caption("Cutoffs in % of grading max.")
                    cuts_dict = {}
                    for dv, g in zip(reversed(DEFAULT_CUTS), reversed(GRADES[1:])):
                        cuts_dict[g] = st.number_input(f"Grade {g}", value=float(dv), step=1.0, key=f"cut_{g}")
                    cuts = [cuts_dict[g] for g in GRADES[1:]]
                    if cuts != sorted(cuts):
                        st.error("Cutoffs must be ascending.")
                        cuts = DEFAULT_CUTS

                # ── 6. Kulanzpunkt ────────────────────────────────────────────
                st.subheader("6. Kulanzpunkt (discretionary point)")
                graded, bins = _grade(results, sections, grading_max, cuts, False)
                n_eligible = int(graded['disc_pt'].sum())
                st.write(f"{n_eligible} student(s) eligible")
                award_kp = st.checkbox(f"Award Kulanzpunkt ({n_eligible})?")
                if award_kp:
                    graded, bins = _grade(results, sections, grading_max, cuts, True)
                    st.success(f"Awarded to {n_eligible} student(s).")
                results = graded

                # keep the graded exam in the archive (Item & Exam Archive › Exam archive)
                try:
                    if qb.save_exam(qb.get_bank(), label, _exam_date(results_file.name),
                                    _payload(results, olat_items, olat_data, matches, bins, award_kp,
                                             grading_max, sections, full_points, excluded), qb.editor_name()):
                        qb.mark_dirty()
                except Exception as e:
                    st.warning(f"Could not store the graded exam in the archive: {e}")

            else:
                st.warning("No points detected. Tick 'Override max points' and enter them.")
                full_points = 0
                files_loaded = False

    _l = locals()
    return SimpleNamespace(**{k: _l.get(k) for k in EXPORT})
