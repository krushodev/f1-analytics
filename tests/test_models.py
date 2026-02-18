"""
Tests for src.models – verify ORM models create tables correctly in SQLite.
"""

import pytest
from sqlalchemy import inspect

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


class TestTableCreation:
    """Ensure all tables are created in the in-memory database."""

    def test_all_tables_exist(self, in_memory_engine):
        inspector = inspect(in_memory_engine)
        table_names = inspector.get_table_names()
        expected = [
            "dim_drivers", "dim_teams", "dim_circuits", "dim_calendar",
            "fact_results", "fact_laps", "fact_pit_stops", "fact_qualifying",
        ]
        for table in expected:
            assert table in table_names, f"Table '{table}' not found"


class TestDimDriver:
    def test_create_driver(self, db_session):
        driver = DimDriver(
            full_name="Max Verstappen",
            abbreviation="VER",
            nationality="NED",
            number=1,
        )
        db_session.add(driver)
        db_session.flush()
        assert driver.driver_id is not None
        assert driver.full_name == "Max Verstappen"

    def test_unique_full_name(self, db_session):
        d1 = DimDriver(full_name="Lewis Hamilton", abbreviation="HAM")
        d2 = DimDriver(full_name="Lewis Hamilton", abbreviation="HAM")
        db_session.add(d1)
        db_session.flush()
        db_session.add(d2)
        with pytest.raises(Exception):
            db_session.flush()


class TestDimTeam:
    def test_create_team(self, db_session):
        team = DimTeam(team_name="Red Bull Racing", team_color="#3671C6")
        db_session.add(team)
        db_session.flush()
        assert team.team_id is not None

    def test_unique_team_name(self, db_session):
        t1 = DimTeam(team_name="Ferrari", team_color="#E80020")
        t2 = DimTeam(team_name="Ferrari", team_color="#E80020")
        db_session.add(t1)
        db_session.flush()
        db_session.add(t2)
        with pytest.raises(Exception):
            db_session.flush()


class TestDimCircuit:
    def test_create_circuit(self, db_session):
        circuit = DimCircuit(
            circuit_name="Silverstone Circuit",
            country="United Kingdom",
            locality="Silverstone",
        )
        db_session.add(circuit)
        db_session.flush()
        assert circuit.circuit_id is not None


class TestDimCalendar:
    def test_create_race(self, db_session):
        circuit = DimCircuit(circuit_name="Bahrain International Circuit", country="Bahrain")
        db_session.add(circuit)
        db_session.flush()

        race = DimCalendar(
            year=2024, round=1, event_name="Bahrain Grand Prix",
            country="Bahrain", circuit_id=circuit.circuit_id,
            event_format="conventional",
        )
        db_session.add(race)
        db_session.flush()
        assert race.race_id is not None
        assert race.circuit.circuit_name == "Bahrain International Circuit"


class TestFactResult:
    def test_create_result(self, db_session):
        driver = DimDriver(full_name="Charles Leclerc", abbreviation="LEC")
        team = DimTeam(team_name="Ferrari", team_color="#E80020")
        circuit = DimCircuit(circuit_name="Monaco", country="Monaco")
        db_session.add_all([driver, team, circuit])
        db_session.flush()

        race = DimCalendar(
            year=2024, round=6, event_name="Monaco Grand Prix",
            circuit_id=circuit.circuit_id,
        )
        db_session.add(race)
        db_session.flush()

        result = FactResult(
            driver_id=driver.driver_id,
            team_id=team.team_id,
            race_id=race.race_id,
            points=25.0,
            grid_position=1,
            final_position=1,
            status="Finished",
            fastest_lap_time=75.123,
            total_race_time=5800.5,
        )
        db_session.add(result)
        db_session.flush()
        assert result.result_id is not None
        assert result.driver.full_name == "Charles Leclerc"


class TestFactPitStop:
    def test_create_pit_stop(self, db_session):
        driver = DimDriver(full_name="Lando Norris", abbreviation="NOR")
        team = DimTeam(team_name="McLaren", team_color="#FF8000")
        race = DimCalendar(year=2024, round=1, event_name="Test GP")
        db_session.add_all([driver, team, race])
        db_session.flush()

        pit = FactPitStop(
            driver_id=driver.driver_id,
            team_id=team.team_id,
            race_id=race.race_id,
            stop_number=1,
            lap_number=15,
            pit_duration=22.5,
            compound_before="SOFT",
            compound_after="MEDIUM",
        )
        db_session.add(pit)
        db_session.flush()
        assert pit.pit_stop_id is not None


class TestFactQualifying:
    def test_create_qualifying(self, db_session):
        driver = DimDriver(full_name="Oscar Piastri", abbreviation="PIA")
        team = DimTeam(team_name="McLaren Test", team_color="#FF8000")
        race = DimCalendar(year=2024, round=2, event_name="Test GP 2")
        db_session.add_all([driver, team, race])
        db_session.flush()

        quali = FactQualifying(
            driver_id=driver.driver_id,
            team_id=team.team_id,
            race_id=race.race_id,
            q1_time=80.123,
            q2_time=79.456,
            q3_time=78.789,
            position=3,
        )
        db_session.add(quali)
        db_session.flush()
        assert quali.qualifying_id is not None
