# 台股斐波那契分析系統

這是一個以 **Python + Streamlit** 製作的台股技術分析 MVP。系統可上傳 OHLCV CSV，偵測波段高低點，計算斐波那契回撤/延伸價位，加入常見技術指標，產生交易判斷、簡易回測、Plotly K 線圖與可下載報告。

> 免責聲明：本專案僅為技術分析與程式回測範例，不構成任何投資建議。

## 功能

- 上傳 CSV 股價資料，欄位需為 `Date, Open, High, Low, Close, Volume`
- 自動偵測波段高點與低點
- 斐波那契回撤：23.6%、38.2%、50%、61.8%、78.6%、88.6%
- 斐波那契延伸：127.2%、161.8%、200%、261.8%
- 技術指標：MA5、MA10、MA20、MA60、RSI、MACD、KD、成交量均量
- 規則式判斷：潛在買點、停損點、停利點、支撐壓力、是否過熱、是否適合追價
- 簡易回測：總報酬、勝率、最大回撤、交易次數、每筆交易紀錄
- Plotly K 線圖：斐波那契線、買賣點、停利停損點、成交量
- 下載：含指標 CSV、交易紀錄 CSV、文字分析報告

## 專案結構

```text
.
├── app.py
├── modules
│   ├── backtester.py
│   ├── charting.py
│   ├── data_loader.py
│   ├── fibonacci.py
│   ├── indicators.py
│   └── signals.py
├── requirements.txt
├── README.md
└── tests
    ├── conftest.py
    ├── test_backtester.py
    ├── test_data_loader.py
    ├── test_fibonacci.py
    └── test_indicators.py
```

## 安裝與執行

建議使用 Python 3.10 以上版本。

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

啟動後可直接使用側邊欄的內建範例資料，也可以上傳自己的台股 CSV。

## CSV 格式

必要欄位：

```csv
Date,Open,High,Low,Close,Volume
2024-01-02,100,103,99,102,1000000
2024-01-03,102,106,101,105,1200000
```

注意事項：

- `Date` 需能被 Pandas 解析為日期。
- `Open, High, Low, Close, Volume` 需為數值。
- 系統會依日期排序，並保留同日最後一筆資料。

## 回測規則（MVP）

此版本使用簡化的多方策略：

- 進場：收盤價高於 MA20、RSI 介於 45 到 70、MACD histogram 大於 0
- 出場：觸及 7% 停損、12% 停利、跌破 MA20、或 RSI 高於 75

後續可擴充為更精細的 Fibonacci 支撐回測、滑價/手續費、分批進出場與台股交易稅費模型。

## 測試

```bash
pytest
```
