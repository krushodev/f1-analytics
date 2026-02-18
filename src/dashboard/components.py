"""
F1 Dashboard – Reusable UI Components
=======================================
KPI cards, styled tables, chart helpers, and layout utilities.
"""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from src.dashboard.theme import (
    COMPOUND_COLORS,
    F1_BLACK,
    F1_GRAY,
    F1_LIGHT_GRAY,
    F1_RED,
    F1_WHITE,
    get_compound_color,
    get_team_color,
    get_team_palette,
    get_theme_vars,
)

# ---------------------------------------------------------------------------
# Layout helpers
# ---------------------------------------------------------------------------

def page_header(title: str, subtitle: str = "") -> None:
    """Render a page header with optional subtitle."""
    tv = get_theme_vars()
    st.markdown(
        f'<h1 style="margin-bottom:0;color:{tv["text"]};">{title}</h1>',
        unsafe_allow_html=True,
    )
    if subtitle:
        st.markdown(
            f'<p style="color:{tv["subtext"]};font-size:1.05rem;margin-top:4px;">{subtitle}</p>',
            unsafe_allow_html=True,
        )
    st.markdown("---")


def section_header(title: str) -> None:
    """Small section divider."""
    tv = get_theme_vars()
    st.markdown(
        f'<h3 style="color:{tv["text"]};margin-top:24px;">{title}</h3>',
        unsafe_allow_html=True,
    )


# ---------------------------------------------------------------------------
# KPI row
# ---------------------------------------------------------------------------

def kpi_row(metrics: list[dict]) -> None:
    """Display a row of KPI cards.

    Each dict: {"label": str, "value": str|int|float, "delta": str|None}
    """
    cols = st.columns(len(metrics))
    for col, m in zip(cols, metrics):
        with col:
            st.metric(
                label=m["label"],
                value=m["value"],
                delta=m.get("delta"),
            )


# ---------------------------------------------------------------------------
# Plotly theme defaults
# ---------------------------------------------------------------------------

def f1_layout(fig: go.Figure, title: str = "", height: int = 450) -> go.Figure:
    """Apply the F1 theme to any Plotly figure (light/dark aware)."""
    tv = get_theme_vars()
    fig.update_layout(
        title=dict(text=title, font=dict(size=16, color=tv["text"], family="Inter")),
        paper_bgcolor=tv["paper_bg"],
        plot_bgcolor=tv["plot_bg"],
        font=dict(color=tv["subtext"], family="Inter"),
        height=height,
        margin=dict(l=50, r=20, t=50 if title else 20, b=40),
        legend=dict(
            bgcolor="rgba(0,0,0,0)",
            font=dict(color=tv["text"], size=11),
        ),
        xaxis=dict(gridcolor=tv["grid"], zerolinecolor=tv["grid"]),
        yaxis=dict(gridcolor=tv["grid"], zerolinecolor=tv["grid"]),
    )
    return fig


# ---------------------------------------------------------------------------
# Chart builders
# ---------------------------------------------------------------------------

def points_evolution_chart(
    df: pd.DataFrame,
    x: str = "round",
    y: str = "cumulative_points",
    color: str = "driver",
    color_map: dict | None = None,
    title: str = "Points Evolution",
) -> go.Figure:
    """Line chart of cumulative points across rounds."""
    fig = px.line(
        df, x=x, y=y, color=color,
        color_discrete_map=color_map or {},
        markers=True,
    )
    fig.update_traces(line=dict(width=2.5), marker=dict(size=6))
    return f1_layout(fig, title=title)


def position_chart(
    df: pd.DataFrame,
    x: str = "lap_number",
    y: str = "position",
    color: str = "driver",
    color_map: dict | None = None,
    title: str = "Position Chart",
) -> go.Figure:
    """Position chart (inverted Y axis, lower = better)."""
    fig = px.line(
        df, x=x, y=y, color=color,
        color_discrete_map=color_map or {},
    )
    fig.update_yaxes(autorange="reversed", dtick=1)
    fig.update_traces(line=dict(width=2))
    return f1_layout(fig, title=title, height=500)


def lap_time_distribution(
    df: pd.DataFrame,
    x: str = "driver",
    y: str = "lap_time",
    color: str = "driver",
    color_map: dict | None = None,
    title: str = "Lap Time Distribution",
) -> go.Figure:
    """Box plot of lap times per driver."""
    fig = px.box(
        df, x=x, y=y, color=color,
        color_discrete_map=color_map or {},
    )
    return f1_layout(fig, title=title, height=450)


