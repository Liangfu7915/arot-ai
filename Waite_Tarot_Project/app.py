from datetime import timedelta
from urllib.parse import quote

import numpy as np
import pandas as pd
import altair as alt
import requests
import streamlit as st


FIB_RETRACEMENTS = [0.0, 0.236, 0.382, 0.5, 0.618, 0.786, 1.0]
FIB_EXTENSIONS = [1.0, 1.272, 1.414, 1.618, 2.0, 2.618, 4.236]
FIB_TIME_COUNTS = [5, 8, 13, 21, 34, 55, 89, 144]
DEFAULT_MARKET_SUFFIXES = ["", ".TW", ".TWO", ".HK", ".SS", ".SZ", ".T"]


st.set_page_config(
    page_title="斐波那契股票分析器",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded",
)


st.markdown(
    """
<style>
    .stApp { background: #0f172a; color: #e2e8f0; }
    [data-testid="stSidebar"] { background: #111827; }
    h1, h2, h3, h4, h5, h6, p, div, span, label { color: #e2e8f0 !important; }
    .metric-card { padding: 1rem; border-radius: .8rem; background: #1e293b; border: 1px solid #334155; }
    .bull { color: #22c55e !important; font-weight: 700; }
    .bear { color: #ef4444 !important; font-weight: 700; }
    .neutral { color: #facc15 !important; font-weight: 700; }
    .stButton button { background: #2563eb; color: white !important; border: 0; font-weight: 700; }
</style>
""",
    unsafe_allow_html=True,
)


def _flatten_columns(data: pd.DataFrame) -> pd.DataFrame:
    if isinstance(data.columns, pd.MultiIndex):
        data = data.copy()
        data.columns = [column[0] for column in data.columns]
    return data


@st.cache_data(ttl=900, show_spinner=False)
def yahoo_symbol_search(query: str) -> list[dict]:
    encoded_query = quote(query.strip())
    if not encoded_query:
        return []
    url = f"https://query2.finance.yahoo.com/v1/finance/search?q={encoded_query}&quotesCount=10&newsCount=0"
    try:
        response = requests.get(url, timeout=8, headers={"User-Agent": "Mozilla/5.0"})
    except requests.RequestException:
        return []
    if response.status_code != 200:
        return []
    quotes = response.json().get("quotes", [])
    return [
        {
            "symbol": quote_data.get("symbol", ""),
            "name": quote_data.get("shortname") or quote_data.get("longname") or quote_data.get("symbol", ""),
            "exchange": quote_data.get("exchDisp") or quote_data.get("exchange", ""),
            "type": quote_data.get("quoteType", ""),
        }
        for quote_data in quotes
        if quote_data.get("symbol")
    ]


@st.cache_data(ttl=900, show_spinner=False)
def fetch_price_data(ticker: str, period: str, interval: str) -> pd.DataFrame:
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{quote(ticker)}"
    params = {"range": period, "interval": interval, "events": "history"}
    try:
        response = requests.get(url, params=params, timeout=12, headers={"User-Agent": "Mozilla/5.0"})
    except requests.RequestException:
        return pd.DataFrame()
    if response.status_code != 200:
        return pd.DataFrame()
    payload = response.json().get("chart", {})
    results = payload.get("result") or []
    if not results:
        return pd.DataFrame()

    result = results[0]
    timestamps = result.get("timestamp") or []
    quote_block = (result.get("indicators", {}).get("quote") or [{}])[0]
    if not timestamps or not quote_block:
        return pd.DataFrame()

    data = pd.DataFrame(
        {
            "Open": quote_block.get("open", []),
            "High": quote_block.get("high", []),
            "Low": quote_block.get("low", []),
            "Close": quote_block.get("close", []),
            "Volume": quote_block.get("volume", []),
        },
        index=pd.to_datetime(timestamps, unit="s"),
    )
    data = data.dropna(subset=["Open", "High", "Low", "Close"])
    return data


