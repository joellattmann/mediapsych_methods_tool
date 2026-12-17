"""Exam Archive tab: browse, edit, delete (to bin), restore, add questions manually."""
import html
import re
import pandas as pd
import streamlit as st

import qbank as qb

KEY_OPTIONS = {"KPRIM": ["+", "-"], "SC": ["1", "0"], "MC": ["1", "0", "-1"], "FIB": ["TEXT", "1", "2"]}
KEY_HELP = {"KPRIM": "+ = true, − = false", "SC": "1 = correct, 0 = wrong",
            "MC": "points: 1 = correct, -1 / 0 = wrong",
            "FIB": "TEXT = text segment; a number = gap worth that many points (answers separated by ;)"}


CHOICE = ("KPRIM", "SC", "MC")


def _is_correct(qtype, key):
    """+ / positive points = correct, - / 0 / negative = wrong, '' = unknown (None)."""
    key = qb.clean(key)
    if key == "":
        return None
    if qtype == "KPRIM":
        return key == "+"
    n = qb.to_num(key)
    return bool(n and n > 0)


def _key_from(qtype, correct, old):
    if correct is None or (isinstance(correct, float) and pd.isna(correct)):
        return ""
    if _is_correct(qtype, old) is not None and _is_correct(qtype, old) == bool(correct):
        return qb.clean(old)  # unchanged: keep the original key (e.g. MC point values)
    if qtype == "KPRIM":
        return "+" if correct else "-"
    if qtype == "SC":
        return "1" if correct else "0"
    return "1" if correct else "-1"


def key_symbol(qtype, key):
    """✅ / ❌ for display (export files keep + / -)."""
    c = _is_correct(qtype, key)
    return "?" if c is None else ("✅" if c else "❌")


def _text_height(text, chars=100):
    """Rough text-area height (px) that shows the whole statement without scrolling."""
    import math
    lines = max(1, sum(math.ceil(max(len(l), 1) / chars) for l in str(text).split("\n")))
    return max(68, 26 * lines + 18)


def _choice_editor(qtype, parts, key, src_type=None):
    """KPrim / SC / MC statements as wrapping text fields with a 'Correct' tick box each."""
    src = src_type if src_type in CHOICE else qtype  # read ticks with the type the keys were written for
    parts = [p for p in parts if p.get("key") != "TEXT"]
    fixed = qtype == "KPRIM" and len(parts) == 4
    new_ids = st.session_state.setdefault(f"{key}_new", [])
    removed = st.session_state.setdefault(f"{key}_rm", set())
    rows = [(p.get("pid") or f"i{i}", p) for i, p in enumerate(parts)] + [(n, {}) for n in new_ids]
    rows = [(rid, p) for rid, p in rows if rid not in removed]
    label = "Statement" if qtype == "KPRIM" else "Option"
    with st.container(border=True, key=f"{key}_stmts"):
        h1, h2, h3 = st.columns([12, 1.4, 0.8])
        h1.markdown(f"<span style='font-size:0.9rem;font-weight:700;'>{label}</span>", unsafe_allow_html=True)
        h2.markdown("<div style='text-align:center;font-size:0.9rem;font-weight:700;'>Correct</div>",
                    unsafe_allow_html=True)
        out = []
        for rid, p in rows:
            c1, c2, c3 = st.columns([12, 1.4, 0.8], vertical_alignment="center")
            tkey, ckey = f"{key}_t_{rid}", f"{key}_c_{rid}"
            text = c1.text_area(label, p.get("text", ""), key=tkey, label_visibility="collapsed",
                                height=_text_height(st.session_state.get(tkey, p.get("text", ""))))
            orig = _is_correct(src, p.get("key")) if p else None
            touched = f"{key}_ct_{rid}"
            ticked = c2.checkbox("Correct", value=bool(orig), key=ckey, label_visibility="collapsed",
                                 on_change=lambda t=touched: st.session_state.update({t: True}))
            corr = None if (orig is None and not st.session_state.get(touched)) else bool(ticked)
            if not fixed and c3.button("✕", key=f"{key}_x_{rid}", help="Remove this row"):
                removed.add(rid)
                st.rerun()
            if not text.strip() and not p.get("pid"):
                continue  # empty new row
            old = (p.get("key") or "") if src == qtype else ""
            out.append({"text": text, "key": _key_from(qtype, corr, old), "extra": "", "pid": p.get("pid") or ""})
        if not fixed and st.button("Add " + label.lower(), key=f"{key}_add"):
            new_ids.append(f"n{len(new_ids)}_{qb.new_id('r')}")
            st.rerun()
    return out


