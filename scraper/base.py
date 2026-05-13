"""
爬蟲基底類別
=============
所有財經來源 (Yahoo / Anue / MoneyDJ ...) 繼承 BaseScraper。

設計重點：
    * 每個 source 用 ScrapedArticle 統一輸出格式
    * BaseScraper 提供 _http_get 帶 UA 與基本 retry
    * 子類別實作 fetch_latest(limit) -> list[ScrapedArticle]
"""

from __future__ import annotations

import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional

import requests


@dataclass
class ScrapedArticle:
    """單篇新聞的標準化結構。"""
    title: str
    url: Optional[str] = None
    summary: str = ""
    published: Optional[str] = None  # ISO 字串
    source: str = ""
    keywords: list[str] = field(default_factory=list)

    def text_for_scoring(self) -> str:
        """組合可被關鍵字評分的文字。"""
        return f"{self.title} {self.summary}"


class BaseScraper(ABC):
    """所有爬蟲的基底。"""

    SOURCE_NAME: str = "base"
    DEFAULT_HEADERS = {
        # 一般桌面 UA，避免被當機器人擋
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/124.0.0.0 Safari/537.36"
        ),
        "Accept-Language": "zh-TW,zh;q=0.9,en;q=0.6",
    }

    def __init__(self, timeout: int = 15, retries: int = 2, retry_delay: float = 1.5) -> None:
        self.timeout = timeout
        self.retries = retries
        self.retry_delay = retry_delay
        self.session = requests.Session()
        self.session.headers.update(self.DEFAULT_HEADERS)

    # ------------------------------------------------------------------
    # HTTP 工具
    # ------------------------------------------------------------------
    def _http_get(self, url: str) -> Optional[str]:
        """帶簡單 retry 的 GET，失敗回 None。"""
        for attempt in range(self.retries + 1):
            try:
                resp = self.session.get(url, timeout=self.timeout)
                if resp.status_code == 200 and resp.text:
                    # 嘗試解碼 (Yahoo 偶爾用 UTF-8 BOM)
                    resp.encoding = resp.apparent_encoding or "utf-8"
                    return resp.text
                # 4xx 不重試
                if 400 <= resp.status_code < 500:
                    return None
            except requests.RequestException:
                pass
            if attempt < self.retries:
                time.sleep(self.retry_delay)
        return None

    # ------------------------------------------------------------------
    # 子類別必須實作
    # ------------------------------------------------------------------
    @abstractmethod
    def fetch_latest(self, limit: int = 30) -> list[ScrapedArticle]:
        """回傳最新 N 篇新聞 (時間新→舊)。"""

    # ------------------------------------------------------------------
    # 共用工具：給子類別解析 HTML 用
    # ------------------------------------------------------------------
    @staticmethod
    def _now_iso() -> str:
        return datetime.now().isoformat(timespec="seconds")
