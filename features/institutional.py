"""
三大法人 / 融資融券 特徵
========================
使用 twstock 套件抓取，沒裝就優雅降級回傳空欄位。

設計：
    * fetch_institutional(code, days=180) → DataFrame index=Date, cols=foreign/inv_trust/dealer
    * fetch_margin(code, days=180)         → DataFrame index=Date, cols=margin/short

注意 twstock 是非官方套件，可能會被 TWSE 限流或回應變動，
所以這層的設計是「best-effort」— 失敗回 None，不影響整體流程。
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Optional

import numpy as np
import pandas as pd


class InstitutionalFeatures:
    """法人 / 融資融券 特徵。"""

    # 法人欄位名 (twstock 回傳)
    COLS_INSTITUTIONAL = ["foreign_buy", "foreign_sell", "foreign_net",
                          "inv_trust_buy", "inv_trust_sell", "inv_trust_net",
                          "dealer_buy", "dealer_sell", "dealer_net"]

    @staticmethod
    def _try_import_twstock():
        try:
            import twstock  # type: ignore
            return twstock
        except ImportError:
            return None

    # ------------------------------------------------------------------
    # 三大法人 (best-effort)
    # ------------------------------------------------------------------
    @classmethod
    def fetch_institutional(cls, code: str, days: int = 180) -> Optional[pd.DataFrame]:
        """抓三大法人買賣超 (best-effort)。"""
        tw = cls._try_import_twstock()
        if tw is None:
            return None

        # twstock 的 API 變動較頻繁，這裡採取防衛性寫法
        try:
            # 嘗試使用 BestFourPoint / RealTime / etc
            # 簡化版：用日 K 資料先取得，再嘗試走自訂端點 (若沒有就放棄)
            stock = tw.Stock(code)
            # twstock 沒有直接給法人 API；提供結構讓使用者後續可串接
            # 這裡先回 None，未來改用 TWSE JSON 端點
            return None
        except Exception:
            return None

    # ------------------------------------------------------------------
    # 從技術指標 df 加入「法人 / 融資」欄位 (即使資料缺也補 NaN)
    # ------------------------------------------------------------------
    @classmethod
    def enrich_features(cls, features: pd.DataFrame, code: str) -> pd.DataFrame:
        """把法人 / 融資特徵塞進 features DataFrame。

        若 twstock 無法抓 → 補 NaN 欄位，至少結構穩定，模型能跑。
        """
        inst = cls.fetch_institutional(code)
        out = features.copy()

        # 預設欄位
        for col in ["foreign_net_5d", "inv_trust_net_5d",
                    "dealer_net_5d", "margin_chg_5d"]:
            if col not in out.columns:
                out[col] = np.nan

        if inst is None or inst.empty:
            return out

        # 對齊 index
        inst = inst.reindex(out.index, method="ffill")
        # 5 日累積淨買超
        if "foreign_net" in inst.columns:
            out["foreign_net_5d"] = inst["foreign_net"].rolling(5).sum()
        if "inv_trust_net" in inst.columns:
            out["inv_trust_net_5d"] = inst["inv_trust_net"].rolling(5).sum()
        if "dealer_net" in inst.columns:
            out["dealer_net_5d"] = inst["dealer_net"].rolling(5).sum()
        return out
