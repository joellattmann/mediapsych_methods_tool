"""Exam Generator tab: pick questions or single statements, arrange by drag & drop,
edit everything on one page, export OLAT import file + Word (questions / solutions)."""
import io
import re
import uuid

import pandas as pd
import streamlit as st

import qbank as qb
from core import validate_semester
from tabs.archive import question_form, overview_table, display, table_clicks, click_table, filter_row, _text_height, search_box, apply_search, count_label

try:
    from streamlit_sortables import sort_items
    HAVE_SORT = True
except Exception:  # component not available (e.g. offline) -> arrow buttons
    HAVE_SORT = False


def _uid():
    return uuid.uuid4().hex[:8]


def _gen():
    return st.session_state.setdefault("gen", [])


def _reset_table():
    """Rebuild the pick table (needed when exam membership changes outside it)."""
    st.session_state["gen_tver"] = st.session_state.get("gen_tver", 0) + 1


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


def _plabel(p, qi, j, qtype="KPRIM"):
    from tabs.archive import key_symbol
    sym = p["key"] if p["key"] == "TEXT" or qtype in qb.GAP_TYPES else key_symbol(qtype, p["key"])
    t = re.sub(r"\s+", " ", p["text"])
    return f"{qi}{'ABCDEFGHIJKLMNOPQRSTUVWXYZ'[j % 26]}{j // 26 or ''}  {sym}  {t[:90]}{'…' if len(t) > 90 else ''}"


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


def _drag_script():
    """Make the question rows draggable (HTML5 drag & drop in the page). On drop, the new order is
    written into the hidden 'gen_order' field, which triggers a rerun that applies it."""
    import json
    import streamlit.components.v1 as components
    js = r"""
(function () {
  if (window.__genDnd) return; window.__genDnd = true;   // installed once, in the page itself
  const doc = document, SEL = 'div[class*="st-key-genq_"]';
  const rows = () => [...doc.querySelectorAll(SEL)];
  const uid = r => [...r.classList].find(c => c.startsWith("st-key-genq_")).slice(12);
  const clearMarks = () => rows().forEach(r => { r.style.boxShadow = ""; });
  function commit(order) {
    const inp = doc.querySelector('div[class*="st-key-gen_order_wrap"] input');
    if (!inp) return;
    const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value").set;
    inp.focus(); setter.call(inp, order.join(","));
    inp.dispatchEvent(new Event("input", { bubbles: true }));
    inp.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", code: "Enter", keyCode: 13, bubbles: true }));
    inp.blur();
  }
  const mark = () => rows().forEach(r => { if (!r.draggable) { r.draggable = true; r.style.cursor = "grab"; } });
  mark(); new MutationObserver(mark).observe(doc.body, { childList: true, subtree: true });
  doc.addEventListener("dragstart", e => {
    const r = e.target.closest && e.target.closest(SEL); if (!r) return;
    if (e.target.closest("input, textarea, [data-testid=stDataFrame], [data-testid=stExpanderDetails]")) { e.preventDefault(); return; }
    window.__genDrag = uid(r); r.style.opacity = "0.45";
    e.dataTransfer.effectAllowed = "move"; e.dataTransfer.setData("text/plain", window.__genDrag);
  }, true);
  doc.addEventListener("dragend", e => { rows().forEach(r => r.style.opacity = ""); clearMarks(); }, true);
  doc.addEventListener("dragover", e => {
    const r = e.target.closest && e.target.closest(SEL); if (!r || !window.__genDrag) return;
    e.preventDefault(); clearMarks();
    const b = r.getBoundingClientRect(), after = e.clientY > b.top + b.height / 2;
    r.style.boxShadow = after ? "0 3px 0 0 #2563eb" : "0 -3px 0 0 #2563eb"; r.dataset.after = after ? "1" : "";
  }, true);
  doc.addEventListener("drop", e => {
    const r = e.target.closest && e.target.closest(SEL); const src = window.__genDrag;
    window.__genDrag = null; clearMarks(); if (!r || !src) return;
    e.preventDefault(); if (src === uid(r)) return;
    const order = rows().map(uid).filter(u => u !== src);
    let i = order.indexOf(uid(r)); if (r.dataset.after) i += 1;
    order.splice(i, 0, src); commit(order);
  }, true);
})();
"""
    components.html("<script>(function(){const d=window.parent.document;if(window.parent.__genDnd)return;"
                    "const s=d.createElement('script');s.textContent=" + json.dumps(js) + ";d.head.appendChild(s);})();"
                    "</script>", height=0)


def _lang():
    return "en" if st.session_state.get("gen_lang") == "English" else "de"


def _hint(t):
    """(section heading, instruction) for a question type in the chosen language, as edited in Step 2."""
    lang = _lang()
    return st.session_state.get(f"hintval_{t}_{lang}", qb.HINTS[lang][t])


