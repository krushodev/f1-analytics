"""
Tests for ETL engine helper functions (get-or-create patterns).
Uses an in-memory SQLite database via conftest fixtures.
"""

import pytest
from sqlalchemy import select

from src.models import DimCircuit, DimDriver, DimTeam


class TestGetOrCreateDriver:
    """Test driver dimension upsert logic."""

    def test_create_new_driver(self, db_session):
        from src.etl_engine import get_or_create_driver

        driver_id = get_or_create_driver(
            db_session, "Max Verstappen", "VER", "NED", 1,
        )
        assert driver_id is not None
        assert driver_id > 0

        driver = db_session.execute(
            select(DimDriver).where(DimDriver.full_name == "Max Verstappen")
        ).scalar_one()
        assert driver.abbreviation == "VER"
        assert driver.nationality == "NED"
        assert driver.number == 1

    def test_get_existing_driver(self, db_session):
        from src.etl_engine import get_or_create_driver

        id1 = get_or_create_driver(db_session, "Lewis Hamilton", "HAM", "GBR", 44)
        id2 = get_or_create_driver(db_session, "Lewis Hamilton", "HAM", "GBR", 44)
        assert id1 == id2

    def test_updates_abbreviation(self, db_session):
        from src.etl_engine import get_or_create_driver

        get_or_create_driver(db_session, "Test Driver", None, None, None)
        get_or_create_driver(db_session, "Test Driver", "TST", None, None)

        driver = db_session.execute(
            select(DimDriver).where(DimDriver.full_name == "Test Driver")
        ).scalar_one()
        assert driver.abbreviation == "TST"


class TestGetOrCreateTeam:
    """Test team dimension upsert logic."""

    def test_create_new_team(self, db_session):
        from src.etl_engine import get_or_create_team

        team_id = get_or_create_team(db_session, "Ferrari", "E80020")
        assert team_id is not None
        assert team_id > 0

        team = db_session.execute(
            select(DimTeam).where(DimTeam.team_name == "Ferrari")
        ).scalar_one()
        assert team.team_color == "#E80020"

    def test_normalizes_team_name(self, db_session):
        from src.etl_engine import get_or_create_team

        id1 = get_or_create_team(db_session, "Renault", "FFD700")
        # Renault normalizes to Alpine
        team = db_session.execute(
            select(DimTeam).where(DimTeam.team_name == "Alpine")
        ).scalar_one()
        assert team is not None
        assert id1 == team.team_id

    def test_get_existing_team(self, db_session):
        from src.etl_engine import get_or_create_team

        id1 = get_or_create_team(db_session, "McLaren", "FF8000")
        id2 = get_or_create_team(db_session, "McLaren", "FF8000")
        assert id1 == id2


class TestGetOrCreateCircuit:
    """Test circuit dimension upsert logic."""

    def test_create_new_circuit(self, db_session):
        from src.etl_engine import get_or_create_circuit

        cid = get_or_create_circuit(db_session, "Silverstone Circuit", "UK", "Silverstone")
        assert cid is not None

        circuit = db_session.execute(
            select(DimCircuit).where(DimCircuit.circuit_name == "Silverstone Circuit")
        ).scalar_one()
        assert circuit.country == "UK"

    def test_get_existing_circuit(self, db_session):
        from src.etl_engine import get_or_create_circuit

        id1 = get_or_create_circuit(db_session, "Monaco", "Monaco", "Monte Carlo")
        id2 = get_or_create_circuit(db_session, "Monaco", "Monaco", "Monte Carlo")
        assert id1 == id2
