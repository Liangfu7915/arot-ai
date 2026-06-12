"""Simple long-only backtester for Fibonacci/indicator signals."""

from __future__ import annotations

import pandas as pd


def run_backtest(df: pd.DataFrame, initial_cash: float = 100_000.0) -> dict[str, object]:
    """Run a deterministic long-only backtest based on indicator rules.

    Entry: close is above MA20, RSI is between 45 and 70, and MACD histogram is positive.
    Exit: close crosses below MA20, RSI overheats above 75, or stop/take-profit is reached.
    """
    cash = float(initial_cash)
    equity_curve: list[float] = []
    trades: list[dict[str, object]] = []
    position = 0.0
    entry_price = 0.0
    entry_date = None
    stop_loss = 0.0
    take_profit = 0.0

    for _, row in df.iterrows():
        close = float(row["Close"])
        date = row["Date"]
        if position == 0:
            can_enter = close > float(row["MA20"]) and 45 <= float(row["RSI"]) <= 70 and float(row["MACD_hist"]) > 0
            if can_enter:
                position = cash / close
                entry_price = close
                entry_date = date
                stop_loss = close * 0.93
                take_profit = close * 1.12
                cash = 0.0
        else:
            exit_reason = None
            if float(row["Low"]) <= stop_loss:
                close = stop_loss
                exit_reason = "停損"
            elif float(row["High"]) >= take_profit:
                close = take_profit
                exit_reason = "停利"
            elif float(row["Close"]) < float(row["MA20"]):
                exit_reason = "跌破MA20"
            elif float(row["RSI"]) > 75:
                exit_reason = "過熱出場"

            if exit_reason:
                cash = position * close
                ret_pct = (close - entry_price) / entry_price * 100
                trades.append(
                    {
                        "entry_date": entry_date,
                        "entry_price": entry_price,
                        "exit_date": date,
                        "exit_price": close,
                        "return_pct": ret_pct,
                        "reason": exit_reason,
                    }
                )
                position = 0.0
                entry_price = 0.0
                entry_date = None

        equity_curve.append(cash if position == 0 else position * float(row["Close"]))

    if position > 0:
        last = df.iloc[-1]
        close = float(last["Close"])
        cash = position * close
        trades.append(
            {
                "entry_date": entry_date,
                "entry_price": entry_price,
                "exit_date": last["Date"],
                "exit_price": close,
                "return_pct": (close - entry_price) / entry_price * 100,
                "reason": "期末平倉",
            }
        )
        equity_curve[-1] = cash

    equity = pd.Series(equity_curve, dtype=float)
    running_max = equity.cummax()
    drawdown = (equity - running_max) / running_max * 100
    trade_df = pd.DataFrame(trades)
    win_rate = float((trade_df["return_pct"] > 0).mean() * 100) if not trade_df.empty else 0.0

    return {
        "total_return_pct": (cash - initial_cash) / initial_cash * 100,
        "win_rate_pct": win_rate,
        "max_drawdown_pct": float(drawdown.min()) if not drawdown.empty else 0.0,
        "trade_count": len(trades),
        "trades": trade_df,
        "equity_curve": equity,
    }
