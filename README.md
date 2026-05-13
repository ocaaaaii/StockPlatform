# 🍯 台股智能 Dashboard

個人股票研究系統 — Phase 1 + 2 + 3 + 4 完整版
奶油色系 · Streamlit + yfinance + scikit-learn · 為自己看盤量身打造。

---

## 📐 系統路線圖

| 階段     | 任務重點                  | 技術細節                                  | 狀態 |
|----------|---------------------------|-------------------------------------------|------|
| Phase 1  | 骨架建立 / 基礎看板        | yfinance + Streamlit + 奶油色系 CSS       | ✅ |
| Phase 2  | 運算強化 / 回測系統        | Strategy Class (OOP) + NumPy 技術指標     | ✅ |
| Phase 3  | 產業延伸 / 供應鏈圖譜      | NetworkX + BeautifulSoup + SQLite         | ✅ |
| Phase 4  | 智能化 / 預測 + 自動報告   | scikit-learn / PyTorch + 週報引擎         | ✅ |

---

## 🚀 快速開始

```bash
pip install -r requirements.txt
streamlit run app.py
```

選用套件：
- `pip install torch`     啟用 LSTM 模型
- `pip install twstock`   啟用三大法人 / 融資融券特徵

---

## 📂 檔案結構

```
股票系統project/
├── app.py                          首頁
├── requirements.txt
├── README.md
│
├── data/
│   ├── supply_chain.json           供應鏈圖譜 (101 節點 / 74 邊 / 37 題材)
│   └── stocks.db                   SQLite (自動建立)
│
├── utils/                          Phase 1 基礎
│   ├── data_fetcher.py             台股 yfinance 封裝
│   ├── indicators.py               技術指標
│   └── styles.py                   奶油色 CSS
│
├── strategies/                     Phase 2 策略
│   ├── base.py
│   ├── ma_cross.py
│   ├── rsi_reversal.py
│   ├── bollinger_break.py
│   └── macd_cross.py
│
├── backtest/                       Phase 2 回測
│   ├── engine.py
│   └── metrics.py
│
├── storage/                        Phase 3 持久化
│   ├── database.py
│   └── repository.py
│
├── industry/                       Phase 3 圖譜
│   └── graph.py                    SupplyChainGraph
│
├── scraper/                        Phase 3 爬蟲
│   ├── base.py
│   ├── yahoo_finance.py
│   └── theme_scorer.py
│
├── features/                       Phase 4 特徵工程
│   ├── base.py                     FeatureBuilder
│   ├── technical.py                技術面特徵
│   ├── institutional.py            法人 / 融資 (best-effort)
│   └── labels.py                   標籤生成
│
├── ml/                             Phase 4 機器學習
│   ├── base.py                     BaseModel 抽象
│   ├── random_forest.py            sklearn RF
│   ├── lstm_model.py               PyTorch LSTM (可選)
│   └── evaluator.py                準確率 / 混淆矩陣 / 方向命中
│
├── reports/                        Phase 4 週報
│   └── weekly.py                   多週期分析 + AI 預測整合
│
└── pages/                          Streamlit 多頁面
    ├── 1_📈_單股查詢.py
    ├── 2_📊_技術指標.py
    ├── 3_📋_自選股清單.py
    ├── 4_⚙️_策略回測.py
    ├── 5_🕸️_供應鏈圖譜.py
    ├── 6_🔥_題材熱度.py
    ├── 7_🤖_AI預測.py              ← Phase 4
    └── 8_📰_週報摘要.py            ← Phase 4
```

---

## 🧠 Phase 4 重點功能

### 特徵工程 (`features/`)

`FeatureBuilder` 一鍵把 OHLCV 轉成 (X, y)：

```python
from features import FeatureBuilder
fb = FeatureBuilder(label_type="direction", horizon=1)
result = fb.build(price_df, code="2330")
# result.X    特徵矩陣 (約 20+ 欄)
# result.y    標籤 (1 = 漲, 0 = 跌)
```

特徵欄位：
- 報酬序列：1d / 5d / 20d
- 波動度、量比、價格相對均線位置
- 全套技術指標：RSI / MACD / KD / Bias / ATR
- 法人 / 融資（裝了 twstock 才有）

### Random Forest 分類

```python
from ml import RandomForestModel, ModelEvaluator
model = RandomForestModel(n_estimators=200, max_depth=8)
X_tr, X_te, y_tr, y_te = ModelEvaluator.time_split(X, y, test_ratio=0.2)
model.fit(X_tr, y_tr)
acc = ModelEvaluator.evaluate_classification(
    y_te.values, model.predict(X_te), model.predict_proba(X_te)
)
```

### LSTM 區間預測 (PyTorch)

```python
from ml import LSTMModel, HAS_TORCH
if HAS_TORCH:
    model = LSTMModel(lookback=30, hidden_size=32, epochs=40)
    model.fit(X_tr, y_tr_return)   # y 是未來 N 日報酬 (%)
```

### 週報引擎

```python
from reports import generate_weekly_summary
from utils import TWStockFetcher
report = generate_weekly_summary(
    codes=["2330", "2317", "2454"],
    fetcher=TWStockFetcher(),
    enable_ai=True,
)
print(report.to_markdown())
```

---

## 🎨 設計理念

- **奶油色系** — 長時間看盤不刺眼
- **OOP 架構** — Strategy / BaseModel / SupplyChainGraph 全部 class，方便擴充
- **時間序列正確切分** — `ModelEvaluator.time_split` 嚴格前 80% 訓練 / 後 20% 測試，避免資料洩漏
- **避開未來資料** — 標籤用 `shift(-horizon)`，特徵全部是「過去 N 日」資訊
- **降級友善** — PyTorch / twstock 沒裝也不會 crash，UI 自動顯示降級訊息

---

## 🛠️ 常見問題

**Q: AI 預測準確率多少才算好？**
台股日漲跌二分類，**隨機 baseline 約 50%**。學術界研究通常 53–58% 為「有資訊量」。**60% 以上要小心過擬合或資料洩漏**，請檢查特徵是否用到未來資訊。

**Q: 為什麼 LSTM 跑出來分數很差？**
LSTM 需要大量資料 + 仔細調 lookback / hidden size。短期內可以先用 Random Forest，等熟悉後再玩 LSTM。資料少於 200 筆基本上跑不動。

**Q: 跑出現 `SyntaxError: source code string cannot contain null bytes`？**
Windows 中文路徑寫檔的偶發問題。在專案根目錄執行：

```python
from pathlib import Path
for p in Path('.').rglob('*.py'):
    data = p.read_bytes()
    if b'\x00' in data:
        p.write_bytes(data.replace(b'\x00', b'').rstrip() + b'\n')
```

---

## 🗺️ 未來方向

完成 Phase 1–4 後，這個系統已是一個完整的個人量化研究平台。可能的擴充：

1. **Telegram / LINE Bot** — 把 `reports/weekly.py` 的輸出推送到聊天工具
2. **多模型 Ensemble** — RF + XGBoost + LSTM 投票
3. **Walk-Forward Backtest** — 滾動視窗訓練，更貼近實戰
4. **圖譜編輯 UI** — 在 Streamlit 上直接編輯 `supply_chain.json`
5. **籌碼面深度** — 主力買賣超、券資比、轉融通

---

> ⚠️ 本系統僅供個人學術研究與投資紀錄使用，**不構成任何投資建議**。
