"""
主力買賣超 (簡化版：用三大法人 + 融資變化推算)
==============================================
真實「主力」需要分點券商明細，TWSE 沒有提供整批 API；
這裡用「三大法人合計 + 融資減少」近似主力進場訊號 — 屬於 best-effort。
若未來要精準，可整合券商分點資料 (商業 API)。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from .institutional import InstitutionalRow
from .margin import MarginRow


@dataclass
class MajorRow:
    code: str
    trade_date: str
    top_buy: Optional[float]
    top_sell: Optional[float]
    major_net: Optional[float]


class MajorTradesFetcher:
    """主力買賣超 (簡化推算)。"""

    @staticmethod
    def estimate(inst: Optional[InstitutionalRow],
                 margin: Optional[MarginRow]) -> Optional[MajorRow]:
        """三大法人 net + (-融資變化) 當作主力訊號代理。
        融資減少 = 散戶離場 → 主力相對買進。
        """
        if inst is None and margin is None:
            return None

        inst_net = (inst.total_net or 0) if inst else 0
        # 融資變化反向：融資減 → 正面訊號
        mg_chg = (margin.margin_chg or 0) if margin else 0
        major_net = inst_net + (-mg_chg / 1000)  # 法人單位通常是股，需要除 1000 對齊張數

        return MajorRow(
            code=(inst.code if inst else margin.code if margin else ""),
            trade_date=(inst.trade_date if inst else margin.trade_date if margin else ""),
            top_buy=None,
            top_sell=None,
            major_net=major_net,
        )
