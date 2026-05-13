"""
Yahoo 奇摩股市新聞爬蟲 (v2 - 更寬鬆 + 多路徑)
=============================================
策略：
    1. 同時嘗試多個 Yahoo TW 端點
    2. 解析時不再只看 href 前綴，而是抓「有實質中文標題」的 anchor
    3. 多重路徑：news listing / RSS / category 頁面
    4. 若全失敗，回傳空 list 而不丟 exception
"""

from __future__ import annotations

import re
from typing import Optional
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from .base import BaseScraper, ScrapedArticle


# 預設關注的熱門題材
DEFAULT_THEMES = [
    "CoWoS", "AI 伺服器", "矽光子", "低軌衛星", "電動車", "重電",
    "資料中心", "HBM", "散熱", "ABF", "GaN", "GaAs",
    "車用半導體", "AI PC", "光通訊", "封測", "晶圓代工",
]


class YahooFinanceScraper(BaseScraper):
    """抓取 Yahoo 奇摩股市新聞列表 (寬鬆版)。"""

    SOURCE_NAME = "yahoo"

    # 多個候選端點，依序試
    CANDIDATE_URLS = [
        "https://tw.stock.yahoo.com/news",
        "https://tw.stock.yahoo.com/news/",
        "https://tw.stock.yahoo.com/class-quote?cat=tw-news",
        "https://tw.news.yahoo.com/finance",
    ]

    BASE_URL = "https://tw.stock.yahoo.com/news"

    def fetch_latest(self, limit: int = 30) -> list:
        """依序試多個端點，回傳第一個有結果的列表。"""
        for url in self.CANDIDATE_URLS:
            html = self._http_get(url)
            if not html:
                continue
            articles = self.parse_listing(html, limit=limit, base_url=url)
            if articles:
                return articles
        return []

    @classmethod
    def parse_listing(cls, html: str, limit: int = 30,
                      base_url: str = "https://tw.stock.yahoo.com/") -> list:
        soup = BeautifulSoup(html, "html.parser")
        seen_urls = set()
        seen_titles = set()
        articles = []

        for a in soup.find_all("a", href=True):
            href = a["href"].strip()
            if not href or href.startswith("#") or href.startswith("javascript:"):
                continue

            title = " ".join(a.get_text(strip=True, separator=" ").split())

            if len(title) < 10:
                continue
            if cls._is_nav_or_ad(title):
                continue
            if cls._is_pure_ascii(title):
                continue

            url = urljoin(base_url, href)
            if url in seen_urls or title in seen_titles:
                continue

            if not cls._is_likely_news_url(url):
                continue

            seen_urls.add(url)
            seen_titles.add(title)
            articles.append(ScrapedArticle(
                title=title,
                url=url,
                summary=cls._extract_summary(a),
                source=cls.SOURCE_NAME,
                published=None,
            ))
            if len(articles) >= limit:
                break

        return articles

    _NAV_KEYWORDS = (
        "下載 App", "下載App", "登入", "註冊", "看更多", "服務條款", "隱私權",
        "回首頁", "繁體中文", "Yahoo 首頁", "幫助說明", "意見回饋", "全站搜尋",
        "立即下載", "立刻申辦", "立即查看",
    )

    _NEWS_URL_HINTS = (
        "/news/", "/finance/", "-news-", "/article/",
    )

    @classmethod
    def _is_nav_or_ad(cls, title: str) -> bool:
        return any(k in title for k in cls._NAV_KEYWORDS)

    @staticmethod
    def _is_pure_ascii(s: str) -> bool:
        return all(ord(c) < 128 for c in s)

    @classmethod
    def _is_likely_news_url(cls, url: str) -> bool:
        return any(h in url for h in cls._NEWS_URL_HINTS)

    @staticmethod
    def _extract_summary(a) -> str:
        parent = a.find_parent()
        if not parent:
            return ""
        for p in parent.find_all(["p", "span"], limit=6):
            txt = " ".join(p.get_text(strip=True, separator=" ").split())
            if len(txt) > 20 and not (txt.startswith("Yahoo") or txt.startswith("廣告")):
                return txt[:200]
        return ""
