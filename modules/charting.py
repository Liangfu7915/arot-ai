"""Plotly chart builders for the Streamlit app."""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from .fibonacci import SwingAnalysis


def create_price_chart(df: pd.DataFrame, swing: SwingAnalysis, levels: dict[str, dict[str, float]], trades: pd.DataFrame | None = None) -> go.Figure:
    """Create a candlestick chart with MA, Fibonacci, volume, and trade markers."""
    fig = make_subplots(
        rows=2,
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.03,
        row_heights=[0.72, 0.28],
        specs=[[{"secondary_y": False}], [{"secondary_y": False}]],
    )

    fig.add_trace(
        go.Candlestick(
            x=df["Date"], open=df["Open"], high=df["High"], low=df["Low"], close=df["Close"], name="K線"
        ),
        row=1,
        col=1,
    )
    for ma in ["MA5", "MA10", "MA20", "MA60"]:
        if ma in df:
            fig.add_trace(go.Scatter(x=df["Date"], y=df[ma], mode="lines", name=ma, line={"width": 1.2}), row=1, col=1)

    colors = {"retracements": "rgba(33, 150, 243, 0.7)", "extensions": "rgba(255, 152, 0, 0.75)"}
    for group, group_levels in levels.items():
        for label, value in group_levels.items():
            fig.add_hline(
                y=value,
                line_dash="dot",
                line_color=colors[group],
                annotation_text=f"{label} {value:.2f}",
                annotation_position="right",
                row=1,
                col=1,
            )

    fig.add_trace(
        go.Scatter(
            x=[swing.low.date, swing.high.date],
            y=[swing.low.price, swing.high.price],
            mode="markers+lines",
            name="偵測波段",
            marker={"size": 10, "color": "purple"},
        ),
        row=1,
        col=1,
    )

    if trades is not None and not trades.empty:
        fig.add_trace(
            go.Scatter(
                x=trades["entry_date"],
                y=trades["entry_price"],
                mode="markers",
                name="買點",
                marker={"symbol": "triangle-up", "size": 12, "color": "green"},
            ),
            row=1,
            col=1,
        )
        fig.add_trace(
            go.Scatter(
                x=trades["exit_date"],
                y=trades["exit_price"],
                mode="markers",
                name="賣點/停利停損",
                marker={"symbol": "triangle-down", "size": 12, "color": "red"},
            ),
            row=1,
            col=1,
        )

    fig.add_trace(go.Bar(x=df["Date"], y=df["Volume"], name="成交量", marker_color="rgba(120,120,120,0.5)"), row=2, col=1)
    fig.add_trace(go.Scatter(x=df["Date"], y=df["Volume_MA20"], mode="lines", name="20日均量"), row=2, col=1)

    fig.update_layout(
        title="台股 K 線與斐波那契分析",
        xaxis_rangeslider_visible=False,
        height=780,
        legend={"orientation": "h", "yanchor": "bottom", "y": 1.02, "xanchor": "right", "x": 1},
        margin={"l": 30, "r": 30, "t": 80, "b": 30},
    )
    return fig
