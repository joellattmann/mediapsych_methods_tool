"""Exam Archive tab: browse, edit, delete (to bin), restore, add questions manually."""
import pandas as pd
import streamlit as st

import qbank as qb

KEY_OPTIONS = {"KPRIM": ["+", "-"], "SC": ["1", "0"], "MC": ["1", "0", "-1"], "FIB": ["TEXT", "1", "2"]}
KEY_HELP = {"KPRIM": "+ = true, − = false", "SC": "1 = correct, 0 = wrong",
            "MC": "points: 1 = correct, -1 / 0 = wrong",
            "FIB": "TEXT = text segment; a number = gap worth that many points (answers separated by ;)"}


def parts_editor(qtype, parts, key):
    """Editable statements table. Returns list of part dicts."""
    if qtype == "ESSAY":
        st.caption("Essay questions have no statements.")
        return []
    df = pd.DataFrame([{"text": p.get("text", ""), "key": p.get("key", ""), "extra": p.get("extra", ""),
                        "pid": p.get("pid", "")} for p in parts], columns=["text", "key", "extra", "pid"])
    cfg = {
        "text": st.column_config.TextColumn("Statement / option" if qtype != "FIB" else "Text or answers",
                                            width="large"),
        "key": st.column_config.SelectboxColumn("Key", options=KEY_OPTIONS.get(qtype, ["+", "-"]),
                                                help=KEY_HELP.get(qtype), width="small"),
        "extra": st.column_config.TextColumn("Gap length", width="small") if qtype == "FIB" else None,
        "pid": None,
    }
    out = st.data_editor(df, column_config=cfg, num_rows="dynamic", hide_index=True,
                         use_container_width=True, key=key)
    return [r for r in out.fillna("").to_dict("records") if str(r["text"]).strip() or r["key"] == "TEXT"]


def question_form(q, key, new=False):
    """Fields + statements editor. Returns (fields, parts)."""
    c1, c2, c3, c4 = st.columns([3, 1.2, 1.2, 0.8])
    title = c1.text_input("Title (as shown in OLAT)", q.get("title", ""), key=f"{key}_title")
    qtype = c2.selectbox("Type", qb.TYPES, index=qb.TYPES.index(q["type"]) if q.get("type") in qb.TYPES else 0,
                         key=f"{key}_type", format_func=lambda t: qb.TYPE_LABEL[t])
    topic = c3.text_input("Topic / lecture", qb.clean(q.get("topic")), key=f"{key}_topic")
    points = c4.text_input("Points", qb.clean(q.get("points")), key=f"{key}_points")
    stem = st.text_area("Question text", qb.clean(q.get("stem")), key=f"{key}_stem", height=90)
    fields = {"title": title, "type": qtype, "topic": topic, "points": points, "stem": stem}
    if qtype == "ESSAY":
        e1, e2 = st.columns(2)
        fields["min_len"] = e1.text_input("Min words", qb.clean(q.get("min_len")), key=f"{key}_min")
        fields["max_len"] = e2.text_input("Max words", qb.clean(q.get("max_len")), key=f"{key}_max")
    fields["notes"] = st.text_input("Notes", qb.clean(q.get("notes")), key=f"{key}_notes")
    parts = parts_editor(qtype, q.get("parts", []), key=f"{key}_parts")
    return fields, parts


LABELS = {"title": "Title", "type": "Type", "topic": "Topic", "points": "Points", "statements": "#",
          "statement_list": "Statements (click to expand)",
          "used_in": "Used in", "planned_in": "Planned in", "edited_by": "Edited by", "edited_at": "Edited at",
          "created_by": "Created by", "source": "Source"}


def statement_lists(bank, qids):
    """qid -> ["+  statement text", ...] for the list column."""
    P = bank["Parts"]
    P = P[P["qid"].isin(set(qids)) & (P["key"] != "TEXT")].sort_values(["qid", "pos"])
    return {q: [f"{k or '?'}  {t}" for k, t in zip(g["key"], g["text"])] for q, g in P.groupby("qid")}


STATEMENTS_COL = st.column_config.ListColumn("Statements (click to expand)", width="large")


def display(df, cols, bank=None):
    """Copy of df[cols] with readable type names and column labels (for st.dataframe).
    With bank given, adds a 'Statements' list column (key + text of every statement)."""
    out = df[cols].copy()
    if bank is not None:
        lists = statement_lists(bank, df["qid"]) if len(df) else {}
        out.insert(min(2, len(out.columns)), "statement_list", [lists.get(q, []) for q in df["qid"]])
    if "type" in out:
        out["type"] = out["type"].map(lambda t: qb.TYPE_LABEL.get(t, t))
    if "edited_at" in out:
        out["edited_at"] = out["edited_at"].astype(str).str.replace("T", " ")
    return out.rename(columns=LABELS)


