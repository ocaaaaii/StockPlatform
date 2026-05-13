"""
Repository 模式：把 SQL 細節包裝在類別裡
=========================================
UI / 業務邏輯只跟 Repo 對話，不直接寫 SQL。
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime
from typing import Iterable, Optional


# ---------------------------------------------------------------
# Watchlist
# ---------------------------------------------------------------
@dataclass
class WatchItem:
    code: str
    name: Optional[str] = None
    note: Optional[str] = None
    tags: Optional[str] = None
    added_at: Optional[str] = None


class WatchlistRepo:
    """自選股清單 CRUD。"""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self.conn = conn

    def all(self) -> list[WatchItem]:
        rows = self.conn.execute(
            "SELECT code, name, note, tags, added_at "
            "FROM watchlist ORDER BY added_at DESC"
        ).fetchall()
        return [WatchItem(**dict(r)) for r in rows]

    def add(self, code: str, name: str = "", note: str = "", tags: str = "") -> bool:
        """新增；若已存在回傳 False。"""
        try:
            self.conn.execute(
                "INSERT INTO watchlist (code, name, note, tags) VALUES (?, ?, ?, ?)",
                (code, name, note, tags),
            )
            self.conn.commit()
            return True
        except sqlite3.IntegrityError:
            return False

    def remove(self, code: str) -> bool:
        cur = self.conn.execute("DELETE FROM watchlist WHERE code = ?", (code,))
        self.conn.commit()
        return cur.rowcount > 0

    def update_note(self, code: str, note: str) -> None:
        self.conn.execute("UPDATE watchlist SET note = ? WHERE code = ?", (note, code))
        self.conn.commit()

    def codes(self) -> list[str]:
        return [w.code for w in self.all()]


# ---------------------------------------------------------------
# News
# ---------------------------------------------------------------
@dataclass
class NewsItem:
    id: Optional[int]
    source: str
    title: str
    url: Optional[str]
    summary: Optional[str]
    published: Optional[str]
    keywords: Optional[str]
    fetched_at: Optional[str] = None


class NewsRepo:
    """財經新聞快取。"""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self.conn = conn

    def upsert(self, item: NewsItem) -> None:
        self.conn.execute(
            """INSERT INTO news_cache (source, title, url, summary, published, keywords)
               VALUES (?,?,?,?,?,?)
               ON CONFLICT(url) DO UPDATE SET
                   title=excluded.title,
                   summary=excluded.summary,
                   published=excluded.published,
                   keywords=excluded.keywords""",
            (item.source, item.title, item.url, item.summary,
             item.published, item.keywords),
        )
        self.conn.commit()

    def bulk_upsert(self, items: Iterable[NewsItem]) -> int:
        n = 0
        for it in items:
            self.upsert(it)
            n += 1
        return n

    def recent(self, days: int = 7, source: Optional[str] = None) -> list[NewsItem]:
        sql = (
            "SELECT id, source, title, url, summary, published, keywords, fetched_at "
            "FROM news_cache WHERE 1=1"
        )
        params: list = []
        if days:
            sql += " AND COALESCE(published, fetched_at) >= datetime('now', ?)"
            params.append(f"-{days} day")
        if source:
            sql += " AND source = ?"
            params.append(source)
        sql += " ORDER BY COALESCE(published, fetched_at) DESC LIMIT 500"
        rows = self.conn.execute(sql, params).fetchall()
        return [NewsItem(**dict(r)) for r in rows]

    def count(self) -> int:
        return int(self.conn.execute("SELECT COUNT(*) FROM news_cache").fetchone()[0])


# ---------------------------------------------------------------
# Theme scores
# ---------------------------------------------------------------
@dataclass
class ThemeScore:
    theme: str
    score_date: str
    mentions: int
    score: float
    related_stocks: Optional[str] = None


class ThemeRepo:
    """題材熱度評分。"""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self.conn = conn

    def upsert(self, score: ThemeScore) -> None:
        self.conn.execute(
            """INSERT INTO theme_scores (theme, score_date, mentions, score, related_stocks)
               VALUES (?,?,?,?,?)
               ON CONFLICT(theme, score_date) DO UPDATE SET
                   mentions = excluded.mentions,
                   score = excluded.score,
                   related_stocks = excluded.related_stocks""",
            (score.theme, score.score_date, score.mentions, score.score, score.related_stocks),
        )
        self.conn.commit()

    def latest(self, top_k: int = 20) -> list[ThemeScore]:
        # 用「最新日期」往前取
        latest_date = self.conn.execute(
            "SELECT MAX(score_date) FROM theme_scores"
        ).fetchone()[0]
        if not latest_date:
            return []
        rows = self.conn.execute(
            "SELECT theme, score_date, mentions, score, related_stocks "
            "FROM theme_scores WHERE score_date = ? "
            "ORDER BY score DESC LIMIT ?",
            (latest_date, top_k),
        ).fetchall()
        return [ThemeScore(**dict(r)) for r in rows]

    def history(self, theme: str, days: int = 30) -> list[ThemeScore]:
        rows = self.conn.execute(
            "SELECT theme, score_date, mentions, score, related_stocks "
            "FROM theme_scores "
            "WHERE theme = ? AND score_date >= date('now', ?) "
            "ORDER BY score_date ASC",
            (theme, f"-{days} day"),
        ).fetchall()
        return [ThemeScore(**dict(r)) for r in rows]



# ===================================================================
# Phase 5 — 基本面 / 籌碼面 Repository
# ===================================================================

@dataclass
class FundamentalsSnapshot:
    code: str
    snapshot_date: str
    pe_ratio: Optional[float] = None
    pb_ratio: Optional[float] = None
    roe: Optional[float] = None
    roa: Optional[float] = None
    dividend_yield: Optional[float] = None
    eps_ttm: Optional[float] = None
    book_value: Optional[float] = None
    market_cap: Optional[float] = None


class FundamentalsRepo:
    """基本面估值 / 獲利指標。"""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self.conn = conn

    def upsert(self, snap: FundamentalsSnapshot) -> None:
        self.conn.execute(
            """INSERT INTO fundamentals
               (code, snapshot_date, pe_ratio, pb_ratio, roe, roa,
                dividend_yield, eps_ttm, book_value, market_cap)
               VALUES (?,?,?,?,?,?,?,?,?,?)
               ON CONFLICT(code, snapshot_date) DO UPDATE SET
                   pe_ratio=excluded.pe_ratio, pb_ratio=excluded.pb_ratio,
                   roe=excluded.roe, roa=excluded.roa,
                   dividend_yield=excluded.dividend_yield, eps_ttm=excluded.eps_ttm,
                   book_value=excluded.book_value, market_cap=excluded.market_cap""",
            (snap.code, snap.snapshot_date, snap.pe_ratio, snap.pb_ratio,
             snap.roe, snap.roa, snap.dividend_yield, snap.eps_ttm,
             snap.book_value, snap.market_cap),
        )
        self.conn.commit()

    def latest(self, code: str) -> Optional[FundamentalsSnapshot]:
        row = self.conn.execute(
            """SELECT code, snapshot_date, pe_ratio, pb_ratio, roe, roa,
                      dividend_yield, eps_ttm, book_value, market_cap
               FROM fundamentals WHERE code = ?
               ORDER BY snapshot_date DESC LIMIT 1""",
            (code,)
        ).fetchone()
        if not row:
            return None
        d = dict(row)
        return FundamentalsSnapshot(**d)


@dataclass
class MonthlyRevenue:
    code: str
    period: str
    revenue: Optional[float] = None
    yoy_pct: Optional[float] = None
    mom_pct: Optional[float] = None
    cumulative: Optional[float] = None
    cumulative_yoy_pct: Optional[float] = None


class MonthlyRevenueRepo:
    def __init__(self, conn: sqlite3.Connection) -> None:
        self.conn = conn

    def upsert(self, rev: MonthlyRevenue) -> None:
        self.conn.execute(
            """INSERT INTO monthly_revenue
               (code, period, revenue, yoy_pct, mom_pct, cumulative, cumulative_yoy_pct)
               VALUES (?,?,?,?,?,?,?)
               ON CONFLICT(code, period) DO UPDATE SET
                   revenue=excluded.revenue, yoy_pct=excluded.yoy_pct,
                   mom_pct=excluded.mom_pct, cumulative=excluded.cumulative,
                   cumulative_yoy_pct=excluded.cumulative_yoy_pct""",
            (rev.code, rev.period, rev.revenue, rev.yoy_pct, rev.mom_pct,
             rev.cumulative, rev.cumulative_yoy_pct),
        )
        self.conn.commit()

    def recent(self, code: str, months: int = 12) -> list[MonthlyRevenue]:
        rows = self.conn.execute(
            """SELECT code, period, revenue, yoy_pct, mom_pct, cumulative, cumulative_yoy_pct
               FROM monthly_revenue WHERE code = ?
               ORDER BY period DESC LIMIT ?""",
            (code, months)
        ).fetchall()
        return [MonthlyRevenue(**dict(r)) for r in rows]


@dataclass
class InstitutionalTrade:
    code: str
    trade_date: str
    foreign_net: Optional[float] = None
    inv_trust_net: Optional[float] = None
    dealer_net: Optional[float] = None
    total_net: Optional[float] = None


class InstitutionalRepo:
    """三大法人買賣超。"""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self.conn = conn

    def upsert(self, t: InstitutionalTrade) -> None:
        self.conn.execute(
            """INSERT INTO institutional_trades
               (code, trade_date, foreign_net, inv_trust_net, dealer_net, total_net)
               VALUES (?,?,?,?,?,?)
               ON CONFLICT(code, trade_date) DO UPDATE SET
                   foreign_net=excluded.foreign_net,
                   inv_trust_net=excluded.inv_trust_net,
                   dealer_net=excluded.dealer_net,
                   total_net=excluded.total_net""",
            (t.code, t.trade_date, t.foreign_net, t.inv_trust_net,
             t.dealer_net, t.total_net),
        )
        self.conn.commit()

    def bulk_upsert(self, trades: list[InstitutionalTrade]) -> int:
        n = 0
        for t in trades:
            self.upsert(t); n += 1
        return n

    def recent(self, code: str, days: int = 60) -> list[InstitutionalTrade]:
        rows = self.conn.execute(
            """SELECT code, trade_date, foreign_net, inv_trust_net, dealer_net, total_net
               FROM institutional_trades
               WHERE code = ? ORDER BY trade_date DESC LIMIT ?""",
            (code, days)
        ).fetchall()
        return [InstitutionalTrade(**dict(r)) for r in rows]


@dataclass
class MarginBalance:
    code: str
    trade_date: str
    margin_used: Optional[float] = None
    margin_chg: Optional[float] = None
    short_used: Optional[float] = None
    short_chg: Optional[float] = None
    margin_short_ratio: Optional[float] = None


class MarginRepo:
    """融資融券餘額。"""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self.conn = conn

    def upsert(self, m: MarginBalance) -> None:
        self.conn.execute(
            """INSERT INTO margin_balance
               (code, trade_date, margin_used, margin_chg, short_used, short_chg, margin_short_ratio)
               VALUES (?,?,?,?,?,?,?)
               ON CONFLICT(code, trade_date) DO UPDATE SET
                   margin_used=excluded.margin_used,
                   margin_chg=excluded.margin_chg,
                   short_used=excluded.short_used,
                   short_chg=excluded.short_chg,
                   margin_short_ratio=excluded.margin_short_ratio""",
            (m.code, m.trade_date, m.margin_used, m.margin_chg,
             m.short_used, m.short_chg, m.margin_short_ratio),
        )
        self.conn.commit()

    def recent(self, code: str, days: int = 60) -> list[MarginBalance]:
        rows = self.conn.execute(
            """SELECT code, trade_date, margin_used, margin_chg,
                      short_used, short_chg, margin_short_ratio
               FROM margin_balance
               WHERE code = ? ORDER BY trade_date DESC LIMIT ?""",
            (code, days)
        ).fetchall()
        return [MarginBalance(**dict(r)) for r in rows]


@dataclass
class MajorTrade:
    code: str
    trade_date: str
    top_buy: Optional[float] = None
    top_sell: Optional[float] = None
    major_net: Optional[float] = None


class MajorTradesRepo:
    """主力買賣超 (前 15 大券商)。"""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self.conn = conn

    def upsert(self, m: MajorTrade) -> None:
        self.conn.execute(
            """INSERT INTO major_trades
               (code, trade_date, top_buy, top_sell, major_net)
               VALUES (?,?,?,?,?)
               ON CONFLICT(code, trade_date) DO UPDATE SET
                   top_buy=excluded.top_buy,
                   top_sell=excluded.top_sell,
                   major_net=excluded.major_net""",
            (m.code, m.trade_date, m.top_buy, m.top_sell, m.major_net),
        )
        self.conn.commit()

    def recent(self, code: str, days: int = 60) -> list[MajorTrade]:
        rows = self.conn.execute(
            """SELECT code, trade_date, top_buy, top_sell, major_net
               FROM major_trades
               WHERE code = ? ORDER BY trade_date DESC LIMIT ?""",
            (code, days)
        ).fetchall()
        return [MajorTrade(**dict(r)) for r in rows]



# ===================================================================
# Phase 5+ — 全市場代號表
# ===================================================================

@dataclass
class StockMaster:
    code: str
    name: str
    industry: Optional[str] = None
    market: str = "TWSE"
    updated_at: Optional[str] = None


class MasterRepo:
    """全市場代號表 (上市 + 上櫃)。"""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self.conn = conn

    def upsert(self, m: StockMaster) -> None:
        self.conn.execute(
            """INSERT INTO stocks_master (code, name, industry, market, updated_at)
               VALUES (?,?,?,?, CURRENT_TIMESTAMP)
               ON CONFLICT(code) DO UPDATE SET
                   name=excluded.name,
                   industry=excluded.industry,
                   market=excluded.market,
                   updated_at=CURRENT_TIMESTAMP""",
            (m.code, m.name, m.industry, m.market),
        )

    def bulk_upsert(self, items) -> int:
        n = 0
        for m in items:
            self.upsert(m)
            n += 1
        self.conn.commit()
        return n

    def get(self, code: str):
        row = self.conn.execute(
            "SELECT code, name, industry, market, updated_at "
            "FROM stocks_master WHERE code = ?",
            (code,)
        ).fetchone()
        return StockMaster(**dict(row)) if row else None

    def name_of(self, code: str):
        row = self.conn.execute(
            "SELECT name FROM stocks_master WHERE code = ?",
            (code,)
        ).fetchone()
        return row["name"] if row else None

    def search(self, query: str, limit: int = 20):
        """模糊搜尋名稱或代號。"""
        q = f"%{query}%"
        rows = self.conn.execute(
            "SELECT code, name, industry, market, updated_at "
            "FROM stocks_master "
            "WHERE code LIKE ? OR name LIKE ? "
            "ORDER BY market, code LIMIT ?",
            (q, q, limit)
        ).fetchall()
        return [StockMaster(**dict(r)) for r in rows]

    def all_codes(self, market = None):
        """傳回所有代號 (可篩市場)。"""
        if market:
            rows = self.conn.execute(
                "SELECT code FROM stocks_master WHERE market = ? ORDER BY code",
                (market,)
            ).fetchall()
        else:
            rows = self.conn.execute(
                "SELECT code FROM stocks_master ORDER BY code"
            ).fetchall()
        return [r["code"] for r in rows]

    def count(self) -> int:
        return int(self.conn.execute(
            "SELECT COUNT(*) FROM stocks_master"
        ).fetchone()[0])
