"""
Tests for src.transformations module.
"""

import numpy as np
import pandas as pd
import pytest

from src.transformations import (
    clean_points,
    clean_position,
    normalize_team_name,
    timedelta_to_seconds,
)


# ---------------------------------------------------------------------------
# normalize_team_name
# ---------------------------------------------------------------------------

class TestNormalizeTeamName:
    def test_known_mapping(self):
        assert normalize_team_name("Renault") == "Alpine"
        assert normalize_team_name("Toro Rosso") == "AlphaTauri"
        assert normalize_team_name("Alfa Romeo") == "Kick Sauber"
        assert normalize_team_name("Racing Point") == "Aston Martin"
        assert normalize_team_name("Haas F1 Team") == "Haas"

    def test_already_canonical(self):
        assert normalize_team_name("Ferrari") == "Ferrari"
        assert normalize_team_name("McLaren") == "McLaren"
        assert normalize_team_name("Mercedes") == "Mercedes"

    def test_unknown_team(self):
        assert normalize_team_name("SomeNewTeam") == "SomeNewTeam"

    def test_none_input(self):
        assert normalize_team_name(None) == "Unknown"

    def test_whitespace_handling(self):
        assert normalize_team_name("  Renault  ") == "Alpine"


# ---------------------------------------------------------------------------
# timedelta_to_seconds
# ---------------------------------------------------------------------------

class TestTimedeltaToSeconds:
    def test_pandas_timedelta(self):
        td = pd.Timedelta("0 days 00:01:36.296000")
        result = timedelta_to_seconds(td)
        assert result == pytest.approx(96.296, abs=0.001)

    def test_short_timedelta(self):
        td = pd.Timedelta("0 days 00:00:25.123000")
        result = timedelta_to_seconds(td)
        assert result == pytest.approx(25.123, abs=0.001)

    def test_none_returns_none(self):
        assert timedelta_to_seconds(None) is None

    def test_nat_returns_none(self):
        assert timedelta_to_seconds(pd.NaT) is None

    def test_python_timedelta(self):
        from datetime import timedelta
        td = timedelta(minutes=1, seconds=30, milliseconds=500)
        result = timedelta_to_seconds(td)
        assert result == pytest.approx(90.5, abs=0.001)


# ---------------------------------------------------------------------------
# clean_position
# ---------------------------------------------------------------------------

class TestCleanPosition:
    def test_valid_int(self):
        assert clean_position(1) == 1
        assert clean_position(20) == 20

    def test_valid_float(self):
        assert clean_position(2.0) == 2

    def test_none(self):
        assert clean_position(None) is None

    def test_nan(self):
        assert clean_position(float("nan")) is None

    def test_zero(self):
        assert clean_position(0) is None

    def test_negative(self):
        assert clean_position(-1) is None

    def test_string_invalid(self):
        assert clean_position("DNF") is None


# ---------------------------------------------------------------------------
# clean_points
# ---------------------------------------------------------------------------

class TestCleanPoints:
    def test_valid_int(self):
        assert clean_points(25) == 25.0

    def test_valid_float(self):
        assert clean_points(18.5) == 18.5

    def test_none(self):
        assert clean_points(None) == 0.0

    def test_nan(self):
        assert clean_points(float("nan")) == 0.0

    def test_string_number(self):
        assert clean_points("15") == 15.0

    def test_zero(self):
        assert clean_points(0) == 0.0
