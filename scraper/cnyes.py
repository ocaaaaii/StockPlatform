"""
鉅亨網 (CNYES) 新聞爬蟲
======================
鉅亨網提供穩定的 JSON API：
    https://api.cnyes.com/media/api/v1/newslist/category/headline?limit=30

回傳格式 (簡化)：
    {
        "items": {
            "data": [
                {"title": "...", "summary": "...", "publishAt": 169...,
                 "newsId": 5xxx, ...}
            ]
        }
    }

文章頁面：
    https://news.cnyes.com/news/id/{newsId}
"""

from __future__ import annotations

import json
from datetime import datetime
from typing import Optional

import requests

from .base import BaseScraper, ScrapedArticle


class CnyesScraper(BaseScraper):
    """鉅亨網新聞爬蟲 (走 JSON API，穩定度高)。"""

    SOURCE_NAME = "cnyes"

    # 多個分類 API：headline (頭條) / tw_stock (台股) / wd_stock (國際)
    API_ENDPOINTS = [
        "https://api.cnyes.com/media/api/v1/newslist/category/tw_stock?limit=30",
        "https://api.cnyes.com/media/api/v1/newslist/category/headline?limit=30",
    ]
    ARTICLE_URL = "https://news.cnyes.com/news/id/{news_id}"

    def fetch_latest(self, limit: int = 30) -> list[ScrapedArticle]:
        articles: list[ScrapedArticle] = []
        seen_ids: set[int] = set()

        for api_url in self.API_ENDPOINTS:
            text = self._http_get(api_url)
            if not text:
                continue
            try:
                data = json.loads(text)
            except (json.JSONDecodeError, TypeError):
                continue

            items = data.get("items", {}).get("data", [])
            for it in items:
                news_id = it.get("newsId")
                if news_id is None or news_id in seen_ids:
                    continue
                seen_ids.add(news_id)

                title = (it.get("title") or "").strip()
                if not title:
                    continue

                summary = (it.get("summary") or "").strip()
                # publishAt 是 Unix 秒
                pub = it.get("publishAt")
                published_iso: Optional[str] = None
                if isinstance(pub, (int, float)):
                    try:
                        published_iso = datetime.fromtimestamp(pub).isoformat(timespec="seconds")
                    except (OSError, ValueError):
                        pass

                articles.append(ScrapedArticle(
                    title=title,
                    url=self.ARTICLE_URL.format(news_id=news_id),
                    summary=summary,
                    source=self.SOURCE_NAME,
                    published=published_iso,
                ))
                if len(articles) >= limit:
                    return articles

        return articles
