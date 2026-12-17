"""Question bank: data model, importers, usage tracking, exporters.

The bank lives in st.session_state["bank"] as a dict of DataFrames and is
persisted by the user as archive.xlsx with these sheets:

  Questions      one row per question (stem, type, points, metadata)
  Parts          one row per statement / option / gap, linked by qid
  Usage          one row per (question or statement) x exam; status planned/used
  Bin_Questions  deleted questions (restorable)
  Bin_Parts      parts of deleted questions

Part keys by type:
  KPRIM  "+" / "-"           SC  "1" (correct) / "0"
  MC     points, e.g. "1" / "-1"
  FIB    part rows alternate: key "TEXT" (text = text segment) and
         key = gap points, text = accepted answers "a;b;c", extra = gap length
ESSAY questions have no parts; min_len / max_len hold the word limits.
"""
import io
import re
import uuid
import copy
from datetime import datetime

import numpy as np
import pandas as pd
import streamlit as st

TYPES = ["KPRIM", "SC", "MC", "ESSAY", "FIB"]
TYPE_LABEL = {"KPRIM": "Kprim", "SC": "Single Choice", "MC": "Multiple Choice",
              "ESSAY": "Freitext", "FIB": "Lückentext", "INLINE": "Lückentext (Dropdown)"}
GAP_TYPES = ("FIB",)  # text with gaps: TEXT parts + gap parts (FIB: answers; INLINE: options, extra = correct)
OLAT_TYPE_NAME = {"INLINE": "Inlinechoice"}  # type name in the OLAT import file (others: the code itself)
# OLAT "Zusaetzliche Informationen" type names -> internal type
OLAT_TYPE = {"kprim": "KPRIM", "single choice": "SC", "sc": "SC", "multiple choice": "MC", "mc": "MC",
             "freitext": "ESSAY", "essay": "ESSAY", "lückentext": "FIB", "fib": "FIB",
             }

Q_COLS = ["qid", "type", "title", "stem", "points", "topic", "min_len", "max_len",
          "source", "legacy_id", "derived_from", "notes",
          "created_by", "created_at", "edited_by", "edited_at", "used_in", "planned_in", "family", "version"]
P_COLS = ["pid", "qid", "pos", "text", "key", "extra", "origin_pid",
          "created_by", "created_at", "edited_by", "edited_at", "used_in"]
U_COLS = ["qid", "pid", "origin_pid", "exam", "status", "order", "olat_title",
          "n", "mean", "max", "pct_correct", "difficulty", "discrimination",
          "recorded_by", "recorded_at"]
BIN_EXTRA = ["deleted_by", "deleted_at"]
E_COLS = ["exam", "date", "n", "mean_grade", "pass_rate", "total_points", "grading_max", "cutoffs", "kulanz",
          "excluded", "saved_by", "saved_at", "sig"]
ED_COLS = ["exam", "chunk", "data"]  # full graded results of an exam (JSON, split into Excel-sized chunks)
SHEETS = {"Questions": Q_COLS, "Parts": P_COLS, "Usage": U_COLS,
          "Bin_Questions": Q_COLS + BIN_EXTRA, "Bin_Parts": P_COLS + BIN_EXTRA,
          "Exams": E_COLS, "Exam_Data": ED_COLS}


# ─────────────────────────────────────────────────────────────────────────────
# Basics
# ─────────────────────────────────────────────────────────────────────────────

def now():
    return datetime.now().isoformat(timespec="seconds")


def new_id(prefix):
    return f"{prefix}{uuid.uuid4().hex[:10]}"


def norm(s):
    """Normalise text for matching: lowercase, unify quotes/whitespace."""
    if s is None or (isinstance(s, float) and pd.isna(s)):
        return ""
    s = str(s).replace("“", '"').replace("”", '"').replace("„", '"')
    s = s.replace("’", "'").replace("\xa0", " ")
    return re.sub(r"\s+", " ", s).strip().lower()


def clean(v):
    """Cell value -> str ('' for empty)."""
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return ""
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v).strip()


def to_num(v):
    try:
        f = float(v)
        return None if pd.isna(f) else f
    except (TypeError, ValueError):
        return None


def exam_label(name, semester, exam_type):
    return " ".join(x for x in [str(name).strip(), str(semester).strip().lower(), str(exam_type).strip()] if x)


def empty_bank():
    return {k: pd.DataFrame(columns=c) for k, c in SHEETS.items()}


def get_bank():
    if "bank" not in st.session_state:
        st.session_state["bank"] = empty_bank()
    return st.session_state["bank"]


def bump_rev():
    st.session_state["bank_rev"] = st.session_state.get("bank_rev", 0) + 1


def mark_dirty():
    st.session_state["archive_dirty"] = True
    bump_rev()


def cached_xlsx():
    """archive.xlsx bytes, rebuilt only when the bank changed (bank_rev)."""
    rev = st.session_state.get("bank_rev", 0)
    c = st.session_state.get("_xlsx_cache")
    if not c or c[0] != rev:
        c = (rev, bank_to_xlsx(get_bank()))
        st.session_state["_xlsx_cache"] = c
    return c[1]


def load_archive_file(name, data):
    """Load archive.xlsx (new or old format) into the session. Returns kind."""
    bank, kind = bank_from_xlsx(data)
    st.session_state["bank"] = bank
    n = prune_placeholders(bank)
    st.session_state["pruned_on_load"] = n
    if n:
        mark_dirty()  # the cleaned archive should be saved
    else:
        bump_rev()
    return kind


def editor_name():
    return (st.session_state.get("editor_name") or "").strip() or "unknown"


def _append(df, rows, cols):
    if not rows:
        return df
    new = pd.DataFrame(rows, columns=cols)
    if df.empty:
        return new
    return pd.concat([df, new], ignore_index=True)


# ─────────────────────────────────────────────────────────────────────────────
# Archive file I/O
# ─────────────────────────────────────────────────────────────────────────────

def bank_from_xlsx(file_bytes):
    """Read archive.xlsx (new multi-sheet format, or the old flat archive)."""
    xl = pd.ExcelFile(io.BytesIO(file_bytes))
    if "Questions" in xl.sheet_names:
        bank = {}
        for name, cols in SHEETS.items():
            if name in xl.sheet_names:
                df = pd.read_excel(xl, name, dtype=object)
                if name == "Exams" and "max_points" in df.columns and "grading_max" not in df.columns:
                    df["grading_max"] = df["max_points"]  # older archives
                for c in cols:
                    if c not in df.columns:
                        df[c] = None
                bank[name] = df[cols]
            else:
                bank[name] = pd.DataFrame(columns=cols)
        for name in ("Parts", "Bin_Parts"):
            bank[name]["key"] = bank[name]["key"].map(clean)
        return bank, "archive"
    # old flat archive (one row per question, stats only)
    df = pd.read_excel(xl, xl.sheet_names[0])
    if "question_name" not in df.columns:
        raise ValueError("Not an archive file. Upload it under 'Question file' instead.")
    bank = empty_bank()
    qs, us = [], []
    for _, r in df.iterrows():
        qid = new_id("q")
        qtype = OLAT_TYPE.get(norm(r.get("question_type")), "")
        qs.append({"qid": qid, "type": qtype, "title": clean(r.get("question_name")), "stem": "",
                   "topic": clean(r.get("section")), "notes": clean(r.get("notes")), "source": "legacy archive",
                   "created_by": "legacy", "created_at": clean(r.get("archived_at")) or now()})
        if clean(r.get("semester")) not in ("", "manual"):
            us.append({"qid": qid, "exam": exam_label(r.get("exam_name"), r.get("semester"), r.get("exam_type")),
                       "status": "used", "olat_title": clean(r.get("question_name")),
                       "n": to_num(r.get("n_students")), "mean": to_num(r.get("mean_score")),
                       "max": to_num(r.get("max_score")), "recorded_by": "legacy",
                       "recorded_at": clean(r.get("archived_at"))})
    bank["Questions"] = _append(bank["Questions"], qs, Q_COLS)
    bank["Usage"] = _append(bank["Usage"], us, U_COLS)
    return bank, "legacy"


EXCL_SUFFIX = " (excluded from grading)"


