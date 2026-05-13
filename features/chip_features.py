"""
籌碼面特徵
==========
從 SQLite 中讀取已撈好的籌碼資料，產生模型可用的特徵欄。

主要特徵 (對齊個股的每日 index)：
    - foreign_net_1d / 5d / 20d   外資累計買賣超
    - inv_trust_net_5d            投信累計買賣超
    - dealer_net_5d               自營商累計買賣超
    - total_net_5d                三大法人合計
    - margin_chg_5d               融資變化 (5 日)
    - short_chg_5d                融券變化 (5 日)
    - margin_short_ratio          當日資券比
"""

from __future__ import annotations

from typing import Optional

import numpy as np
import pandas as pd


class ChipFeatures:
    """從 SQLite 撈籌碼特徵。需要 DB 連線。"""

    @staticmethod
    def enrich(features: pd.DataFrame, code: str, conn=None) -> pd.DataFrame:
        """把籌碼面特徵塞進 features DataFrame。
        若 conn 為 None 或表為空，補 NaN 欄位讓結構穩定。
        """
        new_cols = [
            "foreign_net_1d", "foreign_net_5d", "foreign_net_20d",
            "inv_trust_net_5d", "dealer_net_5d", "total_net_5d",
            "margin_chg_5d", "short_chg_5d", "margin_short_ratio",
        ]
        out = features.copy()
        for c in new_cols:
            if c not in out.columns:
                out[c] = np.nan

        if conn is None:
            return out

        # 讀法人
        try:
            inst_rows = conn.execute(
                "SELECT trade_date, foreign_net, inv_trust_net, dealer_net, total_net "
                "FROM institutional_trades WHERE code = ? ORDER BY trade_date",
                (code,)
            ).fetchall()
        except Exception:
            inst_rows = []

        if inst_rows:
            inst_df = pd.DataFrame([dict(r) for r in inst_rows])
            inst_df["trade_date"] = pd.to_datetime(inst_df["trade_date"])
            inst_df = inst_df.set_index("trade_date")
            # 對齊主 features index
            aligned = inst_df.reindex(out.index, method="ffill")
            out["foreign_net_1d"] = aligned["foreign_net"]
            out["foreign_net_5d"] = aligned["foreign_net"].rolling(5).sum()
            out["foreign_net_20d"] = aligned["foreign_net"].rolling(20).sum()
            out["inv_trust_net_5d"] = aligned["inv_trust_net"].rolling(5).sum()
            out["dealer_net_5d"] = aligned["dealer_net"].rolling(5).sum()
            out["total_net_5d"] = aligned["total_net"].rolling(5).sum()

        # 讀融資融券
        try:
            mg_rows = conn.execute(
                "SELECT trade_date, margin_chg, short_chg, margin_short_ratio "
                "FROM margin_balance WHERE code = ? ORDER BY trade_date",
                (code,)
            ).fetchall()
        except Exception:
            mg_rows = []

        if mg_rows:
            mg_df = pd.DataFrame([dict(r) for r in mg_rows])
            mg_df["trade_date"] = pd.to_datetime(mg_df["trade_date"])
            mg_df = mg_df.set_index("trade_date")
            aligned = mg_df.reindex(out.index, method="ffill")
            out["margin_chg_5d"] = aligned["margin_chg"].rolling(5).sum()
            out["short_chg_5d"] = aligned["short_chg"].rolling(5).sum()
            out["margin_short_ratio"] = aligned["margin_short_ratio"]

        return out