def _section_header(t, editable=True):
    """Section heading + instruction shown above each block of questions of one type (as in the Word file)."""
    lang = _lang()
    h, txt = _hint(t)
    label = "Instructions" if lang == "en" else "Bearbeitungshinweis"
    with st.container(key=f"gensec_{t}_{'e' if editable else uuid.uuid4().hex[:6]}"):
        if editable:
            c1, c2 = st.columns([1, 3])
            hk, tk = f"hint_h_{t}_{lang}", f"hint_t_{t}_{lang}"
            h2 = c1.text_input("Section", h, key=hk)
            t2 = c2.text_area(label, txt, key=tk, height=_text_height(st.session_state.get(tk, txt), 80))
            st.session_state[f"hintval_{t}_{lang}"] = (h2, t2)  # kept while the fields are hidden
        else:
            st.markdown(f"**{h}** · <span style='color:#6b7280;'>{label}: see above</span>",
                        unsafe_allow_html=True)


def render(ctx):
    bank = qb.get_bank()
    gen = _gen()
    ver = st.session_state.get("gen_ver", 0)
    st.subheader("Exam Generator")

    # ── Exam info ─────────────────────────────────────────────────────────────
    c1, c2, c3, c4 = st.columns([3, 1, 1, 1])
    name = c1.text_input("New exam name", key="gen_name", placeholder="e.g. Rezeptions- und Wirkungsforschung")
    sem = c2.text_input("Semester", key="gen_sem", placeholder="e.g. fs27")
    etype = c3.selectbox("Type", ["Main", "Repeat"], key="gen_type")
    c4.selectbox("Language", ["Deutsch", "English"], key="gen_lang",
                 help="Language of the section headings and instructions in the Word file.")
    sem_ok = validate_semester(sem) if sem.strip() else False
    if sem.strip() and not sem_ok:
        st.warning("Semester must be hs/fs + 2-digit year, e.g. fs27.")
    label = qb.exam_label(name, sem, etype)

    # ── 1. Pick ───────────────────────────────────────────────────────────────
    st.markdown("#### Step 1: Pick Questions")
    Q = bank["Questions"]
    if Q.empty:
        st.info("Archive is empty. Load an archive or question files in the sidebar first, "
                "or start with an empty question below.")
        view = pd.DataFrame(columns=["qid", "qtext", "title", "type", "topic", "statements", "keys_ok", "used_in", "planned_in"])
    else:
        df = overview_table(bank)
        term = search_box("gen_search", note="Click a question to add it to the exam, click again to remove it.")
        view = filter_row(apply_search(df, bank, term), "gen").reset_index(drop=True)

    count_label(len(view), len(Q) if not Q.empty else None)
    in_exam = {e.get("src_qid") for e in gen if e.get("src_qid")}
    for q in table_clicks("gen_tbl"):  # a click toggles the question in / out of the exam
        if q == "*all*":  # header tick box: add all shown questions, or remove them if all are in
            shown = list(view["qid"])
            if shown and all(x in in_exam for x in shown):
                st.session_state["gen"] = gen = [e for e in gen if e.get("src_qid") not in set(shown)]
                in_exam.difference_update(shown)
            else:
                for x in shown:
                    if x not in in_exam:
                        gen.append(_from_archive(bank, x))
                        in_exam.add(x)
        elif q in in_exam:
            st.session_state["gen"] = gen = [e for e in gen if e.get("src_qid") != q]
            in_exam.discard(q)
        elif q in set(Q["qid"]):
            gen.append(_from_archive(bank, q))
            in_exam.add(q)
    click_table(display(view, ["qtext", "type", "used_in", "title", "planned_in"], bank), list(view["qid"]),
                "gen_tbl", selected=in_exam, mode="toggle", max_height=420)

    def _add_empty(t):
        n = 4 if t == "KPRIM" else (0 if t == "ESSAY" or t in qb.GAP_TYPES else 2)
        _gen().append({"uid": _uid(), "src_qid": None, "type": t, "title": "", "stem": "",
                       "points": "2" if t == "KPRIM" else "1", "topic": "", "min_len": "", "max_len": "",
                       "parts": [{"pid": _uid(), "text": "", "key": "", "extra": "", "origin_pid": None,
                                  "src_qid": None} for _ in range(n)]})
        _bump()

    with st.popover("Empty question"):
        st.caption("Add a new question written from scratch:")
        for t in qb.TYPES:
            st.button(qb.TYPE_LABEL[t], key=f"gen_empty_{t}", on_click=_add_empty, args=(t,),
                      use_container_width=True)
    if not gen:
        st.info("No questions in the new exam yet.")
        return

    # ── 2. Arrange & edit ─────────────────────────────────────────────────────
    h_l, h_r = st.columns([5, 1], vertical_alignment="center")
    h_l.markdown("#### Step 2: Arrange & Edit")
    if h_r.button("Clear exam", key="gen_clear", use_container_width=True):
        st.session_state["gen"] = []
        _reset_table()
        _bump()
        st.rerun()
    summary = st.empty()  # filled after the editors below, so it reflects this run's edits
    # apply an order dropped in the browser (written into the hidden field by the drag script)
    order = st.session_state.get("gen_order", "")
    if order:
        uids = order.split(",")
        by = {e["uid"]: e for e in gen}
        if sorted(uids) == sorted(by):
            st.session_state["gen"] = gen = [by[u] for u in uids]
            _bump()
        st.session_state["gen_order"] = ""
    with st.container(key="gen_order_wrap"):
        st.text_input("order", key="gen_order", label_visibility="collapsed")

    mix = HAVE_SORT and st.toggle("Mix statements between questions", key="gen_drag",
                                  help="Shows the statements as drag-and-drop lists to move them within or "
                                       "between questions.")
    if mix:
        movable = [e for e in gen if e["type"] != "ESSAY" and e["type"] not in qb.GAP_TYPES]
        if movable:
            pool, containers = {}, []
            for e in movable:
                qi = gen.index(e) + 1
                items = []
                for j, p in enumerate(e["parts"]):
                    lab = _plabel(p, qi, j, e["type"])
                    pool[lab] = p
                    items.append(lab)
                containers.append({"header": _qlabel(e, qi), "items": items})
            st.caption("Drag statements within a question to reorder, or into another question to move them.")
            res = sort_items(containers, multi_containers=True, direction="vertical", key=f"sort_p_{ver}",
                             custom_style=SORT_CSS)
            if res != containers:
                for e, c in zip(movable, res):
                    e["parts"] = [pool[it] for it in c["items"]]
                _bump()
                st.rerun()
    else:
        prev_type, shown_types = None, set()
        for i, eq in enumerate(list(gen)):
            if eq["type"] != prev_type:  # new section: Bearbeitungshinweis above its questions (as in the Word file)
                prev_type = eq["type"]
                _section_header(eq["type"], editable=eq["type"] not in shown_types)
                shown_types.add(eq["type"])
            warn = qb.validate(eq)
            head = _qlabel(eq, i + 1) + (f"  ⚠️ {'; '.join(warn)}" if warn else "")
            with st.container(key=f"genq_{eq['uid']}"):
                with st.expander(head, expanded=False):
                    fields, parts = question_form(eq, key=f"g_{eq['uid']}_{ver}")
                    prev = {p["pid"]: p for p in eq["parts"]}
                    eq.update(fields)
                    eq["parts"] = [{"pid": p.get("pid") or _uid(), "text": p["text"], "key": p["key"],
                                    "extra": p.get("extra", ""),
                                    "origin_pid": prev.get(p.get("pid"), {}).get("origin_pid"),
                                    "src_qid": prev.get(p.get("pid"), {}).get("src_qid")} for p in parts]
                with st.container(key=f"genrm_{eq['uid']}"):  # ✕ shown at the right end of the row
                    if st.button("✕", key=f"rm_{eq['uid']}", help="Remove from exam"):
                        gen.remove(eq)
                        _reset_table()
                        _bump()
                        st.rerun()
        _drag_script()

    total = sum(qb.to_num(e.get("points")) or 0 for e in gen)
    warns = [(i, e, qb.validate(e)) for i, e in enumerate(gen, 1)]
    warns = [w for w in warns if w[2]]
    with summary.container():
        st.write(f"**{len(gen)} questions · {total:g} points**" + (f" · ⚠️ {len(warns)} with warnings" if warns else ""))
        if warns:
            st.warning("Check before exporting:\n" + "\n".join(
                f"- **{i}. {qb.clean(e.get('title')) or '(untitled)'}**: {', '.join(w)}" for i, e, w in warns))

    # ── Export ────────────────────────────────────────────────────────────────
    st.markdown("##### Export")
    title = (f'{"Exam" if _lang() == "en" else "Prüfung"} "{name.strip()}", {sem.strip().upper()}'
             if name.strip() else "")
    hints = {t: _hint(t) for t in dict.fromkeys(e["type"] for e in gen)}
    ready = bool(name.strip()) and sem_ok
    if not ready:
        st.caption("Enter exam name and semester above to enable downloads.")
    user = qb.editor_name()

    def commit():
        new = qb.commit_planned(bank, st.session_state["gen"], label, user)
        st.session_state["gen_committed"] = (label, new)

    safe = re.sub(r"[^\w\-]+", "_", f"{name}_{sem}_{etype}").strip("_") or "exam"
    import zipfile
    wbuf = io.BytesIO()
    with zipfile.ZipFile(wbuf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(f"{safe}.docx", qb.export_docx(title, gen, False, hints, _lang()))
        z.writestr(f"{safe}_responses.docx", qb.export_docx(title, gen, True, hints, _lang()))
    d1, d2 = st.columns(2)
    d1.download_button("OLAT import (.xlsx)", data=qb.export_olat_xlsx(gen), file_name=f"{safe}_OLAT_import.xlsx",
                       disabled=not ready, on_click=commit, use_container_width=True, type="primary",
                       mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    d2.download_button("Word (questions + solutions)", data=wbuf.getvalue(), file_name=f"{safe}_Word.zip",
                       disabled=not ready, on_click=commit, use_container_width=True, mime="application/zip",
                       help="A zip with both Word files: the exam and the version with solutions.")
    if st.session_state.get("gen_committed", (None,))[0] == label:
        new = st.session_state["gen_committed"][1]
        st.success(f"Marked as planned for “{label}” in the archive"
                   + (f" ({new} new/changed question(s) added)" if new else "")
                   + ". Save the archive with the round download button (bottom right).")
