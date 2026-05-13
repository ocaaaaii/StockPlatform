"""
題材熱度評分
==============
給一組新聞和一組題材關鍵字，算出每個題材的：
    - mentions      : 該題材在新聞中被提到幾次
    - articles      : 命中該題材的文章列表
    - score         : 0~100 的標準化熱度分數
    - related_stocks: 從 SupplyChainGraph 反查的相關個股

評分邏輯：
    raw_score   = mentions × weight(出現位置：標題權重 2、摘要權重 1)
    score (0~100) = NumPy min-max normalize across all themes
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

import numpy as np

from .base import ScrapedArticle


@dataclass
class ThemeResult:
    theme: str
    mentions: int
    raw_score: float
    score: float                  # 0~100
    articles: list[ScrapedArticle] = field(default_factory=list)
    related_stocks: list[str] = field(default_factory=list)


class ThemeScorer:
    """關鍵字熱度評分器。"""

    TITLE_WEIGHT = 2.0
    SUMMARY_WEIGHT = 1.0

    def __init__(self, themes: list[str], graph=None) -> None:
        """
        Args:
            themes: 要評分的題材關鍵字 (例 ["CoWoS", "矽光子", ...])
            graph: 可選的 SupplyChainGraph，用來反查相關個股
        """
        self.themes = themes
        self.graph = graph

    # ------------------------------------------------------------------
    # 主入口
    # ------------------------------------------------------------------
    def score(self, articles: list[ScrapedArticle]) -> list[ThemeResult]:
        results: list[ThemeResult] = []
        raw_scores: list[float] = []

        for theme in self.themes:
            mentions = 0
            raw = 0.0
            hit_articles: list[ScrapedArticle] = []

            for art in articles:
                t_hits = art.title.count(theme)
                s_hits = art.summary.count(theme)
                if t_hits + s_hits > 0:
                    mentions += t_hits + s_hits
                    raw += t_hits * self.TITLE_WEIGHT + s_hits * self.SUMMARY_WEIGHT
                    art.keywords = list(set((art.keywords or []) + [theme]))
                    hit_articles.append(art)

            related = self._related_stocks(theme) if self.graph else []
            results.append(ThemeResult(
                theme=theme,
                mentions=mentions,
                raw_score=raw,
                score=0.0,  # 待標準化
                articles=hit_articles,
                related_stocks=related,
            ))
            raw_scores.append(raw)

        # NumPy 標準化到 0~100
        arr = np.array(raw_scores, dtype=float)
        if arr.max() > 0:
            normalized = (arr - arr.min()) / (arr.max() - arr.min()) * 100
        else:
            normalized = np.zeros_like(arr)

        for r, s in zip(results, normalized):
            r.score = float(round(s, 1))

        # 依熱度由高到低
        results.sort(key=lambda r: r.score, reverse=True)
        return results

    # ------------------------------------------------------------------
    # 輔助：從供應鏈圖譜找相關個股
    # ------------------------------------------------------------------
    def _related_stocks(self, theme: str) -> list[str]:
        if self.graph is None:
            return []
        try:
            return self.graph.by_theme(theme)
        except Exception:
            return []
