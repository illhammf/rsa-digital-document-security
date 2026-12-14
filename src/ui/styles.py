import streamlit as st


_CSS = """
<style>
:root {
    --bg: #070B14;
    --surface: #0F1626;
    --surface-2: #141D31;
    --border: #1F2A40;
    --border-strong: #2A3858;
    --text: #E6EBF5;
    --muted: #93A0B8;
    --faint: #64728C;
    --accent: #22D3EE;
    --accent-2: #8B5CF6;
    --good: #0aac23;
    --warn: #fbb315;
    --bad: #dc3c3d;
    --info: #338ced;
}

/* ---------- App shell ---------- */
.stApp {
    background:
        radial-gradient(1100px 520px at 88% -12%, rgba(139, 92, 246, 0.13), transparent 60%),
        radial-gradient(900px 480px at -12% 8%, rgba(34, 211, 238, 0.08), transparent 55%),
        var(--bg);
}
[data-testid="stHeader"] { background: transparent; }
.block-container { max-width: 1320px; padding-top: 2.2rem; padding-bottom: 4rem; }
[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #0B1222 0%, #080D19 100%);
    border-right: 1px solid var(--border);
}
[data-testid="stSidebarNav"] a {
    border-radius: 10px;
    margin: 2px 6px;
}
[data-testid="stSidebarNav"] a[aria-current="page"] {
    background: linear-gradient(90deg, rgba(34, 211, 238, 0.16), rgba(139, 92, 246, 0.10));
    box-shadow: inset 2px 0 0 var(--accent);
}
h1, h2, h3, h4 { color: var(--text) !important; letter-spacing: -0.2px; }
p, li, label { color: #C9D2E3; }

/* ---------- Widgets ---------- */
[data-testid="stBaseButton-primary"],
[data-testid="stBaseButton-primaryFormSubmit"] {
    background: linear-gradient(135deg, #06B6D4 0%, #7C3AED 100%) !important;
    border: none !important;
    color: #FFFFFF !important;
    font-weight: 700 !important;
    border-radius: 12px !important;
    min-height: 46px;
    box-shadow: 0 10px 28px -12px rgba(124, 58, 237, 0.75);
    transition: transform 0.12s ease, box-shadow 0.12s ease;
}
[data-testid="stBaseButton-primary"]:hover,
[data-testid="stBaseButton-primaryFormSubmit"]:hover {
    transform: translateY(-1px);
    box-shadow: 0 14px 32px -12px rgba(34, 211, 238, 0.7);
}
[data-testid="stBaseButton-secondary"],
[data-testid="stBaseButton-secondaryFormSubmit"] {
    background: var(--surface-2) !important;
    border: 1px solid var(--border-strong) !important;
    color: var(--text) !important;
    border-radius: 12px !important;
    min-height: 46px;
    font-weight: 600 !important;
}
[data-testid="stBaseButton-secondary"]:hover { border-color: var(--accent) !important; }
[data-testid="stFileUploaderDropzone"] {
    background: rgba(34, 211, 238, 0.035);
    border: 1.5px dashed rgba(34, 211, 238, 0.38);
    border-radius: 16px;
    padding: 22px;
}
[data-testid="stFileUploaderDropzone"]:hover { background: rgba(34, 211, 238, 0.07); }
[data-baseweb="input"] > div,
[data-baseweb="select"] > div {
    background: var(--surface-2) !important;
    border-color: var(--border-strong) !important;
    border-radius: 10px !important;
}
[data-testid="stDataFrame"] {
    border: 1px solid var(--border);
    border-radius: 12px;
    overflow: hidden;
}
[data-testid="stExpander"] details {
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 14px;
}
[data-testid="stMetric"] {
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 14px;
    padding: 16px 18px;
}
[data-testid="stAlert"] { border-radius: 12px; }

/* ---------- Hero header ---------- */
.hero {
    position: relative;
    overflow: hidden;
    padding: 28px 30px 26px;
    margin-bottom: 22px;
    border: 1px solid var(--border);
    border-radius: 20px;
    background: linear-gradient(135deg, rgba(34, 211, 238, 0.09), rgba(139, 92, 246, 0.10) 55%, rgba(15, 22, 38, 0.65));
}
.hero::after {
    content: "";
    position: absolute;
    right: -70px;
    top: -90px;
    width: 280px;
    height: 280px;
    border-radius: 50%;
    background: radial-gradient(circle, rgba(34, 211, 238, 0.22), transparent 70%);
    pointer-events: none;
}
.hero-kicker {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    padding: 5px 11px;
    border: 1px solid rgba(34, 211, 238, 0.35);
    border-radius: 999px;
    background: rgba(34, 211, 238, 0.08);
    color: #67E8F9;
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 2px;
    text-transform: uppercase;
}
.hero-kicker .dot {
    width: 6px;
    height: 6px;
    border-radius: 50%;
    background: var(--accent);
    box-shadow: 0 0 10px var(--accent);
}
.hero-title {
    margin: 14px 0 8px;
    color: var(--text);
    font-size: 34px;
    font-weight: 800;
    line-height: 1.15;
    letter-spacing: -0.6px;
}
.hero-title .grad {
    background: linear-gradient(90deg, #67E8F9, #A78BFA);
    -webkit-background-clip: text;
    background-clip: text;
    color: transparent;
}
.hero-desc { max-width: 780px; margin: 0; color: var(--muted); font-size: 15px; line-height: 1.65; }
.chip-row { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 16px; }
.chip {
    padding: 4px 11px;
    border: 1px solid var(--border-strong);
    border-radius: 999px;
    background: rgba(255, 255, 255, 0.035);
    color: var(--text);
    font-size: 12px;
}
.chip b { color: #67E8F9; font-weight: 700; }

/* ---------- Section heading ---------- */
.section-head { display: flex; align-items: center; gap: 12px; margin: 28px 0 12px; }
.section-num {
    padding: 3px 9px;
    border-radius: 8px;
    background: linear-gradient(135deg, #67E8F9, #A78BFA);
    color: #070B14;
    font-size: 12px;
    font-weight: 800;
}
.section-title { color: var(--text); font-size: 19px; font-weight: 750; }
.section-sub { color: var(--muted); font-size: 13px; margin: -6px 0 12px; }

/* ---------- Stat cards ---------- */
.stat-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
    gap: 12px;
    margin: 6px 0 16px;
}
.stat-card {
    position: relative;
    overflow: hidden;
    padding: 15px 18px;
    border: 1px solid var(--border);
    border-radius: 14px;
    background: var(--surface);
}
.stat-card::before {
    content: "";
    position: absolute;
    left: 0;
    top: 0;
    bottom: 0;
    width: 3px;
    background: var(--tone, var(--accent));
}
.stat-label { color: var(--muted); font-size: 12px; font-weight: 600; }
.stat-value { margin-top: 6px; color: var(--text); font-size: 23px; font-weight: 750; line-height: 1.2; }
.stat-hint { margin-top: 4px; color: var(--faint); font-size: 12px; }
.tone-good { --tone: var(--good); }
.tone-warn { --tone: var(--warn); }
.tone-bad { --tone: var(--bad); }
.tone-info { --tone: var(--info); }
.tone-accent { --tone: var(--accent); }
.tone-violet { --tone: var(--accent-2); }

/* ---------- Pipeline ---------- */
.pipeline {
    display: grid;
    grid-template-columns: repeat(var(--steps), minmax(0, 1fr));
    gap: 14px;
    margin: 2px 0 22px;
}
.pipe-step {
    position: relative;
    padding: 14px 16px;
    border: 1px solid var(--border);
    border-radius: 14px;
    background: var(--surface);
}
.pipe-step:not(:last-child)::after {
    content: "\\2192";
    position: absolute;
    top: 50%;
    right: -14px;
    width: 14px;
    transform: translateY(-50%);
    color: var(--accent);
    text-align: center;
    font-size: 13px;
}
.pipe-index { color: var(--accent); font-size: 11px; font-weight: 800; letter-spacing: 1px; }
.pipe-title { margin-top: 4px; color: var(--text); font-size: 14px; font-weight: 700; }
.pipe-sub { margin-top: 2px; color: var(--muted); font-size: 12px; line-height: 1.45; }

/* ---------- Verdict ---------- */
.verdict {
    display: flex;
    align-items: center;
    gap: 16px;
    margin: 8px 0 14px;
    padding: 18px 20px;
    border: 1px solid var(--border);
    border-left: 4px solid var(--tone);
    border-radius: 14px;
    background: var(--surface);
}
.verdict-icon {
    display: grid;
    flex: 0 0 auto;
    place-items: center;
    width: 40px;
    height: 40px;
    border-radius: 12px;
    background: color-mix(in srgb, var(--tone) 22%, transparent);
    color: #FFFFFF;
    font-size: 18px;
    font-weight: 800;
}
.verdict-title { color: var(--text); font-size: 18px; font-weight: 750; }
.verdict-detail { margin-top: 2px; color: var(--muted); font-size: 14px; }

/* ---------- Conclusion ---------- */
.conclusion {
    padding: 6px 20px;
    border: 1px solid var(--border);
    border-radius: 14px;
    background: var(--surface);
}
.conclusion-item {
    display: flex;
    gap: 14px;
    padding: 13px 0;
    border-bottom: 1px solid var(--border);
    color: var(--text);
    font-size: 14px;
    line-height: 1.6;
}
.conclusion-item:last-child { border-bottom: none; }
.c-badge {
    flex: 0 0 82px;
    height: fit-content;
    margin-top: 2px;
    padding: 3px 0;
    border-radius: 6px;
    font-size: 10.5px;
    font-weight: 800;
    letter-spacing: 0.6px;
    text-align: center;
}
.c-good { background: rgba(10, 172, 35, 0.16); color: #6EE07A; }
.c-info { background: rgba(51, 140, 237, 0.16); color: #8DC0F7; }
.c-warn { background: rgba(251, 179, 21, 0.16); color: #FCC94F; }
.c-bad { background: rgba(220, 60, 61, 0.18); color: #F49A9B; }

/* ---------- Segmented bar ---------- */
.segbar { display: flex; gap: 2px; height: 28px; margin: 4px 0 10px; }
.seg {
    display: flex;
    align-items: center;
    padding-left: 8px;
    border-radius: 4px;
    color: #FFFFFF;
    font-size: 11px;
    font-weight: 700;
    white-space: nowrap;
}
.seg-legend { display: flex; flex-wrap: wrap; gap: 6px 18px; color: var(--muted); font-size: 12px; }
.seg-legend .sw {
    display: inline-block;
    width: 10px;
    height: 10px;
    margin-right: 6px;
    border-radius: 3px;
    vertical-align: -1px;
}

/* ---------- Quick links ---------- */
[data-testid="stPageLink"] a {
    padding: 14px 16px;
    border: 1px solid var(--border);
    border-radius: 14px;
    background: var(--surface);
}
[data-testid="stPageLink"] a:hover {
    border-color: rgba(34, 211, 238, 0.55);
    background: linear-gradient(135deg, rgba(34, 211, 238, 0.10), rgba(139, 92, 246, 0.10));
}

/* ---------- Cards & misc ---------- */
.info-card {
    padding: 16px 18px;
    border: 1px solid var(--border);
    border-radius: 14px;
    background: var(--surface);
    color: #C9D2E3;
    font-size: 13.5px;
    line-height: 1.6;
}
.info-card h4 { margin: 0 0 8px; font-size: 14px; }
.format-group { margin-bottom: 10px; }
.format-group .label { color: var(--muted); font-size: 11px; font-weight: 700; letter-spacing: 1px; text-transform: uppercase; }
.format-group .chips { display: flex; flex-wrap: wrap; gap: 5px; margin-top: 5px; }
.format-group .chips span {
    padding: 2px 8px;
    border: 1px solid var(--border-strong);
    border-radius: 6px;
    background: var(--surface-2);
    color: var(--text);
    font-size: 11px;
    font-family: ui-monospace, Consolas, monospace;
}
.mono { font-family: ui-monospace, Consolas, monospace; font-size: 12px; color: #C9D2E3; word-break: break-all; }
.fingerprint { font-family: ui-monospace, Consolas, monospace; font-size: 12px; color: #C9D2E3; word-break: break-all; }
.empty-state {
    margin-top: 18px;
    padding: 34px 20px;
    border: 1px dashed var(--border-strong);
    border-radius: 16px;
    color: var(--muted);
    text-align: center;
}
.empty-state .big { margin-bottom: 4px; color: var(--text); font-size: 16px; font-weight: 700; }
.sidebar-card {
    margin: 8px 4px 0;
    padding: 12px 14px;
    border: 1px solid var(--border);
    border-radius: 12px;
    background: rgba(15, 22, 38, 0.7);
    color: var(--muted);
    font-size: 12px;
    line-height: 1.6;
}
.sidebar-card b { color: var(--text); }
.status-dot { display: inline-block; width: 8px; height: 8px; margin-right: 6px; border-radius: 50%; }

@media (max-width: 900px) {
    .pipeline { grid-template-columns: 1fr; }
    .pipe-step:not(:last-child)::after { display: none; }
    .hero-title { font-size: 27px; }
}
</style>
"""


def load_custom_css():
    st.markdown(_CSS, unsafe_allow_html=True)
