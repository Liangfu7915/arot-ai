from __future__ import annotations

from modules.indicators import add_indicators


def test_add_indicators_creates_required_columns(sample_prices) -> None:
    df = add_indicators(sample_prices)
    for column in ["MA5", "MA10", "MA20", "MA60", "RSI", "MACD", "MACD_signal", "MACD_hist", "K", "D", "Volume_MA5", "Volume_MA20"]:
        assert column in df.columns
    assert df["RSI"].between(0, 100).all()
    assert df["K"].between(0, 100).all()
    assert df["D"].between(0, 100).all()
