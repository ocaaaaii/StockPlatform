"""籌碼面模組 - Phase 5

用法:
    from chips import ChipsFetcher
    cf = ChipsFetcher()
    inst = cf.institutional_for_date("20260512")    # 三大法人
    mgn  = cf.margin_for_date("20260512")            # 融資融券
"""
from .institutional import InstitutionalFetcher
from .margin import MarginFetcher
from .majors import MajorTradesFetcher
from .base import ChipsFetcher

__all__ = [
    "ChipsFetcher",
    "InstitutionalFetcher",
    "MarginFetcher",
    "MajorTradesFetcher",
]
