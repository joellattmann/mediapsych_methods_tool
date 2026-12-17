"""Global CSS and logo loading."""
import streamlit as st

import base64 as _b64, os as _os

def _img_b64(path):
    if _os.path.exists(path):
        with open(path, "rb") as f:
            return _b64.b64encode(f.read()).decode()
    return None

_dept_b64 = _img_b64("images/dept_logo.png")
_uzh_b64  = _img_b64("images/uzh_logo.png")

def inject_css():
    st.markdown("""
<style>
/* ── Hide Streamlit chrome ───────────────────────────────────────────────── */
#MainMenu, header [data-testid="stToolbar"],
footer, [data-testid="stDeployButton"]          { display: none !important; }
header { background: transparent !important; height: 0 !important; min-height: 0 !important; }

/* ── Sidebar always expanded, hide collapse button ─────────────────────── */
[data-testid="collapsedControl"] { display: none !important; }
[data-testid="stSidebar"] [data-testid="stSidebarCollapsedControl"] { display: none !important; }
button[data-testid="baseButton-header"] { display: none !important; }
[data-testid="stSidebarCollapseButton"], [data-testid="stExpandSidebarButton"] { display: none !important; }
/* Remove the empty sidebar header so the logos sit at the very top */
[data-testid="stSidebarHeader"] { display: none !important; }
[data-testid="stSidebarUserContent"] { padding-top: 0.75rem !important; }
section[data-testid="stSidebar"] { min-width: 320px !important; width: 320px !important; transform: none !important; }

/* ── Global font & background ───────────────────────────────────────────── */
html, body, [class*="css"] { font-family: "Inter", "Segoe UI", sans-serif; }
.stApp, .stApp * { color-scheme: light !important; }
.stApp { background-color: #ffffff !important; color: #0f172a !important; }
.main, .main * { color: #0f172a !important; background-color: transparent !important; }
.main .block-container, [data-testid="stMainBlockContainer"] { padding-top: 1.25rem !important; padding-bottom: 2rem; max-width: 1200px; background-color: #ffffff !important; }
/* Dataframe light theme ─────────────────────────────────────────────────── */
[data-testid="stDataFrame"] { color-scheme: light !important; }
[data-testid="stDataFrame"] iframe { color-scheme: light !important; }

/* ── App title ───────────────────────────────────────────────────────────── */
h1 { font-size: 1.75rem !important; font-weight: 700 !important; letter-spacing: -0.5px; color: #0f172a !important; margin-bottom: 0.25rem !important; }

/* ── Sidebar ─────────────────────────────────────────────────────────────── */
/* floating, transparent panel with a grey outline */
section[data-testid="stSidebar"] { background: transparent !important; border-right: none !important; box-shadow: none !important; }
section[data-testid="stSidebar"] > div:first-child { background: transparent !important; margin: 12px 0 12px 12px;
  height: calc(100vh - 24px) !important; border: 1px solid #d1d5db; border-radius: 14px; }
[data-testid="stSidebar"], [data-testid="stSidebar"] *, [data-testid="stSidebar"] label, [data-testid="stSidebar"] p,
[data-testid="stSidebar"] span, [data-testid="stSidebar"] div { color: #111827 !important; }
[data-testid="stSidebar"] h1,
[data-testid="stSidebar"] h2,
[data-testid="stSidebar"] h3 { color: #111827 !important; font-size: 0.75rem !important; font-weight: 700 !important; text-transform: uppercase; letter-spacing: 0.08em; margin-top: 1.2rem !important; }
[data-testid="stSidebar"] .stTextInput input,
[data-testid="stSidebar"] .stNumberInput input { background: #f3f4f6 !important; border: 1px solid #d1d5db !important; color: #111827 !important; border-radius: 6px !important; }
[data-testid="stSidebar"] input::placeholder,
[data-testid="stSidebar"] textarea::placeholder { color: #6b7280 !important; opacity: 1 !important; }
[data-testid="stSidebar"] [data-baseweb="select"] > div { background: #f3f4f6 !important; border: 1px solid #d1d5db !important; border-radius: 6px !important; }
[data-testid="stSidebar"] [data-baseweb="select"] * { color: #111827 !important; }
[data-testid="stSidebar"] [data-baseweb="select"] svg { fill: #6b7280 !important; }
[data-testid="stSidebar"] hr { border-color: #e5e7eb !important; }
[data-testid="stSidebar"] [data-testid="stFileUploader"] { background: #f3f4f6 !important; border: 1px solid #d1d5db !important; border-radius: 8px !important; padding: 0.55rem 0.75rem 0.75rem !important; }
[data-testid="stSidebar"] [data-testid="stFileUploader"] * { color: #4b5563 !important; background: transparent !important; }
[data-testid="stSidebar"] [data-testid="stFileUploader"] [data-testid="stWidgetLabel"],
[data-testid="stSidebar"] [data-testid="stFileUploader"] [data-testid="stWidgetLabel"] * { color: #111827 !important; font-weight: 700 !important; }
[data-testid="stSidebar"] [data-testid="stFileUploaderDropzone"] { background: #ffffff !important; border: 1px dashed #d1d5db !important; }
[data-testid="stSidebar"] [data-testid="stFileUploaderDropzone"] button { background: transparent !important; border: none !important; box-shadow: none !important; }
[data-testid="stFileUploaderDropzone"] > span > button { background: transparent !important; border: none !important; box-shadow: none !important; }
[data-testid="stFileUploaderDropzone"] > span > button [data-testid="stIconMaterial"] { color: #6b7280 !important; font-size: 1.35rem !important; position: relative; top: 5px; }
/* upload boxes: no size/type hint (stated once under Setup), icon-only full-width button */
[data-testid="stFileUploaderDropzoneInstructions"] { display: none !important; }
[data-testid="stFileUploaderDropzone"] { padding: 0.5rem !important; }
[data-testid="stFileUploaderDropzone"] > span { width: 100% !important; display: block !important; }
[data-testid="stFileUploaderDropzone"] > span > button { width: 100% !important; justify-content: center !important; }
[data-testid="stFileUploaderDropzone"] > span > button [data-testid="stMarkdownContainer"] { display: none !important; }
[data-testid="stSidebar"] .stNumberInput button { background: #e5e7eb !important; color: #111827 !important; border: 1px solid #d1d5db !important; }
[data-testid="stSidebar"] .stNumberInput button:hover { background: #d1d5db !important; }
[data-testid="stSidebar"] .stAlert, [data-testid="stSidebar"] [data-testid="stAlert"] > div { background: #f3f4f6 !important; border: 1px solid #d1d5db !important; font-size: 0.8rem !important; }
[data-testid="stSidebar"] [data-testid="stExpander"] { background: #f3f4f6 !important; border: 1px solid #d1d5db !important; }
[data-testid="stSidebar"] .stButton > button { background: #f3f4f6 !important; border: 1px solid #d1d5db !important; color: #111827 !important; width: 100%; }
[data-testid="stSidebar"] .stButton > button:hover { background: #e5e7eb !important; }
[data-testid="stSidebar"] [data-testid="stDownloadButton"] > button { background: #f3f4f6 !important; border: 1px solid #d1d5db !important; width: 100%; }
[data-testid="stSidebar"] [data-testid="stDownloadButton"] > button * { color: #111827 !important; }
[data-testid="stSidebar"] [data-testid="stDownloadButton"] > button[kind="primary"],
[data-testid="stSidebar"] [data-testid="stDownloadButton"] > button[data-testid="stBaseButton-primary"] { background: #2563eb !important; border-color: #2563eb !important; }
[data-testid="stSidebar"] [data-testid="stDownloadButton"] > button[data-testid="stBaseButton-primary"] * { color: #ffffff !important; }

/* ── Points field highlighted after a question-type change ── */
div[class*="_ptsbox_warn"] [data-baseweb="input"] { border: 2px solid #dc2626 !important; background: #fef2f2 !important; border-radius: 8px; }
div[class*="_ptsbox_warn"] input { background: #fef2f2 !important; }
div[class*="_ptsbox_warn"] span.pts-warn { color: #dc2626 !important; font-size: 0.72rem; font-weight: 600; }

/* ── Plotly: always-visible download icon instead of the camera ── */
.modebar-btn[data-title*="Download"] svg { display: none !important; }
.modebar-btn[data-title*="Download"] { width: 26px; height: 26px; display: inline-block !important;
  background: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='%234b5563' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='M12 4v11M7 10l5 5 5-5M5 20h14'/%3E%3C/svg%3E") center / 22px no-repeat !important; opacity: 0.8; }
.modebar-btn[data-title*="Download"]:hover { opacity: 1; }
.js-plotly-plot .plotly .modebar { opacity: 1 !important; }
.modebar { background: transparent !important; }

/* exam question rows: ✕ overlaid at the right end of the expander bar */
div[class*="st-key-genq_"] { position: relative; }
div[class*="st-key-genrm_"] { position: absolute !important; top: 6px; right: 10px; width: auto !important; z-index: 5; }
div[class*="st-key-genrm_"] button { border: none !important; background: transparent !important; box-shadow: none !important;
  padding: 0.2rem 0.55rem !important; min-height: 0 !important; color: #6b7280 !important; }
div[class*="st-key-genrm_"] button:hover { color: #dc2626 !important; background: #fef2f2 !important; }

/* floating download-archive button, bottom right */
div[class*="st-key-float_save"] { position: fixed !important; right: 28px; bottom: 28px; width: auto !important; z-index: 1000; }
div[class*="st-key-float_save"] button { width: 58px !important; height: 58px !important; min-height: 0 !important;
  border-radius: 50% !important; padding: 0 !important; font-size: 1.5rem !important;
  background: #6b7280 !important; border: none !important; box-shadow: 0 6px 18px rgba(0,0,0,0.18) !important; }
div[class*="st-key-float_save"] button * { color: #ffffff !important; font-size: 1.5rem !important; }
div[class*="st-key-float_save_dirty"] button { background: #2563eb !important; }
div[class*="st-key-float_save"] button:hover { filter: brightness(1.1); transform: translateY(-1px); }

/* hidden field that carries the drag-and-drop order of exam questions */
div[class*="st-key-gen_order_wrap"] { display: none !important; }

/* ── Tabs ────────────────────────────────────────────────────────────────── */
[data-testid="stTabs"] [role="tablist"] { gap: 1.75rem; border-bottom: none !important; justify-content: center !important; }
[data-testid="stTabs"] [role="tablist"]::after { display: none !important; }
[data-testid="stTabs"] .react-aria-SelectionIndicator, [data-testid="stTabs"] [data-baseweb="tab-highlight"],
[data-testid="stTabs"] [data-baseweb="tab-border"] { display: none !important; }
[data-testid="stTabs"] [role="tab"] { padding: 0.5rem 0.1rem !important; }
[data-testid="stTabs"] button[role="tab"] { font-size: 0.82rem !important; font-weight: 500 !important; color: #64748b !important; background: transparent !important; border: none !important; border-radius: 6px 6px 0 0 !important; padding: 0.45rem 0.9rem !important; transition: all 0.15s; }
[data-testid="stTabs"] button[role="tab"]:hover { color: #0f172a !important; background: #f1f5f9 !important; }
[data-testid="stTabs"] button[role="tab"][aria-selected="true"] { color: #2563eb !important; background: #eff6ff !important; border-bottom: 2px solid #2563eb !important; font-weight: 600 !important; }

/* ── Buttons ─────────────────────────────────────────────────────────────── */
.stButton > button { border-radius: 7px !important; font-size: 0.83rem !important; font-weight: 500 !important; padding: 0.38rem 1rem !important; border: 1.5px solid #e2e8f0 !important; background: #ffffff !important; color: #0f172a !important; transition: all 0.15s !important; box-shadow: 0 1px 2px rgba(0,0,0,0.06) !important; }
.stButton > button:hover { background: #f8fafc !important; border-color: #94a3b8 !important; box-shadow: 0 2px 6px rgba(0,0,0,0.09) !important; }
/* download buttons look like the other buttons (zero specificity, so sidebar / floating-button rules still win) */
:where(.stDownloadButton > button[data-testid="stBaseButton-secondary"]) { border-radius: 7px !important; font-size: 0.83rem !important; font-weight: 500 !important; padding: 0.38rem 1rem !important; border: 1.5px solid #e2e8f0 !important; background: #ffffff !important; color: #0f172a !important; box-shadow: 0 1px 2px rgba(0,0,0,0.06) !important; }
:where(.stDownloadButton > button[data-testid="stBaseButton-secondary"]:hover) { background: #f8fafc !important; border-color: #94a3b8 !important; box-shadow: 0 2px 6px rgba(0,0,0,0.09) !important; }

/* ── Inputs ──────────────────────────────────────────────────────────────── */
.stTextInput input, .stNumberInput input, .stTextArea textarea { border-radius: 7px !important; border: 1.5px solid #e2e8f0 !important; font-size: 0.85rem !important; transition: border-color 0.15s !important; }
.stTextInput input:focus, .stNumberInput input:focus, .stTextArea textarea:focus { border-color: #2563eb !important; box-shadow: 0 0 0 3px rgba(37,99,235,0.1) !important; }

/* ── Metrics ─────────────────────────────────────────────────────────────── */
[data-testid="stMetric"] { background: #f8fafc; border: 1.5px solid #e2e8f0; border-radius: 10px; padding: 0.7rem 1rem; }
[data-testid="stMetricLabel"] { color: #64748b !important; font-size: 0.75rem !important; }
[data-testid="stMetricValue"] { color: #0f172a !important; font-size: 1.4rem !important; font-weight: 700 !important; }

/* ── Dataframes ──────────────────────────────────────────────────────────── */
[data-testid="stDataFrame"] { border: 1.5px solid #e2e8f0 !important; border-radius: 10px !important; overflow: hidden; }

/* ── Expanders ───────────────────────────────────────────────────────────── */
[data-testid="stExpander"] { border: 1.5px solid #e2e8f0 !important; border-radius: 10px !important; background: #fafafa !important; }
[data-testid="stExpander"] summary { font-size: 0.85rem !important; font-weight: 600 !important; color: #334155 !important; }

/* ── Alerts ──────────────────────────────────────────────────────────────── */
[data-testid="stAlert"] { border-radius: 8px !important; font-size: 0.83rem !important; }
/* dean's list banner: blue box like st.info, holding text, download button and the no-result table */
div[class*="st-key-deans_box"] { background: rgba(28, 131, 225, 0.1); border-radius: 8px; padding: 0.9rem 1rem;
  margin-bottom: 1rem; }
div[class*="st-key-deans_box"] [data-testid="stMarkdownContainer"] > p { color: #004280;
  margin: 0; }
div[class*="st-key-deans_box"] [data-testid="stExpander"] { background: #fff !important; }
div[class*="st-key-deans_box"] [data-testid="stExpander"] > details > div table { margin-bottom: 0; }

/* ── Headings ────────────────────────────────────────────────────────────── */
.main h2 { font-size: 1.15rem !important; font-weight: 700 !important; color: #0f172a !important; }
.main h3 { font-size: 0.95rem !important; font-weight: 600 !important; color: #334155 !important; }
.main h4 { font-size: 0.88rem !important; font-weight: 600 !important; color: #475569 !important; }

/* ── Divider ─────────────────────────────────────────────────────────────── */
hr { border-color: #e2e8f0 !important; margin: 1rem 0 !important; }

/* ── Multiselect tags ────────────────────────────────────────────────────── */
[data-testid="stMultiSelect"] [data-baseweb="tag"] { background: #eff6ff !important; color: #1d4ed8 !important; border-radius: 5px !important; font-size: 0.78rem !important; }
/* statement editor: compact ✕ to remove a row */
div[class*="_stmts"] div[class*="_x_"] button { padding: 0.3rem 0 !important; min-width: 2rem !important; width: 100% !important; }
/* statement editor: tick box centred under "Correct" */
div[class*="_stmts"] div[data-testid="stElementContainer"]:has(div[data-testid="stCheckbox"]) {
  display: flex !important; justify-content: center !important; width: 100% !important; }
div[class*="_stmts"] div[data-testid="stCheckbox"] { width: auto !important; }
div[class*="_stmts"] div[data-testid="stCheckbox"] label { width: auto !important; margin: 0 !important; }
/* exam generator: questions indented under their section's Bearbeitungshinweis */
div[class*="st-key-genq_"] { margin-left: 1.6rem; width: calc(100% - 1.6rem) !important; }
div[class*="st-key-gensec_"] { margin-top: 0.6rem; }
/* no link icon next to headings */
[data-testid="stHeaderActionElements"], [data-testid="stHeadingWithActionElements"] a[href^="#"] { display: none !important; }
/* tabs wrap onto a second line instead of scrolling when the window is narrow */
[data-testid="stTabs"] [role="tablist"] { flex-wrap: wrap !important; justify-content: center !important;
  overflow: visible !important; }
[data-testid="stTabs"] [data-testid="stTabsScrollButton"], [data-testid="stTabs"] button[aria-label*="croll"] { display: none !important; }
/* ── narrow windows / phones: sidebar on top, content below (no overlay) ── */
@media (max-width: 900px) {
  [data-testid="stAppViewContainer"] { flex-direction: column !important; }
  section[data-testid="stSidebar"] { position: relative !important; width: 100% !important; min-width: 0 !important;
    max-width: none !important; height: auto !important; transform: none !important; left: 0 !important; }
  section[data-testid="stSidebar"] > div:first-child { margin: 12px !important; height: auto !important;
    width: calc(100% - 24px) !important; }
  [data-testid="stSidebarContent"], [data-testid="stSidebarUserContent"] { height: auto !important; overflow: visible !important; }
  [data-testid="stAppViewContainer"] { overflow: auto !important; }
  [data-testid="stAppViewContainer"] > div { position: static !important; height: auto !important; }
  section[data-testid="stMain"] { position: relative !important; width: 100% !important; height: auto !important;
    overflow: visible !important; }
}
div[class*="st-key-sb_type_wrap"] { margin-top: 1.8rem; }
/* Main and Repeat on one line, centred on the semester box */
div[class*="st-key-sb_type_wrap"] [role="radiogroup"] { flex-wrap: nowrap !important; row-gap: 0 !important;
  column-gap: 0.6rem !important; }
div[class*="st-key-sb_type_wrap"] [role="radiogroup"] label, div[class*="st-key-sb_type_wrap"] [role="radiogroup"] p {
  white-space: nowrap !important; }
div[class*="st-key-sb_type_wrap"] [role="radiogroup"] label { min-height: 0 !important; margin: 0 !important;
  padding-top: 0 !important; padding-bottom: 0 !important; line-height: 1.15 !important; }
/* ── clickable question tables (archive / generator) ── */
div[class*="_clickwrap"] { display: none !important; }
.ctbl { overflow: auto; border: 1.5px solid #e2e8f0; border-radius: 10px; margin-bottom: 1rem; }
.ctbl table { width: 100%; border-collapse: collapse; font-size: 0.85rem; }
.ctbl th { position: sticky; top: 0; z-index: 1; background: #f8fafc; font-weight: 600; color: #475569; text-align: left;
  padding: 0.45rem 0.7rem; border-bottom: 1.5px solid #e2e8f0; white-space: nowrap; }
.ctbl td { padding: 0.45rem 0.7rem; border-bottom: 1px solid #f1f5f9; vertical-align: top; color: #111827; }
.ctbl tbody tr { cursor: pointer; }
.ctbl th.ckcell { cursor: pointer; }
.ctbl tbody tr:hover td { background: #f8fafc; }
.ctbl tbody tr.sel td { background: #eff6ff; }
.ctbl .stmt { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; color: #4b5563; font-size: 0.8rem;
  line-height: 1.45; }
.iatbl .ckcell { cursor: pointer; display: inline-block; padding: 2px 4px; }
.iatbl .ckcell.ro { cursor: default; }
.iatbl tr.excl td { color: #9ca3af; }
.iatbl tr.excl td b { color: #9ca3af; }
.ctbl .ck, .iatbl .ck { display: inline-block; width: 16px; height: 16px; border: 1.5px solid #9ca3af; border-radius: 4px;
  margin-top: 2px; background: #fff; }
.ctbl .ck.on, .iatbl .ck.on { background: #2563eb; border-color: #2563eb; }
.ctbl .ck.on::after, .iatbl .ck.on::after { content: "✓"; color: #fff; font-size: 12px; line-height: 13px; display: block; text-align: center; }
</style>
""", unsafe_allow_html=True)