def parts_editor(qtype, parts, key, src_type=None):
    """Editable statements table. Returns list of part dicts."""
    if qtype == "ESSAY":
        st.caption("Essay questions have no statements.")
        return []
    if qtype in CHOICE:
        return _choice_editor(qtype, parts, key, src_type)
    df = pd.DataFrame([{"text": p.get("text", ""), "key": p.get("key", ""), "extra": p.get("extra", ""),
                        "pid": p.get("pid", "")} for p in parts], columns=["text", "key", "extra", "pid"])
    cfg = {
        "text": st.column_config.TextColumn("Text or answers", width="large"),
        "key": st.column_config.SelectboxColumn("Kind", options=KEY_OPTIONS.get(qtype, ["TEXT", "1"]),
                                                help=KEY_HELP.get(qtype), width="small"),
        "extra": st.column_config.TextColumn("Gap length", width="small"),
        "pid": None,
    }
    out = st.data_editor(df, column_config=cfg, num_rows="dynamic", hide_index=True,
                         use_container_width=True, key=key)
    st.caption("TEXT rows are text, number rows are gaps (accepted answers separated by ;). Add a row in the "
               "empty last row; to delete, tick the box at the left and click 🗑 at the top right.")
    return [r for r in out.fillna("").to_dict("records") if str(r["text"]).strip() or r["key"] == "TEXT"]


def question_form(q, key, new=False):
    """Fields + statements editor. Returns (fields, parts)."""
    c1, c2, c4 = st.columns([3.6, 1.4, 0.9])
    title = c1.text_input("Title (as shown in OLAT)", q.get("title", ""), key=f"{key}_title")
    qtype = c2.selectbox("Type", qb.TYPES, index=qb.TYPES.index(q["type"]) if q.get("type") in qb.TYPES else 0,
                         key=f"{key}_type", format_func=lambda t: qb.TYPE_LABEL[t])
    topic = qb.clean(q.get("topic"))  # kept in the archive, not shown
    # remember a type change until the points are edited (autosave stores the new type at once)
    flag = key.rsplit("_", 1)[0] + "_ptswarn"  # survives the editor's version bumps
    if bool(q.get("type")) and qtype != q.get("type") and not new and flag not in st.session_state:
        st.session_state[flag] = (q.get("type"), qb.clean(q.get("points")))
    if flag in st.session_state:
        orig_type, orig_pts = st.session_state[flag]
        if qtype == orig_type or st.session_state.get(f"{key}_points", orig_pts) != orig_pts:
            del st.session_state[flag]  # type reverted or points edited -> warning done
    type_changed = flag in st.session_state or (bool(q.get("type")) and qtype != q.get("type"))
    with c4.container(key=f"{key}_ptsbox{'_warn' if type_changed else ''}"):
        points = st.text_input("Points", qb.clean(q.get("points")), key=f"{key}_points")
        if type_changed:
            st.markdown('<span class="pts-warn">Type changed: check points</span>', unsafe_allow_html=True)
    parts_in = q.get("parts", []) or []
    # remember each type's statements, so a quick switch to another type and back restores them
    stash = st.session_state.setdefault(key.rsplit("_", 1)[0] + "_stash", {})
    src_type = q.get("type")
    if q.get("type"):
        if parts_in or q.get("type") not in stash:
            stash[q["type"]] = [dict(p) for p in parts_in]
        if qtype != q["type"] and stash.get(qtype):
            parts_in, src_type = [dict(p) for p in stash[qtype]], qtype
            q = {**q, "type": qtype, "parts": parts_in}
    gap_q = qtype in qb.GAP_TYPES
    if gap_q:  # Lückentext: one text with {gap} markers, one row per gap below
        old_gap = q.get("type") in qb.GAP_TYPES
        stem_default = _gap_text(q.get("stem"), parts_in if old_gap else [])
        old_gaps = [p for p in parts_in if p.get("key") != "TEXT"] if q.get("type") == qtype else []
        help_ = "Mark each gap with {gap}. Without a marker there is one gap at the end of the text."
    else:
        stem_default = qb.clean(q.get("stem"))
        if q.get("type") in qb.GAP_TYPES:  # switched away from a Lückentext: keep its text, drop the markers
            stem_default = _gap_text(q.get("stem"), [p for p in parts_in if p.get("key") == "TEXT"])
        help_ = None
    stem = st.text_area("Question text", stem_default, key=f"{key}_stem", help=help_,
                        height=_text_height(st.session_state.get(f"{key}_stem", stem_default), 120))
    fields = {"title": title, "type": qtype, "topic": topic, "points": points, "stem": stem}
    if qtype == "ESSAY":
        e1, e2 = st.columns(2)
        fields["min_len"] = e1.text_input("Min words", qb.clean(q.get("min_len")), key=f"{key}_min")
        fields["max_len"] = e2.text_input("Max words", qb.clean(q.get("max_len")), key=f"{key}_max")
    if gap_q:
        segs = re.split(r"\{\s*gap\s*\}", stem, flags=re.I)
        if len(segs) == 1:
            segs.append("")  # no marker: one gap at the end
        n = len(segs) - 1
        gaps = (old_gaps + [{"key": "1", "extra": "30" if qtype == "FIB" else ""} for _ in range(n)])[:n]
        gap_rows = gap_editor(gaps, key=f"{key}_gaps", q_points=points, kind=qtype)
        parts = []
        for i, seg in enumerate(segs):
            if seg.strip():
                parts.append({"text": seg.strip(), "key": "TEXT", "extra": "", "pid": ""})
            if i < n:
                parts.append(gap_rows[i])
        # keep the ids of unchanged text segments
        old_texts = [p for p in parts_in if p.get("key") == "TEXT"]
        for p_new in parts:
            if p_new["key"] == "TEXT":
                m = next((p for p in old_texts if qb.clean(p.get("text")) == p_new["text"]), None)
                if m:
                    p_new["pid"] = m.get("pid", "")
                    old_texts.remove(m)
        fields["stem"] = ""  # OLAT keeps a Lückentext's text in its text elements, not in the question field
    else:
        parts = parts_editor(qtype, parts_in, key=f"{key}_parts", src_type=src_type)
    return fields, parts


