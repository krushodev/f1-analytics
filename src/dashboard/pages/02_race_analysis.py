"""
Page 2 – Race Analysis
========================
Per-race deep dive: results, position chart, tyre strategy, lap time distribution.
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
    lap_time_distribution,
    page_header,
    position_chart,
    qualifying_comparison_chart,
    section_header,
    standings_table,
    tyre_strategy_chart,
)
from src.dashboard.data import (
    get_qualifying_results,
    get_race_laps,
    get_race_pit_stops,
    get_race_results,
    get_races_for_season,
    get_seasons,
)
from src.dashboard.theme import get_compound_color

# ---------------------------------------------------------------------------
# Selectors
# ---------------------------------------------------------------------------
seasons = get_seasons()
if not seasons:
    st.warning("No data in database. Run the ETL first.")
    st.stop()

selected_year = st.sidebar.selectbox("📅 Season", seasons, index=0, key="race_year")
races = get_races_for_season(selected_year)

if races.empty:
    st.info(f"No races found for {selected_year}.")
    st.stop()

race_options = {f"R{r['round']} — {r['event_name']}": r["race_id"] for _, r in races.iterrows()}
selected_race_label = st.sidebar.selectbox("🏁 Race", list(race_options.keys()), key="race_select")
race_id = race_options[selected_race_label]

race_info = races[races["race_id"] == race_id].iloc[0]

# ---------------------------------------------------------------------------
# Header
# ---------------------------------------------------------------------------
page_header(
    f"🏁 {race_info['event_name']}",
    f"Round {race_info['round']} · {race_info.get('country', '')} · {selected_year}",
)

# ---------------------------------------------------------------------------
# Load data
# ---------------------------------------------------------------------------
results = get_race_results(race_id)
laps = get_race_laps(race_id)
pit_stops = get_race_pit_stops(race_id)
quali = get_qualifying_results(race_id)

if results.empty:
    st.info("No results available for this race.")
    st.stop()

# ---------------------------------------------------------------------------
# KPIs
# ---------------------------------------------------------------------------
winner = results.iloc[0]
fastest_lap_row = results.dropna(subset=["fastest_lap_time"])
fastest_lap_driver = ""
fastest_lap_val = ""
if not fastest_lap_row.empty:
    fl = fastest_lap_row.sort_values("fastest_lap_time").iloc[0]
    fastest_lap_driver = fl["abbreviation"]
    secs = fl["fastest_lap_time"]
    mins = int(secs // 60)
    remainder = secs - mins * 60
    fastest_lap_val = f"{mins}:{remainder:06.3f}"

dnfs = len(results[results["final_position"].isna()])

kpi_row([
    {"label": "Winner", "value": winner["driver"].split()[-1]},
    {"label": "Team", "value": winner["team_name"]},
    {"label": "Fastest Lap", "value": fastest_lap_val or "N/A", "delta": fastest_lap_driver or None},
    {"label": "DNFs", "value": dnfs},
    {"label": "Total Laps", "value": int(laps["lap_number"].max()) if not laps.empty else "N/A"},
])

st.markdown("")

# ---------------------------------------------------------------------------
# Tabs
# ---------------------------------------------------------------------------
tab_results, tab_position, tab_strategy, tab_laptimes, tab_quali = st.tabs(
    ["📋 Results", "📈 Position Chart", "🔧 Strategy", "⏱ Lap Times", "🏎 Qualifying"]
)

# Build color map from team colors
color_map = {}
for _, r in results.iterrows():
    c = r["team_color"]
    color_map[r["driver"]] = c if c and str(c).startswith("#") else "#888888"

# ---- RESULTS ----
with tab_results:
    display_cols = ["driver", "team_name", "grid_position", "final_position", "points", "status"]
    display_df = results[display_cols].copy()
    display_df.columns = ["Driver", "Team", "Grid", "Finish", "Points", "Status"]
    display_df.insert(0, "Pos", range(1, len(display_df) + 1))
    standings_table(display_df)

# ---- POSITION CHART ----
with tab_position:
    if not laps.empty and "position" in laps.columns and laps["position"].notna().any():
        fig = position_chart(laps, x="lap_number", y="position", color="driver", color_map=color_map)
        st.plotly_chart(fig)
    else:
        st.info("Position data not available for this race.")

# ---- STRATEGY ----
with tab_strategy:
    if not laps.empty and "compound" in laps.columns and laps["compound"].notna().any():
        # Build stint data
        stint_data = []
        for driver in laps["driver"].unique():
            d_laps = laps[laps["driver"] == driver].sort_values("lap_number")
            if d_laps.empty:
                continue
            current_compound = d_laps.iloc[0]["compound"]
            stint_start = d_laps.iloc[0]["lap_number"]
            for i in range(1, len(d_laps)):
                row = d_laps.iloc[i]
                if row["compound"] != current_compound:
                    stint_data.append({
                        "driver": driver.split()[-1],
                        "compound": current_compound,
                        "lap_start": int(stint_start),
                        "lap_end": int(d_laps.iloc[i - 1]["lap_number"]),
                        "stint_length": int(d_laps.iloc[i - 1]["lap_number"] - stint_start + 1),
                    })
                    current_compound = row["compound"]
                    stint_start = row["lap_number"]
            # Last stint
            stint_data.append({
                "driver": driver.split()[-1],
                "compound": current_compound,
                "lap_start": int(stint_start),
                "lap_end": int(d_laps.iloc[-1]["lap_number"]),
                "stint_length": int(d_laps.iloc[-1]["lap_number"] - stint_start + 1),
            })

        if stint_data:
            stint_df = pd.DataFrame(stint_data)
            fig_strat = tyre_strategy_chart(stint_df, title="Tyre Strategy")
            st.plotly_chart(fig_strat)

        # Pit stops table
        if not pit_stops.empty:
            section_header("Pit Stops")
            pit_display = pit_stops[["driver", "stop_number", "lap_number", "pit_duration", "compound_before", "compound_after"]].copy()
            pit_display.columns = ["Driver", "Stop #", "Lap", "Duration (s)", "From", "To"]
            pit_display["Duration (s)"] = pd.to_numeric(pit_display["Duration (s)"], errors="coerce").round(2)
            standings_table(pit_display)
    else:
        st.info("Tyre strategy data not available for this race.")

# ---- LAP TIMES ----
with tab_laptimes:
    if not laps.empty and laps["lap_time"].notna().any():
        # Filter out outliers (pit laps, first lap) for cleaner visualization
        clean_laps = laps[
            (laps["lap_time"].notna()) &
            (laps["is_pit_out_lap"] == 0) &
            (laps["is_pit_in_lap"] == 0) &
            (laps["lap_number"] > 1)
        ].copy()

        if not clean_laps.empty:
            # Use last names for readability
            clean_laps["driver_short"] = clean_laps["driver"].apply(lambda x: x.split()[-1])
            short_color_map = {r["driver"].split()[-1]: color_map.get(r["driver"], "#888") for _, r in results.iterrows()}

            fig_dist = lap_time_distribution(
                clean_laps, x="driver_short", y="lap_time", color="driver_short",
                color_map=short_color_map, title="Lap Time Distribution (excl. pit laps)",
            )
            st.plotly_chart(fig_dist)
        else:
            st.info("Not enough clean lap data to display.")
    else:
        st.info("Lap time data not available for this race.")

# ---- QUALIFYING ----
with tab_quali:
    if not quali.empty:
        quali_display = quali[["driver", "team_name", "position", "q1_time", "q2_time", "q3_time"]].copy()
        quali_display.columns = ["Driver", "Team", "Pos", "Q1 (s)", "Q2 (s)", "Q3 (s)"]
        for col in ["Q1 (s)", "Q2 (s)", "Q3 (s)"]:
            quali_display[col] = quali_display[col].round(3)
        standings_table(quali_display)

        # Qualifying gap to pole
        section_header("Gap to Pole")
        pole_q3 = quali["q3_time"].min()
        if pd.notna(pole_q3):
            quali_gap = quali.dropna(subset=["q3_time"]).copy()
            quali_gap["gap_to_pole"] = quali_gap["q3_time"] - pole_q3
            quali_gap["driver_short"] = quali_gap["driver"].apply(lambda x: x.split()[-1])

            quali_color_map = {}
            for _, r in quali_gap.iterrows():
                c = r["team_color"]
                quali_color_map[r["driver_short"]] = c if c and str(c).startswith("#") else "#888888"

            fig_gap = px.bar(
                quali_gap.sort_values("gap_to_pole"),
                x="driver_short", y="gap_to_pole",
                color="driver_short",
                color_discrete_map=quali_color_map,
                title="Gap to Pole (Q3)",
            )
            fig_gap = f1_layout(fig_gap, title="Gap to Pole (Q3)", height=380)
            fig_gap.update_layout(showlegend=False)
            fig_gap.update_yaxes(title="Seconds")
            st.plotly_chart(fig_gap)
    else:
        st.info("Qualifying data not available for this race.")
