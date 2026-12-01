
import streamlit as st


def load_custom_css():
    st.markdown(
        """
        <style>

        /* =================================
           GLOBAL
        ================================= */

        .stApp {
            background:
                radial-gradient(
                    circle at 80% 0%,
                    rgba(14, 165, 233, 0.10),
                    transparent 35%
                ),
                #080F1C;
        }

        [data-testid="stHeader"] {
            background: transparent;
        }

        .block-container {
            padding-top: 2rem;
            padding-bottom: 2rem;
            max-width: 1400px;
        }

        h1, h2, h3 {
            color: #E5F0FF !important;
            font-weight: 700 !important;
        }

        p, label, li {
            color: #B8C7DC;
        }


        /* =================================
           SIDEBAR
        ================================= */

        [data-testid="stSidebar"] {
            background: #0D1728;
            border-right: 1px solid #1E314B;
        }

        [data-testid="stSidebar"] h1,
        [data-testid="stSidebar"] h2,
        [data-testid="stSidebar"] h3 {
            color: #E5F0FF !important;
        }


        /* =================================
           TABS
        ================================= */

        button[data-baseweb="tab"] {
            color: #94A3B8;
            font-weight: 600;
            padding: 12px 18px;
        }

        button[data-baseweb="tab"][aria-selected="true"] {
            color: #38BDF8;
        }

        div[data-baseweb="tab-highlight"] {
            background-color: #38BDF8;
        }


        /* =================================
           BUTTONS
        ================================= */

        .stButton > button,
        .stDownloadButton > button {
            border-radius: 10px;
            min-height: 44px;
            font-weight: 600;
            border: 1px solid #2563EB;
            transition: all 0.2s ease;
        }

        .stButton > button[kind="primary"] {
            background: linear-gradient(
                135deg,
                #0284C7,
                #2563EB
            );
            color: white;
            border: none;
        }

        .stButton > button:hover,
        .stDownloadButton > button:hover {
            border-color: #38BDF8;
            color: #7DD3FC;
            transform: translateY(-1px);
        }


        /* =================================
           INPUTS
        ================================= */

        input, textarea {
            border-radius: 9px !important;
        }

        [data-baseweb="select"] > div {
            border-radius: 9px;
        }


        /* =================================
           METRICS
        ================================= */

        [data-testid="stMetric"] {
            background: #111C2E;
            border: 1px solid #223650;
            border-radius: 14px;
            padding: 18px;
        }

        [data-testid="stMetricLabel"] {
            color: #94A3B8;
        }

        [data-testid="stMetricValue"] {
            color: #7DD3FC;
        }


        /* =================================
           ALERTS
        ================================= */

        [data-testid="stAlert"] {
            border-radius: 10px;
        }


        /* =================================
           FILE UPLOADER
        ================================= */

        [data-testid="stFileUploader"] {
            background: #111C2E;
            border: 1px dashed #2563EB;
            border-radius: 14px;
            padding: 12px;
        }


        /* =================================
           DIVIDERS
        ================================= */

        hr {
            border-color: #223650;
        }


        /* =================================
           CUSTOM COMPONENTS
        ================================= */

        .hero-card {
            background: linear-gradient(
                135deg,
                #12243B,
                #102D48
            );
            border: 1px solid #245078;
            border-radius: 18px;
            padding: 28px;
            margin-bottom: 24px;
        }

        .hero-label {
            color: #7DD3FC;
            font-size: 12px;
            font-weight: 700;
            letter-spacing: 2px;
            text-transform: uppercase;
        }

        .hero-title {
            color: #F0F9FF;
            font-size: 30px;
            font-weight: 800;
            margin-top: 10px;
        }

        .hero-description {
            color: #B8C7DC;
            font-size: 14px;
            margin-top: 8px;
        }

        .section-card {
            background: #111C2E;
            border: 1px solid #223650;
            border-radius: 14px;
            padding: 20px;
        }

        .section-card-title {
            color: #E5F0FF;
            font-weight: 700;
            font-size: 17px;
            margin-bottom: 8px;
        }

        .section-card-description {
            color: #94A3B8;
            font-size: 13px;
        }

        .security-badge {
            display: inline-block;
            background: rgba(34, 197, 94, 0.12);
            color: #4ADE80;
            border: 1px solid rgba(34, 197, 94, 0.3);
            padding: 5px 12px;
            border-radius: 20px;
            font-size: 12px;
            font-weight: 600;
        }

        .app-footer {
            color: #64748B;
            font-size: 12px;
            text-align: center;
            padding: 20px 0;
        }

        </style>
        """,
        unsafe_allow_html=True,
    )
