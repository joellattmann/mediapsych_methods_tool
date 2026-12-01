"""Exam Generator tab: pick questions or single statements, arrange by drag & drop,
edit everything on one page, export OLAT import file + Word (questions / solutions)."""
import re
import uuid

import pandas as pd
import streamlit as st

import qbank as qb
from core import validate_semester
from tabs.archive import question_form, overview_table

try:
    from streamlit_sortables import sort_items
    HAVE_SORT = True
except Exception:  # component not available (e.g. offline) -> arrow buttons
    HAVE_SORT = False


def _uid():
    return uuid.uuid4().hex[:8]


def _gen():
    return st.session_state.setdefault("gen", [])


def _bump():
    st.session_state["gen_ver"] = st.session_state.get("gen_ver", 0) + 1


def _from_archive(bank, qid):
    q = qb.question_dict(bank, qid)
    return {"uid": _uid(), "src_qid": qid, "type": q["type"], "title": q["title"], "stem": q["stem"],
            "points": qb.clean(q["points"]) or ("2" if q["type"] == "KPRIM" else "1"), "topic": q["topic"],
            "min_len": q.get("min_len", ""), "max_len": q.get("max_len", ""),
            "parts": [dict(p, pid=_uid()) for p in q["parts"]]}


def _label(eq, i):
    return f"{i}. {eq['title'] or '(untitled)'}  ·  {qb.TYPE_LABEL[eq['type']]}  ·  {eq.get('points') or '?'} P  [{eq['uid']}]"


def _qlabel(eq, i):
    return f"{i}. {eq['title'] or '(untitled)'}  ·  {qb.TYPE_LABEL[eq['type']]}  ·  {eq.get('points') or '?'} P"


def _plabel(p, qi, j):
    t = re.sub(r"\s+", " ", p["text"])
    return f"{qi}{'ABCDEFGHIJKLMNOPQRSTUVWXYZ'[j % 26]}{j // 26 or ''}  {p['key'] or '?'}  {t[:90]}{'…' if len(t) > 90 else ''}"


SORT_CSS = """
.sortable-component { background: transparent; border: none; padding: 0; }
.sortable-container { background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 8px; }
.sortable-container-header { background: transparent; color: #334155; font-weight: 600; font-size: 0.85rem; }
.sortable-container-body { background: transparent; }
.sortable-item, .sortable-item:hover { background: #ffffff; color: #0f172a; border: 1px solid #e2e8f0;
  border-radius: 6px; font-size: 0.84rem; justify-content: flex-start; padding: 0.35rem 0.75rem;
  text-align: left; cursor: grab; }
.sortable-item:hover { border-color: #2563eb; }
"""


def render(ctx):
    bank = qb.get_bank()
    gen = _gen()
    ver = st.session_state.get("gen_ver", 0)
    st.subheader("Exam Generator")
    st.caption("1 · pick questions or single statements → 2 · drag to arrange and mix → "
               "3 · edit on this page → 4 · download. Questions are marked *planned* in the archive on download "
               "and become *used* once that exam's OLAT results are recorded.")

    # ── Exam info ─────────────────────────────────────────────────────────────
    c1, c2, c3 = st.columns([3, 1, 1])
    name = c1.text_input("New exam name", key="gen_name", placeholder="e.g. Rezeptions- und Wirkungsforschung")
    sem = c2.text_input("Semester", key="gen_sem", placeholder="e.g. fs27")
    etype = c3.selectbox("Type", ["Main", "Repeat"], key="gen_type")
    sem_ok = validate_semester(sem) if sem.strip() else False
    if sem.strip() and not sem_ok:
        st.warning("Semester must be hs/fs + 2-digit year, e.g. fs27.")
    label = qb.exam_label(name, sem, etype)

    # ── 1. Pick ───────────────────────────────────────────────────────────────
    st.markdown("#### 1 · Pick")
    Q = bank["Questions"]
    if Q.empty:
        st.info("Archive is empty. Load an archive or question files in the sidebar first, "
                "or start with an empty question below.")
        view = pd.DataFrame(columns=["qid", "title", "type", "topic", "statements", "used_in", "planned_in"])
    else:
        df = overview_table(bank)
        f1, f2, f3, f4 = st.columns([2.2, 1.3, 1.3, 1.2])
        search = f1.text_input("Search", key="gen_search")
        types = f2.multiselect("Type", qb.TYPES, key="gen_types", format_func=lambda t: qb.TYPE_LABEL[t])
        topics = f3.multiselect("Topic", sorted(df["topic"].dropna().astype(str).unique()), key="gen_topics")
        status = f4.selectbox("Show", ["all", "never used", "used", "complete keys only"], key="gen_status")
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
        elif status == "complete keys only":
            m &= df["missing_keys"] == 0
        view = df[m].reset_index(drop=True)

    tab_q, tab_s = st.tabs(["Whole questions", "Single statements"])
    with tab_q:
        sel = st.dataframe(view[["title", "type", "topic", "statements", "used_in", "planned_in"]] if not view.empty else view,
                           hide_index=True, use_container_width=True, height=260, on_select="rerun",
                           selection_mode="multi-row", key=f"gen_table_{ver}")
        rows = sel.selection.rows if sel and sel.selection else []
        b1, b2, b3 = st.columns([1.4, 1.2, 2])
        if b1.button(f"➕ Add {len(rows)} selected", disabled=not rows, key="gen_add_sel", type="primary"):
            for r in rows:
                gen.append(_from_archive(bank, view.loc[r, "qid"]))
            _bump()
            st.rerun()
        new_type = b3.selectbox("Empty question type", qb.TYPES, key="gen_new_type",
                                format_func=lambda t: qb.TYPE_LABEL[t], label_visibility="collapsed")
        if b2.button("➕ Empty question", key="gen_add_empty"):
            n = 4 if new_type == "KPRIM" else (0 if new_type == "ESSAY" else 2)
            gen.append({"uid": _uid(), "src_qid": None, "type": new_type, "title": "", "stem": "",
                        "points": "2" if new_type == "KPRIM" else "1", "topic": "", "min_len": "", "max_len": "",
                        "parts": [{"pid": _uid(), "text": "", "key": "", "extra": "", "origin_pid": None,
                                   "src_qid": None} for _ in range(n)]})
            _bump()
            st.rerun()
    with tab_s:
        st.caption("Pull individual statements from any question (filtered above) into a new or existing question.")
        opts = {}
        if not view.empty:
            stt = qb.statements_table(bank, view["qid"])
            for r in stt.itertuples():
                p = {"pid": r.pid, "text": qb.clean(r.text), "key": qb.clean(r.key), "extra": qb.clean(r.extra),
                     "origin_pid": r.origin_pid or r.pid}
                opts[f"{str(r.title)[:40]} › {p['key'] or '?'} | {p['text'][:90]}  [{r.pid}]"] = (r.qid, p)
        picked = st.multiselect("Statements", list(opts), key=f"gen_pick_st_{ver}",
                                placeholder="Type to search statements…")
        targets = ["New KPrim question"] + [_label(e, i) for i, e in enumerate(gen, 1) if e["type"] != "ESSAY"]
        target = st.selectbox("Add to", targets, key=f"gen_target_{ver}")
        if st.button("➕ Add statements", disabled=not picked, key="gen_add_st"):
            new_parts = [dict(opts[k][1], pid=_uid(), src_qid=opts[k][0]) for k in picked]
            if target == targets[0]:
                first = qb.question_dict(bank, opts[picked[0]][0])
                gen.append({"uid": _uid(), "src_qid": None, "type": "KPRIM", "title": first["title"],
                            "stem": first["stem"], "points": "2", "topic": first["topic"], "min_len": "",
                            "max_len": "", "parts": new_parts})
            else:
                uid = re.search(r"\[(\w+)\]$", target).group(1)
                next(e for e in gen if e["uid"] == uid)["parts"].extend(new_parts)
            _bump()
            st.rerun()

    if not gen:
        st.info("No questions in the new exam yet.")
        return

    # ── 2. Arrange (drag & drop) ──────────────────────────────────────────────
    st.markdown("#### 2 · Arrange")
    if HAVE_SORT:
        st.caption("Drag questions to reorder them. Below, drag statements within or between questions.")
        labels = [_qlabel(e, i) for i, e in enumerate(gen, 1)]
        new = sort_items(labels, direction="vertical", key=f"sort_q_{ver}", custom_style=SORT_CSS)
        if new != labels:
            by = dict(zip(labels, gen))
            st.session_state["gen"] = [by[l] for l in new]
            _bump()
            st.rerun()
        movable = [e for e in gen if e["type"] != "ESSAY"]
        if movable:
            pool, containers = {}, []
            for e in movable:
                qi = gen.index(e) + 1
                items = []
                for j, p in enumerate(e["parts"]):
                    lab = _plabel(p, qi, j)
                    pool[lab] = p
                    items.append(lab)
                containers.append({"header": _qlabel(e, qi), "items": items})
            st.caption("**Mix statements**: drag within a question to reorder, or into another question to move.")
            res = sort_items(containers, multi_containers=True, direction="vertical", key=f"sort_p_{ver}",
                             custom_style=SORT_CSS)
            if res != containers:
                for e, c in zip(movable, res):
                    e["parts"] = [pool[it] for it in c["items"]]
                _bump()
                st.rerun()
    else:
        st.caption("Use ▲ ▼ in each question to reorder.")

    # ── 3. Edit ───────────────────────────────────────────────────────────────
    st.markdown("#### 3 · Edit")
    for i, eq in enumerate(list(gen)):
        warn = qb.validate(eq)
        head = _qlabel(eq, i + 1) + (f"  ⚠️ {'; '.join(warn)}" if warn else "  ✅")
        with st.expander(head, expanded=False):
            fields, parts = question_form(eq, key=f"g_{eq['uid']}_{ver}")
            prev = {p["pid"]: p for p in eq["parts"]}
            eq.update(fields)
            eq["parts"] = [{"pid": p.get("pid") or _uid(), "text": p["text"], "key": p["key"],
                            "extra": p.get("extra", ""),
                            "origin_pid": prev.get(p.get("pid"), {}).get("origin_pid"),
                            "src_qid": prev.get(p.get("pid"), {}).get("src_qid")} for p in parts]
            a1, a2, a3, _ = st.columns([0.5, 0.5, 1, 4])
            if not HAVE_SORT:
                if a1.button("▲", key=f"up_{eq['uid']}", disabled=i == 0):
                    gen[i - 1], gen[i] = gen[i], gen[i - 1]
                    _bump()
                    st.rerun()
                if a2.button("▼", key=f"dn_{eq['uid']}", disabled=i == len(gen) - 1):
                    gen[i + 1], gen[i] = gen[i], gen[i + 1]
                    _bump()
                    st.rerun()
            if a3.button("✖ Remove", key=f"rm_{eq['uid']}"):
                gen.remove(eq)
                _bump()
                st.rerun()
    c1, c2 = st.columns([1, 5])
    if c1.button("Clear exam", key="gen_clear"):
        st.session_state["gen"] = []
        _bump()
        st.rerun()

    # ── 4. Generate ───────────────────────────────────────────────────────────
    st.markdown("#### 4 · Generate")
    total = sum(qb.to_num(e.get("points")) or 0 for e in gen)
    n_warn = sum(1 for e in gen if qb.validate(e))
    st.write(f"**{len(gen)} questions · {total:g} points**" + (f" · ⚠️ {n_warn} with warnings" if n_warn else ""))
    title = st.text_input("Title in Word file", key="gen_doc_title",
                          value=f'Prüfung "{name}", {sem.upper()}' if name else "")
    hints = {}
    with st.expander("Section instructions (Bearbeitungshinweis)"):
        for t in dict.fromkeys(e["type"] for e in gen):
            h, txt = qb.DEFAULT_HINTS[t]
            c1, c2 = st.columns([1, 4])
            hints[t] = (c1.text_input("Section", h, key=f"hint_h_{t}"), c2.text_input("Instruction", txt, key=f"hint_t_{t}"))
    ready = bool(name.strip()) and sem_ok
    if not ready:
        st.caption("Enter exam name and semester above to enable downloads.")
    user = qb.editor_name()

    def commit():
        new = qb.commit_planned(bank, st.session_state["gen"], label, user)
        st.session_state["gen_committed"] = (label, new)

    safe = re.sub(r"[^\w\-]+", "_", f"{name}_{sem}_{etype}").strip("_") or "exam"
    d1, d2, d3 = st.columns(3)
    d1.download_button("📥 OLAT import (.xlsx)", data=qb.export_olat_xlsx(gen), file_name=f"{safe}_OLAT_import.xlsx",
                       disabled=not ready, on_click=commit, use_container_width=True, type="primary",
                       mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    d2.download_button("📄 Word: questions", data=qb.export_docx(title, gen, False, hints),
                       file_name=f"{safe}.docx", disabled=not ready, on_click=commit, use_container_width=True,
                       mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document")
    d3.download_button("📄 Word: solutions", data=qb.export_docx(title, gen, True, hints),
                       file_name=f"{safe}_responses.docx", disabled=not ready, on_click=commit,
                       use_container_width=True,
                       mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document")
    if st.session_state.get("gen_committed", (None,))[0] == label:
        new = st.session_state["gen_committed"][1]
        st.success(f"Marked as planned for “{label}” in the archive"
                   + (f" ({new} new/changed question(s) added)" if new else "")
                   + ". Save the archive in the sidebar.")
