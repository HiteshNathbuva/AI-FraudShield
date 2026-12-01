"""Admin portal (Milestone 6)."""
from __future__ import annotations
import streamlit as st
from core.analytics import admin_home
from components.charts import bar_chart, line_chart


def render(actor):
    st.title("Admin Portal")
    data = admin_home(actor)
    st.json({k: v for k, v in data.items() if k not in ("daily", "risk", "verification", "by_bank")})
    st.plotly_chart(bar_chart(data["risk"], "risk", "count", st.session_state.get("theme", "dark"), "Risk distribution"))
    st.plotly_chart(line_chart(data["daily"], st.session_state.get("theme", "dark"), "Daily activity"))