def refresh_summaries(bank):
    """Recompute used_in / planned_in text columns from the Usage sheet."""
    U, Q, P = bank["Usage"], bank["Questions"], bank["Parts"]

    def summary(df, key):
        out = {}
        for k, g in df.groupby(key):
            out[k] = "; ".join(dict.fromkeys(g["exam"].astype(str)))
        return out

    qu = U[U["pid"].isna() | (U["pid"].astype(str) == "")] if not U.empty else U
    if not qu.empty:  # questions excluded from an exam's grading (Exams › excluded = question numbers)
        E = bank.get("Exams")
        ex = {}
        if E is not None and not E.empty and "excluded" in E:
            for _, r in E.iterrows():
                nums = {int(x) for x in re.findall(r"\d+", clean(r["excluded"]))}
                if nums:
                    ex[str(r["exam"])] = nums
        if ex:
            qu = qu.copy()
            o = pd.to_numeric(qu["order"], errors="coerce")
            hit = [str(e) in ex and pd.notna(n) and int(n) in ex[str(e)] for e, n in zip(qu["exam"], o)]
            qu.loc[hit, "exam"] = qu.loc[hit, "exam"].astype(str) + EXCL_SUFFIX
    used = summary(qu[qu["status"] == "used"], "qid") if not qu.empty else {}
    planned = summary(qu[qu["status"] == "planned"], "qid") if not qu.empty else {}
    if not Q.empty:
        Q["used_in"] = Q["qid"].map(used).fillna("")
        Q["planned_in"] = Q["qid"].map(planned).fillna("")
    if not P.empty:
        pu = U[(U["status"] == "used") & U["origin_pid"].notna()] if not U.empty else U
        pused = summary(pu, "origin_pid") if not pu.empty else {}
        P["used_in"] = P["origin_pid"].map(pused).fillna("")


def bank_to_xlsx(bank):
    refresh_summaries(bank)
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as w:
        for name, cols in SHEETS.items():
            df = bank.get(name, pd.DataFrame(columns=cols))
            df[[c for c in cols if c in df.columns]].to_excel(w, sheet_name=name, index=False)
    return buf.getvalue()


# ─────────────────────────────────────────────────────────────────────────────
# Accessors
# ─────────────────────────────────────────────────────────────────────────────

def parts_of(bank, qid):
    P = bank["Parts"]
    return P[P["qid"] == qid].sort_values("pos")


def question_dict(bank, qid):
    """Archive question -> plain dict with a 'parts' list (used by editor and generator)."""
    q = bank["Questions"].loc[bank["Questions"]["qid"] == qid].iloc[0].to_dict()
    q = {k: ("" if (v is None or (isinstance(v, float) and pd.isna(v))) else v) for k, v in q.items()}
    q["parts"] = [{"pid": r["pid"], "text": clean(r["text"]), "key": clean(r["key"]), "extra": clean(r["extra"]),
                   "origin_pid": r["origin_pid"] or r["pid"], "src_qid": qid}
                  for _, r in parts_of(bank, qid).iterrows()]
    return q


def join_text(chunks):
    """Join text pieces with spaces, but no space before punctuation ('{gap}.' not '{gap} .')."""
    out = ""
    for c in (clean(x) for x in chunks):
        if not c:
            continue
        out += c if (not out or c[0] in ".,;:!?)»\u201c\"'") else " " + c
    return out


def signature(qtype, stem, parts):
    return (qtype, norm(stem), tuple(norm(p.get("text")) for p in parts if clean(p.get("key")) != "TEXT"
                                     or qtype in GAP_TYPES))


def has_text(q):
    """True if the question has wording: a question text, or (Lückentext) text segments."""
    if not q:
        return False
    if clean(q.get("stem")):
        return True
    return any(clean(p.get("key")) == "TEXT" and clean(p.get("text")) for p in (q.get("parts") or []))


def qids_with_text(bank):
    """Set of question ids that have wording (vectorised has_text for the whole archive)."""
    Q, P = bank["Questions"], bank["Parts"]
    ids = set(Q.loc[Q["stem"].map(clean) != "", "qid"])
    if not P.empty:
        ids |= set(P.loc[(P["key"].map(clean) == "TEXT") & (P["text"].map(clean) != ""), "qid"])
    return ids


def find_duplicate(bank, qd):
    """qid of an existing question with the same type, stem and part texts, else None."""
    sig = signature(qd.get("type"), qd.get("stem"), qd.get("parts", []))
    if not has_text(qd):  # no wording (e.g. title-only from OLAT results): never a duplicate
        return None
    Q = bank["Questions"]
    cand = Q[(Q["type"] == qd.get("type")) & (Q["stem"].map(norm) == sig[1])]
    for qid in cand["qid"]:
        if signature(qd.get("type"), qd.get("stem"), question_dict(bank, qid)["parts"]) == sig:
            return qid
    return None


# ─────────────────────────────────────────────────────────────────────────────
# Mutations (all record editor + timestamp)
# ─────────────────────────────────────────────────────────────────────────────

def add_question(bank, qd, user, source):
    """Add a question dict (with 'parts', optional 'usage'). Returns (qid, created: bool).
    Duplicates (same type/stem/parts) are merged: missing keys and metadata are filled in."""
    dup = find_duplicate(bank, qd)
    ts = now()
    if dup:
        _merge_into(bank, dup, qd, user)
        _add_usage(bank, dup, qd.get("usage", []), user)
        return dup, False
    qid = new_id("q")
    row = {c: qd.get(c, "") for c in Q_COLS}
    row.update({"qid": qid, "source": source, "created_by": user, "created_at": ts,
                "edited_by": "", "edited_at": "", "used_in": "", "planned_in": ""})
    bank["Questions"] = _append(bank["Questions"], [row], Q_COLS)
    prow = []
    for i, p in enumerate(qd.get("parts", []), start=1):
        pid = new_id("p")
        prow.append({"pid": pid, "qid": qid, "pos": i, "text": clean(p.get("text")), "key": clean(p.get("key")),
                     "extra": clean(p.get("extra")), "origin_pid": p.get("origin_pid") or pid,
                     "created_by": user, "created_at": ts, "edited_by": "", "edited_at": "", "used_in": ""})
    bank["Parts"] = _append(bank["Parts"], prow, P_COLS)
    _add_usage(bank, qid, qd.get("usage", []), user)
    return qid, True


def _merge_into(bank, qid, qd, user):
    Q = bank["Questions"]
    i = Q.index[Q["qid"] == qid][0]
    for c in ("title", "points", "topic", "legacy_id", "min_len", "max_len", "notes"):
        if clean(qd.get(c)) and not clean(Q.at[i, c]):
            Q.at[i, c] = qd.get(c)
    P = bank["Parts"]
    idx = list(P.index[P["qid"] == qid])
    idx.sort(key=lambda j: P.at[j, "pos"])
    for j, p in zip(idx, qd.get("parts", [])):
        if clean(p.get("key")) and not clean(P.at[j, "key"]):
            P.at[j, "key"] = clean(p.get("key"))
    # filling in missing data while merging a duplicate is not recorded as an edit


def _add_usage(bank, qid, usage, user):
    rows = []
    U = bank["Usage"]
    for u in usage:
        if not U.empty and ((U["qid"] == qid) & (U["exam"] == u["exam"]) & U["pid"].isna()).any():
            continue
        r = {c: u.get(c) for c in U_COLS}
        r.update({"qid": qid, "recorded_by": u.get("recorded_by", user), "recorded_at": u.get("recorded_at", now())})
        rows.append(r)
    bank["Usage"] = _append(bank["Usage"], rows, U_COLS)


def update_question(bank, qid, fields, parts, user):
    """Overwrite question fields and its parts. parts: list of dicts (text, key, extra, pid?)."""
    Q, ts = bank["Questions"], now()
    i = Q.index[Q["qid"] == qid][0]
    for k, v in fields.items():
        Q.at[i, k] = v
    Q.at[i, "edited_by"], Q.at[i, "edited_at"] = user, ts
    P = bank["Parts"]
    old = P[P["qid"] == qid].set_index("pid")
    keep_rows = []
    for pos, p in enumerate(parts, start=1):
        pid = p.get("pid") if p.get("pid") in old.index else None
        if pid:
            o = old.loc[pid].to_dict()
            changed = (clean(o["text"]), clean(o["key"]), clean(o["extra"])) != \
                      (clean(p.get("text")), clean(p.get("key")), clean(p.get("extra")))
            o.update({"pid": pid, "pos": pos, "text": clean(p.get("text")), "key": clean(p.get("key")),
                      "extra": clean(p.get("extra"))})
            if changed:
                o["edited_by"], o["edited_at"] = user, ts
            keep_rows.append(o)
        else:
            npid = new_id("p")
            keep_rows.append({"pid": npid, "qid": qid, "pos": pos, "text": clean(p.get("text")),
                              "key": clean(p.get("key")), "extra": clean(p.get("extra")),
                              "origin_pid": p.get("origin_pid") or npid, "created_by": user, "created_at": ts,
                              "edited_by": "", "edited_at": "", "used_in": ""})
    bank["Parts"] = _append(P[P["qid"] != qid].reset_index(drop=True), keep_rows, P_COLS)
    mark_dirty()


def family_of(bank, qid):
    """Id shared by all versions of a question (the first version's qid)."""
    Q = bank["Questions"]
    row = Q[Q["qid"] == qid]
    f = clean(row["family"].iloc[0]) if len(row) and "family" in Q else ""
    return f or qid


