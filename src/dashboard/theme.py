"""
F1 Dashboard Theme System
==========================
Team-specific color palettes, tyre compound colors, and dynamic CSS injection.
Supports light and dark modes.
"""

from __future__ import annotations

import streamlit as st

# ---------------------------------------------------------------------------
# Theme state helpers
# ---------------------------------------------------------------------------

def is_dark_mode() -> bool:
    """Return True if the app is in dark mode."""
    return st.session_state.get("theme_mode", "dark") == "dark"


# ---------------------------------------------------------------------------
# F1 brand palette (base theme)
# ---------------------------------------------------------------------------
F1_RED = "#E10600"
F1_BLACK = "#0F1117"
F1_WHITE = "#FFFFFF"
F1_GRAY = "#38383F"
F1_LIGHT_GRAY = "#B0B0B8"

# Light mode equivalents
LIGHT_BG = "#F5F5F7"
LIGHT_CARD_BG = "#FFFFFF"
LIGHT_SIDEBAR_BG = "#EAEAEE"
LIGHT_TEXT = "#1A1A2E"
LIGHT_SUBTEXT = "#555566"
LIGHT_BORDER = "#D0D0D8"
LIGHT_GRID = "#E0E0E8"
LIGHT_PLOT_BG = "#FAFAFE"

# ---------------------------------------------------------------------------
# Team palettes  {team_name: (primary, secondary, accent)}
# Keys must match canonical names from transformations.normalize_team_name
# ---------------------------------------------------------------------------
TEAM_COLORS: dict[str, dict[str, str]] = {
    "Red Bull Racing": {
        "primary": "#3671C6",
        "secondary": "#1B1F27",
        "accent": "#FFD700",
        "logo_emoji": "🐂",
    },
    "Ferrari": {
        "primary": "#E80020",
        "secondary": "#FFEB3B",
        "accent": "#FFFFFF",
        "logo_emoji": "🐎",
    },
    "Mercedes": {
        "primary": "#27F4D2",
        "secondary": "#000000",
        "accent": "#AAAAAA",
        "logo_emoji": "⭐",
    },
    "McLaren": {
        "primary": "#FF8000",
        "secondary": "#47C7FC",
        "accent": "#FFFFFF",
        "logo_emoji": "🟠",
    },
    "Aston Martin": {
        "primary": "#229971",
        "secondary": "#CEDC00",
        "accent": "#FFFFFF",
        "logo_emoji": "🟢",
    },
    "Alpine": {
        "primary": "#FF87BC",
        "secondary": "#0093CC",
        "accent": "#FFFFFF",
        "logo_emoji": "🗼",
    },
    "Williams": {
        "primary": "#64C4FF",
        "secondary": "#041E42",
        "accent": "#FFFFFF",
        "logo_emoji": "🔵",
    },
    "RB": {
        "primary": "#6692FF",
        "secondary": "#1B3D73",
        "accent": "#FFFFFF",
        "logo_emoji": "🔷",
    },
    "Kick Sauber": {
        "primary": "#52E252",
        "secondary": "#000000",
        "accent": "#FFFFFF",
        "logo_emoji": "💚",
    },
    "Haas": {
        "primary": "#B6BABD",
        "secondary": "#B6181C",
        "accent": "#FFFFFF",
        "logo_emoji": "🇺🇸",
    },
}

DEFAULT_TEAM_PALETTE = {
    "primary": F1_RED,
    "secondary": F1_BLACK,
    "accent": F1_WHITE,
    "logo_emoji": "🏎",
}

# ---------------------------------------------------------------------------
# Tyre compound colors (official F1 style)
# ---------------------------------------------------------------------------
COMPOUND_COLORS: dict[str, str] = {
    "SOFT": "#FF3333",
    "MEDIUM": "#FFD700",
    "HARD": "#F0F0EC",
    "INTERMEDIATE": "#43B02A",
    "WET": "#0072C6",
    "UNKNOWN": "#888888",
}

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def get_team_palette(team_name: str | None) -> dict[str, str]:
    """Return the color palette for a given team, falling back to F1 default."""
    if team_name is None:
        return DEFAULT_TEAM_PALETTE
    return TEAM_COLORS.get(team_name, DEFAULT_TEAM_PALETTE)


