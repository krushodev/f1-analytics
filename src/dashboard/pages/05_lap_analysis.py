"""
Page 5 – Lap & Strategy Analysis
===================================
Detailed lap-level analysis: tyre degradation, sector heatmaps, gap to leader.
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
    page_header,
    section_header,
    standings_table,
)
from src.dashboard.data import (
    get_race_laps,
    get_races_for_season,
    get_seasons,
)
from src.dashboard.theme import COMPOUND_COLORS, get_compound_color

# ---------------------------------------------------------------------------
# Selectors
# ---------------------------------------------------------------------------
seasons = get_seasons()
if not seasons:
    st.warning("No data in database. Run the ETL first.")
    st.stop()

selected_year = st.sidebar.selectbox("📅 Season", seasons, index=0, key="lap_year")
races = get_races_for_season(selected_year)

if races.empty:
    st.info(f"No races found for {selected_year}.")
    st.stop()

race_options = {f"R{r['round']} — {r['event_name']}": r["race_id"] for _, r in races.iterrows()}
selected_race_label = st.sidebar.selectbox("🏁 Race", list(race_options.keys()), key="lap_race_select")
race_id = race_options[selected_race_label]
race_info = races[races["race_id"] == race_id].iloc[0]

# Load lap data
laps = get_race_laps(race_id)

if laps.empty:
    page_header("⏱ Lap & Strategy Analysis", f"{race_info['event_name']} — {selected_year}")
    st.info("No lap data available for this race.")
    st.stop()

# Driver selector
driver_names = sorted(laps["driver"].unique().tolist())
selected_drivers = st.sidebar.multiselect(
    "🏎 Drivers (leave empty for all)",
    driver_names,
    default=[],
    key="lap_drivers",
)
if selected_drivers:
    laps = laps[laps["driver"].isin(selected_drivers)]

page_header(
    "⏱ Lap & Strategy Analysis",
    f"{race_info['event_name']} · Round {race_info['round']} · {selected_year}",
)

# Build color map
color_map = {}
for _, r in laps.drop_duplicates("driver").iterrows():
    c = r["team_color"]
    color_map[r["driver"]] = c if c and str(c).startswith("#") else "#888888"

# ---------------------------------------------------------------------------
# Tabs
# ---------------------------------------------------------------------------
tab_evolution, tab_degradation, tab_sectors, tab_gap = st.tabs(
    ["📈 Lap Time Evolution", "🔄 Tyre Degradation", "🗺 Sector Analysis", "📊 Gap to Leader"]
)

# ---- LAP TIME EVOLUTION ----
with tab_evolution:
    clean = laps[
        (laps["lap_time"].notna()) &
        (laps["is_pit_out_lap"] == 0) &
        (laps["is_pit_in_lap"] == 0) &
        (laps["lap_number"] > 1)
    ].copy()

    if not clean.empty:
        clean["driver_short"] = clean["driver"].apply(lambda x: x.split()[-1])
        short_map = {drv.split()[-1]: color_map.get(drv, "#888") for drv in color_map}

        fig = px.line(
            clean, x="lap_number", y="lap_time", color="driver_short",
            color_discrete_map=short_map,
            markers=False,
        )
        fig.update_traces(line=dict(width=1.5))
        fig = f1_layout(fig, title="Lap Time Evolution (excl. pit laps)", height=480)
        fig.update_xaxes(title="Lap Number")
        fig.update_yaxes(title="Lap Time (s)")
        st.plotly_chart(fig)
    else:
        st.info("No clean lap data to display.")

# ---- TYRE DEGRADATION ----
with tab_degradation:
    tyre_data = laps[
        (laps["lap_time"].notna()) &
        (laps["compound"].notna()) &
        (laps["tyre_life"].notna()) &
        (laps["is_pit_out_lap"] == 0) &
        (laps["is_pit_in_lap"] == 0) &
        (laps["lap_number"] > 1)
    ].copy()

    if not tyre_data.empty:
        # Allow user to pick which compound(s) to analyze
        compounds_available = sorted(tyre_data["compound"].unique().tolist())
        selected_compounds = st.multiselect(
            "Compounds", compounds_available, default=compounds_available, key="deg_compounds"
        )
        tyre_data = tyre_data[tyre_data["compound"].isin(selected_compounds)]

        if not tyre_data.empty:
            tyre_data["driver_short"] = tyre_data["driver"].apply(lambda x: x.split()[-1])

            fig_deg = px.scatter(
                tyre_data, x="tyre_life", y="lap_time",
                color="compound",
                color_discrete_map=COMPOUND_COLORS,
                opacity=0.5,
                title="Tyre Degradation",
            )
            fig_deg = f1_layout(fig_deg, title="Lap Time vs Tyre Life", height=480)
            fig_deg.update_xaxes(title="Tyre Life (laps)")
            fig_deg.update_yaxes(title="Lap Time (s)")
            st.plotly_chart(fig_deg)

            # Average degradation per compound
            section_header("Average Lap Time by Tyre Life")
            avg_by_life = tyre_data.groupby(["compound", "tyre_life"])["lap_time"].mean().reset_index()
            fig_avg = px.line(
                avg_by_life, x="tyre_life", y="lap_time",
                color="compound",
                color_discrete_map=COMPOUND_COLORS,
                markers=True,
            )
            fig_avg = f1_layout(fig_avg, title="Avg Lap Time by Tyre Age", height=400)
            fig_avg.update_xaxes(title="Tyre Life (laps)")
            fig_avg.update_yaxes(title="Avg Lap Time (s)")
            st.plotly_chart(fig_avg)
    else:
        st.info("Tyre degradation data not available.")

# ---- SECTOR ANALYSIS ----
with tab_sectors:
    sector_data = laps[
        (laps["s1_time"].notna()) &
        (laps["s2_time"].notna()) &
        (laps["s3_time"].notna()) &
        (laps["is_pit_out_lap"] == 0) &
        (laps["is_pit_in_lap"] == 0) &
        (laps["lap_number"] > 1)
    ].copy()

    if not sector_data.empty:
        sector_data["driver_short"] = sector_data["driver"].apply(lambda x: x.split()[-1])

        # Best sectors per driver
        section_header("Best Sector Times")
        best_sectors = sector_data.groupby("driver_short").agg(
            best_s1=("s1_time", "min"),
            best_s2=("s2_time", "min"),
            best_s3=("s3_time", "min"),
        ).reset_index()
        best_sectors["theoretical_best"] = best_sectors["best_s1"] + best_sectors["best_s2"] + best_sectors["best_s3"]
        best_sectors = best_sectors.sort_values("theoretical_best")
        best_sectors.columns = ["Driver", "Best S1", "Best S2", "Best S3", "Theoretical Best"]
        for col in ["Best S1", "Best S2", "Best S3", "Theoretical Best"]:
            best_sectors[col] = best_sectors[col].round(3)
        standings_table(best_sectors)

        # Sector comparison chart
        section_header("Sector Comparison")
        sector_choice = st.radio("Sector", ["S1", "S2", "S3"], horizontal=True, key="sector_radio")
        col_map = {"S1": "s1_time", "S2": "s2_time", "S3": "s3_time"}
        sect_col = col_map[sector_choice]

        short_map = {drv.split()[-1]: color_map.get(drv, "#888") for drv in color_map}
        fig_sect = px.box(
            sector_data, x="driver_short", y=sect_col,
            color="driver_short",
            color_discrete_map=short_map,
        )
        fig_sect = f1_layout(fig_sect, title=f"{sector_choice} Time Distribution", height=400)
        fig_sect.update_layout(showlegend=False)
        fig_sect.update_xaxes(title="Driver")
        fig_sect.update_yaxes(title=f"{sector_choice} Time (s)")
        st.plotly_chart(fig_sect)

        # Heatmap: driver × lap → sector time
        section_header(f"{sector_choice} Heatmap by Driver & Lap")
        pivot = sector_data.pivot_table(
            index="driver_short", columns="lap_number", values=sect_col, aggfunc="first"
        )
        if not pivot.empty:
            fig_heat = go.Figure(go.Heatmap(
                z=pivot.values,
                x=[str(c) for c in pivot.columns],
                y=pivot.index.tolist(),
                colorscale=[[0, "#6C3483"], [0.5, "#F4D03F"], [1, "#27AE60"]],
                colorbar_title="Seconds",
                hovertemplate="Driver: %{y}<br>Lap: %{x}<br>Time: %{z:.3f}s<extra></extra>",
            ))
            fig_heat = f1_layout(fig_heat, title=f"{sector_choice} Heatmap", height=max(300, len(pivot) * 28 + 80))
            st.plotly_chart(fig_heat)
    else:
        st.info("Sector data not available for this race.")

# ---- GAP TO LEADER ----
with tab_gap:
    if laps["position"].notna().any() and laps["lap_time"].notna().any():
        gap_data = laps[laps["lap_time"].notna()].copy()
        gap_data = gap_data.sort_values(["lap_number", "driver"])

        # Compute cumulative race time per driver
        gap_data["cum_time"] = gap_data.groupby("driver")["lap_time"].cumsum()

        # For each lap, find the leader's cumulative time
        leader_times = gap_data.groupby("lap_number")["cum_time"].min().reset_index()
        leader_times.columns = ["lap_number", "leader_cum_time"]
        gap_data = gap_data.merge(leader_times, on="lap_number")
        gap_data["gap_to_leader"] = gap_data["cum_time"] - gap_data["leader_cum_time"]

        gap_data["driver_short"] = gap_data["driver"].apply(lambda x: x.split()[-1])
        short_map = {drv.split()[-1]: color_map.get(drv, "#888") for drv in color_map}

        fig_gap = px.line(
            gap_data, x="lap_number", y="gap_to_leader", color="driver_short",
            color_discrete_map=short_map,
        )
        fig_gap.update_traces(line=dict(width=1.5))
        fig_gap = f1_layout(fig_gap, title="Gap to Leader", height=480)
        fig_gap.update_xaxes(title="Lap Number")
        fig_gap.update_yaxes(title="Gap (seconds)")
        st.plotly_chart(fig_gap)
    else:
        st.info("Gap data not available for this race.")