def version_of(bank, qid):
    Q = bank["Questions"]
    row = Q[Q["qid"] == qid]
    v = to_num(row["version"].iloc[0]) if len(row) and "version" in Q else None
    return int(v) if v else 1


def family_qids(bank, qid):
    """All versions of the question (incl. itself), oldest first."""
    Q = bank["Questions"]
    f = family_of(bank, qid)
    fam = Q[(Q["family"].map(clean) == f) | (Q["qid"] == f)] if "family" in Q else Q[Q["qid"] == qid]
    return sorted(fam["qid"], key=lambda x: version_of(bank, x))


def new_version(bank, qid, fields, parts, user):
    """Save an edited question as a new version next to the original (which stays unchanged).
    The new version starts without usage; its statements keep their origin, so their history stays linked."""
    Q, P, ts = bank["Questions"], bank["Parts"], now()
    f = family_of(bank, qid)
    vmax = max(version_of(bank, x) for x in family_qids(bank, qid))
    i = Q.index[Q["qid"] == qid][0]
    if not clean(Q.at[i, "family"]):
        Q.at[i, "family"], Q.at[i, "version"] = f, str(version_of(bank, qid))
    row = {c: Q.at[i, c] for c in Q_COLS}
    row.update({k: v for k, v in fields.items() if k in Q_COLS})
    nq = new_id("q")
    row.update({"qid": nq, "source": "new version", "derived_from": qid, "family": f, "version": str(vmax + 1),
                "created_by": user, "created_at": ts, "edited_by": "", "edited_at": "", "used_in": "",
                "planned_in": ""})
    bank["Questions"] = _append(Q, [row], Q_COLS)
    old = P[P["qid"] == qid].set_index("pid")
    prow = []
    for pos, p in enumerate(parts, start=1):
        npid = new_id("p")
        origin = old.at[p["pid"], "origin_pid"] if p.get("pid") in old.index else None
        prow.append({"pid": npid, "qid": nq, "pos": pos, "text": clean(p.get("text")), "key": clean(p.get("key")),
                     "extra": clean(p.get("extra")), "origin_pid": clean(origin) or npid, "created_by": user,
                     "created_at": ts, "edited_by": "", "edited_at": "", "used_in": ""})
    bank["Parts"] = _append(P, prow, P_COLS)
    mark_dirty()
    return nq


def delete_question(bank, qid, user):
    """Move a question and its parts to the bin."""
    ts = now()
    for src, dst in (("Questions", "Bin_Questions"), ("Parts", "Bin_Parts")):
        df = bank[src]
        rows = df[df["qid"] == qid].copy()
        rows["deleted_by"], rows["deleted_at"] = user, ts
        bank[dst] = _append(bank[dst], rows.to_dict("records"), SHEETS[dst])
        bank[src] = df[df["qid"] != qid].reset_index(drop=True)
    mark_dirty()


def restore_question(bank, qid, user):
    for src, dst in (("Bin_Questions", "Questions"), ("Bin_Parts", "Parts")):
        df = bank[src]
        rows = df[df["qid"] == qid].drop(columns=BIN_EXTRA).copy()
        if dst == "Questions":
            rows["edited_by"], rows["edited_at"] = user, now()
        bank[dst] = _append(bank[dst], rows.to_dict("records"), SHEETS[dst])
        bank[src] = df[df["qid"] != qid].reset_index(drop=True)
    mark_dirty()


# ─────────────────────────────────────────────────────────────────────────────
# Importers
# ─────────────────────────────────────────────────────────────────────────────

_KW = {"type": "type", "typ": "type", "title": "title", "question": "stem", "points": "points",
       "min": "min_len", "max": "max_len", "max answers": "max_answers", "min answers": "min_answers",
       "topic": "topic"}
_IGNORED_KW = {"keywords", "coverage", "language", "subject", "license", "level", "typical learning time",
               "required grading time", "difficulty index", "standard deviation", "discrimination index",
               "distractors", "editor", "hint", "correct solution", "feedback correct answer",
               "feedback wrong answer", "editor version", "information: alle optionalen felder aus dem type fib können auch bei den anderen typen verwendet werden.",
               "keyword / punkte"}


def parse_import_rows(rows, topic=""):
    """Parse OLAT import-format rows (list of tuples). Returns (questions, skipped_types)."""
    out, skipped, cur = [], {}, None

    def close():
        if cur and cur["type"] in TYPES:
            out.append(cur)

    for r in rows:
        r = list(r) + [None] * 4
        k = clean(r[0])
        kl = k.lower()
        if kl in ("type", "typ"):
            close()
            t = clean(r[1]).upper()
            t = {"KPRIM": "KPRIM", "SC": "SC", "MC": "MC", "ESSAY": "ESSAY", "FIB": "FIB"}.get(t, t)
            cur = {"type": t, "title": "", "stem": "", "points": "", "topic": topic, "parts": []}
            if t not in TYPES:
                skipped[t] = skipped.get(t, 0) + 1
            continue
        if cur is None or cur["type"] not in TYPES:
            continue
        if kl in _KW:
            cur[_KW[kl]] = clean(r[1])
            continue
        if kl in _IGNORED_KW or not k and not clean(r[1]):
            continue
        if cur["type"] in GAP_TYPES:
            if kl == "text":
                cur["parts"].append({"text": clean(r[1]), "key": "TEXT", "extra": ""})
            elif to_num(k) is not None:
                cur["parts"].append({"text": clean(r[1]), "key": k, "extra": clean(r[2])})
        elif k in ("+", "-") or to_num(k) is not None:
            cur["parts"].append({"text": clean(r[1]), "key": k, "extra": ""})
    close()
    return out, skipped


def _is_import_sheet(rows):
    return sum(1 for r in rows[:400] if clean(r[0] if r else "").lower() in ("type", "typ")) >= 1


def _is_itempool_sheet(rows):
    hdr = [norm(v) for v in (rows[0] if rows else [])]
    return "frage" in hdr and "option_a" in hdr


def parse_itempool_rows(rows):
    """Item-pool 'Items' sheet (ID, VL, Titel der Frage, Frage, Option_A-D, yearly stats)."""
    hdr = [clean(v) for v in rows[0]]
    col = {h: i for i, h in enumerate(hdr) if h}
    out = []
    years = {}
    for h, i in col.items():
        m = re.fullmatch(r"(?:Prüf\.|HS)\s*(\d{2})", h)
        if m:
            years[m.group(1)] = i
    planned_cols = [(h, i) for h, i in col.items() if re.fullmatch(r"P\d{2}\.\d", h)]

    def yearcol(yy, word):
        for h, i in col.items():
            if word in h and yy in h:
                return i
        return None

    for r in rows[1:]:
        r = list(r) + [None] * (len(hdr) - len(r))
        if not clean(r[col.get("Frage", 0)]):
            continue
        parts = [{"text": clean(r[col[f"Option_{c}"]]), "key": "", "extra": ""}
                 for c in "ABCD" if f"Option_{c}" in col and clean(r[col[f"Option_{c}"]])]
        notes = "; ".join(f"{h}: {clean(r[col[h]])}" for h in ("Verwenden", "Angepasst", "Quiz")
                          if h in col and clean(r[col[h]]))
        usage = []
        for yy, i in years.items():
            v = to_num(r[i])
            if v:
                usage.append({"exam": f"Item pool 20{yy} · Prüfung {int(v)}", "status": "used",
                              "n": to_num(r[yearcol(yy, 'Versuche')]) if yearcol(yy, 'Versuche') is not None else None,
                              "difficulty": to_num(r[yearcol(yy, 'Leichtigkeit')]) if yearcol(yy, 'Leichtigkeit') is not None else None,
                              "discrimination": to_num(r[yearcol(yy, 'Trenn')]) if yearcol(yy, 'Trenn') is not None else None,
                              "recorded_by": "item pool import"})
        for h, i in planned_cols:
            if to_num(r[i]):
                yy, n = re.fullmatch(r"P(\d{2})\.(\d)", h).groups()
                usage.append({"exam": f"Item pool 20{yy} · Prüfung {n}", "status": "planned",
                              "recorded_by": "item pool import"})
        vl = clean(r[col["VL"]]) if "VL" in col else ""
        out.append({"type": "KPRIM", "title": clean(r[col.get("Titel der Frage", 0)]),
                    "stem": clean(r[col["Frage"]]), "points": "", "topic": f"VL {vl}" if vl else "",
                    "legacy_id": clean(r[col["ID"]]) if "ID" in col else "", "notes": notes,
                    "parts": parts, "usage": usage})
    return out


