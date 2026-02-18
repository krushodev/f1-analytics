"""
Page 3 – Driver Comparison (Head-to-Head)
===========================================
Radar chart, race-by-race comparison, and aggregated stats for two drivers.
"""

from __future__ import annotations

import sys
from pathlib import Path

_root = str(Path(__file__).resolve().parent.parent.parent.parent)
if _root not in sys.path:
    sys.path.insert(0, _root)

import pandas as pd
import streamlit as st

from src.dashboard.components import (
    f1_layout,
    kpi_row,
    page_header,
    radar_chart,
    section_header,
    standings_table,
)
from src.dashboard.data import (
    get_driver_season_stats,
    get_drivers_for_season,
    get_head_to_head,
    get_seasons,
)
from src.dashboard.theme import get_team_color, get_theme_vars

# ---------------------------------------------------------------------------
# Selectors
# ---------------------------------------------------------------------------
seasons = get_seasons()
if not seasons:
    st.warning("No data in database. Run the ETL first.")
    st.stop()

selected_year = st.sidebar.selectbox("📅 Season", seasons, index=0, key="compare_year")
drivers_df = get_drivers_for_season(selected_year)

if drivers_df.empty:
    st.info(f"No driver data found for {selected_year}.")
    st.stop()

driver_names = drivers_df["full_name"].tolist()

col_a, col_b = st.sidebar.columns(2)
with col_a:
    driver_a = st.selectbox("Driver A", driver_names, index=0, key="driver_a")
with col_b:
    default_b = 1 if len(driver_names) > 1 else 0
    driver_b = st.selectbox("Driver B", driver_names, index=default_b, key="driver_b")

if driver_a == driver_b:
    st.warning("Please select two different drivers.")
    st.stop()

# ---------------------------------------------------------------------------
# Load data
# ---------------------------------------------------------------------------
stats = get_driver_season_stats(selected_year)
h2h = get_head_to_head(selected_year, driver_a, driver_b)

stat_a = stats[stats["driver"] == driver_a]
stat_b = stats[stats["driver"] == driver_b]

if stat_a.empty or stat_b.empty:
    st.info("Not enough data for the selected drivers.")
    st.stop()

sa = stat_a.iloc[0]
sb = stat_b.iloc[0]

# Colors from team
info_a = drivers_df[drivers_df["full_name"] == driver_a].iloc[0]
info_b = drivers_df[drivers_df["full_name"] == driver_b].iloc[0]
color_a = info_a["team_color"] if info_a["team_color"] and str(info_a["team_color"]).startswith("#") else "#E10600"
color_b = info_b["team_color"] if info_b["team_color"] and str(info_b["team_color"]).startswith("#") else "#3671C6"

# ---------------------------------------------------------------------------
# Header
# ---------------------------------------------------------------------------
page_header(
    "👥 Driver Comparison",
    f"{driver_a} vs {driver_b} — {selected_year}",
)

# ---------------------------------------------------------------------------
# Side-by-side KPIs
# ---------------------------------------------------------------------------
tv = get_theme_vars()
col1, col_vs, col2 = st.columns([5, 1, 5])

with col1:
    st.markdown(
        f'<div style="text-align:center;">'
        f'<span style="font-size:1.4rem;font-weight:800;color:{color_a};">{driver_a}</span><br>'
        f'<span style="font-size:0.9rem;color:{tv["subtext"]};">{sa["team_name"]}</span>'
        f'</div>',
        unsafe_allow_html=True,
    )
    kpi_row([
        {"label": "Points", "value": int(sa["total_points"])},
        {"label": "Wins", "value": int(sa["wins"])},
        {"label": "Podiums", "value": int(sa["podiums"])},
    ])
    kpi_row([
        {"label": "Avg Finish", "value": float(sa["avg_finish"]) if pd.notna(sa["avg_finish"]) else "N/A"},
        {"label": "DNFs", "value": int(sa["dnfs"])},
    ])

with col_vs:
    st.markdown(
        f'<div style="display:flex;align-items:center;justify-content:center;height:200px;">'
        f'<span style="font-size:2rem;font-weight:900;color:{tv["subtext"]};">VS</span>'
        f'</div>',
        unsafe_allow_html=True,
    )

