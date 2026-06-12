"""Rule-based signal generation and text reporting."""

from __future__ import annotations

import pandas as pd

from .fibonacci import SwingAnalysis, nearest_level


def _fmt(value: float) -> str:
    return f"{value:,.2f}"


def analyze_latest(df: pd.DataFrame, swing: SwingAnalysis, levels: dict[str, dict[str, float]]) -> dict[str, object]:
    """Analyze the latest bar and produce trading-plan suggestions."""
    latest = df.iloc[-1]
    previous = df.iloc[-2] if len(df) >= 2 else latest
    close = float(latest["Close"])
    label, level_value, distance = nearest_level(close, levels)
    tolerance = max(close * 0.015, 0.01)

    retracement_values = sorted(levels["retracements"].items(), key=lambda item: item[1])
    extension_values = sorted(levels["extensions"].items(), key=lambda item: item[1])
    supports = [(name, value) for name, value in retracement_values if value <= close]
    resistances = [(name, value) for name, value in retracement_values + extension_values if value >= close]
    support = supports[-1] if supports else min(retracement_values, key=lambda item: item[1])
    resistance = resistances[0] if resistances else max(extension_values, key=lambda item: item[1])

    rsi = float(latest["RSI"])
    macd_hist = float(latest["MACD_hist"])
    kd_hot = float(latest["K"]) > 80 and float(latest["D"]) > 80
    ma_bullish = close >= float(latest["MA20"]) >= float(latest["MA60"])
    volume_expanded = float(latest["Volume"]) >= float(latest["Volume_MA20"]) * 1.2
    macd_turning_up = macd_hist > 0 and macd_hist >= float(previous["MACD_hist"])

    near_support = abs(close - support[1]) <= tolerance
    overheated = rsi >= 72 or kd_hot or close >= max(levels["extensions"].values())
    potential_buy = near_support and (macd_turning_up or ma_bullish) and not overheated
    suitable_chase = ma_bullish and volume_expanded and 55 <= rsi <= 70 and close < resistance[1] * 0.985

    stop_loss = min(float(latest["Low"]), support[1] * 0.97)
    take_profit = resistance[1]
    if take_profit <= close:
        take_profit = min(value for value in levels["extensions"].values() if value >= close) if any(
            value >= close for value in levels["extensions"].values()
        ) else close * 1.08

    status = {
        "latest_close": close,
        "trend": "上升波段" if swing.trend == "up" else "下降波段",
        "nearest_fibonacci": label,
        "nearest_fibonacci_price": level_value,
        "support": {"label": support[0], "price": support[1]},
        "resistance": {"label": resistance[0], "price": resistance[1]},
        "potential_buy": potential_buy,
        "stop_loss": stop_loss,
        "take_profit": take_profit,
        "overheated": overheated,
        "suitable_chase": suitable_chase,
        "risk_reward": (take_profit - close) / max(close - stop_loss, 0.01),
        "notes": [],
    }

    if potential_buy:
        status["notes"].append("價格接近斐波那契支撐，且動能條件改善，可列入潛在買點觀察。")
    else:
        status["notes"].append("目前未同時滿足支撐、趨勢與動能條件，建議等待更明確訊號。")
    if overheated:
        status["notes"].append("RSI/KD 或延伸位置顯示偏過熱，追價風險升高。")
    if suitable_chase:
        status["notes"].append("趨勢、量能與 RSI 條件支持小部位順勢追價；仍須遵守停損。")
    else:
        status["notes"].append("不建議盲目追價，優先等待拉回支撐或突破後回測。")

    return status


def build_text_report(df: pd.DataFrame, swing: SwingAnalysis, levels: dict[str, dict[str, float]], analysis: dict[str, object], backtest: dict[str, object]) -> str:
    """Build a downloadable plain-text analysis report."""
    latest = df.iloc[-1]
    lines = [
        "台股斐波那契分析報告",
        "=" * 28,
        f"資料期間: {df.iloc[0]['Date'].date()} ~ {latest['Date'].date()}",
        f"最新收盤價: {_fmt(float(latest['Close']))}",
        f"波段方向: {analysis['trend']}",
        f"波段低點: {swing.low.date.date()} / {_fmt(swing.low.price)}",
        f"波段高點: {swing.high.date.date()} / {_fmt(swing.high.price)}",
        "",
        "斐波那契回撤:",
    ]
    lines.extend([f"- {label}: {_fmt(value)}" for label, value in levels["retracements"].items()])
    lines.append("斐波那契延伸:")
    lines.extend([f"- {label}: {_fmt(value)}" for label, value in levels["extensions"].items()])
    lines.extend(
        [
            "",
            "交易判斷:",
            f"- 潛在買點: {'是' if analysis['potential_buy'] else '否'}",
            f"- 停損點: {_fmt(float(analysis['stop_loss']))}",
            f"- 停利點: {_fmt(float(analysis['take_profit']))}",
            f"- 支撐: {analysis['support']['label']} / {_fmt(float(analysis['support']['price']))}",
            f"- 壓力: {analysis['resistance']['label']} / {_fmt(float(analysis['resistance']['price']))}",
            f"- 是否過熱: {'是' if analysis['overheated'] else '否'}",
            f"- 是否適合追價: {'是' if analysis['suitable_chase'] else '否'}",
            f"- 風報比: {float(analysis['risk_reward']):.2f}",
            "",
            "理由:",
        ]
    )
    lines.extend([f"- {note}" for note in analysis["notes"]])
    lines.extend(
        [
            "",
            "簡易回測:",
            f"- 總報酬: {backtest['total_return_pct']:.2f}%",
            f"- 勝率: {backtest['win_rate_pct']:.2f}%",
            f"- 最大回撤: {backtest['max_drawdown_pct']:.2f}%",
            f"- 交易次數: {backtest['trade_count']}",
            "",
            "免責聲明: 本系統為技術分析與回測範例，不構成投資建議。",
        ]
    )
    return "\n".join(lines)
