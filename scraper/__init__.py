"""題材爬蟲模組 - Phase 3

用法:
    from scraper import YahooFinanceScraper, ThemeScorer
    scraper = YahooFinanceScraper()
    items = scraper.fetch_latest(limit=50)
    scorer = ThemeScorer(themes=["CoWoS", "矽光子", "低軌衛星"])
    scores = scorer.score(items)
"""
from .base import BaseScraper, ScrapedArticle
from .yahoo_finance import YahooFinanceScraper, DEFAULT_THEMES
from .cnyes import CnyesScraper
from .theme_scorer import ThemeScorer, ThemeResult


SOURCE_REGISTRY = {
    "yahoo": YahooFinanceScraper,
    "cnyes": CnyesScraper,
}


def fetch_all_sources(limit_per_source: int = 30) -> list[ScrapedArticle]:
    """從所有來源各抓 N 篇，合併去重 (依 url)。"""
    seen: set[str] = set()
    all_articles: list[ScrapedArticle] = []
    for name, cls in SOURCE_REGISTRY.items():
        try:
            for art in cls().fetch_latest(limit=limit_per_source):
                key = art.url or art.title
                if key in seen:
                    continue
                seen.add(key)
                all_articles.append(art)
        except Exception:
            continue
    return all_articles


__all__ = [
    "BaseScraper",
    "ScrapedArticle",
    "YahooFinanceScraper",
    "CnyesScraper",
    "DEFAULT_THEMES",
    "ThemeScorer",
    "ThemeResult",
    "SOURCE_REGISTRY",
    "fetch_all_sources",
]
