"""
F1 Dashboard – Data Access Layer
==================================
Cached query functions that read from the PostgreSQL star schema.
All functions return pandas DataFrames and use Streamlit's cache.
"""

from __future__ import annotations

import pandas as pd
import streamlit as st
from sqlalchemy import text

from src.config import engine


def _safe_query(query, params: dict | None = None) -> pd.DataFrame:
    """Execute a query and return a DataFrame; return empty on connection error."""
    try:
        with engine.connect() as conn:
            return pd.read_sql(text(query) if isinstance(query, str) else query, conn, params=params or {})
    except Exception:
        return pd.DataFrame()


@st.cache_data(ttl=600, show_spinner=False)
def get_seasons() -> list[int]:
    """Return list of available seasons (years) in the database."""
    df = _safe_query("SELECT DISTINCT year FROM dim_calendar ORDER BY year DESC")
    return df["year"].tolist() if not df.empty else []


@st.cache_data(ttl=600, show_spinner=False)
def get_races_for_season(year: int) -> pd.DataFrame:
    """Return races for a given season."""
    return _safe_query("""
        SELECT c.race_id, c.round, c.event_name, c.country, c.event_date, c.event_format,
               ci.circuit_name, ci.locality
        FROM dim_calendar c
        LEFT JOIN dim_circuits ci ON c.circuit_id = ci.circuit_id
        WHERE c.year = :year
        ORDER BY c.round
    """, {"year": year})


@st.cache_data(ttl=600, show_spinner=False)
def get_drivers_for_season(year: int) -> pd.DataFrame:
    """Return drivers who participated in a given season."""
    return _safe_query("""
        SELECT DISTINCT d.driver_id, d.full_name, d.abbreviation, d.nationality, d.number,
               t.team_name, t.team_color
        FROM fact_results fr
        JOIN dim_drivers d ON fr.driver_id = d.driver_id
        JOIN dim_teams t ON fr.team_id = t.team_id
        JOIN dim_calendar c ON fr.race_id = c.race_id
        WHERE c.year = :year
        ORDER BY d.full_name
    """, {"year": year})


@st.cache_data(ttl=600, show_spinner=False)
def get_teams_for_season(year: int) -> pd.DataFrame:
    """Return teams that participated in a given season."""
    return _safe_query("""
        SELECT DISTINCT t.team_id, t.team_name, t.team_color
        FROM fact_results fr
        JOIN dim_teams t ON fr.team_id = t.team_id
        JOIN dim_calendar c ON fr.race_id = c.race_id
        WHERE c.year = :year
        ORDER BY t.team_name
    """, {"year": year})


@st.cache_data(ttl=600, show_spinner=False)
def get_driver_standings(year: int) -> pd.DataFrame:
    """Championship standings: cumulative points per driver for a season."""
    df = _safe_query("""
        SELECT d.full_name AS driver, d.abbreviation, t.team_name, t.team_color,
               c.round, c.event_name,
               fr.points, fr.final_position, fr.grid_position, fr.status
        FROM fact_results fr
        JOIN dim_drivers d ON fr.driver_id = d.driver_id
        JOIN dim_teams t ON fr.team_id = t.team_id
        JOIN dim_calendar c ON fr.race_id = c.race_id
        WHERE c.year = :year
        ORDER BY d.full_name, c.round
    """, {"year": year})

    if df.empty:
        return df

    df["cumulative_points"] = df.groupby("driver")["points"].cumsum()
    return df


@st.cache_data(ttl=600, show_spinner=False)
def get_constructor_standings(year: int) -> pd.DataFrame:
    """Constructor standings: cumulative team points for a season."""
    df = _safe_query("""
        SELECT t.team_name, t.team_color, c.round, c.event_name,
               SUM(fr.points) AS points
        FROM fact_results fr
        JOIN dim_teams t ON fr.team_id = t.team_id
        JOIN dim_calendar c ON fr.race_id = c.race_id
        WHERE c.year = :year
        GROUP BY t.team_name, t.team_color, c.round, c.event_name
        ORDER BY t.team_name, c.round
    """, {"year": year})

    if df.empty:
        return df

    df["cumulative_points"] = df.groupby("team_name")["points"].cumsum()
    return df