def overview_table(bank):
    Q, P = bank["Questions"], bank["Parts"]
    qb.refresh_summaries(bank)
    nparts = P.groupby("qid").size() if not P.empty else pd.Series(dtype=int)
    missing = P[(P["key"].astype(str) == "") & (P["key"] != "TEXT")].groupby("qid").size() if not P.empty else pd.Series(dtype=int)
    df = Q.copy()
    df["statements"] = df["qid"].map(nparts).fillna(0).astype(int)
    df["missing_keys"] = df["qid"].map(missing).fillna(0).astype(int)
    return df


def render(ctx):
    bank = qb.get_bank()
    user = qb.editor_name()
    st.subheader("Exam Archive")
    st.caption("Every question you upload or build ends up here. Select a row to edit it. "
               "Deleted questions go to the bin and can be restored. Save the archive from the sidebar.")

    with st.expander("➕ Add question manually"):
        nk = st.session_state.setdefault("new_q_counter", 0)
        fields, parts = question_form({"type": "KPRIM", "parts": [{"text": "", "key": ""} for _ in range(4)]},
                                      key=f"new{nk}", new=True)
        if st.button("Add to archive", key="add_manual"):
            if not fields["title"].strip():
                st.warning("Title is required.")
            else:
                qid, created = qb.add_question(bank, {**fields, "parts": parts}, user, "manual")
                qb.mark_dirty()
                st.session_state["new_q_counter"] = nk + 1
                st.session_state["arc_selected"] = qid
                st.rerun() if created else st.info("An identical question already exists. It was selected.")

    supply_section(bank, user)

    Q = bank["Questions"]
    if Q.empty:
        st.info("Archive is empty. Upload an archive or question files in the sidebar, or add questions manually.")
        bin_section(bank, user)
        return

    df = overview_table(bank)
    f1, f2, f3, f4 = st.columns([2.2, 1.3, 1.3, 1.2])
    search = f1.text_input("Search title / text", key="arc_search")
    types = f2.multiselect("Type", qb.TYPES, key="arc_types", format_func=lambda t: qb.TYPE_LABEL[t])
    topics = f3.multiselect("Topic", sorted(df["topic"].dropna().astype(str).unique()), key="arc_topics")
    status = f4.selectbox("Show", ["all", "never used", "used", "planned", "missing answer keys"], key="arc_status")
    m = pd.Series(True, index=df.index)
    if search:
        s = search.lower()
        m &= df["title"].astype(str).str.lower().str.contains(s, regex=False) | \
             df["stem"].astype(str).str.lower().str.contains(s, regex=False)
    if types:
        m &= df["type"].isin(types)
    if topics:
        m &= df["topic"].astype(str).isin(topics)
    if status == "never used":
        m &= df["used_in"] == ""
    elif status == "used":
        m &= df["used_in"] != ""
    elif status == "planned":
        m &= df["planned_in"] != ""
    elif status == "missing answer keys":
        m &= df["missing_keys"] > 0
    view = df[m].reset_index(drop=True)
    st.caption(f"{len(view)} of {len(df)} question(s)")
    cols = ["title", "type", "topic", "points", "statements", "used_in", "planned_in", "edited_by", "edited_at",
            "created_by", "source"]
    sel = st.dataframe(display(view, cols, bank), hide_index=True, use_container_width=True, height=360,
                       on_select="rerun", selection_mode="single-row", key="arc_table",
                       column_config={"Title": st.column_config.TextColumn(width="medium"),
                                      "Statements (click to expand)": STATEMENTS_COL,
                                      "#": st.column_config.NumberColumn(width="small")})
    rows = sel.selection.rows if sel and sel.selection else []
    if rows:
        st.session_state["arc_selected"] = view.loc[rows[0], "qid"]
    qid = st.session_state.get("arc_selected")
    if qid and qid in set(Q["qid"]):
        edit_section(bank, qid, user)
    bin_section(bank, user)


