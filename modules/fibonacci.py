"""Swing detection and Fibonacci price-level calculations."""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

RETRACEMENT_RATIOS = [0.236, 0.382, 0.5, 0.618, 0.786, 0.886]
EXTENSION_RATIOS = [1.272, 1.618, 2.0, 2.618]


@dataclass(frozen=True)
class SwingPoint:
    """A detected swing high or swing low."""

    index: int
    date: pd.Timestamp
    price: float
    kind: str


@dataclass(frozen=True)
class SwingAnalysis:
    """Latest meaningful swing used for Fibonacci calculations."""

    low: SwingPoint
    high: SwingPoint
    trend: str
    all_swings: list[SwingPoint]


def detect_swing_points(df: pd.DataFrame, window: int = 5) -> list[SwingPoint]:
    """Detect local highs and lows using a centered rolling window."""
    if len(df) < 3:
        return []

    window = max(1, int(window))
    points: list[SwingPoint] = []
    for idx in range(window, len(df) - window):
        local = df.iloc[idx - window : idx + window + 1]
        row = df.iloc[idx]
        if row["High"] == local["High"].max():
            points.append(SwingPoint(idx, row["Date"], float(row["High"]), "high"))
        if row["Low"] == local["Low"].min():
            points.append(SwingPoint(idx, row["Date"], float(row["Low"]), "low"))

    if not points and len(df) >= 2:
        low_idx = int(df["Low"].idxmin())
        high_idx = int(df["High"].idxmax())
        points = [
            SwingPoint(low_idx, df.loc[low_idx, "Date"], float(df.loc[low_idx, "Low"]), "low"),
            SwingPoint(high_idx, df.loc[high_idx, "Date"], float(df.loc[high_idx, "High"]), "high"),
        ]

    return sorted(points, key=lambda point: (point.index, point.kind))


def select_latest_swing(df: pd.DataFrame, window: int = 5) -> SwingAnalysis:
    """Select the most recent low-high or high-low pair for Fibonacci analysis."""
    points = detect_swing_points(df, window)
    if len(points) >= 2:
        for later in reversed(points):
            for earlier in reversed(points[: points.index(later)]):
                if later.kind != earlier.kind:
                    trend = "up" if earlier.kind == "low" and later.kind == "high" else "down"
                    low = earlier if earlier.kind == "low" else later
                    high = earlier if earlier.kind == "high" else later
                    return SwingAnalysis(low=low, high=high, trend=trend, all_swings=points)

    low_idx = int(df["Low"].idxmin())
    high_idx = int(df["High"].idxmax())
    low = SwingPoint(low_idx, df.loc[low_idx, "Date"], float(df.loc[low_idx, "Low"]), "low")
    high = SwingPoint(high_idx, df.loc[high_idx, "Date"], float(df.loc[high_idx, "High"]), "high")
    trend = "up" if low_idx < high_idx else "down"
    return SwingAnalysis(low=low, high=high, trend=trend, all_swings=points)


def calculate_fibonacci_levels(swing: SwingAnalysis) -> dict[str, dict[str, float]]:
    """Calculate retracement and extension levels from a selected swing."""
    low = swing.low.price
    high = swing.high.price
    price_range = high - low

    if price_range <= 0:
        raise ValueError("波段高低點無法計算斐波那契價位。")

    if swing.trend == "up":
        retracements = {f"{ratio * 100:.1f}%": high - price_range * ratio for ratio in RETRACEMENT_RATIOS}
        extensions = {f"{ratio * 100:.1f}%": low + price_range * ratio for ratio in EXTENSION_RATIOS}
    else:
        retracements = {f"{ratio * 100:.1f}%": low + price_range * ratio for ratio in RETRACEMENT_RATIOS}
        extensions = {f"{ratio * 100:.1f}%": high - price_range * ratio for ratio in EXTENSION_RATIOS}

    return {"retracements": retracements, "extensions": extensions}


def nearest_level(price: float, levels: dict[str, dict[str, float]]) -> tuple[str, float, float]:
    """Return the closest Fibonacci level to a price."""
    flat = {f"{group} {label}": value for group, values in levels.items() for label, value in values.items()}
    label, value = min(flat.items(), key=lambda item: abs(item[1] - price))
    return label, value, abs(price - value)