def parse_question_workbook(file_bytes):
    """Any uploaded question file -> (questions, report). Handles OLAT import-format sheets
    (one or many) and item-pool 'Items' sheets. Import-format sheets are parsed first so that
    their correct answers are available when item-pool rows are merged in."""
    import openpyxl
    wb = openpyxl.load_workbook(io.BytesIO(file_bytes), data_only=True, read_only=True)
    imp, pool, report = [], [], {"sheets": [], "skipped_types": {}}
    for ws in wb.worksheets:
        rows = [tuple(r) for r in ws.iter_rows(values_only=True)]
        if not rows:
            continue
        if _is_itempool_sheet(rows):
            qs = parse_itempool_rows(rows)
            pool += qs
            report["sheets"].append((ws.title, "item pool", len(qs)))
        elif _is_import_sheet(rows):
            m = re.fullmatch(r"\s*VL\s*(\d+)\s*", ws.title)
            qs, sk = parse_import_rows(rows, topic=f"VL {m.group(1)}" if m else "")
            for t, n in sk.items():
                report["skipped_types"][t] = report["skipped_types"].get(t, 0) + n
            imp += [dict(q, _sheet=ws.title) for q in qs]
            report["sheets"].append((ws.title, "OLAT import format", len(qs)))
    report["keys_filled"] = _fill_pool_keys(pool, imp)
    return imp + pool, report


def _fill_pool_keys(pool, imp, cutoff=0.85):
    """Item-pool rows carry no +/- keys; copy them from the closest import-format version
    (stem and statement wording similar >= cutoff). Returns number of statements filled."""
    import difflib
    by_stem = {}
    for q in imp:
        if q["type"] == "KPRIM":
            by_stem.setdefault(norm(q["stem"]), []).append(q)
    stems = list(by_stem)
    filled = 0
    for p in pool:
        s = norm(p["stem"])
        cands = by_stem.get(s) or [q for m in difflib.get_close_matches(s, stems, n=3, cutoff=cutoff)
                                   for q in by_stem[m]]
        for part in p["parts"]:
            if part["key"]:
                continue
            best, score = None, cutoff
            for q in cands:
                for qp in q["parts"]:
                    r = difflib.SequenceMatcher(None, norm(part["text"]), norm(qp["text"])).ratio()
                    if r >= score and qp["key"] in ("+", "-"):
                        best, score = qp["key"], r
            if best:
                part["key"] = best
                filled += 1
    return filled


def _sig_map(bank):
    """signature -> qid for all archive questions (one pass)."""
    Q, P = bank["Questions"], bank["Parts"]
    texts = {}
    if not P.empty:
        Ps = P.sort_values(["qid", "pos"])
        for qid, g in Ps.groupby("qid", sort=False):
            texts[qid] = list(zip(g["text"], g["key"]))
    out = {}
    for qid, t, stem in zip(Q["qid"], Q["type"], Q["stem"]):
        parts = [{"text": a, "key": k} for a, k in texts.get(qid, [])]
        out.setdefault(signature(t, stem, parts), qid)
    return out


def import_questions(bank, questions, user, source):
    """Bulk version of add_question: one duplicate index, one concat. Returns (added, merged)."""
    sigs = _sig_map(bank)
    ts = now()
    q_rows, p_rows, u_rows, new_by_qid = [], [], [], {}
    existing_merge = []
    added = merged = 0
    for qd in questions:
        sig = signature(qd.get("type"), qd.get("stem"), qd.get("parts", []))
        qid = sigs.get(sig) if has_text(qd) else None
        if qid:
            merged += 1
            if qid in new_by_qid:  # duplicate within this upload: fill gaps in the pending rows
                row, prows = new_by_qid[qid]
                for c in ("title", "points", "topic", "legacy_id", "min_len", "max_len", "notes"):
                    if clean(qd.get(c)) and not clean(row.get(c)):
                        row[c] = qd.get(c)
                for pr, p in zip(prows, qd.get("parts", [])):
                    if clean(p.get("key")) and not pr["key"]:
                        pr["key"] = clean(p.get("key"))
                for u in qd.get("usage", []):
                    if not any(x["exam"] == u["exam"] and x["qid"] == qid for x in u_rows):
                        u_rows.append(dict({c: u.get(c) for c in U_COLS}, qid=qid,
                                           recorded_by=u.get("recorded_by", user), recorded_at=ts))
            else:
                existing_merge.append((qid, qd))
            continue
        qid = new_id("q")
        added += 1
        row = {c: qd.get(c, "") for c in Q_COLS}
        row.update({"qid": qid, "source": source, "created_by": user, "created_at": ts,
                    "edited_by": "", "edited_at": "", "used_in": "", "planned_in": ""})
        prows = []
        for i, p in enumerate(qd.get("parts", []), start=1):
            pid = new_id("p")
            prows.append({"pid": pid, "qid": qid, "pos": i, "text": clean(p.get("text")), "key": clean(p.get("key")),
                          "extra": clean(p.get("extra")), "origin_pid": p.get("origin_pid") or pid,
                          "created_by": user, "created_at": ts, "edited_by": "", "edited_at": "", "used_in": ""})
        for u in qd.get("usage", []):
            u_rows.append(dict({c: u.get(c) for c in U_COLS}, qid=qid,
                               recorded_by=u.get("recorded_by", user), recorded_at=ts))
        q_rows.append(row)
        p_rows += prows
        new_by_qid[qid] = (row, prows)
        sigs[sig] = qid
    bank["Questions"] = _append(bank["Questions"], q_rows, Q_COLS)
    bank["Parts"] = _append(bank["Parts"], p_rows, P_COLS)
    bank["Usage"] = _append(bank["Usage"], u_rows, U_COLS)
    for qid, qd in existing_merge:
        _merge_into(bank, qid, qd, user)
        _add_usage(bank, qid, qd.get("usage", []), user)
    if added or merged:
        mark_dirty()
    return added, merged


def statements_table(bank, qids):
    """All non-text parts of the given questions, with question title (vectorised)."""
    P, Q = bank["Parts"], bank["Questions"]
    P = P[P["qid"].isin(set(qids)) & (P["key"] != "TEXT")]
    t = Q.set_index("qid")["title"]
    return P.assign(title=P["qid"].map(t)).sort_values(["qid", "pos"])


# ─────────────────────────────────────────────────────────────────────────────
# OLAT results -> usage
# ─────────────────────────────────────────────────────────────────────────────

def parse_olat_items(file_bytes):
    """Item list of an OLAT results export, in exam order:
    [{title, type, olat_id, section, cols: {'points': col, 'parts': [col,...]}}]"""
    raw = pd.read_excel(io.BytesIO(file_bytes), header=None, sheet_name=None)
    res = raw[list(raw)[0]]
    r0, r1 = res.iloc[0].tolist(), res.iloc[1].tolist()
    info = []
    if "Zusaetzliche Informationen" in raw:
        z = raw["Zusaetzliche Informationen"]
        for _, r in z.iloc[2:].iterrows():
            if clean(r.iloc[2]):
                info.append({"olat_id": clean(r.iloc[1]), "title": clean(r.iloc[2]),
                             "type": OLAT_TYPE.get(norm(r.iloc[3]), clean(r.iloc[3]).upper())})
    items, section = [], ""
    starts = [i for i, v in enumerate(r0) if isinstance(v, str) and v.strip()]
    for n, i in enumerate(starts):
        name = r0[i].strip()
        if name.startswith("Sektion"):
            section = name.replace("Sektion", "").strip().strip('"“”')
            continue
        if name in ("Kurs", "Test"):
            continue
        end = starts[n + 1] if n + 1 < len(starts) else len(r0)
        sub = {j: clean(r1[j]) for j in range(i, end)}
        parts = [j for j, s in sub.items() if re.fullmatch(r"\d+_[A-Za-z]+\d+", s)]
        if not parts:
            continue  # not a question (e.g. grade columns added in Excel)
        from core import olat_points_col
        pts = olat_points_col(r1, i, end)
        items.append({"title": name, "section": section, "cols": {"points": pts, "parts": parts}})
    # attach type / id from info sheet, by order of title occurrence
    seen = {}
    for it in items:
        k = seen.get(it["title"], 0)
        seen[it["title"]] = k + 1
        same = [x for x in info if x["title"] == it["title"]]
        if k < len(same):
            it.update({"olat_id": same[k]["olat_id"], "type": same[k]["type"]})
        else:
            it.update({"olat_id": "", "type": ""})
    data = res.iloc[2:].reset_index(drop=True)
    return items, data


def _occurrence_match(items, candidates):
    """Match result items to candidate question dicts by title, k-th occurrence to k-th occurrence.
    candidates: list of (title, payload). Returns list aligned with items (payload or None)."""
    pools = {}
    for t, payload in candidates:
        pools.setdefault(norm(t), []).append(payload)
    out = []
    for it in items:
        lst = pools.get(norm(it["title"]), [])
        out.append(lst.pop(0) if lst else None)
    return out


def planned_exams(bank):
    U = bank["Usage"]
    if U.empty:
        return []
    return sorted(U.loc[U["status"] == "planned", "exam"].dropna().unique())