def get_team_color(team_name: str) -> str:
    """Return the primary color for a team."""
    return get_team_palette(team_name)["primary"]


def get_compound_color(compound: str | None) -> str:
    """Return the color for a tyre compound."""
    if compound is None:
        return COMPOUND_COLORS["UNKNOWN"]
    return COMPOUND_COLORS.get(compound.upper(), COMPOUND_COLORS["UNKNOWN"])


# ---------------------------------------------------------------------------
# Dynamic CSS injection
# ---------------------------------------------------------------------------

def _theme_vars() -> dict[str, str]:
    """Return CSS variable values based on current theme mode."""
    if is_dark_mode():
        return {
            "bg": F1_BLACK,
            "sidebar_bg": "#15151E",
            "card_bg": "linear-gradient(135deg, #1A1A2E 0%, #16213E 100%)",
            "card_border": F1_GRAY,
            "text": F1_WHITE,
            "subtext": F1_LIGHT_GRAY,
            "tab_text": F1_LIGHT_GRAY,
            "border": F1_GRAY,
            "grid": "#2A2A3E",
            "plot_bg": "#1A1A2E",
            "paper_bg": "rgba(0,0,0,0)",
            "hr_color": F1_GRAY,
        }
    return {
        "bg": LIGHT_BG,
        "sidebar_bg": LIGHT_SIDEBAR_BG,
        "card_bg": f"linear-gradient(135deg, {LIGHT_CARD_BG} 0%, #F0F0F8 100%)",
        "card_border": LIGHT_BORDER,
        "text": LIGHT_TEXT,
        "subtext": LIGHT_SUBTEXT,
        "tab_text": LIGHT_SUBTEXT,
        "border": LIGHT_BORDER,
        "grid": LIGHT_GRID,
        "plot_bg": LIGHT_PLOT_BG,
        "paper_bg": "rgba(0,0,0,0)",
        "hr_color": LIGHT_BORDER,
    }


def get_theme_vars() -> dict[str, str]:
    """Public accessor for current theme variables."""
    return _theme_vars()


