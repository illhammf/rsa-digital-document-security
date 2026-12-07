from datetime import datetime

import streamlit as st

from src.services.activity_service import get_activity
from src.ui.components import render_page_header


def render():
    render_page_header(
        "Audit Trail",
        "Activity Logs",
        "Catatan lokal aktivitas keamanan tanpa password atau material kriptografi.",
    )

    activities = get_activity()
    if not activities:
        st.info("Belum ada aktivitas yang tercatat.")
        return

    for item in activities:
        timestamp = item.get("timestamp", "-")
        action = item.get("action", "unknown")
        details = item.get("details", {})
        detail_text = ""
        if isinstance(details, dict) and details:
            detail_text = "  ·  ".join(
                f"{key}: {value}"
                for key, value in details.items()
            )
        st.markdown(
            f"""
            <div class="log-card">
                <strong>{action}</strong>
                <div style="color:#777777;font-size:12px;margin-top:6px;">
                    {timestamp}
                    {("<br>" + detail_text) if detail_text else ""}
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