def students_data(file_bytes, exclude=("testuser", "res-user")):
    """Items + one row per real student (test users and empty rows removed)."""
    items, data = parse_olat_items(file_bytes)
    first = {c: i for i, c in enumerate(pd.read_excel(io.BytesIO(file_bytes), header=None, nrows=2).iloc[1])}
    if "Vorname" in first:
        data = data[~data.iloc[:, first["Vorname"]].astype(str).isin(exclude)]
    if "Matrikelnummer" in first:
        data = data[data.iloc[:, first["Matrikelnummer"]].notna()]
    return items, data.reset_index(drop=True)


def match_items(bank, items, wording=None, planned=None):
    """For each OLAT item find its question, without changing the bank.
    Returns list of {"qid", "q" (question dict or None), "via"} aligned with items.
    Priority: wording file (title + order) > planned generator exam > unique title in archive."""
    out = [{"qid": None, "q": None, "via": ""} for _ in items]
    if wording:
        for o, wq in zip(out, _occurrence_match(items, [(q["title"], q) for q in wording])):
            if wq:
                o.update(q=wq, via="wording", qid=find_duplicate(bank, wq))
    if planned:
        U = bank["Usage"]
        pl = U[(U["exam"] == planned) & U["pid"].isna()]
        # planned rows (exam not yet recorded) or, once recorded, its used rows
        pl = pl[pl["status"] == ("planned" if (pl["status"] == "planned").any() else "used")].sort_values("order")
        cands = [(r["olat_title"] or _title(bank, r["qid"]), r["qid"]) for _, r in pl.iterrows()]
        for o, qid in zip(out, _occurrence_match(items, cands)):
            if qid and not o["q"]:
                o.update(qid=qid, q=question_dict(bank, qid), via="planned exam")
    Q = bank["Questions"]
    tnorm = Q["title"].map(norm) if not Q.empty else pd.Series(dtype=str)
    for o, it in zip(out, items):
        if o["q"]:
            continue
        hits = Q[tnorm == norm(it["title"])]
        if it.get("type") in TYPES and "type" in Q:  # same title but other type (e.g. SC vs KPrim): not the same item
            hits = hits[hits["type"] == it["type"]]
        if len(hits) == 1:
            o.update(qid=hits["qid"].iloc[0], q=question_dict(bank, hits["qid"].iloc[0]), via="title")
    return out


def detect_max_points(items, data, matches):
    """Max points per item: from the matched question, else the highest score achieved (rounded up to .5)."""
    out = []
    for it, m in zip(items, matches):
        p = to_num((m["q"] or {}).get("points"))
        src = "question"
        if not p:
            col = it["cols"]["points"]
            obs = pd.to_numeric(data.iloc[:, col], errors="coerce").max() if col is not None else None
            p = (float(np.ceil(obs * 2) / 2) if obs is not None and not pd.isna(obs) else 0.0)
            src = "max achieved"
        out.append((p, src))
    return out


def infer_keys(it, data):
    """KPrim answer keys inferred from the scores: per statement, the answer whose respondents
    scored higher on the question is the correct one. Returns list of '+', '-' or ''."""
    c = it["cols"]["points"]
    if c is None:
        return [""] * len(it["cols"]["parts"])
    pts = pd.to_numeric(data.iloc[:, c], errors="coerce").fillna(0)
    out = []
    for pc in it["cols"]["parts"]:
        resp = data.iloc[:, pc].map(clean)
        if not set(resp.unique()) <= {"+", "-", ""}:
            out.append("")
            continue
        mp, mm = pts[resp == "+"].mean(), pts[resp == "-"].mean()
        out.append("" if pd.isna(mp) or pd.isna(mm) or mp == mm else ("+" if mp > mm else "-"))
    # statements everyone answered the same way: pick the key that best reproduces the OLAT scores
    # (KPrim: 4 correct = full points, 3 correct = half, fewer = 0)
    open_ = [j for j, k in enumerate(out) if k == "" and set(data.iloc[:, it["cols"]["parts"][j]].map(clean).unique()) <= {"+", "-", ""}]
    if open_ and len(it["cols"]["parts"]) == 4 and len(open_) <= 2:
        resp = [data.iloc[:, pc].map(clean) for pc in it["cols"]["parts"]]
        full = pts.max() or 2

        def fit(keys):
            nc = sum((resp[j] == keys[j]).astype(int) for j in range(4))
            pred = nc.map({4: full, 3: full / 2}).fillna(0)
            return int((pred == pts).sum())
        import itertools
        best = max(itertools.product("+-", repeat=len(open_)),
                   key=lambda combo: fit([dict(zip(open_, combo)).get(j, k) for j, k in enumerate(out)]))
        for j, k in zip(open_, best):
            out[j] = k
    return out


def _placeholder_parts(it, data):
    if it.get("type") not in ("KPRIM", "SC", "MC"):  # essays / gaps: no statement rows
        return []
    keys = infer_keys(it, data) if it.get("type") == "KPRIM" else [""] * len(it["cols"]["parts"])
    return [{"text": f"Statement {j}", "key": k, "extra": ""} for j, k in enumerate(keys, start=1)]


def record_results(bank, file_bytes, label, user, wording=None, planned=None, dirty=True):
    """Link an OLAT results export to archive questions and record 'used' usage.
    Unmatched items become title-only questions. Returns a report dict incl. 'created_qids'."""
    items, data = students_data(file_bytes)
    matches = match_items(bank, items, wording, planned)
    rep = {"matched_wording": 0, "matched_planned": 0, "matched_title": 0, "created": 0, "items": len(items),
           "created_qids": []}
    qids = []
    for it, m in zip(items, matches):
        if m["via"] == "wording":
            qid, _ = add_question(bank, m["q"], user, "wording upload")
            rep["matched_wording"] += 1
        elif m["qid"]:
            qid = m["qid"]
            rep["matched_planned" if m["via"] == "planned exam" else "matched_title"] += 1
        else:
            qid, _ = add_question(bank, {"type": it["type"], "title": it["title"], "stem": "",
                                         "topic": it["section"], "parts": _placeholder_parts(it, data),
                                         "notes": "wording missing (from OLAT results; keys inferred)"
                                         if it["type"] == "KPRIM" else "wording missing (from OLAT results)"},
                                  user, "OLAT results")
            rep["created"] += 1
            rep["created_qids"].append(qid)
        if it.get("type") in ("KPRIM", "SC", "MC") and it["cols"]["parts"] and parts_of(bank, qid).empty:
            update_question(bank, qid, {}, _placeholder_parts(it, data), user)  # no statements yet
        qids.append(qid)

    U = bank["Usage"]
    if planned:
        U = U[~((U["exam"] == planned) & (U["status"] == "planned"))]
    U = U[~((U["exam"] == label) & (U["status"] == "used"))]
    # difficulty / discrimination per question and statement (same as the Item analysis tab)
    linked = [{"q": question_dict(bank, qid), "via": m["via"] or "created"} for qid, m in zip(qids, matches)]
    ia = item_analysis(items, data, linked)
    rows, ts = [], now()
    for order, (it, qid) in enumerate(zip(items, qids), start=1):
        pts = pd.to_numeric(data.iloc[:, it["cols"]["points"]], errors="coerce") if it["cols"]["points"] is not None else pd.Series(dtype=float)
        qa = ia[(ia["no"] == order) & (ia["level"] == "question")]
        sa = ia[(ia["no"] == order) & (ia["level"] == "statement")].reset_index(drop=True)
        rows.append({"qid": qid, "pid": None, "origin_pid": None, "exam": label, "status": "used", "order": order,
                     "olat_title": it["title"], "n": int(pts.notna().sum()),
                     "mean": round(float(pts.mean()), 3) if pts.notna().any() else None,
                     "max": float(pts.max()) if pts.notna().any() else None,
                     "difficulty": qa["p"].iloc[0] if len(qa) else None,
                     "discrimination": qa["r_it"].iloc[0] if len(qa) else None,
                     "recorded_by": user, "recorded_at": ts})
        parts = [p for p in question_dict(bank, qid)["parts"] if p["key"] != "TEXT"]
        for j, (p, c) in enumerate(zip(parts, it["cols"]["parts"])):
            resp = data.iloc[:, c].map(clean)
            answered = resp[resp != ""]
            srow = sa.iloc[j] if j < len(sa) else None
            rows.append({"qid": qid, "pid": p["pid"], "origin_pid": p["origin_pid"], "exam": label, "status": "used",
                         "order": order, "olat_title": it["title"], "n": int(len(answered)),
                         "pct_correct": srow["p"] if srow is not None else None,
                         "difficulty": srow["p"] if srow is not None else None,
                         "discrimination": srow["r_it"] if srow is not None else None,
                         "recorded_by": user, "recorded_at": ts})
    bank["Usage"] = _append(U.reset_index(drop=True), rows, U_COLS)
    prune_placeholders(bank)
    if dirty:
        mark_dirty()
    return rep


