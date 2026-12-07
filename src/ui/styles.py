import streamlit as st


def load_custom_css():
    st.markdown(
        """
        <style>
        :root {
            --black: #080808;
            --panel: #121212;
            --panel-soft: #1E1E1E;
            --gray: #777777;
            --gray-light: #D0D0D0;
            --white: #FFFFFF;
        }
        .stApp {
            background: #080808;
        }
        [data-testid="stHeader"] {
            background: rgba(8, 8, 8, 0.92);
        }
        [data-testid="stSidebar"] {
            background: #121212;
            border-right: 1px solid #282828;
        }
        .block-container {
            max-width: 1380px;
            padding-top: 1.8rem;
            padding-bottom: 3rem;
        }
        h1, h2, h3, h4, h5, h6,
        [data-testid="stMetricLabel"],
        [data-testid="stMetricValue"] {
            color: #FFFFFF !important;
        }
        p, li, label, caption, small {
            color: #D0D0D0;
        }
        hr {
            border-color: #282828;
        }
        [data-testid="stSidebarNav"] {
            padding-top: 1rem;
        }
        [data-testid="stSidebarNav"] a {
            border-radius: 8px;
            color: #D0D0D0;
            margin: 2px 8px;
            padding: 8px 10px;
        }
        [data-testid="stSidebarNav"] a[aria-current="page"] {
            background: #242424;
            color: #FFFFFF;
            border-left: 2px solid #FFFFFF;
        }
        .stButton > button,
        .stDownloadButton > button,
        [data-testid="stFormSubmitButton"] > button {
            border: 1px solid #3A3A3A;
            background: #151515;
            color: #FFFFFF;
            border-radius: 8px;
            min-height: 42px;
            font-weight: 700;
        }
        .stButton > button[kind="primary"],
        .stDownloadButton > button {
            background: #FFFFFF;
            color: #080808;
            border: 1px solid #FFFFFF;
        }
        [data-testid="stMetric"] {
            background: #121212;
            border: 1px solid #292929;
            border-radius: 10px;
            padding: 18px;
        }
        [data-baseweb="input"] > div,
        [data-baseweb="textarea"] > div,
        [data-baseweb="select"] > div {
            background: #151515 !important;
            border-color: #343434 !important;
            border-radius: 8px !important;
        }
        [data-testid="stFileUploader"] {
            background: #121212;
            border: 1px dashed #555555;
            border-radius: 10px;
            padding: 14px;
        }
        [data-testid="stAlert"] {
            background: #151515;
            border: 1px solid #303030;
            border-radius: 8px;
        }
        .page-header {
            border-bottom: 1px solid #292929;
            padding-bottom: 18px;
            margin-bottom: 24px;
        }
        .page-kicker {
            color: #777777;
            font-size: 11px;
            font-weight: 800;
            letter-spacing: 2.5px;
            text-transform: uppercase;
        }
        .page-title {
            color: #FFFFFF;
            font-size: 32px;
            font-weight: 800;
            margin-top: 7px;
        }
        .page-description {
            color: #AAAAAA;
            max-width: 760px;
            line-height: 1.7;
            margin-top: 5px;
        }
        .key-card, .log-card, .surface-card {
            background: #121212;
            border: 1px solid #292929;
            border-radius: 10px;
            padding: 18px;
            margin-bottom: 12px;
        }
        .key-status {
            display: inline-block;
            border: 1px solid #454545;
            border-radius: 20px;
            padding: 5px 9px;
            color: #D0D0D0;
            font-size: 11px;
            font-weight: 800;
        }
        .key-status.active {
            background: #FFFFFF;
            color: #080808;
            border-color: #FFFFFF;
        }
        .fingerprint {
            color: #D0D0D0;
            font-family: monospace;
            word-break: break-all;
            font-size: 12px;
        }
        .flow-line {
            display: grid;
            grid-template-columns: 1fr 40px 1fr 40px 1fr;
            align-items: center;
            text-align: center;
            gap: 8px;
        }
        .flow-node {
            background: #121212;
            border: 1px solid #303030;
            border-radius: 10px;
            padding: 16px 8px;
            color: #FFFFFF;
            font-weight: 700;
        }
        .flow-arrow {
            color: #777777;
        }
        @media (max-width: 700px) {
            .flow-line { grid-template-columns: 1fr; }
            .flow-arrow { transform: rotate(90deg); }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )
