"""
F1 Historical ETL Engine
=========================
Extracts data from FastF1, transforms it, and loads into PostgreSQL Star Schema.
"""

import sys
import time
from datetime import date
from pathlib import Path

import fastf1
import numpy as np
import pandas as pd
from sqlalchemy import select

from src.config import CACHE_DIR, END_YEAR, START_YEAR, SessionLocal, engine
from src.logger import setup_logger
from src.models import (
    Base,
    DimCalendar,
    DimCircuit,
    DimDriver,
    DimTeam,
    FactLap,
    FactPitStop,
    FactQualifying,
    FactResult,
)
from src.transformations import (
    clean_points,
    clean_position,
    normalize_team_name,
    timedelta_to_seconds,
)

logger = setup_logger()


def _clean_str(value) -> str | None:
    """Return a clean string or None for NaN/NaT/'nan' values."""
    if value is None:
        return None
    try:
        if pd.isna(value):
            return None
    except (ValueError, TypeError):
        pass
    s = str(value).strip()
    if s.lower() in ("nan", "nat", ""):
        return None
    return s


# ---------------------------------------------------------------------------
# FastF1 cache setup
# ---------------------------------------------------------------------------
fastf1.Cache.enable_cache(str(CACHE_DIR))


# ---------------------------------------------------------------------------
# Dimension helpers (get-or-create pattern)
# ---------------------------------------------------------------------------

def get_or_create_driver(
    session, full_name: str, abbreviation: str | None,
    nationality: str | None, number: int | None,
) -> int:
    """Return driver_id, creating the record if it doesn't exist."""
    stmt = select(DimDriver).where(DimDriver.full_name == full_name)
    driver = session.execute(stmt).scalar_one_or_none()
    if driver:
        if abbreviation and abbreviation != driver.abbreviation:
            driver.abbreviation = abbreviation
            session.flush()
        return driver.driver_id
    new_driver = DimDriver(
        full_name=full_name,
        abbreviation=abbreviation,
        nationality=nationality,
        number=number,
    )
    session.add(new_driver)
    session.flush()
    return new_driver.driver_id


def get_or_create_team(session, team_name: str, team_color: str | None) -> int:
    """Return team_id, creating the record if it doesn't exist."""
    canonical = normalize_team_name(team_name)
    stmt = select(DimTeam).where(DimTeam.team_name == canonical)
    team = session.execute(stmt).scalar_one_or_none()
    if team:
        if team_color and team_color != team.team_color:
            team.team_color = team_color
            session.flush()
        return team.team_id
    color = f"#{team_color}" if team_color and not team_color.startswith("#") else team_color
    new_team = DimTeam(team_name=canonical, team_color=color)
    session.add(new_team)
    session.flush()
    return new_team.team_id


def get_or_create_circuit(
    session, circuit_name: str, country: str | None, locality: str | None,
) -> int:
    """Return circuit_id, creating the record if it doesn't exist."""
    stmt = select(DimCircuit).where(DimCircuit.circuit_name == circuit_name)
    circuit = session.execute(stmt).scalar_one_or_none()
    if circuit:
        return circuit.circuit_id
    new_circuit = DimCircuit(
        circuit_name=circuit_name, country=country, locality=locality,
    )
    session.add(new_circuit)
    session.flush()
    return new_circuit.circuit_id


def get_or_create_race(
    session, year: int, round_num: int, event_name: str,
    country: str | None, circuit_id: int | None,
    event_date: date | None, event_format: str | None,
) -> int:
    """Return race_id, creating the record if it doesn't exist."""
    stmt = select(DimCalendar).where(
        DimCalendar.year == year,
        DimCalendar.round == round_num,
    )
    race = session.execute(stmt).scalar_one_or_none()
    if race:
        return race.race_id
    new_race = DimCalendar(
        year=year, round=round_num, event_name=event_name,
        country=country, circuit_id=circuit_id,
        event_date=event_date, event_format=event_format,
    )
    session.add(new_race)
    session.flush()
    return new_race.race_id


def race_already_loaded(session, race_id: int) -> bool:
    """Check if results for this race_id already exist (incremental guard)."""
    stmt = select(FactResult.result_id).where(FactResult.race_id == race_id).limit(1)
    return session.execute(stmt).first() is not None


# ---------------------------------------------------------------------------
# Lookup-cache builder (per race)
# ---------------------------------------------------------------------------

def _build_lookup_caches(session, results_df, driver_cache, team_cache):
    """Populate driver_cache and team_cache from race results."""
    for _, row in results_df.iterrows():
        abbrev = str(row.get("Abbreviation", ""))
        if abbrev and abbrev not in driver_cache:
            fn = str(row.get("FullName", abbrev))
            stmt = select(DimDriver.driver_id).where(DimDriver.full_name == fn)
            did = session.execute(stmt).scalar_one_or_none()
            driver_cache[abbrev] = did if did else 0

        team_raw = str(row.get("TeamName", "Unknown"))
        if team_raw not in team_cache:
            canonical = normalize_team_name(team_raw)
            stmt = select(DimTeam.team_id).where(DimTeam.team_name == canonical)
            tid = session.execute(stmt).scalar_one_or_none()
            team_cache[team_raw] = tid if tid else 0


# ---------------------------------------------------------------------------
# Core ETL per race
# ---------------------------------------------------------------------------

def process_race(session, year: int, round_num: int) -> None:
    """Extract, transform, and load data for a single race."""
    try:
        event = fastf1.get_event(year, round_num)
    except Exception as exc:
        logger.warning("Could not fetch event %d R%d: %s", year, round_num, exc)
        return

    event_name = str(getattr(event, "EventName", "Unknown"))
    country = str(getattr(event, "Country", None))
    locality = str(getattr(event, "Location", None))
    event_format = str(getattr(event, "EventFormat", None))

    # Parse event date
    raw_date = getattr(event, "EventDate", None)
    event_date = None
    if raw_date is not None:
        try:
            event_date = pd.Timestamp(raw_date).date()
        except Exception:
            pass

    # Circuit dimension
    circuit_name = str(getattr(event, "OfficialEventName", event_name))
    circuit_id = get_or_create_circuit(session, circuit_name, country, locality)

    race_id = get_or_create_race(
        session, year, round_num, event_name, country,
        circuit_id, event_date, event_format,
    )

    if race_already_loaded(session, race_id):
        logger.info("  ⏭  Already loaded %d R%d – %s, skipping.", year, round_num, event_name)
        return

    # ------------------------------------------------------------------
    # Load race session from FastF1 (with rate-limit retry)
    # ------------------------------------------------------------------
    try:
        race_session = fastf1.get_session(year, round_num, "R")
        race_session.load(telemetry=False, weather=False, messages=False)
    except Exception as exc:
        if "500 calls" in str(exc) or "RateLimit" in type(exc).__name__:
            logger.warning("  ⏭  Rate limit – skipping %d R%d (re-run later)", year, round_num)
        else:
            logger.warning("  ⚠  Could not load race session %d R%d: %s", year, round_num, exc)
        return

    results = race_session.results
    if results is None or results.empty:
        logger.warning("  ⚠  No results for %d R%d", year, round_num)
        return

    # ------------------------------------------------------------------
    # Fact Results
    # ------------------------------------------------------------------
    for _, row in results.iterrows():
        full_name = str(row.get("FullName", row.get("BroadcastName", "Unknown")))
        abbreviation = str(row.get("Abbreviation", "")) if pd.notna(row.get("Abbreviation")) else None
        nationality = str(row.get("CountryCode", None)) if pd.notna(row.get("CountryCode")) else None
        driver_number = int(row["DriverNumber"]) if pd.notna(row.get("DriverNumber")) else None
        team_name = str(row.get("TeamName", "Unknown"))
        team_color = str(row.get("TeamColor", None)) if pd.notna(row.get("TeamColor")) else None

        driver_id = get_or_create_driver(session, full_name, abbreviation, nationality, driver_number)
        team_id = get_or_create_team(session, team_name, team_color)

        grid = clean_position(row.get("GridPosition"))
        position = clean_position(row.get("Position"))
        points = clean_points(row.get("Points"))
        status = str(row.get("Status", "Unknown"))

        # Fastest lap & total race time from FastF1 results
        fastest_lap_time = timedelta_to_seconds(row.get("FastestLapTime")) if "FastestLapTime" in row.index else None
        fastest_lap_number = None
        if "FastestLapNumber" in row.index and pd.notna(row.get("FastestLapNumber")):
            try:
                fastest_lap_number = int(row["FastestLapNumber"])
            except (ValueError, TypeError):
                pass
        total_race_time = timedelta_to_seconds(row.get("Time")) if "Time" in row.index else None

        fact = FactResult(
            driver_id=driver_id,
            team_id=team_id,
            race_id=race_id,
            points=points,
            grid_position=grid,
            final_position=position,
            status=status,
            fastest_lap_time=fastest_lap_time,
            fastest_lap_number=fastest_lap_number,
            total_race_time=total_race_time,
        )
        session.add(fact)

    # Commit dimensions + fact_results so they are visible to to_sql
    # (to_sql uses a separate connection that cannot see uncommitted rows)
    session.commit()

    # Build lookup caches for lap / pit / quali processing
    driver_cache: dict[str, int] = {}
    team_cache: dict[str, int] = {}
    _build_lookup_caches(session, results, driver_cache, team_cache)

    # ------------------------------------------------------------------
    # Fact Laps
    # ------------------------------------------------------------------
    laps_df = race_session.laps
    if laps_df is not None and not laps_df.empty:
        lap_records: list[dict] = []

        for _, lap in laps_df.iterrows():
            driver_name = str(lap.get("Driver", "Unknown"))
            d_id = driver_cache.get(driver_name, 0)

            lap_team = str(lap.get("Team", "Unknown"))
            t_id = team_cache.get(lap_team, 0)
            if d_id == 0 or t_id == 0:
                continue

            tyre_life = None
            if "TyreLife" in lap.index and pd.notna(lap.get("TyreLife")):
                try:
                    tyre_life = int(lap["TyreLife"])
                except (ValueError, TypeError):
                    pass

            lap_position = None
            if "Position" in lap.index and pd.notna(lap.get("Position")):
                try:
                    lap_position = int(lap["Position"])
                except (ValueError, TypeError):
                    pass

            is_pit_out = 1 if lap.get("PitOutTime") is not None and pd.notna(lap.get("PitOutTime")) else 0
            is_pit_in = 1 if lap.get("PitInTime") is not None and pd.notna(lap.get("PitInTime")) else 0

            lap_records.append(
                {
                    "driver_id": d_id,
                    "team_id": t_id,
                    "race_id": race_id,
                    "lap_number": int(lap.get("LapNumber", 0)),
                    "lap_time": timedelta_to_seconds(lap.get("LapTime")),
                    "s1_time": timedelta_to_seconds(lap.get("Sector1Time")),
                    "s2_time": timedelta_to_seconds(lap.get("Sector2Time")),
                    "s3_time": timedelta_to_seconds(lap.get("Sector3Time")),
                    "compound": _clean_str(lap.get("Compound")),
                    "tyre_life": tyre_life,
                    "position": lap_position,
                    "is_pit_out_lap": is_pit_out,
                    "is_pit_in_lap": is_pit_in,
                }
            )

        if lap_records:
            lap_df = pd.DataFrame(lap_records)
            lap_df.to_sql(
                "fact_laps",
                con=engine,
                if_exists="append",
                index=False,
                method="multi",
                chunksize=100,
            )
            logger.info("  ✅ Loaded %d laps for %d R%d – %s", len(lap_records), year, round_num, event_name)

        # --------------------------------------------------------------
        # Fact Pit Stops (derived from laps data)
        # --------------------------------------------------------------
        _process_pit_stops(session, laps_df, results, race_id, driver_cache, team_cache)

    else:
        logger.info("  ℹ  No lap data for %d R%d", year, round_num)

    # ------------------------------------------------------------------
    # Fact Qualifying
    # ------------------------------------------------------------------
    _process_qualifying(session, year, round_num, race_id, driver_cache, team_cache)

    session.commit()