def _gap_text(stem, parts):
    """Question text with {gap} markers, built from the stored text segments and gaps.
    A single gap at the very end is shown without marker (that is the default)."""
    chunks = [qb.clean(stem)] if qb.clean(stem) else []
    for p in parts:
        chunks.append(qb.clean(p.get("text")) if p.get("key") == "TEXT" else "{gap}")
    gaps = [i for i, c in enumerate(chunks) if c == "{gap}"]
    if len(gaps) == 1 and gaps[0] == len(chunks) - 1:
        chunks = chunks[:-1]
    return qb.join_text(chunks)


def gap_editor(gaps, key, q_points="", kind="FIB"):
    """One row per gap. kind FIB: accepted answers (;-separated) + gap length; kind INLINE: dropdown options
    (;-separated) + the correct one. With a single gap its points are the question's points."""
    single = len(gaps) == 1
    hdr = "<span style='font-size:0.9rem;font-weight:700;'>{}</span>"
    rows = []
    with st.container(border=True, key=f"{key}_gapbox"):
        if kind == "INLINE":
            cols_w = [6, 3] + ([] if single else [1.3])
            heads = ["Options (separate with ;)", "Correct option"] + ([] if single else ["Points"])
        else:
            cols_w = [8] + ([] if single else [1.3]) + [1.3]
            heads = ["Accepted answers (separate with ;)"] + ([] if single else ["Points"]) + ["Gap length"]
        if not gaps:
            st.caption("No gap yet: add {gap} to the question text.")
        for i, g in enumerate(gaps):
            if not single:
                st.markdown(hdr.format(f"Gap {i + 1}"), unsafe_allow_html=True)
            if i == 0 or not single:
                hs = st.columns(cols_w)
                for h, t in zip(hs, heads):
                    h.markdown(f"<span style='font-size:0.85rem;color:#6b7280;'>{t}</span>", unsafe_allow_html=True)
            cs = st.columns(cols_w, vertical_alignment="top")
            akey = f"{key}_a{i}"
            ans0 = qb.clean(g.get("text")).replace(";", "; ")
            ans = cs[0].text_area("Answers", ans0, key=akey, label_visibility="collapsed",
                                  height=_text_height(st.session_state.get(akey, ans0), 90 if kind == "INLINE" else 100))
            items = [a.strip() for a in ans.split(";") if a.strip()]
            pcol = None if single else (cs[2] if kind == "INLINE" else cs[1])
            if single:
                pts = qb.clean(q_points) or qb.clean(g.get("key")) or "1"
            else:
                pts = pcol.text_input("Points", qb.clean(g.get("key")) or "1", key=f"{key}_p{i}",
                                      label_visibility="collapsed")
            if kind == "INLINE":
                cur = qb.clean(g.get("extra"))
                opts = items or [""]
                extra = cs[1].selectbox("Correct option", opts, index=opts.index(cur) if cur in opts else 0,
                                        key=f"{key}_c{i}_{abs(hash(tuple(opts))) % 10**8}", label_visibility="collapsed")
            else:
                extra = cs[-1].text_input("Gap length", qb.clean(g.get("extra")), key=f"{key}_l{i}",
                                          label_visibility="collapsed")
            rows.append({"text": ";".join(items), "key": qb.clean(pts) or "1", "extra": qb.clean(extra),
                         "pid": g.get("pid") or ""})
        if len(gaps) > 1:
            total = sum(qb.to_num(r["key"]) or 0 for r in rows)
            st.caption(f"Gap points add up to {total:g}"
                       + ("" if qb.to_num(q_points) == total else f" (question points: {qb.clean(q_points) or '–'})")
                       + ".")
    return rows


LABELS = {"version": "Version", "qtext": "Question text", "title": "Title", "type": "Type", "topic": "Topic", "points": "Points", "statements": "#",
          "statement_list": "Statements", "keys_ok": "Keys complete",
          "used_in": "Used in", "planned_in": "Planned in", "edited_by": "Edited by", "edited_at": "Edited at",
          "created_by": "Created by", "source": "Source"}


def statement_lists(bank, qids):
    """qid -> ["+  statement text", ...] for the list column."""
    P = bank["Parts"]
    P = P[P["qid"].isin(set(qids)) & (P["key"] != "TEXT")].sort_values(["qid", "pos"])
    types = bank["Questions"].set_index("qid")["type"].to_dict()
    return {q: [f"{key_symbol(types.get(q), k)}  {t}" for k, t in zip(g["key"], g["text"])]
            for q, g in P.groupby("qid")}


STATEMENTS_COL = st.column_config.ListColumn("Statements (click to expand)", width=190)
QTEXT_COL = st.column_config.TextColumn("Question text", width=640)
TITLE_COL = st.column_config.TextColumn("Title", width=300)
USED_COL = st.column_config.TextColumn(width=200)  # also used for "Planned in"
ROW_H = 64  # room for two statement chips per row


