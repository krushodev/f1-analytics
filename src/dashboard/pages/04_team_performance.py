"""
Page 4 – Team Performance
===========================
Team-specific analysis with dynamic accent colors, teammate comparison, reliability.
"""

from __future__ import annotations

import sys
from pathlib import Path

_root = str(Path(__file__).resolve().parent.parent.parent.parent)
if _root not in sys.path:
    sys.path.insert(0, _root)

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from src.dashboard.components import (
    f1_layout,
    kpi_row,
    page_header,
    section_header,
    standings_table,
)
from src.dashboard.data import (
    get_constructor_standings,
    get_driver_season_stats,
    get_driver_standings,
    get_seasons,
    get_team_season_stats,
    get_teams_for_season,
)
from src.dashboard.theme import (
    get_team_palette,
    get_theme_vars,
    inject_team_accent_css,
    team_header_html,
)

# ---------------------------------------------------------------------------
# Selectors
# ---------------------------------------------------------------------------
seasons = get_seasons()
if not seasons:
    st.warning("No data in database. Run the ETL first.")
    st.stop()

selected_year = st.sidebar.selectbox("📅 Season", seasons, index=0, key="team_year")
teams_df = get_teams_for_season(selected_year)

if teams_df.empty:
    st.info(f"No team data found for {selected_year}.")
    st.stop()

team_names = teams_df["team_name"].tolist()
selected_team = st.sidebar.selectbox("🏢 Team", team_names, index=0, key="team_select")

# Apply team accent dynamically
inject_team_accent_css(selected_team)
palette = get_team_palette(selected_team)

# ---------------------------------------------------------------------------
# Header
# ---------------------------------------------------------------------------
st.markdown(team_header_html(selected_team), unsafe_allow_html=True)
page_header(
    f"Team Performance",
    f"{selected_team} — {selected_year} Season",
)

# ---------------------------------------------------------------------------
# Load data
# ---------------------------------------------------------------------------
team_stats = get_team_season_stats(selected_year)
driver_stats = get_driver_season_stats(selected_year)
driver_standings = get_driver_standings(selected_year)
constructor_standings = get_constructor_standings(selected_year)

team_row = team_stats[team_stats["team_name"] == selected_team]
team_drivers = driver_stats[driver_stats["team_name"] == selected_team]

if team_row.empty:
    st.info("No data for this team.")
    st.stop()

ts = team_row.iloc[0]

# ---------------------------------------------------------------------------
# KPIs
# ---------------------------------------------------------------------------
# Find constructor position
constructor_pos = "—"
for i, (_, row) in enumerate(team_stats.iterrows(), start=1):
    if row["team_name"] == selected_team:
        constructor_pos = i
        break

kpi_row([
    {"label": "Constructor Position", "value": constructor_pos},
    {"label": "Total Points", "value": int(ts["total_points"])},
    {"label": "Wins", "value": int(ts["wins"])},
    {"label": "Podiums", "value": int(ts["podiums"])},
    {"label": "DNFs", "value": int(ts["dnfs"])},
    {"label": "Avg Finish", "value": float(ts["avg_finish"]) if pd.notna(ts["avg_finish"]) else "N/A"},
])

st.markdown("")

# ---------------------------------------------------------------------------
# Tabs
# ---------------------------------------------------------------------------
tab_overview, tab_teammates, tab_reliability, tab_quali_vs_race = st.tabs(
    ["📊 Overview", "👥 Teammates", "🔧 Reliability", "🏁 Quali vs Race"]
)

# ---- OVERVIEW ----
with tab_overview:
    col1, col2 = st.columns(2)

    with col1:
        section_header("Points Progression")
        team_points = constructor_standings[constructor_standings["team_name"] == selected_team]
        if not team_points.empty:
            fig = go.Figure()
            fig.add_trace(go.Scatter(
                x=team_points["round"],
                y=team_points["cumulative_points"],
                mode="lines+markers",
                line=dict(color=palette["primary"], width=3),
                marker=dict(size=8, color=palette["primary"]),
                fill="tozeroy",
                fillcolor=f"rgba({int(palette['primary'][1:3],16)},{int(palette['primary'][3:5],16)},{int(palette['primary'][5:7],16)},0.15)",
                name=selected_team,
            ))
            fig = f1_layout(fig, title="Cumulative Points", height=350)
            fig.update_xaxes(title="Round", dtick=1)
            fig.update_yaxes(title="Points")
            st.plotly_chart(fig)

    with col2:
        section_header("Points per Race")
        if not team_points.empty:
            fig_bar = go.Figure()
            fig_bar.add_trace(go.Bar(
                x=team_points["round"],
                y=team_points["points"],
                marker_color=palette["primary"],
                name="Points",
                text=team_points["event_name"],
                hovertemplate="<b>%{text}</b><br>Points: %{y}<extra></extra>",
            ))
            fig_bar = f1_layout(fig_bar, title="Points Scored per Race", height=350)
            fig_bar.update_xaxes(title="Round", dtick=1)
            st.plotly_chart(fig_bar)

    # Driver stats table
    section_header("Driver Stats")
    if not team_drivers.empty:
        td = team_drivers[["driver", "total_points", "wins", "podiums", "dnfs", "avg_finish", "avg_grid"]].copy()
        td.columns = ["Driver", "Points", "Wins", "Podiums", "DNFs", "Avg Finish", "Avg Grid"]
        standings_table(td)