def fetch_company_profile(ticker: str, fallback_results: tuple = ()) -> dict:
    matched = next((item for item in fallback_results if item.get("symbol") == ticker), {})
    url = "https://query1.finance.yahoo.com/v7/finance/quote"
    quote_data = {}
    try:
        response = requests.get(url, params={"symbols": ticker}, timeout=8, headers={"User-Agent": "Mozilla/5.0"})
    except requests.RequestException:
        response = None
    if response is not None and response.status_code == 200:
        quote_data = ((response.json().get("quoteResponse") or {}).get("result") or [{}])[0]
    return {
        "name": quote_data.get("longName") or quote_data.get("shortName") or matched.get("name") or ticker,
        "currency": quote_data.get("currency", ""),
        "exchange": quote_data.get("fullExchangeName") or quote_data.get("exchange") or matched.get("exchange", ""),
        "sector": quote_data.get("sector", ""),
        "industry": quote_data.get("industry", ""),
        "market_cap": quote_data.get("marketCap"),
    }


def resolve_ticker(user_input: str, period: str, interval: str) -> tuple[str, list[dict]]:
    raw = user_input.strip().upper()
    if not raw:
        return "", []

    search_results = yahoo_symbol_search(raw)
    candidate_symbols = [result["symbol"] for result in search_results]
    if raw.isdigit() and len(raw) == 4:
        candidate_symbols = [f"{raw}{suffix}" for suffix in DEFAULT_MARKET_SUFFIXES] + candidate_symbols
    else:
        candidate_symbols = [raw] + candidate_symbols

    seen = set()
    unique_candidates = []
    for symbol in candidate_symbols:
        if symbol and symbol not in seen:
            seen.add(symbol)
            unique_candidates.append(symbol)

    for symbol in unique_candidates[:8]:
        data = fetch_price_data(symbol, period, interval)
        if not data.empty:
            return symbol, search_results
    return raw, search_results


def add_indicators(data: pd.DataFrame) -> pd.DataFrame:
    enriched = data.copy()
    enriched["SMA20"] = enriched["Close"].rolling(20).mean()
    enriched["SMA50"] = enriched["Close"].rolling(50).mean()
    enriched["SMA200"] = enriched["Close"].rolling(200).mean()
    delta = enriched["Close"].diff()
    gain = delta.clip(lower=0).rolling(14).mean()
    loss = (-delta.clip(upper=0)).rolling(14).mean()
    rs = gain / loss.replace(0, np.nan)
    enriched["RSI14"] = 100 - (100 / (1 + rs))
    ema12 = enriched["Close"].ewm(span=12, adjust=False).mean()
    ema26 = enriched["Close"].ewm(span=26, adjust=False).mean()
    enriched["MACD"] = ema12 - ema26
    enriched["MACD_SIGNAL"] = enriched["MACD"].ewm(span=9, adjust=False).mean()
    enriched["ATR14"] = pd.concat(
        [
            enriched["High"] - enriched["Low"],
            (enriched["High"] - enriched["Close"].shift()).abs(),
            (enriched["Low"] - enriched["Close"].shift()).abs(),
        ],
        axis=1,
    ).max(axis=1).rolling(14).mean()
    return enriched


def find_pivots(data: pd.DataFrame, pivot_window: int) -> pd.DataFrame:
    pivots = data.copy()
    rolling_high = pivots["High"].rolling(pivot_window * 2 + 1, center=True).max()
    rolling_low = pivots["Low"].rolling(pivot_window * 2 + 1, center=True).min()
    pivots["PivotHigh"] = np.where(pivots["High"].eq(rolling_high), pivots["High"], np.nan)
    pivots["PivotLow"] = np.where(pivots["Low"].eq(rolling_low), pivots["Low"], np.nan)
    return pivots


def select_swing(data: pd.DataFrame, lookback: int, pivot_window: int) -> dict:
    working = find_pivots(data.tail(lookback), pivot_window)
    pivot_highs = working[working["PivotHigh"].notna()]["PivotHigh"]
    pivot_lows = working[working["PivotLow"].notna()]["PivotLow"]

    if pivot_highs.empty:
        high_date = working["High"].idxmax()
        high_price = float(working.loc[high_date, "High"])
    else:
        high_date = pivot_highs.idxmax()
        high_price = float(pivot_highs.loc[high_date])

    if pivot_lows.empty:
        low_date = working["Low"].idxmin()
        low_price = float(working.loc[low_date, "Low"])
    else:
        low_date = pivot_lows.idxmin()
        low_price = float(pivot_lows.loc[low_date])

    trend = "up" if low_date < high_date else "down"
    start_date = low_date if trend == "up" else high_date
    end_date = high_date if trend == "up" else low_date
    start_price = low_price if trend == "up" else high_price
    end_price = high_price if trend == "up" else low_price
    price_range = abs(high_price - low_price)

    return {
        "trend": trend,
        "high_date": high_date,
        "high_price": high_price,
        "low_date": low_date,
        "low_price": low_price,
        "start_date": start_date,
        "end_date": end_date,
        "start_price": start_price,
        "end_price": end_price,
        "range": price_range,
    }