def prune_placeholders(bank):
    """Remove title-only questions created from OLAT results that no exam uses any more (left behind when an
    exam is recorded again, e.g. after the question file was added). Returns how many were removed."""
    Q, P, U = bank["Questions"], bank["Parts"], bank["Usage"]
    if Q.empty:
        return 0
    used = set(U["qid"]) if not U.empty else set()
    with_text = qids_with_text(bank)
    drop = Q.loc[(Q["source"].map(clean) == "OLAT results") & ~Q["qid"].isin(used) & ~Q["qid"].isin(with_text),
                 "qid"].tolist()
    if drop:
        bank["Questions"] = Q[~Q["qid"].isin(drop)].reset_index(drop=True)
        bank["Parts"] = P[~P["qid"].isin(drop)].reset_index(drop=True)
    return len(drop)


def used_exams(bank):
    U = bank["Usage"]
    if U.empty:
        return []
    return sorted(U.loc[U["status"] == "used", "exam"].dropna().unique())


def best_sheet(sheets, titles):
    """Key of the sheet (dict name -> question dicts) whose titles best fit `titles`, or None."""
    titles = [norm(t) for t in titles]

    def overlap(qs):
        pool = [norm(q["title"]) for q in qs]
        return sum(1 for t in titles if t in pool) - 0.001 * abs(len(qs) - len(titles))
    if not sheets:
        return None
    best = max(sheets, key=lambda k: overlap(sheets[k]))
    return best if overlap(sheets[best]) > 0 else None


def supply_wording(bank, label, wording, user):
    """Give the questions of an already recorded exam their wording afterwards.
    Matches by OLAT title + order. Questions without text are filled in place (usage kept);
    if the wording already exists as another archive question, usage moves there and the
    placeholder is removed. Questions that already have text are left alone."""
    U = bank["Usage"]
    rows = U[(U["exam"] == label) & (U["status"] == "used") & U["pid"].isna()].sort_values("order")
    items = [{"title": r["olat_title"] or _title(bank, r["qid"]), "qid": r["qid"]} for _, r in rows.iterrows()]
    rep = {"filled": 0, "merged": 0, "kept": 0, "unmatched": 0}
    for it, wq in zip(items, _occurrence_match(items, [(q["title"], q) for q in wording])):
        qid = it["qid"]
        if wq is None:
            rep["unmatched"] += 1
            continue
        cur = question_dict(bank, qid)
        if has_text(cur):
            rep["kept"] += 1
            continue
        dup = find_duplicate(bank, wq)
        if dup and dup != qid:  # wording already in archive: re-point usage, drop placeholder
            old_parts = [p for p in cur["parts"] if p["key"] != "TEXT"]
            new_parts = [p for p in question_dict(bank, dup)["parts"] if p["key"] != "TEXT"]
            pmap = {o["pid"]: (n["pid"], n["origin_pid"]) for o, n in zip(old_parts, new_parts)}
            U = bank["Usage"]
            m = U["qid"] == qid
            U.loc[m, "qid"] = dup
            for i in U.index[m & U["pid"].notna()]:
                if U.at[i, "pid"] in pmap:
                    U.at[i, "pid"], U.at[i, "origin_pid"] = pmap[U.at[i, "pid"]]
            for name in ("Questions", "Parts"):
                bank[name] = bank[name][bank[name]["qid"] != qid].reset_index(drop=True)
            rep["merged"] += 1
            continue
        # fill in place; keep placeholder part ids (and thus their usage) in order
        old = cur["parts"]
        parts = [dict(p, pid=old[j]["pid"]) if j < len(old) else dict(p) for j, p in enumerate(wq["parts"])]
        fields = {k: wq.get(k) for k in ("stem", "points", "topic", "min_len", "max_len") if clean(wq.get(k))}
        fields["type"] = wq["type"]
        notes = clean(cur.get("notes"))
        fields["notes"] = "" if notes.startswith("wording missing") else notes
        update_question(bank, qid, fields, parts, user)
        rep["filled"] += 1
    mark_dirty()
    return rep


def unrecord(bank, label, created_qids=(), dirty=True):
    """Undo an automatic recording: drop its usage rows and the title-only questions it created."""
    U = bank["Usage"]
    bank["Usage"] = U[~((U["exam"] == label) & (U["status"] == "used"))].reset_index(drop=True)
    U = bank["Usage"]
    still_used = set(U["qid"])
    drop = [q for q in created_qids if q not in still_used]
    if drop:
        bank["Questions"] = bank["Questions"][~bank["Questions"]["qid"].isin(drop)].reset_index(drop=True)
        bank["Parts"] = bank["Parts"][~bank["Parts"]["qid"].isin(drop)].reset_index(drop=True)
    if dirty:
        mark_dirty()


def item_analysis(items, data, matches):
    """Per question and per statement: difficulty (share of points / % correct) and
    discrimination (corrected item-total correlation: item vs. total score without that question)."""
    pts = {}
    for i, it in enumerate(items):
        c = it["cols"]["points"]
        pts[i] = pd.to_numeric(data.iloc[:, c], errors="coerce").fillna(0) if c is not None else pd.Series(0.0, index=data.index)
    total = sum(pts.values()) if pts else pd.Series(dtype=float)
    maxes = detect_max_points(items, data, matches)

    def corr(a, b):
        a, b = pd.Series(a, dtype=float), pd.Series(b, dtype=float)
        if a.std() == 0 or b.std() == 0 or len(a) < 3:
            return None
        return round(float(a.corr(b)), 2)

    rows = []
    for i, (it, m) in enumerate(zip(items, matches)):
        rest = total - pts[i]
        mx = maxes[i][0] or None
        rows.append({"level": "question", "no": i + 1, "section": it["section"], "item": it["title"],
                     "type": TYPE_LABEL.get(it.get("type"), it.get("type") or ""), "key": "",
                     "n": len(data), "mean": round(float(pts[i].mean()), 2), "max": mx,
                     "p": round(float(pts[i].mean() / mx), 2) if mx else None,
                     "r_it": corr(pts[i], rest),
                     "linked": m["via"] if has_text(m["q"]) else "—"})
        # statements of questions without wording are placeholders: re-infer their keys
        parts = [p for p in ((m["q"] or {}).get("parts") or []) if p.get("key") != "TEXT"] \
            if has_text(m["q"]) else []
        for j, c in enumerate(it["cols"]["parts"]):
            resp = data.iloc[:, c].map(clean)
            p = parts[j] if j < len(parts) else None
            key = clean(p["key"]) if p else ""
            label = (p["text"] if p else "") or f"Statement {j + 1}"
            row = {"level": "statement", "no": i + 1, "section": it["section"], "item": label,
                   "type": "", "key": key, "n": int((resp != "").sum()), "mean": None, "max": None,
                   "p": None, "r_it": None, "linked": ""}
            if key not in ("+", "-") and set(resp.unique()) <= {"+", "-", ""} and (resp != "").any():
                # infer the key: KPrim points grow with correct statements, so the answer whose
                # respondents scored higher on this question is the correct one
                mp, mm = pts[i][resp == "+"].mean(), pts[i][resp == "-"].mean()
                if not (pd.isna(mp) or pd.isna(mm)) and mp != mm:
                    key = "+" if mp > mm else "-"
                    row["key"] = key + " (inferred)"
            if key in ("+", "-"):
                correct = (resp == key).astype(float)
                row["p"] = round(float(correct.mean()), 2)
                row["r_it"] = corr(correct, rest)
            rows.append(row)
    return pd.DataFrame(rows)


def _title(bank, qid):
    Q = bank["Questions"]
    s = Q.loc[Q["qid"] == qid, "title"]
    return s.iloc[0] if len(s) else ""


# ─────────────────────────────────────────────────────────────────────────────
# Generator: commit a built exam to the archive as 'planned'
# ─────────────────────────────────────────────────────────────────────────────

def _same_as_source(bank, eq):
    srcs = {p.get("src_qid") for p in eq["parts"]} | ({eq.get("src_qid")} if eq.get("src_qid") else set())
    srcs.discard(None)
    if len(srcs) != 1:
        return None
    qid = srcs.pop()
    if qid not in set(bank["Questions"]["qid"]):
        return None
    src = question_dict(bank, qid)
    same = (norm(src["stem"]) == norm(eq["stem"]) and src["type"] == eq["type"]
            and [(norm(p["text"]), p["key"]) for p in src["parts"]] ==
            [(norm(p["text"]), clean(p["key"])) for p in eq["parts"]])
    return qid if same else None


