from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pandas as pd
import pytest


@pytest.fixture
def sample_prices() -> pd.DataFrame:
    dates = pd.date_range("2024-01-01", periods=90, freq="D")
    close = [100 + i * 0.6 for i in range(30)] + [118 - i * 0.5 for i in range(25)] + [105.5 + i * 0.9 for i in range(35)]
    rows = []
    for date, c in zip(dates, close):
        rows.append(
            {
                "Date": date,
                "Open": c - 0.5,
                "High": c + 1.5,
                "Low": c - 1.5,
                "Close": c,
                "Volume": 1_000_000 + int(c * 1000),
            }
        )
    return pd.DataFrame(rows)
