import streamlit as st

from src.ui.theme import palette


# Hanya memakai variabel warna; nilainya ditentukan oleh tema aktif (theme.py).
_CSS = """
/* ---------- Kerangka ---------- */
.stApp { background: var(--bg); }
[data-testid="stHeader"] { background: transparent; }
.block-container { max-width: 1240px; padding-top: 2.4rem; padding-bottom: 4rem; }
[data-testid="stSidebar"] {
    background: var(--surface);
    border-right: 1px solid var(--border);
}
[data-testid="stSidebarNav"] a { border-radius: 8px; margin: 2px 6px; padding: 7px 10px; }
[data-testid="stSidebarNav"] a[aria-current="page"] { background: var(--accent-soft); }
[data-testid="stSidebarNav"] a[aria-current="page"] span { color: var(--accent-text); font-weight: 700; }
h1, h2, h3, h4 { color: var(--text) !important; }

/* ---------- Tombol ---------- */
[data-testid^="stBaseButton-primary"],
[data-testid^="stBaseButton-secondary"] {
    min-height: 44px;
    border-radius: 8px !important;
    font-weight: 600 !important;
}
[data-testid^="stBaseButton-primary"] {
    background: var(--accent) !important;
    border: 1px solid var(--accent) !important;
}
[data-testid^="stBaseButton-primary"],
[data-testid^="stBaseButton-primary"] * { color: #FFFFFF !important; }
[data-testid^="stBaseButton-primary"]:hover:not(:disabled) {
    background: var(--accent-hover) !important;
    border-color: var(--accent-hover) !important;
}
[data-testid^="stBaseButton-secondary"] {
    background: var(--surface) !important;
    border: 1px solid var(--border-strong) !important;
    color: var(--text) !important;
}
[data-testid^="stBaseButton-secondary"]:hover:not(:disabled) {
    background: var(--accent-soft) !important;
    border-color: var(--accent) !important;
}
/* Tombol nonaktif harus terlihat nonaktif */
[data-testid^="stBaseButton-"]:disabled {
    background: var(--surface-2) !important;
    border: 1px dashed var(--border-strong) !important;
    cursor: not-allowed;
}
[data-testid^="stBaseButton-"]:disabled,
[data-testid^="stBaseButton-"]:disabled * { color: var(--muted) !important; }
button:focus-visible, a:focus-visible { outline: 3px solid var(--accent-text) !important; outline-offset: 2px; }
/* Teks tab & pilihan aktif tetap kontras di kedua tema */
[role="tab"][aria-selected="true"],
[role="tab"][aria-selected="true"] *,
button[data-variant="segmented_control"][aria-checked="true"],
button[data-variant="segmented_control"][aria-checked="true"] * { color: var(--accent-text) !important; font-weight: 700; }

/* ---------- Input & wadah ---------- */
[data-testid="stFileUploaderDropzone"] {
    background: var(--accent-soft);
    border: 2px dashed var(--accent);
    border-radius: 12px;
    padding: 22px;
}
/* Teks bawaan "200MB per file" disembunyikan; batas aplikasi yang sebenarnya
   (10 MB per file, 10 file per kategori) ditulis di bawah kotak upload. */
[data-testid="stFileUploaderDropzoneInstructions"] { display: none; }
[data-testid="stForm"],
[data-testid="stExpander"] details {
    background: var(--surface);
    border-color: var(--border);
    border-radius: 12px;
}
[class*="st-key-card_"] { background: var(--surface); border-radius: 12px; }
[data-testid="stDataFrame"] { border-radius: 10px; }
[data-testid="stPageLink"] a {
    padding: 14px 16px;
    border: 1px solid var(--border-strong);
    border-radius: 10px;
    background: var(--surface);
}
[data-testid="stPageLink"] a:hover { background: var(--accent-soft); border-color: var(--accent); }

/* ---------- Judul halaman & bagian ---------- */
.page-head { margin-bottom: 20px; padding-bottom: 16px; border-bottom: 1px solid var(--border); }
.page-title { color: var(--text); font-size: 30px; font-weight: 750; line-height: 1.2; }
.page-desc { max-width: 70ch; margin: 6px 0 0; color: var(--muted); font-size: 15px; line-height: 1.6; }
.section-head { display: flex; align-items: center; gap: 10px; margin: 24px 0 10px; }
.section-num {
    display: grid;
    place-items: center;
    width: 26px;
    height: 26px;
    border-radius: 50%;
    background: var(--accent);
    color: #FFFFFF;
    font-size: 13px;
    font-weight: 700;
}
.section-title { color: var(--text); font-size: 18px; font-weight: 700; }
.section-sub { margin: -4px 0 12px; color: var(--muted); font-size: 13.5px; }

/* ---------- Kartu angka ---------- */
.stat-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
    gap: 12px;
    margin: 6px 0 16px;
}
.stat-card {
    padding: 14px 16px;
    border: 1px solid var(--border);
    border-top: 3px solid var(--tone, var(--accent));
    border-radius: 10px;
    background: var(--surface);
}
.stat-label { color: var(--muted); font-size: 13px; }
.stat-value { margin-top: 4px; color: var(--text); font-size: 23px; font-weight: 750; line-height: 1.25; }
.stat-hint { margin-top: 2px; color: var(--muted); font-size: 12px; overflow-wrap: anywhere; }
.tone-good { --tone: var(--good); }
.tone-warn { --tone: var(--warn); }
.tone-bad { --tone: var(--bad); }
.tone-info, .tone-accent, .tone-violet { --tone: var(--accent); }

/* ---------- Alur proses ---------- */
.pipeline {
    display: grid;
    grid-template-columns: repeat(var(--steps), minmax(0, 1fr));
    gap: 14px;
    margin: 2px 0 12px;
}
.pipe-step {
    position: relative;
    padding: 14px;
    border: 1px solid var(--border);
    border-radius: 10px;
    background: var(--surface);
}
.pipe-step:not(:last-child)::after {
    content: "\\203A";
    position: absolute;
    top: 50%;
    right: -13px;
    width: 12px;
    transform: translateY(-50%);
    color: var(--muted);
    text-align: center;
    font-size: 18px;
}
.pipe-index { color: var(--accent-text); font-size: 13px; font-weight: 700; }
.pipe-title { margin-top: 2px; color: var(--text); font-size: 14px; font-weight: 700; }
.pipe-sub { margin-top: 2px; color: var(--muted); font-size: 12.5px; line-height: 1.45; }

/* ---------- Status hasil & kesimpulan ---------- */
.verdict {
    display: flex;
    align-items: center;
    gap: 14px;
    margin: 8px 0 14px;
    padding: 16px 18px;
    border: 1px solid var(--tone);
    border-radius: 10px;
    background: var(--tone-soft);
}
.verdict-icon {
    display: grid;
    flex: 0 0 auto;
    place-items: center;
    width: 36px;
    height: 36px;
    border-radius: 50%;
    border: 2px solid var(--tone);
    color: var(--tone);
    font-size: 17px;
    font-weight: 800;
}
.verdict-title { color: var(--text); font-size: 17px; font-weight: 750; }
.verdict-detail { color: var(--muted); font-size: 14px; }
.conclusion {
    padding: 4px 18px;
    border: 1px solid var(--border);
    border-radius: 10px;
    background: var(--surface);
}
.conclusion-item {
    display: flex;
    gap: 14px;
    padding: 12px 0;
    border-bottom: 1px solid var(--border);
    color: var(--text);
    font-size: 14.5px;
    line-height: 1.6;
}
.conclusion-item:last-child { border-bottom: none; }
.c-badge {
    flex: 0 0 84px;
    height: fit-content;
    margin-top: 1px;
    padding: 2px 0;
    border-radius: 6px;
    font-size: 12px;
    font-weight: 700;
    text-align: center;
}
.c-good { background: var(--good-soft); color: var(--good); }
.c-info { background: var(--accent-soft); color: var(--accent-text); }
.c-warn { background: var(--warn-soft); color: var(--warn); }
.c-bad { background: var(--bad-soft); color: var(--bad); }

/* ---------- Kuota per kategori ---------- */
.quota-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(170px, 1fr));
    gap: 12px;
    margin: 4px 0 16px;
}
.quota {
    padding: 12px 14px;
    border: 1px solid var(--border);
    border-radius: 10px;
    background: var(--surface);
}
.quota-top { display: flex; align-items: baseline; justify-content: space-between; gap: 8px; }
.quota-name { color: var(--text); font-size: 14px; font-weight: 700; }
.quota-count { color: var(--muted); font-size: 13px; font-variant-numeric: tabular-nums; }
.quota-count b { color: var(--text); font-size: 18px; }
.quota-bar { height: 6px; margin: 8px 0 6px; border-radius: 3px; background: var(--surface-2); overflow: hidden; }
.quota-bar span { display: block; height: 100%; border-radius: 3px; background: var(--accent); }
.quota-note { color: var(--muted); font-size: 12.5px; }
.quota-empty .quota-name { color: var(--muted); }
.quota-full .quota-note { color: var(--text); font-weight: 600; }
.quota-warn { border-color: var(--warn); }
.quota-warn .quota-bar span { background: var(--warn); }
.quota-warn .quota-note { color: var(--warn); font-weight: 700; }

/* ---------- File ditolak ---------- */
.reject-panel {
    margin: 6px 0 16px;
    border: 1px solid var(--warn);
    border-radius: 10px;
    background: var(--surface);
    overflow: hidden;
}
.reject-head { display: flex; align-items: flex-start; gap: 12px; padding: 14px 18px; background: var(--warn-soft); }
.reject-icon {
    display: grid;
    flex: 0 0 auto;
    place-items: center;
    width: 26px;
    height: 26px;
    border: 2px solid var(--warn);
    border-radius: 50%;
    color: var(--warn);
    font-size: 14px;
    font-weight: 800;
}
.reject-title { color: var(--text); font-size: 16px; font-weight: 750; }
.reject-sub { color: var(--muted); font-size: 13.5px; line-height: 1.5; }
.reject-group { padding: 14px 18px; border-top: 1px solid var(--border); color: var(--text); font-size: 14px; line-height: 1.55; }
.reject-group-title { display: flex; align-items: center; gap: 10px; font-size: 15px; font-weight: 700; }
.reject-count { padding: 1px 8px; border-radius: 6px; background: var(--warn-soft); color: var(--warn); font-size: 12px; font-weight: 700; }
.reject-files { margin: 8px 0 10px; padding: 0; list-style: none; }
.reject-files li { display: flex; flex-wrap: wrap; gap: 2px 12px; margin: 0; padding: 5px 0; border-bottom: 1px dashed var(--border); }
.reject-files li:last-child { border-bottom: none; }
.reject-files .fname { font-weight: 600; overflow-wrap: anywhere; }
.reject-files .freason { color: var(--muted); }
.reject-why { margin: 0 0 8px; }
.reject-steps ul { margin: 4px 0 0; padding-left: 20px; }
.reject-steps li { margin: 3px 0; }

/* ---------- Bar porsi ---------- */
.segbar { display: flex; gap: 2px; height: 28px; margin: 4px 0 10px; }
.seg { display: flex; align-items: center; padding-left: 8px; border-radius: 4px; font-size: 12px; font-weight: 700; white-space: nowrap; }
.seg-legend { display: flex; flex-wrap: wrap; gap: 6px 18px; color: var(--muted); font-size: 12.5px; }
.seg-legend .sw { display: inline-block; width: 10px; height: 10px; margin-right: 6px; border-radius: 3px; vertical-align: -1px; }

/* ---------- Lain-lain ---------- */
.info-card {
    padding: 16px 18px;
    border: 1px solid var(--border);
    border-radius: 10px;
    background: var(--surface);
    color: var(--text);
    font-size: 13.5px;
    line-height: 1.6;
}
.info-card h4 { margin: 0 0 8px; padding: 0; font-size: 14.5px; }
.format-group { margin-bottom: 10px; }
.format-group .label { color: var(--muted); font-size: 12.5px; font-weight: 700; }
.format-group .chips { display: flex; flex-wrap: wrap; gap: 5px; margin-top: 4px; }
.format-group .chips span { padding: 1px 8px; border: 1px solid var(--border); border-radius: 6px; background: var(--surface-2); font-size: 12px; }
.fingerprint { margin-bottom: 10px; color: var(--text); font-family: ui-monospace, Consolas, monospace; font-size: 12.5px; word-break: break-all; }
.empty-state {
    margin-top: 16px;
    padding: 30px 20px;
    border: 1px dashed var(--border-strong);
    border-radius: 10px;
    background: var(--surface);
    color: var(--muted);
    text-align: center;
}
.empty-state .big { margin-bottom: 4px; color: var(--text); font-size: 16px; font-weight: 700; }
.sidebar-card {
    padding: 10px 12px;
    border: 1px solid var(--border);
    border-radius: 10px;
    background: var(--surface-2);
    color: var(--muted);
    font-size: 12.5px;
    line-height: 1.6;
}
.sidebar-card b { color: var(--text); overflow-wrap: anywhere; }
.status-dot { display: inline-block; width: 8px; height: 8px; margin-right: 6px; border-radius: 50%; }

@media (max-width: 900px) {
    .pipeline { grid-template-columns: 1fr; }
    .pipe-step:not(:last-child)::after { display: none; }
    .page-title { font-size: 25px; }
}
"""


def load_custom_css():
    variables = "".join(
        f"--{name}: {value};"
        for name, value in palette().items()
        if name != "stages"
    )
    st.markdown(
        f"<style>:root {{{variables}}}{_CSS}</style>",
        unsafe_allow_html=True,
    )