@st.cache_data(ttl=600, show_spinner=False)
def get_race_results(race_id: int) -> pd.DataFrame:
    """Full results for a specific race."""
    return _safe_query("""
        SELECT d.full_name AS driver, d.abbreviation, t.team_name, t.team_color,
               fr.grid_position, fr.final_position, fr.points, fr.status,
               fr.fastest_lap_time, fr.fastest_lap_number, fr.total_race_time
        FROM fact_results fr
        JOIN dim_drivers d ON fr.driver_id = d.driver_id
        JOIN dim_teams t ON fr.team_id = t.team_id
        WHERE fr.race_id = :race_id
        ORDER BY fr.final_position NULLS LAST
    """, {"race_id": race_id})


@st.cache_data(ttl=600, show_spinner=False)
def get_race_laps(race_id: int) -> pd.DataFrame:
    """All laps for a specific race."""
    return _safe_query("""
        SELECT d.full_name AS driver, d.abbreviation, t.team_name, t.team_color,
               fl.lap_number, fl.lap_time, fl.s1_time, fl.s2_time, fl.s3_time,
               fl.compound, fl.tyre_life, fl.position,
               fl.is_pit_out_lap, fl.is_pit_in_lap
        FROM fact_laps fl
        JOIN dim_drivers d ON fl.driver_id = d.driver_id
        JOIN dim_teams t ON fl.team_id = t.team_id
        WHERE fl.race_id = :race_id
        ORDER BY d.full_name, fl.lap_number
    """, {"race_id": race_id})


@st.cache_data(ttl=600, show_spinner=False)
def get_race_pit_stops(race_id: int) -> pd.DataFrame:
    """Pit stops for a specific race."""
    return _safe_query("""
        SELECT d.full_name AS driver, d.abbreviation, t.team_name, t.team_color,
               fp.stop_number, fp.lap_number, fp.pit_duration,
               fp.compound_before, fp.compound_after
        FROM fact_pit_stops fp
        JOIN dim_drivers d ON fp.driver_id = d.driver_id
        JOIN dim_teams t ON fp.team_id = t.team_id
        WHERE fp.race_id = :race_id
        ORDER BY d.full_name, fp.stop_number
    """, {"race_id": race_id})


@st.cache_data(ttl=600, show_spinner=False)
def get_qualifying_results(race_id: int) -> pd.DataFrame:
    """Qualifying results for a specific race."""
    return _safe_query("""
        SELECT d.full_name AS driver, d.abbreviation, t.team_name, t.team_color,
               fq.q1_time, fq.q2_time, fq.q3_time, fq.position
        FROM fact_qualifying fq
        JOIN dim_drivers d ON fq.driver_id = d.driver_id
        JOIN dim_teams t ON fq.team_id = t.team_id
        WHERE fq.race_id = :race_id
        ORDER BY fq.position NULLS LAST
    """, {"race_id": race_id})


@st.cache_data(ttl=600, show_spinner=False)
def get_driver_season_stats(year: int) -> pd.DataFrame:
    """Aggregated season stats per driver: wins, podiums, DNFs, avg position, etc."""
    return _safe_query("""
        SELECT d.full_name AS driver, d.abbreviation, t.team_name, t.team_color,
               COUNT(*) AS races,
               SUM(fr.points) AS total_points,
               COUNT(*) FILTER (WHERE fr.final_position = 1) AS wins,
               COUNT(*) FILTER (WHERE fr.final_position <= 3) AS podiums,
               COUNT(*) FILTER (WHERE fr.final_position IS NULL) AS dnfs,
               ROUND(AVG(fr.final_position)::numeric, 1) AS avg_finish,
               ROUND(AVG(fr.grid_position)::numeric, 1) AS avg_grid,
               MIN(fr.fastest_lap_time) AS best_fastest_lap
        FROM fact_results fr
        JOIN dim_drivers d ON fr.driver_id = d.driver_id
        JOIN dim_teams t ON fr.team_id = t.team_id
        JOIN dim_calendar c ON fr.race_id = c.race_id
        WHERE c.year = :year
        GROUP BY d.full_name, d.abbreviation, t.team_name, t.team_color
        ORDER BY total_points DESC
    """, {"year": year})


