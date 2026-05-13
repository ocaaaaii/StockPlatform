"""
週報引擎
=========
給一籃子股票，自動產出：
    1. 多週期分析 — 日線型態 + 週/月線乖離
    2. 隔日漲跌 AI 預測 (Random Forest)
    3. 自選股摘要 (現價、週漲跌、技術面)

輸出格式：
    Markdown 字串，可在 Streamlit 顯示，也可直接送 Telegram / LINE Bot。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Optional

import numpy as np
import pandas as pd

from utils.indicators import TechnicalIndicators
from features import FeatureBuilder
from ml import RandomForestModel, ModelEvaluator


@dataclass
class StockSnapshot:
    code: str
    name: str
    close: float
    week_change_pct: float
    month_change_pct: float
    rsi: float
    bias20: float
    bias60: Optional[float]
    trend: str
    macd_hist: float
    bb_position: str
    daily_pattern: list[str]                 # 偵測到的 K 線型態
    prediction_proba_up: Optional[float] = None
    prediction_accuracy: Optional[float] = None
    notes: list[str] = field(default_factory=list)


def _detect_daily_patterns(enriched: pd.DataFrame) -> list[str]:
    """偵測近期日線型態。"""
    if len(enriched) < 5:
        return []
    last = enriched.iloc[-1]
    prev = enriched.iloc[-2]

    patterns = []

    # 多頭 / 空頭排列
    if str(last.get("Trend", "")) == "bull":
        patterns.append("多頭排列")
    elif str(last.get("Trend", "")) == "bear":
        patterns.append("空頭排列")

    # 跳空缺口
    gaps = TechnicalIndicators.detect_gaps(enriched.tail(5))
    if not gaps.empty:
        gap_type = gaps["GapType"].iloc[-1]
        if gap_type == "gap_up":
            patterns.append("近期向上跳空")
        elif gap_type == "gap_down":
            patterns.append("近期向下跳空")

    # 黃金/死亡交叉 (5MA 與 20MA)
    if pd.notna(last.get("MA5")) and pd.notna(last.get("MA20")):
        if last["MA5"] > last["MA20"] and prev["MA5"] <= prev["MA20"]:
            patterns.append("黃金交叉 (5/20)")
        elif last["MA5"] < last["MA20"] and prev["MA5"] >= prev["MA20"]:
            patterns.append("死亡交叉 (5/20)")

    return patterns


def _analyze_single(code: str, name: str, df: pd.DataFrame,
                    enable_ai: bool = True) -> Optional[StockSnapshot]:
    """單一股票的多週期分析 + AI 預測。"""
    if df.empty or len(df) < 60:
        return None

    enriched = TechnicalIndicators.enrich(df)
    last = enriched.iloc[-1]

    close = float(last["Close"])
    week_chg = (close / float(df["Close"].iloc[-5]) - 1) * 100 if len(df) >= 5 else 0
    month_chg = (close / float(df["Close"].iloc[-20]) - 1) * 100 if len(df) >= 20 else 0

    # 60 日乖離 (給長期過熱判斷)
    if len(df) >= 60:
        ma60 = float(df["Close"].rolling(60).mean().iloc[-1])
        bias60 = (close - ma60) / ma60 * 100
    else:
        bias60 = None

    bb_pos = "middle"
    if pd.notna(last.get("BB_Upper")) and close >= last["BB_Upper"]:
        bb_pos = "upper"
    elif pd.notna(last.get("BB_Lower")) and close <= last["BB_Lower"]:
        bb_pos = "lower"

    notes: list[str] = []
    if bias60 is not None and bias60 > 15:
        notes.append("⚠️ 長期乖離過熱 (60MA Bias > 15%)")
    if bias60 is not None and bias60 < -15:
        notes.append("⚠️ 長期乖離過冷 (60MA Bias < -15%)")
    if pd.notna(last.get("RSI14")):
        if last["RSI14"] >= 80:
            notes.append("⚠️ RSI 嚴重超買 (≥80)")
        elif last["RSI14"] <= 20:
            notes.append("⚠️ RSI 嚴重超賣 (≤20)")

    # AI 預測 (RF)
    proba_up = None
    acc = None
    if enable_ai and len(df) >= 120:
        try:
            fb = FeatureBuilder(include_institutional=False,
                                label_type="direction", horizon=1)
            result = fb.build(df, code=code)
            if len(result.X) >= 60:
                X_tr, X_te, y_tr, y_te = ModelEvaluator.time_split(
                    result.X, result.y, test_ratio=0.2
                )
                model = RandomForestModel()
                model.fit(X_tr, y_tr)
                # 評估
                y_pred = model.predict(X_te)
                rep = ModelEvaluator.evaluate_classification(
                    y_te.values, y_pred, model.predict_proba(X_te)
                )
                acc = rep.accuracy
                # 預測最後一根
                last_row = result.X.iloc[[-1]]
                proba = model.predict_proba(last_row)[0]
                proba_up = float(proba[1])
        except Exception as e:
            notes.append(f"AI 預測失敗：{type(e).__name__}")

    return StockSnapshot(
        code=code,
        name=name,
        close=close,
        week_change_pct=round(week_chg, 2),
        month_change_pct=round(month_chg, 2),
        rsi=round(float(last["RSI14"]), 1) if pd.notna(last.get("RSI14")) else float("nan"),
        bias20=round(float(last["Bias20"]), 2) if pd.notna(last.get("Bias20")) else float("nan"),
        bias60=round(bias60, 2) if bias60 is not None else None,
        trend=str(last.get("Trend", "")),
        macd_hist=round(float(last["MACD_Hist"]), 3) if pd.notna(last.get("MACD_Hist")) else float("nan"),
        bb_position=bb_pos,
        daily_pattern=_detect_daily_patterns(enriched),
        prediction_proba_up=proba_up,
        prediction_accuracy=acc,
        notes=notes,
    )


@dataclass
class WeeklyReport:
    """整批分析結果。"""
    generated_at: str
    snapshots: list[StockSnapshot]

    def to_markdown(self) -> str:
        lines: list[str] = [
            "# 📰 每週個股摘要",
            f"_生成時間：{self.generated_at}_",
            "",
            f"共追蹤 **{len(self.snapshots)}** 檔股票。",
            "",
            "## 一覽表",
            "",
            "| 代號 | 名稱 | 收盤 | 週漲跌% | 月漲跌% | RSI | Bias20 | 趨勢 | AI 看多機率 |",
            "|------|------|------|--------:|--------:|-----:|-------:|------|------------:|",
        ]
        trend_map = {"bull": "🐂", "bear": "🐻", "mixed": "↔️"}
        for s in self.snapshots:
            prob = f"{s.prediction_proba_up * 100:.0f}%" if s.prediction_proba_up is not None else "—"
            lines.append(
                f"| {s.code} | {s.name} | {s.close:.2f} | "
                f"{s.week_change_pct:+.2f}% | {s.month_change_pct:+.2f}% | "
                f"{s.rsi:.1f} | {s.bias20:+.2f}% | "
                f"{trend_map.get(s.trend, s.trend)} | {prob} |"
            )

        lines += ["", "## 重點警示", ""]
        any_note = False
        for s in self.snapshots:
            if s.notes or s.daily_pattern:
                any_note = True
                lines.append(f"### {s.code} {s.name}")
                for p in s.daily_pattern:
                    lines.append(f"  - 🎯 {p}")
                for n in s.notes:
                    lines.append(f"  - {n}")
                lines.append("")
        if not any_note:
            lines.append("_本週無特別警示。_")

        return "\n".join(lines)


def generate_weekly_summary(
    codes: list[str],
    fetcher,
    period: str = "6mo",
    enable_ai: bool = True,
) -> WeeklyReport:
    """產生整批週報。

    Args:
        codes:    股票代號清單
        fetcher:  TWStockFetcher 實例
        period:   抓取多長的歷史 (預設 6mo)
        enable_ai: 是否跑 RF 預測 (慢一點)
    """
    snaps: list[StockSnapshot] = []
    for code in codes:
        df = fetcher.history(code, period=period, interval="1d")
        if df.empty:
            continue
        name = fetcher.name_of(code)
        snap = _analyze_single(code, name, df, enable_ai=enable_ai)
        if snap is not None:
            snaps.append(snap)

    return WeeklyReport(
        generated_at=date.today().isoformat(),
        snapshots=snaps,
    )
