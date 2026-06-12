from __future__ import annotations

from modules.fibonacci import calculate_fibonacci_levels, select_latest_swing
from modules.indicators import add_indicators


def test_select_latest_swing_and_fibonacci_levels(sample_prices) -> None:
    df = add_indicators(sample_prices)
    swing = select_latest_swing(df, window=3)
    levels = calculate_fibonacci_levels(swing)

    assert swing.low.price < swing.high.price
    assert set(levels) == {"retracements", "extensions"}
    assert "61.8%" in levels["retracements"]
    assert "161.8%" in levels["extensions"]
    assert len(levels["retracements"]) == 6
    assert len(levels["extensions"]) == 4