@st.cache_data(ttl=600, show_spinner=False)
def get_team_season_stats(year: int) -> pd.DataFrame:
    """Aggregated season stats per team."""
    return _safe_query("""
        SELECT t.team_name, t.team_color,
               COUNT(DISTINCT d.driver_id) AS drivers,
               COUNT(*) AS race_entries,
               SUM(fr.points) AS total_points,
               COUNT(*) FILTER (WHERE fr.final_position = 1) AS wins,
               COUNT(*) FILTER (WHERE fr.final_position <= 3) AS podiums,
               COUNT(*) FILTER (WHERE fr.final_position IS NULL) AS dnfs,
               ROUND(AVG(fr.final_position)::numeric, 1) AS avg_finish,
               ROUND(AVG(fr.grid_position)::numeric, 1) AS avg_grid
        FROM fact_results fr
        JOIN dim_drivers d ON fr.driver_id = d.driver_id
        JOIN dim_teams t ON fr.team_id = t.team_id
        JOIN dim_calendar c ON fr.race_id = c.race_id
        WHERE c.year = :year
        GROUP BY t.team_name, t.team_color
        ORDER BY total_points DESC
    """, {"year": year})


@st.cache_data(ttl=600, show_spinner=False)
def get_head_to_head(year: int, driver_a: str, driver_b: str) -> pd.DataFrame:
    """Race-by-race comparison of two drivers in a season."""
    return _safe_query("""
        SELECT c.round, c.event_name,
               a.final_position AS pos_a, a.grid_position AS grid_a,
               a.points AS pts_a, a.status AS status_a,
               b.final_position AS pos_b, b.grid_position AS grid_b,
               b.points AS pts_b, b.status AS status_b
        FROM dim_calendar c
        LEFT JOIN (
            SELECT fr.race_id, fr.final_position, fr.grid_position, fr.points, fr.status
            FROM fact_results fr
            JOIN dim_drivers d ON fr.driver_id = d.driver_id
            WHERE d.full_name = :driver_a
        ) a ON c.race_id = a.race_id
        LEFT JOIN (
            SELECT fr.race_id, fr.final_position, fr.grid_position, fr.points, fr.status
            FROM fact_results fr
            JOIN dim_drivers d ON fr.driver_id = d.driver_id
            WHERE d.full_name = :driver_b
        ) b ON c.race_id = b.race_id
        WHERE c.year = :year AND (a.race_id IS NOT NULL OR b.race_id IS NOT NULL)
        ORDER BY c.round
    """, {"year": year, "driver_a": driver_a, "driver_b": driver_b})


@st.cache_data(ttl=600, show_spinner=False)
def get_db_summary() -> dict:
    """Quick summary of the database contents."""
    keys = ["seasons", "races", "drivers", "teams", "results", "laps", "pit_stops", "qualifying"]
    queries = {
        "seasons": "SELECT COUNT(DISTINCT year) FROM dim_calendar",
        "races": "SELECT COUNT(*) FROM dim_calendar",
        "drivers": "SELECT COUNT(*) FROM dim_drivers",
        "teams": "SELECT COUNT(*) FROM dim_teams",
        "results": "SELECT COUNT(*) FROM fact_results",
        "laps": "SELECT COUNT(*) FROM fact_laps",
        "pit_stops": "SELECT COUNT(*) FROM fact_pit_stops",
        "qualifying": "SELECT COUNT(*) FROM fact_qualifying",
    }
    summary = {k: 0 for k in keys}
    try:
        with engine.connect() as conn:
            for key, q in queries.items():
                try:
                    result = conn.execute(text(q)).scalar()
                    summary[key] = result or 0
                except Exception:
                    pass
    except Exception:
        pass
    return summary