# ---------------------------------------------------------------------------
# Pit-stop extraction from laps data
# ---------------------------------------------------------------------------

def _process_pit_stops(
    session, laps_df, results_df, race_id: int,
    driver_cache: dict, team_cache: dict,
) -> None:
    """Derive pit-stop records from laps where PitInTime is not NaT."""
    pit_laps = laps_df[laps_df["PitInTime"].notna()].copy() if "PitInTime" in laps_df.columns else pd.DataFrame()
    if pit_laps.empty:
        return

    pit_records: list[dict] = []
    for driver_abbr, group in pit_laps.groupby("Driver"):
        d_id = driver_cache.get(str(driver_abbr), 0)
        if d_id == 0:
            continue

        team_raw = str(group.iloc[0].get("Team", "Unknown"))
        t_id = team_cache.get(team_raw, 0)
        if t_id == 0:
            continue

        group_sorted = group.sort_values("LapNumber")
        for stop_idx, (_, pit_lap) in enumerate(group_sorted.iterrows(), start=1):
            pit_duration = timedelta_to_seconds(pit_lap.get("PitOutTime")) if pd.notna(pit_lap.get("PitOutTime")) else None
            # Try to get actual pit stop duration from PitInTime → PitOutTime delta
            if pd.notna(pit_lap.get("PitInTime")) and pd.notna(pit_lap.get("PitOutTime")):
                try:
                    pit_duration = (pit_lap["PitOutTime"] - pit_lap["PitInTime"]).total_seconds()
                except Exception:
                    pass

            lap_num = int(pit_lap.get("LapNumber", 0))
            compound_before = _clean_str(pit_lap.get("Compound"))

            # Compound after: look at next lap for same driver
            compound_after = None
            next_laps = laps_df[
                (laps_df["Driver"] == driver_abbr) &
                (laps_df["LapNumber"] == lap_num + 1)
            ]
            if not next_laps.empty:
                compound_after = _clean_str(next_laps.iloc[0].get("Compound"))

            pit_records.append({
                "driver_id": d_id,
                "team_id": t_id,
                "race_id": race_id,
                "stop_number": stop_idx,
                "lap_number": lap_num,
                "pit_duration": pit_duration,
                "compound_before": compound_before,
                "compound_after": compound_after,
            })

    if pit_records:
        pit_df = pd.DataFrame(pit_records)
        pit_df.to_sql(
            "fact_pit_stops",
            con=engine,
            if_exists="append",
            index=False,
            method="multi",
            chunksize=100,
        )
        logger.info("    🔧 Loaded %d pit stops", len(pit_records))


