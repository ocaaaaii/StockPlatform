"""
FeatureBuilder：整合技術指標、基本面、籌碼面
==============================================
一鍵把 OHLCV → (X, y) — 隨機森林、XGBoost、LSTM 可以直接吃。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

import numpy as np
import pandas as pd

from .technical import TechnicalFeatures
from .institutional import InstitutionalFeatures
from .labels import make_direction_label, make_return_label


@dataclass
class BuildResult:
    X: pd.DataFrame
    y: pd.Series
    feature_cols: list
    dropped_na: int = 0
    dropped_cols: list = field(default_factory=list)


class FeatureBuilder:
    """從 OHLCV 抽取機器學習特徵。"""

    def __init__(self, include_institutional: bool = True,
                 include_fundamentals: bool = False,
                 include_chips: bool = False,
                 db_conn=None,
                 label_type: str = "direction",
                 horizon: int = 1) -> None:
        self.include_institutional = include_institutional
        self.include_fundamentals = include_fundamentals
        self.include_chips = include_chips
        self.db_conn = db_conn
        self.label_type = label_type
        self.horizon = int(horizon)

    def build(self, df: pd.DataFrame, code: Optional[str] = None) -> BuildResult:
        # 1) 技術面
        features = TechnicalFeatures.from_ohlcv(df)

        # 2) 法人 / 融資 (舊版 best-effort，無 conn 時 NaN)
        if self.include_institutional and code:
            features = InstitutionalFeatures.enrich_features(features, code)

        # 3) 籌碼面 (從 SQLite)
        if self.include_chips and code and self.db_conn is not None:
            try:
                from .chip_features import ChipFeatures
                features = ChipFeatures.enrich(features, code, self.db_conn)
            except Exception:
                pass

        # 4) 基本面 (從 SQLite)
        if self.include_fundamentals and code and self.db_conn is not None:
            try:
                from .fundamental_features import FundamentalFeatures
                features = FundamentalFeatures.enrich(features, code, self.db_conn)
            except Exception:
                pass

        # 5) 標籤
        close = df["Close"]
        if self.label_type == "direction":
            y = make_direction_label(close, horizon=self.horizon)
        else:
            y = make_return_label(close, horizon=self.horizon)

        # 6) 對齊 + 清掉全 NaN 欄 + sanitize inf + dropna
        combined = features.copy()
        combined["__y__"] = y
        before = len(combined)

        all_nan_cols = [c for c in combined.columns
                        if c != "__y__" and combined[c].isna().all()]
        if all_nan_cols:
            combined = combined.drop(columns=all_nan_cols)

        # 把 inf / -inf 轉成 NaN，避免 sklearn 噴 "X contains infinity"
        # (常見於 pct_change 分母為 0、yfinance 偶有 0 開盤價等情況)
        combined = combined.replace([np.inf, -np.inf], np.nan)

        combined = combined.dropna()
        dropped = before - len(combined)

        y_clean = combined["__y__"]
        X_clean = combined.drop(columns=["__y__"])

        return BuildResult(
            X=X_clean, y=y_clean,
            feature_cols=list(X_clean.columns),
            dropped_na=dropped,
            dropped_cols=all_nan_cols,
        )