def commit_planned(bank, exam_questions, label, user):
    """Store new/changed generator questions in the archive and mark all as planned for `label`."""
    U = bank["Usage"]
    bank["Usage"] = U[~((U["exam"] == label) & (U["status"] == "planned"))].reset_index(drop=True)
    rows, ts, new = [], now(), 0
    for order, eq in enumerate(exam_questions, start=1):
        qid = _same_as_source(bank, eq)
        if not qid:
            srcs = sorted({p.get("src_qid") for p in eq["parts"] if p.get("src_qid")} | ({eq.get("src_qid")} - {None, ""}))
            qd = {k: eq.get(k, "") for k in ("type", "title", "stem", "points", "topic", "min_len", "max_len")}
            qd["derived_from"] = ", ".join(srcs)
            qd["parts"] = [{"text": p["text"], "key": p["key"], "extra": p.get("extra", ""),
                            "origin_pid": p.get("origin_pid")} for p in eq["parts"]]
            qid, created = add_question(bank, qd, user, "generator")
            new += created
        rows.append({"qid": qid, "exam": label, "status": "planned", "order": order, "olat_title": eq["title"],
                     "recorded_by": user, "recorded_at": ts})
        for p in parts_of(bank, qid).itertuples():
            rows.append({"qid": qid, "pid": p.pid, "origin_pid": p.origin_pid, "exam": label, "status": "planned",
                         "order": order, "olat_title": eq["title"], "recorded_by": user, "recorded_at": ts})
    bank["Usage"] = _append(bank["Usage"], rows, U_COLS)
    mark_dirty()
    return new


# ─────────────────────────────────────────────────────────────────────────────
# Exporters
# ─────────────────────────────────────────────────────────────────────────────

def export_olat_xlsx(exam_questions):
    """Department OLAT import format (Typ / Title / Question / Points / answer lines)."""
    rows = []
    for q in exam_questions:
        gap = q["type"] in GAP_TYPES
        rows += [["Typ", OLAT_TYPE_NAME.get(q["type"], q["type"])], ["Title", q["title"]],
                 ["Question", (q["stem"] + " ") if gap and clean(q["stem"]) else q["stem"]],
                 ["Points", clean(q.get("points")) or "1"]]
        if q["type"] == "ESSAY":
            if clean(q.get("min_len")):
                rows.append(["Min", clean(q["min_len"])])
            if clean(q.get("max_len")):
                rows.append(["Max", clean(q["max_len"])])
        elif gap:  # OLAT joins the pieces without spaces, so the text pieces carry their own
            for p in q["parts"]:
                if p["key"] == "TEXT":  # no space before punctuation that directly follows a gap
                    t_ = p["text"]
                    rows.append(["Text", (t_ if t_[:1] in ".,;:!?)»" else " " + t_) + " "])
                elif q["type"] == "INLINE":
                    rows.append([p["key"] or "1", p["text"], p.get("extra", "")])  # options ; correct option
                else:
                    rows.append([p["key"] or "1", p["text"], p.get("extra", "")])
        else:
            if q["type"] == "MC":
                rows += [["Max answers", str(len(q["parts"]))], ["Min answers", "1"]]
            for p in q["parts"]:
                rows.append([p["key"], p["text"]])
    df = pd.DataFrame(rows)
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as w:
        df.to_excel(w, index=False, header=False, sheet_name="Import")
    return buf.getvalue()


# section heading + instruction per question type and language (Word export, Bearbeitungshinweis)
HINTS = {
    "de": {
        "KPRIM": ("KPrim Fragen", "Kreuzen Sie zutreffende Antworten an. Es können zwischen null und vier der "
                                  "Antwortmöglichkeiten richtig sein. Bei Bedarf darf ein Wörterbuch verwendet werden."),
        "SC": ("Single-Choice-Fragen", "Kreuzen Sie die eine zutreffende Antwort an. "
                                       "Bei Bedarf darf ein Wörterbuch verwendet werden."),
        "MC": ("Multiple-Choice-Fragen", "Kreuzen Sie alle zutreffenden Antworten an. "
                                         "Bei Bedarf darf ein Wörterbuch verwendet werden."),
        "FIB": ("Short-Answer-Fragen",
                "Für jede Short-Answer-Frage darf genau ein Begriff eingesetzt werden. Als ein Begriff gelten:\n"
                "• Fachausdrücke aus nur einem Wort, z. B. «chatbots».\n"
                "• Fachausdrücke aus mehreren Wörtern, z. B. «regression model» oder «well-being» "
                "(mit oder ohne Bindestrich).\n\n"
                "Bei Bedarf darf ein Wörterbuch verwendet werden."),
        "INLINE": ("Lückentexte mit Auswahl", "Wählen Sie in jeder Lücke die zutreffende Antwort aus. "
                                              "Bei Bedarf darf ein Wörterbuch verwendet werden."),
        "ESSAY": ("Essay-Fragen",
                  "Pro Frage lässt sich jeder der vier Teilpunkte in einem Satz beantworten. Es sind keine "
                  "150 Wörter erforderlich, um die volle Punktzahl zu erreichen. Seien Sie konzise!\n\n"
                  "Bei Bedarf darf ein Wörterbuch verwendet werden."),
    },
    "en": {
        "KPRIM": ("KPrim Questions", "Check the applicable answers. Between zero and four of the provided answer "
                                     "options may be correct. If needed, you may consult a dictionary."),
        "SC": ("Single Choice Questions", "Check the one correct answer. If needed, you may consult a dictionary."),
        "MC": ("Multiple Choice Questions", "Check all applicable answers. "
                                            "If needed, you may consult a dictionary."),
        "FIB": ("Short Answer Questions",
                "For each short answer question, exactly one term may be entered. One term is defined as:\n"
                "• Technical terms consisting of a single word, e.g., \"chatbots\".\n"
                "• Technical terms consisting of multiple words, e.g., \"regression model\" or \"well-being\" "
                "(with or without a hyphen).\n\n"
                "If needed, you may consult a dictionary."),
        "INLINE": ("Gap Questions with Dropdown", "Select the correct answer in each gap. "
                                                  "If needed, you may consult a dictionary."),
        "ESSAY": ("Essay Questions",
                  "Each of the four sub-points per essay question can be answered in one sentence. 150 words are "
                  "not required to achieve full marks. Be concise!\n\n"
                  "If needed, you may consult a dictionary."),
    },
}
HINT_LABEL = {"de": "Bearbeitungshinweis:\xa0 ", "en": "Instructions: "}
DEFAULT_HINTS = HINTS["de"]
TEMPLATE_PATH = "templates/olat_word_template.docx"