def inject_base_css() -> None:
    """Inject the base F1-themed CSS into the Streamlit app."""
    tv = _theme_vars()
    st.markdown(
        f"""
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800;900&display=swap');

        /* ---------- Global ---------- */
        .stApp {{
            background-color: {tv["bg"]};
            font-family: 'Inter', sans-serif;
        }}

        /* ---------- Sidebar ---------- */
        section[data-testid="stSidebar"] {{
            background-color: {tv["sidebar_bg"]};
            border-right: 1px solid {tv["border"]};
        }}
        section[data-testid="stSidebar"] .stMarkdown h1,
        section[data-testid="stSidebar"] .stMarkdown h2,
        section[data-testid="stSidebar"] .stMarkdown h3 {{
            color: {tv["text"]};
        }}

        /* ---------- Headers ---------- */
        h1, h2, h3 {{
            font-family: 'Inter', sans-serif;
            font-weight: 800;
            letter-spacing: -0.02em;
            color: {tv["text"]};
        }}

        /* ---------- Metric cards ---------- */
        div[data-testid="stMetric"] {{
            background: {tv["card_bg"]};
            border: 1px solid {tv["card_border"]};
            border-radius: 12px;
            padding: 16px 20px;
        }}
        div[data-testid="stMetric"] label {{
            color: {tv["subtext"]} !important;
            font-size: 0.85rem !important;
            font-weight: 500 !important;
            text-transform: uppercase;
            letter-spacing: 0.05em;
        }}
        div[data-testid="stMetric"] [data-testid="stMetricValue"] {{
            font-size: 1.8rem !important;
            font-weight: 800 !important;
            color: {tv["text"]} !important;
        }}

        /* ---------- Tabs ---------- */
        .stTabs [data-baseweb="tab-list"] {{
            gap: 8px;
        }}
        .stTabs [data-baseweb="tab"] {{
            background: transparent;
            border-radius: 8px;
            padding: 8px 16px;
            color: {tv["tab_text"]};
            font-weight: 600;
        }}
        .stTabs [aria-selected="true"] {{
            background: {F1_RED};
            color: white !important;
        }}

        /* ---------- Tables / DataFrames ---------- */
        .stDataFrame {{
            border-radius: 8px;
            overflow: hidden;
        }}

        /* ---------- Selectbox / Inputs ---------- */
        div[data-baseweb="select"] {{
            border-radius: 8px;
        }}
        div[data-baseweb="select"] > div,
        div[data-baseweb="popover"] > div {{
            background-color: {tv["sidebar_bg"]} !important;
            color: {tv["text"]} !important;
        }}
        div[data-baseweb="input"] > div {{
            background-color: {tv["sidebar_bg"]} !important;
            color: {tv["text"]} !important;
        }}

        /* ---------- Multiselect tags ---------- */
        span[data-baseweb="tag"] {{
            background-color: {tv["card_border"]} !important;
            color: {tv["text"]} !important;
        }}

        /* ---------- Buttons ---------- */
        .stButton > button {{
            color: {tv["text"]} !important;
            border-color: {tv["border"]} !important;
        }}

        /* ---------- Sidebar labels ---------- */
        section[data-testid="stSidebar"] label,
        section[data-testid="stSidebar"] .stMarkdown p,
        section[data-testid="stSidebar"] span {{
            color: {tv["text"]} !important;
        }}

        /* ---------- Radio / Checkbox ---------- */
        .stRadio label, .stCheckbox label, .stMultiSelect label {{
            color: {tv["text"]} !important;
        }}

        /* ---------- Expander ---------- */
        details[data-testid="stExpander"] {{
            background-color: {tv["sidebar_bg"]};
            border-color: {tv["border"]};
        }}

        /* ---------- Info / Warning / Error boxes ---------- */
        div[data-testid="stAlert"] p {{
            color: inherit !important;
        }}

        /* ---------- Divider ---------- */
        hr {{
            border-color: {tv["hr_color"]};
            opacity: 0.5;
        }}

        /* ---------- General text ---------- */
        .stMarkdown p, .stMarkdown li, .stMarkdown span {{
            color: {tv["text"]};
        }}
        label {{
            color: {tv["subtext"]} !important;
        }}

        /* ---------- Plotly modebar (chart toolbar) ---------- */
        .modebar {{
            background: transparent !important;
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def inject_team_accent_css(team_name: str | None) -> None:
    """Override accent colors based on the selected team."""
    palette = get_team_palette(team_name)
    primary = palette["primary"]
    secondary = palette["secondary"]
    st.markdown(
        f"""
        <style>
        /* Team accent overrides */
        .stTabs [aria-selected="true"] {{
            background: {primary} !important;
        }}
        div[data-testid="stMetric"] {{
            border-left: 4px solid {primary};
        }}
        h1 {{
            color: {primary} !important;
        }}
        h2, h3 {{
            color: {primary} !important;
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


# ---------------------------------------------------------------------------
# Reusable HTML blocks
# ---------------------------------------------------------------------------

def team_header_html(team_name: str) -> str:
    """Return an HTML block for a team header with colored badge."""
    palette = get_team_palette(team_name)
    emoji = palette.get("logo_emoji", "🏎")
    return (
        f'<div style="display:flex;align-items:center;gap:12px;margin-bottom:8px;">'
        f'<span style="font-size:2.2rem;">{emoji}</span>'
        f'<span style="font-size:1.6rem;font-weight:800;color:{palette["primary"]};">'
        f'{team_name}</span>'
        f'</div>'
    )


def colored_badge(text: str, color: str) -> str:
    """Small colored badge for inline use."""
    return (
        f'<span style="background:{color};color:#fff;padding:2px 10px;'
        f'border-radius:4px;font-size:0.8rem;font-weight:700;">{text}</span>'
    )
