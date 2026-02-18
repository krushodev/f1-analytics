"""
F1 Data Warehouse — Interactive Dashboard
===========================================
Main entry point for the Streamlit multi-page application.

Run with:  streamlit run src/dashboard/app.py
"""

from __future__ import annotations

import sys
from pathlib import Path

# Ensure project root is on sys.path so `src.*` imports work
_project_root = str(Path(__file__).resolve().parent.parent.parent)
if _project_root not in sys.path:
    sys.path.insert(0, _project_root)

import streamlit as st

st.set_page_config(
    page_title="F1 Analytics Hub — Historical Race Intelligence",
    page_icon="🏎",
    layout="wide",
    initial_sidebar_state="expanded",
)

from src.dashboard.theme import (
    F1_LIGHT_GRAY,
    F1_RED,
    F1_WHITE,
    TEAM_COLORS,
    get_theme_vars,
    inject_base_css,
    inject_team_accent_css,
    is_dark_mode,
    team_header_html,
)

# ---------------------------------------------------------------------------
# Theme mode (must be set before inject_base_css)
# ---------------------------------------------------------------------------
if "theme_mode" not in st.session_state:
    st.session_state["theme_mode"] = "dark"

with st.sidebar:
    # Theme toggle
    theme_label = "🌙 Dark" if is_dark_mode() else "☀️ Light"
    if st.button(theme_label, key="theme_toggle"):
        st.session_state["theme_mode"] = "light" if is_dark_mode() else "dark"
        st.rerun()

# ---------------------------------------------------------------------------
# Inject base CSS
# ---------------------------------------------------------------------------
inject_base_css()
tv = get_theme_vars()

# ---------------------------------------------------------------------------
# Sidebar
# ---------------------------------------------------------------------------
with st.sidebar:
    st.markdown(
        f"""
        <div style="text-align:center;padding:16px 0 8px 0;">
            <span style="font-size:3rem;">🏎</span>
            <h2 style="color:{tv['text']};margin:4px 0 0 0;font-weight:900;letter-spacing:-0.02em;">
                F1 DATA HUB
            </h2>
            <p style="color:{tv['subtext']};font-size:0.85rem;margin-top:2px;">
                Powered by FastF1 &amp; PostgreSQL
            </p>
        </div>
        <hr style="border-color:{tv['border']};margin:8px 0 16px 0;">
        """,
        unsafe_allow_html=True,
    )

    # Team accent selector (global)
    team_options = ["— Default (F1 Red) —"] + sorted(TEAM_COLORS.keys())
    selected_team = st.selectbox("🎨 Team Accent", team_options, index=0)
    active_team = None if selected_team.startswith("—") else selected_team

    if active_team:
        inject_team_accent_css(active_team)
        st.markdown(team_header_html(active_team), unsafe_allow_html=True)

    st.markdown(
        f"""
        <hr style="border-color:{tv['border']};margin:16px 0 8px 0;">
        <p style="color:{tv['subtext']};font-size:0.75rem;text-align:center;">
            Data: 2018 – 2025 seasons<br>
            Star Schema · PostgreSQL 15
        </p>
        """,
        unsafe_allow_html=True,
    )

# ---------------------------------------------------------------------------
# Multi-page navigation
# ---------------------------------------------------------------------------
overview_page = st.Page("pages/01_overview.py", title="Championship Overview", icon="🏆")
race_page = st.Page("pages/02_race_analysis.py", title="Race Analysis", icon="🏁")
driver_page = st.Page("pages/03_driver_compare.py", title="Driver Comparison", icon="👥")
team_page = st.Page("pages/04_team_performance.py", title="Team Performance", icon="🏢")
lap_page = st.Page("pages/05_lap_analysis.py", title="Lap & Strategy", icon="⏱")

pg = st.navigation([overview_page, race_page, driver_page, team_page, lap_page])
pg.run()