def calculate_fibonacci_levels(swing: dict) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    high = swing["high_price"]
    low = swing["low_price"]
    price_range = swing["range"]
    trend = swing["trend"]

    retracement_rows = []
    extension_rows = []
    for ratio in FIB_RETRACEMENTS:
        level = high - price_range * ratio if trend == "up" else low + price_range * ratio
        retracement_rows.append({"類型": "回撤", "比率": ratio, "價格": level})
    for ratio in FIB_EXTENSIONS:
        level = low + price_range * ratio if trend == "up" else high - price_range * ratio
        extension_rows.append({"類型": "擴展", "比率": ratio, "價格": level})

    time_rows = []
    for count in FIB_TIME_COUNTS:
        projected_date = swing["end_date"] + timedelta(days=count)
        time_rows.append({"Fibonacci 天數": count, "時間窗": projected_date.date()})

    return pd.DataFrame(retracement_rows), pd.DataFrame(extension_rows), pd.DataFrame(time_rows)


def nearest_level(price: float, levels: pd.DataFrame) -> pd.Series:
    distances = (levels["價格"] - price).abs()
    return levels.loc[distances.idxmin()]


def build_signal(data: pd.DataFrame, swing: dict, retracements: pd.DataFrame, extensions: pd.DataFrame, tolerance_pct: float) -> dict:
    latest = data.iloc[-1]
    close = float(latest["Close"])
    atr = float(latest.get("ATR14", np.nan)) if pd.notna(latest.get("ATR14", np.nan)) else swing["range"] * 0.03
    tolerance = max(close * tolerance_pct / 100, atr * 0.35)
    watched_ratios = [0.382, 0.5, 0.618, 0.786]
    watched_levels = retracements[retracements["比率"].isin(watched_ratios)]
    near = watched_levels[(watched_levels["價格"] - close).abs() <= tolerance]
    closest = nearest_level(close, retracements)

    score = 0
    reasons = []
    if not near.empty:
        score += 2
        reasons.append("價格貼近 38.2%～78.6% 的主要回撤帶")
    if latest["RSI14"] < 35:
        score += 1
        reasons.append("RSI 接近超賣區，可能有反彈條件")
    elif latest["RSI14"] > 70:
        score -= 1
        reasons.append("RSI 過熱，追價風險偏高")
    if latest["MACD"] > latest["MACD_SIGNAL"]:
        score += 1
        reasons.append("MACD 位於訊號線上方，動能偏多")
    if latest["Close"] > latest["SMA50"]:
        score += 1
        reasons.append("收盤價站上 50 日均線，趨勢支撐較佳")
    if swing["trend"] == "down":
        score -= 1
        reasons.append("主要波段仍為下跌，買點需更保守")

    if score >= 4:
        rating = "強買點候選"
    elif score >= 2:
        rating = "觀察買點"
    elif score <= 0:
        rating = "暫不進場"
    else:
        rating = "中性等待"

    if swing["trend"] == "up":
        stop_candidates = retracements[retracements["比率"].isin([0.786, 1.0])]["價格"].tolist()
        stop_loss = min(stop_candidates) - atr * 0.5
        targets = extensions[extensions["比率"].isin([1.0, 1.272, 1.618, 2.0])].copy()
    else:
        stop_candidates = retracements[retracements["比率"].isin([0.786, 1.0])]["價格"].tolist()
        stop_loss = max(stop_candidates) + atr * 0.5
        targets = extensions[extensions["比率"].isin([1.0, 1.272, 1.618, 2.0])].copy()

    take_profit = targets[targets["價格"] > close].head(3) if swing["trend"] == "up" else targets[targets["價格"] < close].head(3)
    if take_profit.empty:
        take_profit = targets.head(3)

    return {
        "score": score,
        "rating": rating,
        "reasons": reasons or ["尚未出現足夠的斐波那契共振訊號"],
        "closest_level": closest,
        "stop_loss": stop_loss,
        "take_profit": take_profit,
        "tolerance": tolerance,
    }