def display(df, cols, bank=None):
    """Copy of df[cols] with readable type names and column labels (for st.dataframe).
    With bank given, adds a 'Statements' list column (key + text of every statement)."""
    out = df[cols].copy()
    if bank is not None:
        lists = statement_lists(bank, df["qid"]) if len(df) else {}
        pos = list(out.columns).index("qtext") + 1 if "qtext" in out else min(2, len(out.columns))
        out.insert(pos, "statement_list", [lists.get(q, []) for q in df["qid"]])
    if "type" in out:
        out["type"] = out["type"].map(lambda t: qb.TYPE_LABEL.get(t, t))
    if "edited_at" in out:
        out["edited_at"] = out["edited_at"].astype(str).str.replace("T", " ")
    return out.rename(columns=LABELS)


# ── clickable HTML table (wraps long question texts; st.dataframe cannot) ─────────────────────
_CLICK_JS = r"""
(function () {
  if (window.__clickTbl) return; window.__clickTbl = true;
  const doc = document; window.__clk = {};
  doc.addEventListener("click", e => {
    const tr = e.target.closest && e.target.closest("tr[data-rowid], tr.hdr"); if (!tr) return;
    const tbl = tr.closest("table[data-tbl]"); if (!tbl) return;
    if (String(window.getSelection ? window.getSelection() : "").length) return;  // let people select text
    const key = tbl.dataset.tbl, onCk = !!e.target.closest(".ckcell");
    let tok;
    if (tr.classList.contains("hdr")) {               // header tick box: select / deselect all rows shown
      if (!onCk) return;
      const cks = [...tbl.querySelectorAll("tbody .ck")], all = cks.length && cks.every(c => c.classList.contains("on"));
      cks.forEach(c => c.classList.toggle("on", !all)); tr.querySelector(".ck").classList.toggle("on", !all);
      tok = "*all*";
    } else if (tbl.dataset.mode === "ckonly") {        // only a click on the tick box itself counts
      if (!onCk) return;
      const c = tr.querySelector(".ck"); if (!c) return; c.classList.toggle("on");
      tok = tr.dataset.rowid;
    } else if (tbl.dataset.mode === "toggle") {
      const c = tr.querySelector(".ck"); if (c) c.classList.toggle("on");
      tok = tr.dataset.rowid;
    } else {                                           // single selection: one tick, one highlighted row
      tbl.querySelectorAll("tr.sel").forEach(r => r.classList.remove("sel")); tr.classList.add("sel");
      tbl.querySelectorAll("tbody .ck.on").forEach(c => c.classList.remove("on"));
      const c = tr.querySelector(".ck"); if (c) c.classList.add("on");
      tok = tr.dataset.rowid;
    }
    const inp = doc.querySelector('div[class*="st-key-' + key + '_clickwrap"] input'); if (!inp) return;
    const log = (window.__clk[key] = window.__clk[key] || []);   // every click, so quick clicks are never lost
    log.push(tok + "~" + Date.now().toString(36) + Math.random().toString(36).slice(2, 6));
    if (log.length > 40) log.splice(0, log.length - 40);
    const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value").set;
    inp.focus(); setter.call(inp, log.join(","));
    inp.dispatchEvent(new Event("input", { bubbles: true }));
    inp.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", code: "Enter", keyCode: 13, bubbles: true }));
    inp.blur();
  }, true);
})();
"""


def table_clicks(key):
    """Row ids clicked in click_table(key) since the last run, in click order."""
    done = st.session_state.setdefault(f"{key}_done", set())
    out = []
    for tok in filter(None, str(st.session_state.get(f"{key}_click", "")).split(",")):
        if tok not in done:
            done.add(tok)
            out.append(tok.rsplit("~", 1)[0])
    return out