# ---------------------------------------------------------------------------
# Qualifying extraction
# ---------------------------------------------------------------------------

def _process_qualifying(
    session, year: int, round_num: int, race_id: int,
    driver_cache: dict, team_cache: dict,
) -> None:
    """Load qualifying session and extract Q1/Q2/Q3 times."""
    try:
        quali_session = fastf1.get_session(year, round_num, "Q")
        quali_session.load(telemetry=False, weather=False, messages=False)
    except Exception:
        return

    quali_results = quali_session.results
    if quali_results is None or quali_results.empty:
        return

    quali_records: list[dict] = []
    for _, row in quali_results.iterrows():
        abbrev = str(row.get("Abbreviation", ""))
        d_id = driver_cache.get(abbrev, 0)

        team_raw = str(row.get("TeamName", "Unknown"))
        t_id = team_cache.get(team_raw, 0)

        # If not cached from race results, try to resolve
        if d_id == 0:
            fn = str(row.get("FullName", abbrev))
            stmt = select(DimDriver.driver_id).where(DimDriver.full_name == fn)
            d_id = session.execute(stmt).scalar_one_or_none() or 0
            driver_cache[abbrev] = d_id
        if t_id == 0:
            canonical = normalize_team_name(team_raw)
            stmt = select(DimTeam.team_id).where(DimTeam.team_name == canonical)
            t_id = session.execute(stmt).scalar_one_or_none() or 0
            team_cache[team_raw] = t_id

        if d_id == 0 or t_id == 0:
            continue

        q1 = timedelta_to_seconds(row.get("Q1")) if "Q1" in row.index else None
        q2 = timedelta_to_seconds(row.get("Q2")) if "Q2" in row.index else None
        q3 = timedelta_to_seconds(row.get("Q3")) if "Q3" in row.index else None
        position = clean_position(row.get("Position"))

        quali_records.append({
            "driver_id": d_id,
            "team_id": t_id,
            "race_id": race_id,
            "q1_time": q1,
            "q2_time": q2,
            "q3_time": q3,
            "position": position,
        })

    if quali_records:
        quali_df = pd.DataFrame(quali_records)
        quali_df.to_sql(
            "fact_qualifying",
            con=engine,
            if_exists="append",
            index=False,
            method="multi",
            chunksize=100,
        )
        logger.info("    🏁 Loaded %d qualifying results", len(quali_records))


# ---------------------------------------------------------------------------
# Main orchestrator
# ---------------------------------------------------------------------------

def run_etl(start_year: int = START_YEAR, end_year: int = END_YEAR) -> None:
    """Run the full ETL pipeline across the configured year range."""
    logger.info("=" * 60)
    logger.info("F1 ETL Pipeline – Processing years %d to %d", start_year, end_year)
    logger.info("=" * 60)

    # Create all tables if they don't exist
    Base.metadata.create_all(engine)
    logger.info("Database schema verified / created.")

    for year in range(start_year, end_year + 1):
        logger.info("━" * 50)
        logger.info("📅 Year %d", year)

        # Get the event schedule for this year (with rate-limit retry)
        try:
            schedule = fastf1.get_event_schedule(year, include_testing=False)
        except Exception as exc:
            logger.error("Could not fetch schedule for %d: %s", year, exc)
            continue

        # Filter to only conventional race rounds (round > 0)
        race_rounds = schedule[schedule["RoundNumber"] > 0]["RoundNumber"].tolist()

        for round_num in race_rounds:
            session = SessionLocal()
            try:
                logger.info("  🏎  Processing %d Round %d …", year, round_num)
                process_race(session, year, round_num)
            except Exception as exc:
                session.rollback()
                logger.error("  ❌ Error processing %d R%d: %s", year, round_num, exc)
            finally:
                session.close()

    logger.info("=" * 60)
    logger.info("ETL Pipeline finished.")
    logger.info("=" * 60)


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    # Allow optional CLI overrides: python -m src.etl_engine 2023 2024
    args = sys.argv[1:]
    if len(args) == 2:
        run_etl(int(args[0]), int(args[1]))
    elif len(args) == 1:
        run_etl(int(args[0]), int(args[0]))
    else:
        run_etl()