with col2:
    st.markdown(
        f'<div style="text-align:center;">'
        f'<span style="font-size:1.4rem;font-weight:800;color:{color_b};">{driver_b}</span><br>'
        f'<span style="font-size:0.9rem;color:{tv["subtext"]};">{sb["team_name"]}</span>'
        f'</div>',
        unsafe_allow_html=True,
    )
    kpi_row([
        {"label": "Points", "value": int(sb["total_points"])},
        {"label": "Wins", "value": int(sb["wins"])},
        {"label": "Podiums", "value": int(sb["podiums"])},
    ])
    kpi_row([
        {"label": "Avg Finish", "value": float(sb["avg_finish"]) if pd.notna(sb["avg_finish"]) else "N/A"},
        {"label": "DNFs", "value": int(sb["dnfs"])},
    ])

st.markdown("")

# ---------------------------------------------------------------------------
# Radar chart
# ---------------------------------------------------------------------------
section_header("Performance Radar")

# Normalize stats to 0-100 scale for radar
max_points = max(stats["total_points"].max(), 1)
max_wins = max(stats["wins"].max(), 1)
max_podiums = max(stats["podiums"].max(), 1)
max_avg = max(stats["avg_finish"].max(), 1)
max_races = max(stats["races"].max(), 1)

def norm(val, max_val):
    if pd.isna(val):
        return 0
    return round(float(val) / float(max_val) * 100, 1)

# For avg_finish, lower is better so invert
def inv_norm(val, max_val):
    if pd.isna(val):
        return 0
    return round((1 - float(val) / float(max_val)) * 100, 1)

categories = ["Points", "Wins", "Podiums", "Consistency", "Reliability"]
vals_a = [
    norm(sa["total_points"], max_points),
    norm(sa["wins"], max_wins),
    norm(sa["podiums"], max_podiums),
    inv_norm(sa["avg_finish"], max_avg),
    norm(sa["races"] - sa["dnfs"], max_races),
]
vals_b = [
    norm(sb["total_points"], max_points),
    norm(sb["wins"], max_wins),
    norm(sb["podiums"], max_podiums),
    inv_norm(sb["avg_finish"], max_avg),
    norm(sb["races"] - sb["dnfs"], max_races),
]

fig_radar = radar_chart(
    categories, vals_a, vals_b,
    name_a=driver_a.split()[-1],
    name_b=driver_b.split()[-1],
    color_a=color_a,
    color_b=color_b,
    title="",
)
st.plotly_chart(fig_radar)

# ---------------------------------------------------------------------------
# Race-by-race comparison
# ---------------------------------------------------------------------------
section_header("Race-by-Race")

if not h2h.empty:
    display_h2h = h2h.copy()
    display_h2h.columns = [
        "Round", "Race",
        f"{driver_a.split()[-1]} Pos", f"{driver_a.split()[-1]} Grid",
        f"{driver_a.split()[-1]} Pts", f"{driver_a.split()[-1]} Status",
        f"{driver_b.split()[-1]} Pos", f"{driver_b.split()[-1]} Grid",
        f"{driver_b.split()[-1]} Pts", f"{driver_b.split()[-1]} Status",
    ]
    standings_table(display_h2h)

    # H2H summary
    both_finished = h2h.dropna(subset=["pos_a", "pos_b"])
    if not both_finished.empty:
        a_ahead = int((both_finished["pos_a"] < both_finished["pos_b"]).sum())
        b_ahead = int((both_finished["pos_b"] < both_finished["pos_a"]).sum())

        st.markdown(
            f'<div style="text-align:center;margin-top:12px;">'
            f'<span style="color:{color_a};font-weight:800;font-size:1.3rem;">'
            f'{driver_a.split()[-1]} {a_ahead}</span>'
            f' <span style="color:{tv["subtext"]};font-size:1.1rem;"> — </span> '
            f'<span style="color:{color_b};font-weight:800;font-size:1.3rem;">'
            f'{b_ahead} {driver_b.split()[-1]}</span>'
            f'<br><span style="color:{tv["subtext"]};font-size:0.85rem;">'
            f'Head-to-head (both finished)</span></div>',
            unsafe_allow_html=True,
        )
else:
    st.info("No head-to-head data available.")
