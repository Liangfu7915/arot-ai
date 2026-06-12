"""Technical indicators used by the Fibonacci analysis workflow."""

from __future__ import annotations

import numpy as np
import pandas as pd

MA_WINDOWS = (5, 10, 20, 60)


def calculate_rsi(close: pd.Series, period: int = 14) -> pd.Series:
    """Calculate Wilder-style RSI."""
    delta = close.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
    rs = avg_gain / avg_loss.replace(0, np.nan)
    rsi = 100 - (100 / (1 + rs))
    return rsi.fillna(50).clip(0, 100)


def calculate_macd(close: pd.Series) -> pd.DataFrame:
    """Calculate MACD DIF, signal, and histogram."""
    ema12 = close.ewm(span=12, adjust=False).mean()
    ema26 = close.ewm(span=26, adjust=False).mean()
    macd = ema12 - ema26
    signal = macd.ewm(span=9, adjust=False).mean()
    hist = macd - signal
    return pd.DataFrame({"MACD": macd, "MACD_signal": signal, "MACD_hist": hist})


def calculate_kd(df: pd.DataFrame, period: int = 9) -> pd.DataFrame:
    """Calculate stochastic K/D lines."""
    low_min = df["Low"].rolling(period, min_periods=1).min()
    high_max = df["High"].rolling(period, min_periods=1).max()
    rsv = ((df["Close"] - low_min) / (high_max - low_min).replace(0, np.nan) * 100).fillna(50)
    k = rsv.ewm(alpha=1 / 3, adjust=False).mean()
    d = k.ewm(alpha=1 / 3, adjust=False).mean()
    return pd.DataFrame({"K": k.clip(0, 100), "D": d.clip(0, 100)})


def add_indicators(df: pd.DataFrame) -> pd.DataFrame:
    """Add MA, RSI, MACD, KD, and volume-average columns."""
    out = df.copy()
    for window in MA_WINDOWS:
        out[f"MA{window}"] = out["Close"].rolling(window, min_periods=1).mean()

    out["RSI"] = calculate_rsi(out["Close"])
    out = pd.concat([out, calculate_macd(out["Close"]), calculate_kd(out)], axis=1)
    out["Volume_MA5"] = out["Volume"].rolling(5, min_periods=1).mean()
    out["Volume_MA20"] = out["Volume"].rolling(20, min_periods=1).mean()
    return out
