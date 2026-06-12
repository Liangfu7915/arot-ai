"""CSV loading and validation utilities for Taiwan stock OHLCV data."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

import pandas as pd

REQUIRED_COLUMNS = ["Date", "Open", "High", "Low", "Close", "Volume"]


@dataclass(frozen=True)
class ValidationResult:
    """Result object for input validation."""

    is_valid: bool
    errors: list[str]


def validate_columns(columns: Iterable[str]) -> ValidationResult:
    """Validate that an uploaded CSV contains the required OHLCV columns."""
    existing = set(columns)
    missing = [column for column in REQUIRED_COLUMNS if column not in existing]
    if missing:
        return ValidationResult(False, [f"缺少必要欄位: {', '.join(missing)}"])
    return ValidationResult(True, [])


def load_price_csv(file_or_path) -> pd.DataFrame:
    """Load, validate, type-cast, and sort an OHLCV CSV file."""
    df = pd.read_csv(file_or_path)
    validation = validate_columns(df.columns)
    if not validation.is_valid:
        raise ValueError("; ".join(validation.errors))

    df = df[REQUIRED_COLUMNS].copy()
    df["Date"] = pd.to_datetime(df["Date"], errors="coerce")
    numeric_columns = ["Open", "High", "Low", "Close", "Volume"]
    for column in numeric_columns:
        df[column] = pd.to_numeric(df[column], errors="coerce")

    df = df.dropna(subset=REQUIRED_COLUMNS)
    if df.empty:
        raise ValueError("CSV 沒有可用的有效股價資料。")

    df = df.sort_values("Date").drop_duplicates("Date", keep="last").reset_index(drop=True)
    return df