def click_table(df, ids, key, selected=(), mode="select", max_height=460, checked=None, select_all=True):
    """Read-only HTML table; clicks are reported via table_clicks(key).
    mode="select": single selection; a row click selects it (highlighted, ticked if checked is given).
    mode="toggle": a row click toggles its tick box; the header tick box reports "*all*"."""
    import html as _h
    import json
    import streamlit.components.v1 as components
    sel = set(selected)
    checked = set(sel if mode == "toggle" else (checked or ()))
    boxes = mode == "toggle" or checked is not None
    cols = list(df.columns)
    W = {"Question text": "min-width:340px;", "Statements": "width:230px;max-width:230px;",
         "Title": "min-width:220px;", "Used in": "min-width:150px;", "Planned in": "min-width:150px;",
         "Exam": "min-width:320px;", "Date": "white-space:nowrap;", "Saved at": "white-space:nowrap;",
         "Cutoffs (min. % per grade)": "min-width:240px;"}
    all_on = bool(ids) and all(i in checked for i in ids)
    hbox = f"<span class='ck{' on' if all_on else ''}'></span>" if mode == "toggle" and select_all else ""  # select-all only when multi
    head = (f"<th class='ckcell' style='width:2.2rem;'>{hbox}</th>" if boxes else "") + "".join(
        f"<th style='{W.get(c, '')}'>{_h.escape(c)}</th>" for c in cols)
    body = []
    for rid, (_, r) in zip(ids, df.iterrows()):
        tds = []
        if boxes:
            tds.append(f"<td class='ckcell'><span class='ck{' on' if rid in checked else ''}'></span></td>")
        for c in cols:
            v = r[c]
            if c == "Statements":
                items = "".join(f"<div class='stmt' title='{_h.escape(str(x), quote=True)}'>{_h.escape(str(x))}</div>"
                                for x in (v or []))
                tds.append(f"<td style='{W[c]}'>{items}</td>")
            else:
                txt = "" if v is None or (isinstance(v, float) and pd.isna(v)) else str(v)
                tds.append(f"<td style='{W.get(c, '')}'>{_h.escape(txt)}</td>")
        cls = " class='sel'" if mode == "select" and rid in sel else ""
        body.append(f"<tr data-rowid='{_h.escape(str(rid), quote=True)}'{cls}>{''.join(tds)}</tr>")
    st.markdown(
        f"""<div class="ctbl" style="max-height:{max_height}px;"><table data-tbl="{key}" data-mode="{mode}">
<thead><tr class="hdr">{head}</tr></thead><tbody>{''.join(body)}</tbody></table></div>""", unsafe_allow_html=True)
    with st.container(key=f"{key}_clickwrap"):
        st.text_input("click", key=f"{key}_click", label_visibility="collapsed")
    components.html("<script>(function(){const w=window.parent;if(w.__clickTbl)return;"
                    "const s=w.document.createElement('script');s.textContent=" + json.dumps(_CLICK_JS) +
                    ";w.document.head.appendChild(s);})();</script>", height=0)


def count_label(n, total=None):
    """Small right-aligned 'n questions' line above a table's right corner."""
    word = "question" if n == 1 else "questions"
    txt = f"{n} of {total} {word}" if total is not None and total != n else f"{n} {word}"
    st.markdown(f'<div style="text-align:right;font-size:0.8rem;color:#6b7280;margin-bottom:0.1rem;">{txt}</div>',
                unsafe_allow_html=True)


def search_box(key, label="Search", note=None):
    """Search field at the top right above a table (optional note on the left)."""
    left, right = st.columns([2, 1], vertical_alignment="center")
    if note:
        left.caption(note)
    return right.text_input(label, key=key, placeholder="Search",
                            label_visibility="collapsed").strip().lower()


def filter_row(df, key):
    """Type / exam filters above a question table. Returns the filtered df."""
    Q = qb.get_bank()["Questions"]  # options from the whole archive, so a search never drops a chosen filter
    if Q.empty:
        return df
    _ex = lambda v: {e.strip().removesuffix(qb.EXCL_SUFFIX) for e in str(v).split(";") if e.strip()}
    exams = sorted(set().union(*Q["used_in"].fillna("").map(_ex)))
    types = [t for t in qb.TYPES if t in set(Q["type"])]
    c1, c2 = st.columns(2)
    ft = c1.multiselect("Type", types, key=f"{key}_ftype", format_func=lambda t: qb.TYPE_LABEL.get(t, t),
                        placeholder="All types", label_visibility="collapsed")
    fe = c2.multiselect("Used in", exams + ["(not used yet)"], key=f"{key}_fexam",
                        placeholder="All exams (used in)", label_visibility="collapsed")
    if ft:
        df = df[df["type"].isin(ft)]
    if fe:
        used = df["used_in"].fillna("").map(_ex)
        want = set(fe) - {"(not used yet)"}
        keep = used.map(lambda u: bool(u & want) or ("(not used yet)" in fe and not u))
        df = df[keep]
    return df


def apply_search(df, bank, term):
    """Rows whose title, question text, statements, type or exams contain the search term."""
    if not term or df.empty:
        return df
    P = bank["Parts"]
    texts = P.groupby("qid")["text"].apply(lambda t: " ".join(map(str, t))) if not P.empty else pd.Series(dtype=str)
    hay = (df["title"].astype(str) + " " + df["stem"].astype(str) + " " + df["qid"].map(texts).fillna("") + " "
           + df["type"].map(lambda t: qb.TYPE_LABEL.get(t, t)) + " " + df["used_in"].astype(str) + " "
           + df["planned_in"].astype(str)).str.lower()
    return df[hay.str.contains(term, regex=False)]


def overview_table(bank):
    Q, P = bank["Questions"], bank["Parts"]
    qb.refresh_summaries(bank)
    nparts = P.groupby("qid").size() if not P.empty else pd.Series(dtype=int)
    missing = P[(P["key"].astype(str) == "") & (P["key"] != "TEXT")].groupby("qid").size() if not P.empty else pd.Series(dtype=int)
    df = Q.copy()
    df["statements"] = df["qid"].map(nparts).fillna(0).astype(int)
    df["missing_keys"] = df["qid"].map(missing).fillna(0).astype(int)
    df["keys_ok"] = (df["missing_keys"] == 0) & ((df["statements"] > 0) | df["type"].isin(["ESSAY"]))
    vcol = df["version"] if "version" in df else pd.Series(None, index=df.index)
    df["version"] = vcol.map(lambda v: f"v{int(qb.to_num(v))}" if qb.to_num(v) else "v1")
    # question text for the tables: the stem, or the lead text of a Lückentext
    lead = P[P["key"] == "TEXT"].sort_values(["qid", "pos"]).groupby("qid")["text"].first() if not P.empty else pd.Series(dtype=str)
    stem = df["stem"].map(qb.clean)
    df["qtext"] = stem.where(stem != "", df["qid"].map(lead).map(qb.clean))
    return df


