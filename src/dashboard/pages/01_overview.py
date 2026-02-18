"""
Page 1 – Championship Overview
================================
KPIs, driver & constructor standings, points evolution.
"""

from __future__ import annotations

import sys
from pathlib import Path

_root = str(Path(__file__).resolve().parent.parent.parent.parent)
if _root not in sys.path:
    sys.path.insert(0, _root)

import pandas as pd
import plotly.express as px
import streamlit as st

from src.dashboard.components import (
    f1_layout,
    kpi_row,
    page_header,
    points_evolution_chart,
    section_header,
    standings_table,
)
from src.dashboard.data import (
    get_constructor_standings,
    get_db_summary,
    get_driver_season_stats,
    get_driver_standings,
    get_seasons,
    get_team_season_stats,
)
from src.dashboard.theme import F1_LIGHT_GRAY, get_team_color, get_theme_vars

# ---------------------------------------------------------------------------
# Season selector
# ---------------------------------------------------------------------------
seasons = get_seasons()

if not seasons:
    st.warning("No data found in the database. Please run the ETL first: `python -m src.etl_engine`")
    st.stop()

selected_year = st.sidebar.selectbox("📅 Season", seasons, index=0, key="overview_year")

# ---------------------------------------------------------------------------
# Header & KPIs
# ---------------------------------------------------------------------------
page_header("🏆 Championship Overview", f"{selected_year} Season")

summary = get_db_summary()
driver_stats = get_driver_season_stats(selected_year)
team_stats = get_team_season_stats(selected_year)

if driver_stats.empty:
    st.info(f"No results found for {selected_year}.")
    st.stop()

champion = driver_stats.iloc[0]
races_count = driver_stats["races"].max() if not driver_stats.empty else 0

kpi_row([
    {"label": "Races", "value": int(races_count)},
    {"label": "Drivers", "value": len(driver_stats)},
    {"label": "Teams", "value": len(team_stats)},
    {"label": "Leader", "value": champion["driver"].split()[-1]},
    {"label": "Leader Points", "value": int(champion["total_points"])},
])

st.markdown("")

# ---------------------------------------------------------------------------
# Tabs: Drivers / Constructors
# ---------------------------------------------------------------------------
tab_drivers, tab_constructors = st.tabs(["🏎 Drivers' Championship", "🏢 Constructors' Championship"])

# ---- DRIVERS TAB ----
with tab_drivers:
    col_chart, col_table = st.columns([3, 2])

    standings = get_driver_standings(selected_year)
    if not standings.empty:
        # Build color map from team colors
        driver_team = standings.drop_duplicates("driver")[["driver", "team_color"]].set_index("driver")
        color_map = {}
        for drv, row in driver_team.iterrows():
            c = row["team_color"]
            color_map[drv] = c if c and str(c).startswith("#") else "#888888"

        with col_chart:
            fig = points_evolution_chart(
                standings, x="round", y="cumulative_points", color="driver",
                color_map=color_map, title="Points Evolution",
            )
            fig.update_layout(showlegend=True, legend=dict(font=dict(size=9)))
            st.plotly_chart(fig)

        with col_table:
            section_header("Standings")
            table_df = driver_stats[["driver", "team_name", "total_points", "wins", "podiums", "avg_finish"]].copy()
            table_df.columns = ["Driver", "Team", "Points", "Wins", "Podiums", "Avg Finish"]
            table_df["Pos"] = range(1, len(table_df) + 1)
            table_df = table_df[["Pos", "Driver", "Team", "Points", "Wins", "Podiums", "Avg Finish"]]
            standings_table(table_df)

# ---- CONSTRUCTORS TAB ----
with tab_constructors:
    col_chart2, col_table2 = st.columns([3, 2])

    constructor_standings = get_constructor_standings(selected_year)
    if not constructor_standings.empty:
        team_color_map = {}
        for _, row in constructor_standings.drop_duplicates("team_name").iterrows():
            c = row["team_color"]
            team_color_map[row["team_name"]] = c if c and str(c).startswith("#") else "#888888"

        with col_chart2:
            fig2 = points_evolution_chart(
                constructor_standings, x="round", y="cumulative_points", color="team_name",
                color_map=team_color_map, title="Constructor Points Evolution",
            )
            st.plotly_chart(fig2)

        with col_table2:
            section_header("Constructor Standings")
            t_df = team_stats[["team_name", "total_points", "wins", "podiums", "avg_finish", "drivers"]].copy()
            t_df.columns = ["Team", "Points", "Wins", "Podiums", "Avg Finish", "Drivers"]
            t_df["Pos"] = range(1, len(t_df) + 1)
            t_df = t_df[["Pos", "Team", "Points", "Wins", "Podiums", "Avg Finish", "Drivers"]]
            standings_table(t_df)

# ---------------------------------------------------------------------------
# Season stats summary
# ---------------------------------------------------------------------------
section_header("Season Stats")
col1, col2 = st.columns(2)

with col1:
    if not driver_stats.empty:
        fig_wins = px.bar(
            driver_stats[driver_stats["wins"] > 0].sort_values("wins", ascending=True),
            x="wins", y="driver", orientation="h",
            color="team_name",
            color_discrete_map={
                row["team_name"]: (row["team_color"] if row["team_color"] and str(row["team_color"]).startswith("#") else "#888")
                for _, row in driver_stats.iterrows()
            },
            title="Race Wins",
        )
        fig_wins = f1_layout(fig_wins, title="Race Wins", height=350)
        st.plotly_chart(fig_wins)

with col2:
    if not driver_stats.empty:
        fig_podiums = px.bar(
            driver_stats[driver_stats["podiums"] > 0].sort_values("podiums", ascending=True),
            x="podiums", y="driver", orientation="h",
            color="team_name",
            color_discrete_map={
                row["team_name"]: (row["team_color"] if row["team_color"] and str(row["team_color"]).startswith("#") else "#888")
                for _, row in driver_stats.iterrows()
            },
            title="Podiums",
        )
        fig_podiums = f1_layout(fig_podiums, title="Podiums", height=350)
        st.plotly_chart(fig_podiums)