def create_chart(data: pd.DataFrame, swing: dict, retracements: pd.DataFrame, extensions: pd.DataFrame, show_fans: bool) -> alt.Chart:
    chart_data = data.reset_index(names="Date")
    base = alt.Chart(chart_data).encode(x=alt.X("Date:T", title="日期"))
    price = base.mark_line(color="#38bdf8", strokeWidth=2).encode(y=alt.Y("Close:Q", title="價格"), tooltip=["Date:T", "Close:Q"])
    sma20 = base.mark_line(color="#facc15", strokeWidth=1).encode(y="SMA20:Q")
    sma50 = base.mark_line(color="#fb7185", strokeWidth=1).encode(y="SMA50:Q")

    level_rows = []
    for _, row in retracements.iterrows():
        level_rows.append({"價格": row["價格"], "標籤": f"回撤 {row['比率']:.3g}"})
    visible_extensions = extensions[(extensions["價格"] >= data["Low"].min() * 0.75) & (extensions["價格"] <= data["High"].max() * 1.35)]
    for _, row in visible_extensions.iterrows():
        level_rows.append({"價格": row["價格"], "標籤": f"擴展 {row['比率']:.3g}"})
    level_data = pd.DataFrame(level_rows)
    levels = (
        alt.Chart(level_data)
        .mark_rule(strokeDash=[5, 5], color="#94a3b8")
        .encode(y="價格:Q", tooltip=["標籤:N", "價格:Q"])
    )
    labels = (
        alt.Chart(level_data)
        .mark_text(align="left", dx=5, color="#e2e8f0")
        .encode(x=alt.value(10), y="價格:Q", text="標籤:N")
    )

    swing_data = pd.DataFrame({"Date": [swing["start_date"], swing["end_date"]], "價格": [swing["start_price"], swing["end_price"]]})
    swing_line = alt.Chart(swing_data).mark_line(point=True, color="#a855f7", strokeWidth=3).encode(x="Date:T", y="價格:Q")

    layers = [price, sma20, sma50, levels, labels, swing_line]
    if show_fans:
        x1 = data.index.max()
        total_days = max((x1 - swing["start_date"]).days, 1)
        swing_days = max((swing["end_date"] - swing["start_date"]).days, 1)
        fan_rows = []
        for ratio in [0.382, 0.5, 0.618]:
            slope = (swing["end_price"] - swing["start_price"]) * ratio / swing_days
            fan_rows.extend([
                {"Date": swing["start_date"], "價格": swing["start_price"], "Fan": f"Fan {ratio:.1%}"},
                {"Date": x1, "價格": swing["start_price"] + slope * total_days, "Fan": f"Fan {ratio:.1%}"},
            ])
        fan_data = pd.DataFrame(fan_rows)
        fans = alt.Chart(fan_data).mark_line(strokeDash=[2, 4]).encode(x="Date:T", y="價格:Q", color="Fan:N")
        layers.append(fans)

    return alt.layer(*layers).resolve_scale(y="shared").properties(height=620).interactive()


