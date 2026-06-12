"""Streamlit MVP for Taiwan stock Fibonacci analysis."""

from __future__ import annotations

from io import StringIO

import pandas as pd
import streamlit as st

from modules.backtester import run_backtest
from modules.charting import create_price_chart
from modules.data_loader import load_price_csv
from modules.fibonacci import calculate_fibonacci_levels, select_latest_swing
from modules.indicators import add_indicators
from modules.signals import analyze_latest, build_text_report

st.set_page_config(page_title="台股斐波那契分析系統", page_icon="📈", layout="wide")

SAMPLE_CSV = """Date,Open,High,Low,Close,Volume
2024-01-02,100,103,99,102,1000000
2024-01-03,102,106,101,105,1200000
2024-01-04,105,108,103,104,980000
2024-01-05,104,110,103,109,1300000
2024-01-08,109,112,107,111,1500000
2024-01-09,111,113,108,109,1250000
2024-01-10,109,111,105,106,1400000
2024-01-11,106,107,101,102,1600000
2024-01-12,102,104,99,103,1100000
2024-01-15,103,108,102,107,1450000
2024-01-16,107,112,106,111,1700000
2024-01-17,111,116,110,115,1900000
2024-01-18,115,118,113,117,2100000
2024-01-19,117,119,114,116,1850000
2024-01-22,116,121,115,120,2300000
2024-01-23,120,124,119,123,2500000
2024-01-24,123,125,120,121,2200000
2024-01-25,121,122,117,118,2000000
2024-01-26,118,120,115,119,1700000
2024-01-29,119,123,118,122,1800000
2024-01-30,122,126,121,125,2400000
2024-01-31,125,128,123,127,2600000
2024-02-01,127,130,125,129,2800000
2024-02-02,129,132,127,131,3000000
2024-02-05,131,133,128,130,2600000
2024-02-06,130,131,126,127,2400000
2024-02-07,127,129,124,128,2100000
2024-02-15,128,134,127,133,3300000
2024-02-16,133,136,132,135,3500000
2024-02-19,135,138,134,137,3600000
"""


def render_metric(label: str, value: str, help_text: str | None = None) -> None:
    """Render one Streamlit metric with optional help text."""
    st.metric(label, value, help=help_text)


def prepare_analysis(raw_df: pd.DataFrame, swing_window: int) -> tuple[pd.DataFrame, object, dict, dict, dict, str]:
    """Run the full analysis pipeline for UI and tests."""
    df = add_indicators(raw_df)
    swing = select_latest_swing(df, window=swing_window)
    levels = calculate_fibonacci_levels(swing)
    analysis = analyze_latest(df, swing, levels)
    backtest = run_backtest(df)
    report = build_text_report(df, swing, levels, analysis, backtest)
    return df, swing, levels, analysis, backtest, report


st.title("📈 台股斐波那契分析系統")
st.caption("上傳 Date, Open, High, Low, Close, Volume 欄位的 CSV，快速產生斐波那契、技術指標、交易判斷與簡易回測。")

with st.sidebar:
    st.header("設定")
    uploaded_file = st.file_uploader("上傳股價 CSV", type=["csv"])
    use_sample = st.toggle("使用內建範例資料", value=uploaded_file is None)
    swing_window = st.slider("波段偵測視窗", min_value=2, max_value=20, value=5, help="數字越大，偵測到的波段越少但越重要。")
    st.download_button("下載範例 CSV", data=SAMPLE_CSV, file_name="sample_tw_stock.csv", mime="text/csv")

try:
    if uploaded_file is not None:
        raw_prices = load_price_csv(uploaded_file)
    elif use_sample:
        raw_prices = load_price_csv(StringIO(SAMPLE_CSV))
    else:
        st.info("請上傳 CSV 或開啟內建範例資料。")
        st.stop()

    prices, swing, fib_levels, latest_analysis, backtest_result, text_report = prepare_analysis(raw_prices, swing_window)
except Exception as exc:  # Streamlit app-level error presentation only.
    st.error(f"資料處理失敗：{exc}")
    st.stop()

latest = prices.iloc[-1]

summary_cols = st.columns(4)
with summary_cols[0]:
    render_metric("最新收盤", f"{latest['Close']:,.2f}", "最新一筆資料的 Close。")
with summary_cols[1]:
    render_metric("波段方向", latest_analysis["trend"])