# ---- TEAMMATES ----
with tab_teammates:
    if len(team_drivers) >= 2:
        # Points comparison
        section_header("Points Comparison")

        team_driver_standings = driver_standings[driver_standings["team_name"] == selected_team]
        if not team_driver_standings.empty:
            fig_mates = go.Figure()
            drivers_in_team = team_driver_standings["driver"].unique()
            colors = [palette["primary"], palette["secondary"]]

            for i, drv in enumerate(drivers_in_team):
                drv_data = team_driver_standings[team_driver_standings["driver"] == drv]
                c = colors[i % len(colors)]
                fig_mates.add_trace(go.Scatter(
                    x=drv_data["round"],
                    y=drv_data["cumulative_points"],
                    mode="lines+markers",
                    name=drv.split()[-1],
                    line=dict(color=c, width=2.5),
                    marker=dict(size=7, color=c),
                ))

            fig_mates = f1_layout(fig_mates, title="Teammate Points Battle", height=400)
            fig_mates.update_xaxes(title="Round", dtick=1)
            fig_mates.update_yaxes(title="Cumulative Points")
            st.plotly_chart(fig_mates)

        # Finish position comparison
        section_header("Finish Position Comparison")
        if not team_driver_standings.empty:
            fig_pos = go.Figure()
            for i, drv in enumerate(drivers_in_team):
                drv_data = team_driver_standings[team_driver_standings["driver"] == drv]
                c = colors[i % len(colors)]
                fig_pos.add_trace(go.Bar(
                    x=drv_data["round"],
                    y=drv_data["final_position"],
                    name=drv.split()[-1],
                    marker_color=c,
                ))
            fig_pos = f1_layout(fig_pos, title="Race Finish Positions", height=400)
            fig_pos.update_layout(barmode="group")
            fig_pos.update_xaxes(title="Round", dtick=1)
            fig_pos.update_yaxes(title="Position", autorange="reversed")
            st.plotly_chart(fig_pos)

        # Head-to-head stat
        both = team_driver_standings.pivot_table(
            index="round", columns="driver", values="final_position"
        ).dropna()
        if not both.empty and len(both.columns) >= 2:
            d1, d2 = both.columns[0], both.columns[1]
            d1_ahead = int((both[d1] < both[d2]).sum())
            d2_ahead = int((both[d2] < both[d1]).sum())
            tv = get_theme_vars()
            st.markdown(
                f'<div style="text-align:center;margin:16px 0;">'
                f'<span style="color:{colors[0]};font-weight:800;font-size:1.3rem;">'
                f'{d1.split()[-1]} {d1_ahead}</span>'
                f'<span style="color:{tv["subtext"]};font-size:1.1rem;"> — </span>'
                f'<span style="color:{colors[1]};font-weight:800;font-size:1.3rem;">'
                f'{d2_ahead} {d2.split()[-1]}</span>'
                f'<br><span style="color:{tv["subtext"]};font-size:0.85rem;">Head-to-head (both finished)</span></div>',
                unsafe_allow_html=True,
            )
    else:
        st.info("Need at least 2 drivers for teammate comparison.")

# ---- RELIABILITY ----
with tab_reliability:
    section_header("Finish Status Breakdown")
    if not team_driver_standings.empty:
        status_counts = team_driver_standings.groupby("status").size().reset_index(name="count")
        status_counts = status_counts.sort_values("count", ascending=False)

        fig_pie = px.pie(
            status_counts, values="count", names="status",
            color_discrete_sequence=[palette["primary"], palette["secondary"], "#555", "#888", "#AAA"],
            hole=0.4,
        )
        fig_pie = f1_layout(fig_pie, title="Race Outcomes", height=400)
        fig_pie.update_traces(textinfo="label+percent")
        st.plotly_chart(fig_pie)

    # DNF details
    if not team_driver_standings.empty:
        dnf_data = team_driver_standings[team_driver_standings["final_position"].isna()]
        if not dnf_data.empty:
            section_header("DNF Details")
            dnf_display = dnf_data[["driver", "event_name", "round", "status"]].copy()
            dnf_display.columns = ["Driver", "Race", "Round", "Reason"]
            standings_table(dnf_display)

# ---- QUALI VS RACE ----
with tab_quali_vs_race:
    section_header("Grid vs Finish Position")
    if not team_driver_standings.empty:
        valid = team_driver_standings.dropna(subset=["grid_position", "final_position"]).copy()
        if not valid.empty:
            valid["positions_gained"] = valid["grid_position"] - valid["final_position"]
            valid["driver_short"] = valid["driver"].apply(lambda x: x.split()[-1])

            fig_gain = go.Figure()
            drivers_in_team = valid["driver"].unique()
            for i, drv in enumerate(drivers_in_team):
                d_data = valid[valid["driver"] == drv]
                c = colors[i % len(colors)]
                fig_gain.add_trace(go.Bar(
                    x=d_data["round"],
                    y=d_data["positions_gained"],
                    name=drv.split()[-1],
                    marker_color=c,
                ))

            fig_gain = f1_layout(fig_gain, title="Positions Gained/Lost (Grid → Finish)", height=400)
            fig_gain.update_layout(barmode="group")
            fig_gain.update_xaxes(title="Round", dtick=1)
            fig_gain.update_yaxes(title="Positions Gained")
            # Add zero line
            fig_gain.add_hline(y=0, line_dash="dash", line_color="#555")
            st.plotly_chart(fig_gain)

            avg_gain = valid.groupby("driver")["positions_gained"].mean()
            for drv, val in avg_gain.items():
                emoji = "📈" if val > 0 else "📉" if val < 0 else "➡️"
                st.markdown(f"{emoji} **{drv.split()[-1]}**: avg {val:+.1f} positions per race")