def export_docx(exam_title, exam_questions, solutions=False, hints=None, lang="de"):
    """Word file in the layout of OLAT's own Word export (question or solutions version)."""
    import docx
    from docx.oxml.ns import qn
    hints = hints or {}
    doc = docx.Document(TEMPLATE_PATH)
    body = doc.element.body
    sect = body[-1]
    proto = [e for e in body.iterchildren() if e is not sect]
    P = {"title": proto[0], "section": proto[1], "hint": proto[2], "qhead": proto[3], "stem": proto[4],
         "table": proto[5], "blank": proto[6], "fib_text": proto[13], "fib_ans": proto[14]}
    for e in proto:
        body.remove(e)
    rel = {r.target_ref: rid for rid, r in doc.part.rels.items() if "image" in r.reltype}
    ON, OFF = rel["media/image1.png"], rel["media/image2.png"]

    def add(el):
        e = copy.deepcopy(el)
        sect.addprevious(e)
        return e

    def set_runs(p_el, texts):
        """Put texts into the first len(texts) runs of a paragraph, drop the rest (incl. math)."""
        runs = p_el.findall(qn("w:r"))
        for child in list(p_el):
            if child.tag not in (qn("w:pPr"), qn("w:r")):
                p_el.remove(child)
        for i, r in enumerate(runs):
            if i < len(texts):
                ts = r.findall(qn("w:t"))
                for t in ts[1:]:
                    r.remove(t)
                ts[0].text = texts[i]
                ts[0].set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
            else:
                p_el.remove(r)

    def para(proto_el, text):
        e = add(proto_el)
        set_runs(e, [text])
        return e

    for s in doc.sections:
        for p in s.header.paragraphs:
            for r in p.runs:
                if "EXAM_TITLE" in r.text:
                    r.text = exam_title
    para(P["title"], exam_title)

    current = None
    for q in exam_questions:
        t = q["type"]
        if t != current:
            current = t
            head, hint = hints.get(t, HINTS.get(lang, DEFAULT_HINTS)[t])
            para(P["section"], head)
            lines = str(hint).split("\n")
            h = add(P["hint"])
            set_runs(h, [HINT_LABEL.get(lang, HINT_LABEL["de"]), lines[0]])
            for ln in lines[1:]:  # further lines: blank lines and "•" bullets, as in the instructions
                e = add(P["hint"])
                bullet = ln.lstrip().startswith(("•", "-"))
                set_runs(e, ["", ("\u2022\u00a0" + ln.lstrip()[1:].strip()) if bullet else ln])
                if bullet:
                    pPr = e.find(qn("w:pPr"))
                    if pPr is None:
                        pPr = e.makeelement(qn("w:pPr"), {})
                        e.insert(0, pPr)
                    for old_ind in pPr.findall(qn("w:ind")):
                        pPr.remove(old_ind)
                    ind = pPr.makeelement(qn("w:ind"), {qn("w:left"): "720", qn("w:hanging"): "220"})
                    pPr.append(ind)
        qh = add(P["qhead"])
        set_runs(qh, [q["title"], " ", f"({TYPE_LABEL[t]}) - {clean(q.get('points')) or '1'}"])
        if t in GAP_TYPES:
            segs = [clean(q.get("stem"))] if clean(q.get("stem")) else []
            n_gap = 0
            for p in q["parts"]:
                if p["key"] == "TEXT":
                    segs.append(p["text"])
                else:
                    n_gap += 1
                    lab = f"({n_gap})" if sum(1 for x in q["parts"] if x["key"] != "TEXT") > 1 else ""
                    if t == "INLINE":
                        segs.append(f"{lab}[ " + " / ".join(o.strip() for o in p["text"].split(";") if o.strip()) + " ]")
                    else:
                        segs.append(f"{lab}__________")
            para(P["stem"], join_text(segs))
            if solutions:
                gaps_ = [p for p in q["parts"] if p["key"] != "TEXT"]
                for i, p in enumerate(gaps_, 1):
                    sol = clean(p.get("extra")) if t == "INLINE" else p["text"].replace(";", ", ")
                    para(P["fib_ans"], (f"({i}) " if len(gaps_) > 1 else "") + sol)
            add(P["blank"])
        elif t == "ESSAY":
            para(P["stem"], q["stem"])
            for _ in range(6):
                add(P["blank"])
        else:
            para(P["stem"], q["stem"])
            tbl = add(P["table"])
            rows = tbl.findall(qn("w:tr"))
            header, proto_row = rows[0], rows[1]
            for r in rows[1:]:
                tbl.remove(r)
            if t != "KPRIM":  # one checkbox column
                for tr in (header, proto_row):
                    tcs = tr.findall(qn("w:tc"))
                    tr.remove(tcs[2])
                hdr_t = header.findall(qn("w:tc"))[1].findall(".//" + qn("w:t"))
                if hdr_t:
                    hdr_t[0].text = "Antwort"
                    for x in hdr_t[1:]:
                        x.text = ""
                grid = tbl.find(qn("w:tblGrid"))
                if grid is not None and len(grid) > 2:
                    grid.remove(grid[-1])
            for p in q["parts"]:
                tr = copy.deepcopy(proto_row)
                tcs = tr.findall(qn("w:tc"))
                tps = tcs[0].findall(qn("w:p"))
                for extra_p in tps[1:]:
                    tcs[0].remove(extra_p)
                set_runs(tps[0], [p["text"]])
                if t == "KPRIM":
                    marks = [p["key"] == "+", p["key"] == "-"]
                else:
                    marks = [to_num(p["key"]) is not None and to_num(p["key"]) > 0]
                for tc, on in zip(tcs[1:], marks):
                    for blip in tc.iter("{http://schemas.openxmlformats.org/drawingml/2006/main}blip"):
                        blip.set(qn("r:embed"), ON if (solutions and on) else OFF)
                tbl.append(tr)
            add(P["blank"])
    # unique drawing ids
    for i, dp in enumerate(body.iter("{http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing}docPr"), 1):
        dp.set("id", str(i))
    for i, cp in enumerate(body.iter("{http://schemas.openxmlformats.org/drawingml/2006/picture}cNvPr"), 1):
        cp.set("id", str(1000 + i))
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def validate(q):
    """Warnings for a generator question."""
    w, t, parts = [], q["type"], [p for p in q["parts"] if p.get("key") != "TEXT"]
    if not clean(q.get("title")):
        w.append("no title")
    if not clean(q.get("stem")) and t not in GAP_TYPES:
        w.append("no question text")
    if t == "KPRIM":
        if len(parts) != 4:
            w.append(f"KPrim needs 4 statements (has {len(parts)})")
        if any(p["key"] not in ("+", "-") for p in parts):
            w.append("not every statement is marked correct / incorrect")
    if t == "SC":
        if sum(1 for p in parts if to_num(p["key"]) and to_num(p["key"]) > 0) != 1:
            w.append("SC needs exactly one correct option")
    if t == "MC" and not any(to_num(p["key"]) and to_num(p["key"]) > 0 for p in parts):
        w.append("MC needs at least one correct option")
    if t in GAP_TYPES and not parts:
        w.append("no gaps")
    if t in GAP_TYPES and not any(p["key"] == "TEXT" for p in q["parts"]) and not clean(q.get("stem")):
        w.append("no question text")
    if t in GAP_TYPES and len(parts) > 1:
        tot = sum(to_num(p["key"]) or 0 for p in parts)
        if to_num(q.get("points")) != tot:
            w.append(f"gap points add up to {tot:g}, question points are {clean(q.get('points')) or '–'}")
    if t == "FIB" and any(not clean(p["text"]) for p in parts):
        w.append("a gap has no accepted answer")
    if t == "INLINE":
        for i, p in enumerate(parts, 1):
            opts = [o.strip() for o in p["text"].split(";") if o.strip()]
            if len(opts) < 2:
                w.append(f"gap {i} needs at least 2 options")
            elif clean(p.get("extra")) not in opts:
                w.append(f"gap {i} has no correct option")
    return w


# ─────────────────────────────────────────────────────────────────────────────
# Exam archive: full graded results per exam, to reopen the analysis later
# ─────────────────────────────────────────────────────────────────────────────

_CHUNK = 30000  # Excel cells hold at most 32,767 characters


def _jsonable(o):
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return float(o)
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, pd.DataFrame):
        return {"__df__": o.to_json(orient="split", date_format="iso")}
    return str(o)


def _unjson(o):
    if isinstance(o, dict):
        if set(o) == {"__df__"}:
            return pd.read_json(io.StringIO(o["__df__"]), orient="split", convert_dates=False)
        return {k: _unjson(v) for k, v in o.items()}
    if isinstance(o, list):
        return [_unjson(v) for v in o]
    return o


def _sheet(bank, name):
    if name not in bank:
        bank[name] = pd.DataFrame(columns=SHEETS[name])
    return bank[name]


def cutoff_text(bins, grades):
    """'1.5: 5 | 2: 15 | … | 6: 95' = minimum percent for each grade (one cell in the Exams sheet)."""
    if not bins or not grades:
        return ""
    return " | ".join(f"{g:g}: {float(c):g}" for g, c in zip(grades[1:], list(bins)[1:-1]))


def save_exam(bank, exam, date, payload, user):
    """Store/replace the graded results of an exam. Returns True if anything changed."""
    import hashlib
    import json
    data = json.dumps(payload, default=_jsonable)
    # signature over the grading only (not the linked question texts), so re-linking alone is no new version
    core = {k: payload.get(k) for k in ("results", "bins", "award_kp", "grading_max", "full_points", "sections")}
    if payload.get("excluded"):  # only when set, so exams saved before this feature keep their signature
        core["excluded"] = payload["excluded"]
    sig = hashlib.md5(json.dumps(core, default=_jsonable).encode()).hexdigest()
    E = _sheet(bank, "Exams")
    if ((E["exam"] == exam) & (E["sig"] == sig)).any():
        return False
    r = payload["results"]
    n = len(r)
    row = {"exam": exam, "date": date, "n": n,
           "mean_grade": round(float(r["grade"].mean()), 2) if n else None,
           "pass_rate": round(100 * float((r["grade"] >= 4).mean()), 1) if n else None,
           "total_points": payload.get("full_points"), "grading_max": payload.get("grading_max"),
           "cutoffs": cutoff_text(payload.get("bins"), payload.get("grades")),
           "kulanz": "yes" if payload.get("award_kp") else "no",
           "excluded": ", ".join(map(str, payload.get("excluded") or [])),
           "saved_by": user or "unknown", "saved_at": now(), "sig": sig}
    bank["Exams"] = _append(E[E["exam"] != exam], [row], E_COLS)
    D = _sheet(bank, "Exam_Data")
    chunks = [{"exam": exam, "chunk": i, "data": data[j:j + _CHUNK]}
              for i, j in enumerate(range(0, len(data), _CHUNK))]
    bank["Exam_Data"] = _append(D[D["exam"] != exam], chunks, ED_COLS)
    return True


def load_exam(bank, exam):
    """Payload dict stored by save_exam (results, olat_items, olat_data, matches, bins, grades, …)."""
    import json
    D = _sheet(bank, "Exam_Data")
    d = D[D["exam"] == exam].copy()
    if d.empty:
        return None
    d["chunk"] = pd.to_numeric(d["chunk"])
    data = "".join(str(x) for x in d.sort_values("chunk")["data"])
    return _unjson(json.loads(data))


def delete_exam(bank, exam):
    for name in ("Exams", "Exam_Data"):
        df = _sheet(bank, name)
        bank[name] = df[df["exam"] != exam].reset_index(drop=True)