def run_backtest(data: pd.DataFrame, lookback: int, pivot_window: int, tolerance_pct: float, min_score: int) -> tuple[pd.DataFrame, dict]:
    rows = []
    in_position = False
    entry_price = stop_loss = target_price = 0.0
    entry_date = None
    capital = 1.0
    equity_curve = []

    for i in range(max(lookback, 80), len(data)):
        historical = data.iloc[: i + 1]
        today = historical.iloc[-1]
        date = historical.index[-1]

        if in_position:
            exit_reason = None
            exit_price = float(today["Close"])
            if float(today["Low"]) <= stop_loss:
                exit_reason = "停損"
                exit_price = stop_loss
            elif float(today["High"]) >= target_price:
                exit_reason = "停利"
                exit_price = target_price

            if exit_reason:
                return_pct = (exit_price - entry_price) / entry_price
                capital *= 1 + return_pct
                rows.append(
                    {
                        "進場日": entry_date.date(),
                        "出場日": date.date(),
                        "進場價": entry_price,
                        "出場價": exit_price,
                        "停損": stop_loss,
                        "目標": target_price,
                        "報酬率": return_pct,
                        "出場原因": exit_reason,
                    }
                )
                in_position = False
            equity_curve.append({"日期": date, "權益": capital})
            continue

        swing = select_swing(historical, lookback, pivot_window)
        retracements, extensions, _ = calculate_fibonacci_levels(swing)
        signal = build_signal(historical, swing, retracements, extensions, tolerance_pct)
        if swing["trend"] == "up" and signal["score"] >= min_score:
            selected_targets = signal["take_profit"]
            if not selected_targets.empty:
                entry_price = float(today["Close"])
                stop_loss = float(signal["stop_loss"])
                target_price = float(selected_targets.iloc[0]["價格"])
                if stop_loss < entry_price < target_price:
                    in_position = True
                    entry_date = date
        equity_curve.append({"日期": date, "權益": capital})

    trades = pd.DataFrame(rows)
    if trades.empty:
        metrics = {"trades": 0, "win_rate": 0, "total_return": 0, "avg_return": 0, "max_drawdown": 0}
        return trades, metrics

    equity = pd.DataFrame(equity_curve).set_index("日期")
    drawdown = equity["權益"] / equity["權益"].cummax() - 1
    metrics = {
        "trades": len(trades),
        "win_rate": float((trades["報酬率"] > 0).mean()),
        "total_return": float(capital - 1),
        "avg_return": float(trades["報酬率"].mean()),
        "max_drawdown": float(drawdown.min()),
    }
    return trades, metrics


def format_money(value: float, currency: str = "") -> str:
    if pd.isna(value):
        return "-"
    return f"{value:,.2f} {currency}".strip()


st.title("📈 斐波那契股票全功能分析器")
st.caption("輸入股票名稱或代號，自動抓取 Yahoo Finance 資料，產生回撤、擴展、買點、停利停損與回測結果。")

with st.sidebar:
    st.header("分析設定")
    user_query = st.text_input("股票名稱 / 代號", value="AAPL", help="可輸入 AAPL、TSLA、2330.TW、台積電等。台股 4 碼會自動嘗試 .TW / .TWO。")
    period = st.selectbox("資料期間", ["6mo", "1y", "2y", "5y", "10y", "max"], index=2)
    interval = st.selectbox("K 線週期", ["1d", "1wk", "1mo"], index=0)
    lookback = st.slider("波段搜尋根數", 60, 500, 180, 10)
    pivot_window = st.slider("轉折點敏感度", 2, 20, 5, 1)
    tolerance_pct = st.slider("買點容許誤差 (%)", 0.2, 5.0, 1.0, 0.1)
    min_score = st.slider("回測進場最低分", 1, 5, 3, 1)
    show_fans = st.checkbox("顯示 Fibonacci Fan", value=True)
    analyze = st.button("開始分析", type="primary")

if not analyze and not user_query:
    st.info("請在左側輸入股票名稱或代號。")
    st.stop()

with st.spinner("正在解析股票與下載歷史資料..."):
    ticker, search_results = resolve_ticker(user_query, period, interval)
    price_data = fetch_price_data(ticker, period, interval)

if price_data.empty:
    st.error("找不到可用股價資料。請改用完整 Yahoo Finance 代號，例如 AAPL、2330.TW、0700.HK。")
    if search_results:
        st.subheader("可能的代號")
        st.dataframe(pd.DataFrame(search_results), use_container_width=True, hide_index=True)
    st.stop()

profile = fetch_company_profile(ticker, tuple(search_results))
data = add_indicators(price_data)
swing = select_swing(data, lookback, pivot_window)
retracements, extensions, time_projection = calculate_fibonacci_levels(swing)
signal = build_signal(data, swing, retracements, extensions, tolerance_pct)
trades, backtest_metrics = run_backtest(data, lookback, pivot_window, tolerance_pct, min_score)
latest = data.iloc[-1]
currency = profile.get("currency", "")