def render(ctx):
    sub_items, sub_exams = st.tabs(["Item archive", "Exam archive"])
    with sub_items:
        item_archive(ctx)
    with sub_exams:
        exam_archive(ctx)


def _final(ctx, exam):
    """Archived exam that is not the one currently loaded in the sidebar (its settings can't change any more)."""
    return not (getattr(ctx, "files_loaded", False) and getattr(ctx, "label", None) == exam)


def exam_archive(ctx):
    """All graded exams, newest first; select one to reopen its full analysis."""
    from types import SimpleNamespace
    from tabs import results as results_tab, students as students_tab
    bank = qb.get_bank()
    E = bank.get("Exams", pd.DataFrame(columns=qb.E_COLS))
    c_l, c_r = st.columns([5, 1], vertical_alignment="center")
    c_l.caption("Every exam graded with this tool is stored here with its full results. "
                "Select an exam to reopen its analysis.")
    if E.empty:
        st.info("No graded exams in the archive yet. Grade an exam (sidebar) and it appears here.")
        return
    compare = c_r.toggle("Side by side", key="exam_arc_compare", help="Select two exams to compare them.")
    view = E.sort_values(["date", "saved_at"], ascending=False).reset_index(drop=True)
    def _num(v):
        n = qb.to_num(v)
        return "" if n is None else f"{n:g}"
    tbl = pd.DataFrame({"Date": view["date"].astype(str), "Exam": view["exam"], "Students": view["n"].map(_num),
                        "Ø grade": view["mean_grade"].map(_num),
                        "Passed": view["pass_rate"].map(lambda v: "" if pd.isna(v) else f"{float(v):g}%"),
                        "Total points": view["total_points"].map(_num), "Grading max": view["grading_max"].map(_num),
                        "Kulanzpunkt": view["kulanz"].map(qb.clean),
                        "Excluded questions": view["excluded"].map(lambda v: ", ".join(f"#{x.strip()}" for x in qb.clean(v).split(",") if x.strip())),
                        "Cutoffs (min. % per grade)": view["cutoffs"].map(qb.clean),
                        "Saved by": view["saved_by"].map(qb.clean),
                        "Saved at": view["saved_at"].astype(str).str.replace("T", " ")})
    st.markdown(f'<div style="text-align:right;font-size:0.8rem;color:#6b7280;margin-bottom:0.1rem;">'
                f'{len(view)} exam{"s" if len(view) != 1 else ""}</div>', unsafe_allow_html=True)
    exams = set(view["exam"])

    if compare:  # tick two exams, shown next to each other
        pair = [e for e in st.session_state.get("exam_arc_pair", []) if e in exams]
        for clicked in table_clicks("exarc_cmp_tbl"):
            if clicked == "*all*":
                continue
            pair = [e for e in pair if e != clicked] if clicked in pair else (pair + [clicked])[-2:]
        st.session_state["exam_arc_pair"] = pair
        click_table(tbl, list(view["exam"]), "exarc_cmp_tbl", selected=set(pair), mode="toggle",
                    max_height=320, select_all=False)
        if len(pair) < 2:
            st.info("Tick two exams to compare them side by side.")
            return
        loaded = [(e, qb.load_exam(bank, e)) for e in pair]
        cols = st.columns(2, gap="large")
        for c, (e, _) in zip(cols, loaded):
            c.markdown(f"#### {e}")
        t1, t2, t3 = st.tabs(["Grades", "Item analysis", "Student results"])
        flagged = False
        for tab, view_fn in ((t1, "grades"), (t2, "items"), (t3, "students")):
            with tab:
                if view_fn == "items":  # notes and filter once for both exams
                    for n in results_tab.IA_NOTES:
                        st.caption(n)
                    f_l, f_r = st.columns([3, 2], vertical_alignment="center")
                    flagged = f_l.checkbox("Only items with discrimination < 0.2", key="exarc_cmp_flag")
                    align = f_r.toggle("Sort right exam by matches", key="exarc_cmp_align",
                                       help="Orders the right exam's questions and statements to line up with the "
                                            "left exam. Questions and statements whose wording matches the left "
                                            "exam are highlighted green.")
                    ref = None
                    if loaded[0][1] is not None:
                        try:
                            ref = results_tab.ia_with_keys(SimpleNamespace(**loaded[0][1]))
                        except Exception:
                            ref = None
                for i, (c, (e, payload)) in enumerate(zip(st.columns(2, gap="large"), loaded)):
                    with c:
                        if payload is None:
                            st.warning("No stored results for this exam.")
                            continue
                        x = SimpleNamespace(**payload)
                        if view_fn == "grades":
                            results_tab.grades_view(x, key=f"exarc_{i}_", final=_final(ctx, e))
                        elif view_fn == "items":
                            results_tab.item_analysis_view(x, key=f"exarc_{i}_", compact=True, only_flagged=flagged,
                                                           ref=ref if (i == 1 and align) else None, align=align and i == 1)
                        else:
                            students_tab.students_view(x.results)
                if view_fn == "items":
                    st.caption(results_tab.IA_LEGEND + ("  \nGreen (right exam): same question or statement "
                               "wording as in the left exam (only where the wording is known)." if align else ""))
        return

    for clicked in table_clicks("exarc_tbl"):
        if clicked != "*all*":
            st.session_state["exam_arc_selected"] = clicked
    exam = st.session_state.get("exam_arc_selected")
    click_table(tbl, list(view["exam"]), "exarc_tbl", selected=[exam], checked={exam}, max_height=320)
    if not exam or exam not in exams:
        return
    payload = qb.load_exam(bank, exam)
    h_l, h_r = st.columns([6, 1], vertical_alignment="center")
    h_l.markdown(f"#### {exam}")
    if h_r.button("Delete", key="exam_arc_del", help="Removes this exam's stored results from the archive.",
                  use_container_width=True):
        qb.delete_exam(bank, exam)
        qb.mark_dirty()
        st.session_state.pop("exam_arc_selected", None)
        st.rerun()
    if payload is None:
        st.warning("No stored results for this exam.")
        return
    x = SimpleNamespace(**payload)
    t1, t2, t3 = st.tabs(["Grades", "Item analysis", "Student results"])
    with t1:
        results_tab.grades_view(x, key="exarc_", final=_final(ctx, exam))
    with t2:
        results_tab.item_analysis_view(x, key="exarc_")
    with t3:
        students_tab.students_view(x.results)


