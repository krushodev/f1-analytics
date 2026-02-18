import pandas as pd
import numpy as np

# ---------------------------------------------------------------------------
# Team name normalization mapping
# Maps historical team names to their current/canonical name.
# ---------------------------------------------------------------------------
TEAM_NAME_MAP: dict[str, str] = {
    # Alpine lineage
    "Renault": "Alpine",
    "Alpine F1 Team": "Alpine",
    # AlphaTauri / RB lineage
    "Toro Rosso": "AlphaTauri",
    "AlphaTauri": "RB",
    "Scuderia AlphaTauri": "RB",
    "Scuderia AlphaTauri Honda": "RB",
    # Alfa Romeo / Kick Sauber lineage
    "Sauber": "Kick Sauber",
    "Alfa Romeo": "Kick Sauber",
    "Alfa Romeo Racing": "Kick Sauber",
    # Aston Martin lineage
    "Racing Point": "Aston Martin",
    "Force India": "Aston Martin",
    # Standardize common variations
    "Haas F1 Team": "Haas",
    "McLaren": "McLaren",
    "Red Bull Racing": "Red Bull Racing",
    "Mercedes": "Mercedes",
    "Ferrari": "Ferrari",
    "Williams": "Williams",
}


def normalize_team_name(name: str | None) -> str:
    """Return the canonical team name, or the original if no mapping exists."""
    if name is None:
        return "Unknown"
    cleaned = name.strip()
    return TEAM_NAME_MAP.get(cleaned, cleaned)


def timedelta_to_seconds(td) -> float | None:
    """Convert a pandas Timedelta / datetime.timedelta to total seconds (float).

    Returns None for NaT / None / NaN values.
    """
    if td is None:
        return None
    try:
        if pd.isna(td):
            return None
    except (ValueError, TypeError):
        pass
    if isinstance(td, pd.Timedelta):
        return td.total_seconds()
    try:
        return td.total_seconds()
    except (AttributeError, TypeError):
        return None


def clean_position(value) -> int | None:
    """Convert a position value to int, returning None for non-finishers."""
    if value is None or (isinstance(value, float) and np.isnan(value)):
        return None
    try:
        pos = int(value)
        return pos if pos > 0 else None
    except (ValueError, TypeError):
        return None


def clean_points(value) -> float:
    """Ensure points is a valid float, defaulting to 0.0."""
    if value is None or (isinstance(value, float) and np.isnan(value)):
        return 0.0
    try:
        return float(value)
    except (ValueError, TypeError):
        return 0.0
