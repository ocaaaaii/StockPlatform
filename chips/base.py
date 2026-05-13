"""
ChipsFetcher：整合三個子模組
============================="""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Optional

from .institutional import InstitutionalFetcher, InstitutionalRow
from .margin import MarginFetcher, MarginRow
from .majors import MajorTradesFetcher, MajorRow


class ChipsFetcher:
    """籌碼面資料一站式取得。"""

    @staticmethod
    def _today() -> str:
        return datetime.now().strftime("%Y%m%d")

    @staticmethod
    def _latest_weekday(reference: Optional[str] = None) -> str:
        """回傳最近一個交易日 (扣掉週末)。"""
        d = datetime.strptime(reference, "%Y%m%d") if reference else datetime.now()
        while d.weekday() >= 5:
            d -= timedelta(days=1)
        return d.strftime("%Y%m%d")

    def institutional_for_date(self, date_yyyymmdd: Optional[str] = None) -> dict[str, InstitutionalRow]:
        date = date_yyyymmdd or self._latest_weekday()
        return InstitutionalFetcher.fetch_date(date)

    def margin_for_date(self, date_yyyymmdd: Optional[str] = None) -> dict[str, MarginRow]:
        date = date_yyyymmdd or self._latest_weekday()
        return MarginFetcher.fetch_date(date)

    def majors_estimated(self, inst_dict, margin_dict) -> dict[str, MajorRow]:
        """根據三大法人 + 融資變化估算主力訊號。"""
        out: dict[str, MajorRow] = {}
        all_codes = set(inst_dict.keys()) | set(margin_dict.keys())
        for code in all_codes:
            est = MajorTradesFetcher.estimate(inst_dict.get(code), margin_dict.get(code))
            if est is not None:
                out[code] = est
        return out