def tyre_strategy_chart(
    df: pd.DataFrame,
    title: str = "Tyre Strategy",
) -> go.Figure:
    """Horizontal stacked bar chart showing tyre stints per driver."""
    fig = go.Figure()

    drivers = df["driver"].unique()
    for driver in drivers:
        driver_data = df[df["driver"] == driver].sort_values("lap_start")
        for _, stint in driver_data.iterrows():
            compound = stint.get("compound", "UNKNOWN")
            color = get_compound_color(compound)
            fig.add_trace(go.Bar(
                y=[driver],
                x=[stint["stint_length"]],
                orientation="h",
                marker_color=color,
                name=compound,
                showlegend=False,
                hovertemplate=(
                    f"<b>{driver}</b><br>"
                    f"Compound: {compound}<br>"
                    f"Laps: {stint['lap_start']}–{stint['lap_end']}<br>"
                    f"Stint: {stint['stint_length']} laps"
                    "<extra></extra>"
                ),
            ))

    fig.update_layout(barmode="stack")
    fig.update_yaxes(categoryorder="array", categoryarray=list(reversed(drivers)))

    # Add legend entries for compounds used
    compounds_used = df["compound"].dropna().unique()
    for compound in compounds_used:
        fig.add_trace(go.Bar(
            y=[None], x=[0],
            marker_color=get_compound_color(compound),
            name=compound,
            showlegend=True,
        ))

    return f1_layout(fig, title=title, height=max(350, len(drivers) * 30 + 100))


def qualifying_comparison_chart(
    df: pd.DataFrame,
    color_map: dict | None = None,
    title: str = "Qualifying Times",
) -> go.Figure:
    """Grouped bar chart of Q1/Q2/Q3 times."""
    fig = go.Figure()
    for q_col, q_label in [("q1_time", "Q1"), ("q2_time", "Q2"), ("q3_time", "Q3")]:
        if q_col in df.columns:
            fig.add_trace(go.Bar(
                x=df["driver"],
                y=df[q_col],
                name=q_label,
            ))
    fig.update_layout(barmode="group")
    return f1_layout(fig, title=title, height=450)


def radar_chart(
    categories: list[str],
    values_a: list[float],
    values_b: list[float],
    name_a: str = "Driver A",
    name_b: str = "Driver B",
    color_a: str = F1_RED,
    color_b: str = "#3671C6",
    title: str = "",
) -> go.Figure:
    """Radar/spider chart comparing two entities."""
    fig = go.Figure()
    fig.add_trace(go.Scatterpolar(
        r=values_a + [values_a[0]],
        theta=categories + [categories[0]],
        fill="toself",
        name=name_a,
        line_color=color_a,
        fillcolor=f"rgba({int(color_a[1:3],16)},{int(color_a[3:5],16)},{int(color_a[5:7],16)},0.25)",
    ))
    fig.add_trace(go.Scatterpolar(
        r=values_b + [values_b[0]],
        theta=categories + [categories[0]],
        fill="toself",
        name=name_b,
        line_color=color_b,
        fillcolor=f"rgba({int(color_b[1:3],16)},{int(color_b[3:5],16)},{int(color_b[5:7],16)},0.25)",
    ))
    tv = get_theme_vars()
    fig.update_layout(
        polar=dict(
            bgcolor=tv["plot_bg"],
            radialaxis=dict(visible=True, gridcolor=tv["grid"], color=tv["subtext"]),
            angularaxis=dict(gridcolor=tv["grid"], color=tv["text"]),
        ),
    )
    return f1_layout(fig, title=title, height=450)


def sector_heatmap(
    df: pd.DataFrame,
    title: str = "Sector Times Heatmap",
) -> go.Figure:
    """Heatmap of sector times by driver and lap."""
    fig = go.Figure()
    for sector, col in [("S1", "s1_time"), ("S2", "s2_time"), ("S3", "s3_time")]:
        if col not in df.columns:
            continue
        pivot = df.pivot_table(index="driver", columns="lap_number", values=col, aggfunc="first")
        fig.add_trace(go.Heatmap(
            z=pivot.values,
            x=pivot.columns,
            y=pivot.index,
            colorscale=[[0, "#6C3483"], [0.5, "#F4D03F"], [1, "#27AE60"]],
            name=sector,
            visible=(sector == "S1"),
            showscale=True,
            colorbar_title="Seconds",
        ))

    buttons = []
    sector_names = ["S1", "S2", "S3"]
    for i, s in enumerate(sector_names):
        vis = [j == i for j in range(3)]
        buttons.append(dict(label=s, method="update", args=[{"visible": vis}]))

    tv = get_theme_vars()
    fig.update_layout(
        updatemenus=[dict(
            type="buttons", direction="right",
            x=0.5, xanchor="center", y=1.12,
            buttons=buttons,
            bgcolor=tv["card_border"], font=dict(color=tv["text"]),
        )],
    )
    return f1_layout(fig, title=title, height=450)


# ---------------------------------------------------------------------------
# Styled standings table
# ---------------------------------------------------------------------------

def standings_table(df: pd.DataFrame, highlight_col: str | None = None) -> None:
    """Display a styled standings DataFrame."""
    st.dataframe(
        df,
        hide_index=True,
        height=min(400, 35 * len(df) + 38),
    )