with summary_cols[2]:
    render_metric("最近斐波那契", f"{latest_analysis['nearest_fibonacci_price']:,.2f}", str(latest_analysis["nearest_fibonacci"]))
with summary_cols[3]:
    render_metric("是否過熱", "是" if latest_analysis["overheated"] else "否")

signal_cols = st.columns(5)
with signal_cols[0]:
    render_metric("潛在買點", "是" if latest_analysis["potential_buy"] else "否")
with signal_cols[1]:
    render_metric("停損點", f"{latest_analysis['stop_loss']:,.2f}")
with signal_cols[2]:
    render_metric("停利點", f"{latest_analysis['take_profit']:,.2f}")
with signal_cols[3]:
    render_metric("風報比", f"{latest_analysis['risk_reward']:.2f}")
with signal_cols[4]:
    render_metric("適合追價", "是" if latest_analysis["suitable_chase"] else "否")

st.subheader("K 線、斐波那契線與買賣點")
fig = create_price_chart(prices, swing, fib_levels, backtest_result["trades"])
st.plotly_chart(fig, use_container_width=True)

tab_overview, tab_levels, tab_indicators, tab_backtest, tab_download = st.tabs(
    ["分析結論", "斐波那契價位", "技術指標", "回測", "下載"]
)

with tab_overview:
    st.write("### 支撐壓力與交易判斷")
    st.markdown(
        f"""
- **支撐**：{latest_analysis['support']['label']} / {latest_analysis['support']['price']:,.2f}
- **壓力**：{latest_analysis['resistance']['label']} / {latest_analysis['resistance']['price']:,.2f}
- **波段低點**：{swing.low.date.date()} / {swing.low.price:,.2f}
- **波段高點**：{swing.high.date.date()} / {swing.high.price:,.2f}
"""
    )
    for note in latest_analysis["notes"]:
        st.info(note)
    st.warning("本系統僅為技術分析與程式回測範例，不構成任何投資建議。")

with tab_levels:
    level_rows = []
    for group_name, group_levels in fib_levels.items():
        display_group = "回撤" if group_name == "retracements" else "延伸"
        for label, value in group_levels.items():
            level_rows.append({"類型": display_group, "比例": label, "價位": round(value, 2)})
    st.dataframe(pd.DataFrame(level_rows), use_container_width=True, hide_index=True)

with tab_indicators:
    indicator_columns = [
        "Date",
        "Close",
        "MA5",
        "MA10",
        "MA20",
        "MA60",
        "RSI",
        "MACD",
        "MACD_signal",
        "MACD_hist",
        "K",
        "D",
        "Volume",
        "Volume_MA5",
        "Volume_MA20",
    ]
    st.dataframe(prices[indicator_columns].tail(120), use_container_width=True, hide_index=True)

with tab_backtest:
    bt_cols = st.columns(4)
    with bt_cols[0]:
        render_metric("總報酬", f"{backtest_result['total_return_pct']:.2f}%")
    with bt_cols[1]:
        render_metric("勝率", f"{backtest_result['win_rate_pct']:.2f}%")
    with bt_cols[2]:
        render_metric("最大回撤", f"{backtest_result['max_drawdown_pct']:.2f}%")
    with bt_cols[3]:
        render_metric("交易次數", str(backtest_result["trade_count"]))

    trades = backtest_result["trades"].copy()
    if not trades.empty:
        trades["entry_date"] = pd.to_datetime(trades["entry_date"]).dt.date
        trades["exit_date"] = pd.to_datetime(trades["exit_date"]).dt.date
    st.dataframe(trades, use_container_width=True, hide_index=True)

with tab_download:
    enriched_csv = prices.to_csv(index=False).encode("utf-8-sig")
    trades_csv = backtest_result["trades"].to_csv(index=False).encode("utf-8-sig")
    report_bytes = text_report.encode("utf-8-sig")
    dl_cols = st.columns(3)
    with dl_cols[0]:
        st.download_button("下載含指標 CSV", enriched_csv, "tw_stock_fib_indicators.csv", "text/csv")
    with dl_cols[1]:
        st.download_button("下載交易紀錄 CSV", trades_csv, "tw_stock_backtest_trades.csv", "text/csv")
    with dl_cols[2]:
        st.download_button("下載文字分析報告", report_bytes, "tw_stock_fib_report.txt", "text/plain")