def item_archive(ctx):
    bank = qb.get_bank()
    user = qb.editor_name()
    st.caption("Every question you upload or build ends up here. "
               "Deleted questions go to the bin and can be restored.")

    with st.expander("Add question manually"):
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
    term = search_box("arc_search", note="Click a row to edit it. Changes are saved in the browser only: the round download button "
                       "(bottom right) turns blue when there are new changes. After editing, download the archive file.")
    view = filter_row(apply_search(df, bank, term), "arc").reset_index(drop=True)
    count_label(len(view), len(df))
    cols = ["qtext", "type", "points", "version", "used_in", "title", "planned_in", "edited_by", "edited_at",
            "created_by", "source"]
    shown = list(view["qid"])
    for clicked in table_clicks("arc_tbl"):
        if clicked != "*all*":
            st.session_state["arc_selected"] = clicked
    sel_q = st.session_state.get("arc_selected")
    click_table(display(view, cols, bank), shown, "arc_tbl",
                selected=[sel_q], checked={sel_q})
    qid = st.session_state.get("arc_selected")
    if qid and qid in set(Q["qid"]):
        edit_section(bank, qid, user)
    bin_section(bank, user)


def _changed(q, fields, parts):
    """True if the form differs from the stored question."""
    for k, v in fields.items():
        if k == "type" and q.get("type") not in qb.TYPES and v == qb.TYPES[0]:
            continue  # unknown stored type shown with the default
        if qb.clean(v) != qb.clean(q.get(k)):
            return True
    old = [(qb.clean(p["text"]), qb.clean(p["key"]), qb.clean(p.get("extra"))) for p in q.get("parts", [])]
    new = [(qb.clean(p["text"]), qb.clean(p["key"]), qb.clean(p.get("extra"))) for p in parts]
    return old != new