name_line = f"{profile['name']} ({ticker})"
st.subheader(name_line)
meta_cols = st.columns(5)
meta_cols[0].metric("最新收盤", format_money(float(latest["Close"]), currency))
meta_cols[1].metric("RSI 14", f"{float(latest['RSI14']):.2f}" if pd.notna(latest["RSI14"]) else "-")
meta_cols[2].metric("趨勢", "上升波段" if swing["trend"] == "up" else "下降波段")
meta_cols[3].metric("買點評級", signal["rating"])
meta_cols[4].metric("訊號分數", f"{signal['score']} / 5")

with st.expander("股票基本資料 / 搜尋結果", expanded=False):
    st.write(
        {
            "代號": ticker,
            "交易所": profile.get("exchange"),
            "幣別": currency,
            "產業": profile.get("industry"),
            "類股": profile.get("sector"),
            "市值": profile.get("market_cap"),
        }
    )
    if search_results:
        st.dataframe(pd.DataFrame(search_results), use_container_width=True, hide_index=True)

chart = create_chart(data, swing, retracements, extensions, show_fans)
st.altair_chart(chart, use_container_width=True)

st.markdown("### 🎯 買點、停利與停損")
signal_cols = st.columns(3)
with signal_cols[0]:
    st.markdown("**最近斐波那契價位**")
    closest = signal["closest_level"]
    st.write(f"{closest['類型']} {closest['比率']:.3g}：{format_money(float(closest['價格']), currency)}")
    st.write(f"容許誤差：±{format_money(float(signal['tolerance']), currency)}")
with signal_cols[1]:
    st.markdown("**建議停損**")
    st.write(format_money(float(signal["stop_loss"]), currency))
    st.caption("預設以 78.6% / 100% 回撤與 ATR 緩衝計算。")
with signal_cols[2]:
    st.markdown("**分批停利目標**")
    st.dataframe(signal["take_profit"].assign(價格=lambda frame: frame["價格"].map(lambda value: format_money(value, currency))), use_container_width=True, hide_index=True)

st.markdown("**訊號理由**")
for reason in signal["reasons"]:
    st.write(f"- {reason}")

level_tab, extension_tab, time_tab, backtest_tab, data_tab = st.tabs(["回撤", "擴展", "時間窗", "回測", "原始數據"])

with level_tab:
    st.markdown("### Fibonacci Retracement 回撤支撐 / 壓力")
    display = retracements.copy()
    display["價格"] = display["價格"].map(lambda value: format_money(value, currency))
    st.dataframe(display, use_container_width=True, hide_index=True)

with extension_tab:
    st.markdown("### Fibonacci Extension / Projection 擴展目標")
    display = extensions.copy()
    display["價格"] = display["價格"].map(lambda value: format_money(value, currency))
    st.dataframe(display, use_container_width=True, hide_index=True)
    st.caption("擴展價位常用於趨勢延伸後的分批停利與壓力 / 支撐推估。")

with time_tab:
    st.markdown("### Fibonacci Time Zone 可能變盤時間窗")
    st.dataframe(time_projection, use_container_width=True, hide_index=True)

with backtest_tab:
    st.markdown("### 策略回測")
    metric_cols = st.columns(5)
    metric_cols[0].metric("交易次數", backtest_metrics["trades"])
    metric_cols[1].metric("勝率", f"{backtest_metrics['win_rate']:.2%}")
    metric_cols[2].metric("總報酬", f"{backtest_metrics['total_return']:.2%}")
    metric_cols[3].metric("平均單筆", f"{backtest_metrics['avg_return']:.2%}")
    metric_cols[4].metric("最大回撤", f"{backtest_metrics['max_drawdown']:.2%}")
    if trades.empty:
        st.info("此期間沒有符合條件的交易。可降低最低分或放寬買點容許誤差。")
    else:
        display_trades = trades.copy()
        for column in ["進場價", "出場價", "停損", "目標"]:
            display_trades[column] = display_trades[column].map(lambda value: format_money(value, currency))
        display_trades["報酬率"] = display_trades["報酬率"].map(lambda value: f"{value:.2%}")
        st.dataframe(display_trades, use_container_width=True, hide_index=True)

with data_tab:
    st.markdown("### 技術指標與 OHLCV")
    st.dataframe(data.sort_index(ascending=False), use_container_width=True)

st.warning("本工具僅供研究與教育用途，不構成投資建議；實際交易請自行控管風險。")
