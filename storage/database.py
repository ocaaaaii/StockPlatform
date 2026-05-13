"""
SQLite 連線與 schema 初始化
============================
DB 檔案放在 data/stocks.db，第一次呼叫時自動建表。
"""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Optional


PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
DB_PATH = DATA_DIR / "stocks.db"


SCHEMA = """
-- 自選股清單
CREATE TABLE IF NOT EXISTS watchlist (
    code        TEXT PRIMARY KEY,
    name        TEXT,
    note        TEXT,
    tags        TEXT,
    added_at    TEXT DEFAULT CURRENT_TIMESTAMP
);

-- 新聞快取
CREATE TABLE IF NOT EXISTS news_cache (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    source      TEXT NOT NULL,
    title       TEXT NOT NULL,
    url         TEXT UNIQUE,
    summary     TEXT,
    published   TEXT,
    keywords    TEXT,
    fetched_at  TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_news_published ON news_cache(published);
CREATE INDEX IF NOT EXISTS idx_news_source    ON news_cache(source);

-- 題材熱度評分
CREATE TABLE IF NOT EXISTS theme_scores (
    theme       TEXT NOT NULL,
    score_date  TEXT NOT NULL,
    mentions    INTEGER NOT NULL,
    score       REAL NOT NULL,
    related_stocks TEXT,
    PRIMARY KEY (theme, score_date)
);

-- 圖譜邊覆寫
CREATE TABLE IF NOT EXISTS supply_chain_overrides (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    from_code    TEXT NOT NULL,
    to_code      TEXT NOT NULL,
    relation     TEXT,
    theme        TEXT,
    note         TEXT,
    created_at   TEXT DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(from_code, to_code, relation)
);

-- ============ Phase 5: 基本面 / 籌碼面 ============

-- 基本面快照
CREATE TABLE IF NOT EXISTS fundamentals (
    code         TEXT NOT NULL,
    snapshot_date TEXT NOT NULL,
    pe_ratio     REAL,
    pb_ratio     REAL,
    roe          REAL,
    roa          REAL,
    dividend_yield REAL,
    eps_ttm      REAL,
    book_value   REAL,
    market_cap   REAL,
    fetched_at   TEXT DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (code, snapshot_date)
);

-- 月營收
CREATE TABLE IF NOT EXISTS monthly_revenue (
    code         TEXT NOT NULL,
    period       TEXT NOT NULL,
    revenue      REAL,
    yoy_pct      REAL,
    mom_pct      REAL,
    cumulative   REAL,
    cumulative_yoy_pct REAL,
    fetched_at   TEXT DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (code, period)
);

-- 季報 EPS
CREATE TABLE IF NOT EXISTS quarterly_earnings (
    code         TEXT NOT NULL,
    period       TEXT NOT NULL,
    eps          REAL,
    revenue      REAL,
    gross_margin REAL,
    op_margin    REAL,
    net_margin   REAL,
    revenue_yoy_pct REAL,
    fetched_at   TEXT DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (code, period)
);

-- 三大法人買賣超
CREATE TABLE IF NOT EXISTS institutional_trades (
    code         TEXT NOT NULL,
    trade_date   TEXT NOT NULL,
    foreign_net  REAL,
    inv_trust_net REAL,
    dealer_net   REAL,
    total_net    REAL,
    fetched_at   TEXT DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (code, trade_date)
);
CREATE INDEX IF NOT EXISTS idx_inst_date ON institutional_trades(trade_date);

-- 融資融券餘額
CREATE TABLE IF NOT EXISTS margin_balance (
    code         TEXT NOT NULL,
    trade_date   TEXT NOT NULL,
    margin_used  REAL,
    margin_chg   REAL,
    short_used   REAL,
    short_chg    REAL,
    margin_short_ratio REAL,
    fetched_at   TEXT DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (code, trade_date)
);
CREATE INDEX IF NOT EXISTS idx_margin_date ON margin_balance(trade_date);

-- 主力買賣超
CREATE TABLE IF NOT EXISTS major_trades (
    code         TEXT NOT NULL,
    trade_date   TEXT NOT NULL,
    top_buy      REAL,
    top_sell     REAL,
    major_net    REAL,
    fetched_at   TEXT DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (code, trade_date)
);

-- ============ Phase 5+: 全市場代號表 ============

-- 上市 + 上櫃所有股票主檔 (每週更新)
CREATE TABLE IF NOT EXISTS stocks_master (
    code         TEXT PRIMARY KEY,
    name         TEXT NOT NULL,
    industry     TEXT,
    market       TEXT NOT NULL,    -- 'TWSE' (上市) / 'TPEX' (上櫃) / 'OTHER'
    updated_at   TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_master_name ON stocks_master(name);
CREATE INDEX IF NOT EXISTS idx_master_industry ON stocks_master(industry);
"""


def init_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(SCHEMA)
    conn.commit()


def get_db(path: Optional[Path] = None) -> sqlite3.Connection:
    db_path = path or DB_PATH
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    init_schema(conn)
    return conn