def edit_section(bank, qid, user):
    q = qb.question_dict(bank, qid)
    fam = qb.family_qids(bank, qid)
    vno = qb.version_of(bank, qid)
    h_l, h_r = st.columns([6, 1], vertical_alignment="center")
    U = bank["Usage"]
    qu = U[(U["qid"] == qid) & (U["pid"].isna() | (U["pid"].astype(str) == ""))] if not U.empty else U
    exams = "; ".join(dict.fromkeys(qu.loc[qu["status"] == "used", "exam"].dropna().astype(str))) if not qu.empty else ""
    plan = "; ".join(dict.fromkeys(qu.loc[qu["status"] == "planned", "exam"].dropna().astype(str))) if not qu.empty else ""
    where = exams or (f"planned for {plan}" if plan else "not used in an exam yet")
    h_l.markdown(f"#### Edit: {html.escape(q['title'] or '(untitled)')} · v{vno} · "
                 f"<span style='color:#6b7280;font-weight:600;'>{html.escape(where)}</span>", unsafe_allow_html=True)
    if h_r.button("Delete", key=f"del_{qid}", help="Moves this version to the bin (restorable).",
                  use_container_width=True):
        qb.delete_question(bank, qid, user)
        st.session_state.pop("arc_selected", None)
        st.rerun()
    meta = f"created {q['created_at']} by {q['created_by']}"
    if q.get("edited_at"):
        meta += f" · last edited {q['edited_at']} by {q['edited_by']}"
    if len(fam) > 1:
        meta += " · versions: " + ", ".join(f"v{qb.version_of(bank, x)}" for x in fam)
    st.caption(meta)
    ver = st.session_state.setdefault(f"ver_{qid}", 0)
    fields, parts = question_form(q, key=f"e_{qid}_{ver}")
    if _changed(q, fields, parts):
        st.caption("Unsaved changes. Overwrite this version, or keep it and save the edit as a new version "
                   "(not used in any exam yet).")
        b1, b2, _ = st.columns([1, 1, 2])
        if b1.button("Overwrite", key=f"ow_{qid}", type="primary", use_container_width=True,
                     help=f"Replace v{vno} with the edited question."):
            qb.update_question(bank, qid, fields, parts, user)
            st.session_state[f"ver_{qid}"] = ver + 1
            st.session_state["arc_saved_at"] = (qid, qb.now()[11:16], f"v{vno} overwritten")
            st.rerun()
        if b2.button("Save as new version", key=f"nv_{qid}", type="primary", use_container_width=True,
                     help="Keep this version as it is and add the edited question as the next version."):
            nq = qb.new_version(bank, qid, fields, parts, user)
            st.session_state[f"ver_{qid}"] = ver + 1  # the old version's editor starts clean again
            st.session_state["arc_selected"] = nq
            st.session_state["arc_saved_at"] = (nq, qb.now()[11:16], f"saved as v{qb.version_of(bank, nq)}")
            st.rerun()
    else:
        saved = st.session_state.get("arc_saved_at")
        st.caption("No unsaved changes." + (f" Last save: {saved[2]} ({saved[1]})." if saved and saved[0] == qid
                                            and len(saved) > 2 else ""))

    # usage history of all versions, filterable by version
    vlabel = {x: f"v{qb.version_of(bank, x)}" for x in fam}
    hist = U[U["qid"].isin(fam)] if not U.empty else U
    if not hist.empty:
        with st.expander("Usage history", expanded=False):
            pick = st.selectbox("Version", ["All versions"] + [vlabel[x] for x in fam], key=f"hist_v_{qid}",
                                label_visibility="collapsed") if len(fam) > 1 else "All versions"
            sel = fam if pick == "All versions" else [x for x in fam if vlabel[x] == pick]
            h = hist[hist["qid"].isin(sel)]
            qh = h[h["pid"].isna()][["qid", "exam", "status", "n", "mean", "max", "difficulty", "discrimination",
                                     "recorded_by", "recorded_at"]].copy()
            qh.insert(0, "Version", qh.pop("qid").map(vlabel))
            qh["difficulty"] = qh["difficulty"].map(_pct)
            st.dataframe(qh.astype(object).where(qh.notna(), "").rename(columns={"exam": "Exam", "status": "Status", "mean": "Ø points", "max": "Max",
                                            "difficulty": "Share correct", "discrimination": "Discrimination",
                                            "recorded_by": "Recorded by", "recorded_at": "Recorded at"}),
                         hide_index=True, use_container_width=True)
            ph = U[U["origin_pid"].isin([p["origin_pid"] for p in q["parts"]]) & (U["status"] == "used")
                   & U["qid"].isin(sel)]
            if not ph.empty:
                txt = {p["origin_pid"]: p["text"][:70] for p in q["parts"]}
                ph = ph.assign(statement=ph["origin_pid"].map(txt), Version=ph["qid"].map(vlabel).fillna(""))[
                    ["Version", "statement", "exam", "n", "pct_correct", "discrimination"]] \
                       .rename(columns={"statement": "Statement", "exam": "Exam", "pct_correct": "Share correct",
                                        "discrimination": "Discrimination"})
                ph["Share correct"] = ph["Share correct"].map(_pct)
                ph = ph.astype(object).where(ph.notna(), "")
                st.caption("Per statement (follows the statement across exams and versions)")
                st.dataframe(ph, hide_index=True, use_container_width=True)


def _pct(v):
    """0.63 -> '63%' (empty if missing)."""
    n = qb.to_num(v)
    return None if n is None else f"{round(100 * n)}%"


def supply_section(bank, user):
    """Add question texts to an exam that was recorded from OLAT results only."""
    exams = qb.used_exams(bank)
    Q = bank["Questions"]
    U = bank["Usage"]
    have_text, existing = qb.qids_with_text(bank), set(Q["qid"])
    qu = U[(U["status"] == "used") & U["pid"].isna()]
    missing = {ex: sum(1 for q in g["qid"].unique() if q in existing and q not in have_text)
               for ex, g in qu.groupby("exam")}
    todo = [e for e in exams if missing[e]]
    if not todo:  # every recorded exam has its question texts
        return
    with st.expander(f"Supply question texts for an exam ({len(todo)} exam(s) without texts)"):
        ex = st.selectbox("Exam", todo, key="sup_exam",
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
    with st.expander(f"Bin ({len(B)})"):
        if B.empty:
            st.caption("Bin is empty.")
            return
        st.dataframe(display(B, ["title", "type", "deleted_by", "deleted_at"])
                     .rename(columns={"deleted_by": "Deleted by", "deleted_at": "Deleted at"}),
                     hide_index=True, use_container_width=True)
        pick = st.selectbox("Restore", B["qid"], format_func=lambda q: B.loc[B["qid"] == q, "title"].iloc[0],
                            key="bin_pick")
        if st.button("Restore question", key="bin_restore"):
            qb.restore_question(bank, pick, user)
            st.rerun()
