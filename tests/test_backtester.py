from __future__ import annotations

import pandas as pd

from modules.backtester import run_backtest
from modules.indicators import add_indicators


def test_run_backtest_returns_metrics(sample_prices) -> None:
    df = add_indicators(sample_prices)
    result = run_backtest(df)

    assert {"total_return_pct", "win_rate_pct", "max_drawdown_pct", "trade_count", "trades", "equity_curve"}.issubset(result)
    assert isinstance(result["trades"], pd.DataFrame)
    assert len(result["equity_curve"]) == len(df)
    assert result["trade_count"] >= 0
