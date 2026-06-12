from __future__ import annotations

from io import StringIO

import pytest

from modules.data_loader import load_price_csv, validate_columns


def test_validate_columns_requires_ohlcv() -> None:
    result = validate_columns(["Date", "Open", "High"])
    assert not result.is_valid
    assert "Low" in result.errors[0]


def test_load_price_csv_sorts_and_casts() -> None:
    csv = StringIO(
        "Date,Open,High,Low,Close,Volume\n"
        "2024-01-03,10,12,9,11,1000\n"
        "2024-01-02,9,11,8,10,900\n"
    )
    df = load_price_csv(csv)
    assert list(df["Close"]) == [10, 11]
    assert str(df["Date"].dtype).startswith("datetime64")


def test_load_price_csv_rejects_missing_columns() -> None:
    with pytest.raises(ValueError):
        load_price_csv(StringIO("Date,Open,Close\n2024-01-01,1,1\n"))