def edit_section(bank, qid, user):
    q = qb.question_dict(bank, qid)
    st.markdown(f"#### Edit: {q['title'] or '(untitled)'}")
    meta = f"created {q['created_at']} by {q['created_by']}"
    if q.get("edited_at"):
        meta += f" · last edited {q['edited_at']} by {q['edited_by']}"
    if q.get("derived_from"):
        meta += f" · derived from {q['derived_from']}"
    st.caption(meta)
    ver = st.session_state.setdefault(f"ver_{qid}", 0)
    fields, parts = question_form(q, key=f"e_{qid}_{ver}")
    b1, b2, _ = st.columns([1, 1, 4])
    if b1.button("💾 Save changes", key=f"save_{qid}", type="primary"):
        qb.update_question(bank, qid, fields, parts, user)
        st.session_state[f"ver_{qid}"] = ver + 1
        st.rerun()
    if b2.button("🗑️ Delete (to bin)", key=f"del_{qid}"):
        qb.delete_question(bank, qid, user)
        st.session_state.pop("arc_selected", None)
        st.rerun()
    U = bank["Usage"]
    hist = U[U["qid"] == qid]
    if not hist.empty:
        with st.expander("Usage history", expanded=False):
            qh = hist[hist["pid"].isna()][["exam", "status", "n", "mean", "max", "difficulty", "discrimination",
                                            "recorded_by", "recorded_at"]]
            st.dataframe(qh.rename(columns={"exam": "Exam", "status": "Status", "mean": "Ø points", "max": "Max",
                                            "difficulty": "Difficulty", "discrimination": "Discrimination",
                                            "recorded_by": "Recorded by", "recorded_at": "Recorded at"}),
                         hide_index=True, use_container_width=True)
            ph = U[U["origin_pid"].isin([p["origin_pid"] for p in q["parts"]]) & (U["status"] == "used")]
            if not ph.empty:
                txt = {p["origin_pid"]: p["text"][:70] for p in q["parts"]}
                ph = ph.assign(statement=ph["origin_pid"].map(txt))[["statement", "exam", "n", "pct_correct"]] \
                       .rename(columns={"statement": "Statement", "exam": "Exam", "pct_correct": "% correct"})
                st.caption("Per statement (follows the statement across exams it was mixed into)")
                st.dataframe(ph, hide_index=True, use_container_width=True)


def supply_section(bank, user):
    """Add question texts to an exam that was recorded from OLAT results only."""
    exams = qb.used_exams(bank)
    Q = bank["Questions"]
    U = bank["Usage"]
    missing = {}
    for ex in exams:
        q = U[(U["exam"] == ex) & (U["status"] == "used") & U["pid"].isna()]["qid"]
        missing[ex] = int((Q[Q["qid"].isin(q)]["stem"].map(qb.clean) == "").sum())
    todo = [e for e in exams if missing[e]]
    with st.expander(f"📝 Supply question texts for an exam" + (f" ({len(todo)} exam(s) without texts)" if todo else "")):
        if not exams:
            st.caption("No exams recorded yet. Upload an OLAT results export in the sidebar.")
            return
        ex = st.selectbox("Exam", todo or exams, key="sup_exam",
                          format_func=lambda e: f"{e} · {missing[e]} question(s) without text")
        f = st.file_uploader("Question file for this exam", type=["xlsx"], key="sup_file",
                             help="OLAT import-format file. The sheet that fits the exam best is used; "
                                  "matching is by title and order.")
        if f is None:
            return
        qs, rep = qb.parse_question_workbook(f.getvalue())
        sheets = {}
        for q in qs:
            if q.get("_sheet"):
                sheets.setdefault(q["_sheet"], []).append(q)
        if not sheets:
            st.warning("No OLAT import-format sheet found in this file.")
            return
        titles = U[(U["exam"] == ex) & (U["status"] == "used") & U["pid"].isna()].sort_values("order")["olat_title"]
        best = qb.best_sheet(sheets, list(titles)) or list(sheets)[0]
        names = list(sheets)
        sheet = st.selectbox("Sheet", names, index=names.index(best), key="sup_sheet") if len(names) > 1 else names[0]
        if st.button("Apply question texts", type="primary", key="sup_apply"):
            qb.import_questions(bank, qs, user, f"file: {f.name}")
            r = qb.supply_wording(bank, ex, sheets[sheet], user)
            st.success(f"{r['filled'] + r['merged']} question(s) got their texts"
                       + (f", {r['kept']} already had texts" if r["kept"] else "")
                       + (f", {r['unmatched']} not found in the sheet" if r["unmatched"] else "") + ".")


def bin_section(bank, user):
    B = bank["Bin_Questions"]
    with st.expander(f"🗑️ Bin ({len(B)})"):
        if B.empty:
            st.caption("Bin is empty.")
            return
        st.dataframe(display(B, ["title", "type", "topic", "deleted_by", "deleted_at"])
                     .rename(columns={"deleted_by": "Deleted by", "deleted_at": "Deleted at"}),
                     hide_index=True, use_container_width=True)
        pick = st.selectbox("Restore", B["qid"], format_func=lambda q: B.loc[B["qid"] == q, "title"].iloc[0],
                            key="bin_pick")
        if st.button("♻️ Restore question", key="bin_restore"):
            qb.restore_question(bank, pick, user)
            st.rerun()
