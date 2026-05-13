"""
每日定時更新腳本 (Phase 5 完整版)
==================================
跑一次會做這些事：
    1. 預熱 yfinance 快取：把自選股的歷史價量重抓一次
    2. 抓今日三大法人 + 融資融券 (TWSE API) — 全市場一次撈
    3. 對自選股更新基本面快照 (yfinance) + 月營收 (TWSE)
    4. 爬 Yahoo + 鉅亨網最新新聞，寫入 SQLite
    5. 跑自選股的 RandomForest 預測，記錄到 log
    6. 輸出今日簡訊摘要 (印出 + 寫到 logs/)

如何排程：
    Windows: 工作排程器 (Task Scheduler) — 詳見 README
    Mac/Linux: crontab

直接執行：
    python scripts/daily_update.py
    python scripts/daily_update.py --no-ai      # 跳過 AI 預測
    python scripts/daily_update.py --no-chips   # 跳過籌碼面
    python scripts/daily_update.py --no-fund    # 跳過基本面
    python scripts/daily_update.py --no-news    # 跳過爬新聞
"""

from __future__ import annotations

import argparse
import sys
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from utils import TWStockFetcher
from storage import (
    get_db,
    WatchlistRepo, NewsRepo, ThemeRepo,
    FundamentalsRepo, MonthlyRevenueRepo,
    InstitutionalRepo, MarginRepo,
)
from storage.repository import (
    NewsItem, ThemeScore,
    FundamentalsSnapshot, MonthlyRevenue,
    InstitutionalTrade, MarginBalance,
)
from scraper import fetch_all_sources, ThemeScorer, DEFAULT_THEMES
from industry import SupplyChainGraph

LOG_DIR = ROOT / "logs"


def log(msg, fh=None):
    line = f"[{datetime.now().strftime('%H:%M:%S')}] {msg}"
    print(line)
    if fh:
        fh.write(line + "\n")


def update_market_master(fh, force: bool = False):
    """更新全市場代號表 (上市 + 上櫃)。
    預設每週一才執行；force=True 則強制更新。
    """
    from datetime import date as _date
    today = _date.today()

    db = get_db()
    try:
        from storage import MasterRepo
        from market import MarketRegistry
    except ImportError as e:
        log(f"  ⚠️ market 模組無法載入：{e}", fh)
        return

    repo = MasterRepo(db)

    # 檢查最後更新時間：超過 7 天才重抓
    if not force:
        row = db.execute(
            "SELECT MAX(updated_at) FROM stocks_master"
        ).fetchone()
        last_str = row[0] if row else None
        if last_str:
            try:
                last_dt = datetime.fromisoformat(last_str.split(".")[0])
                age_days = (datetime.now() - last_dt).days
                if age_days < 7:
                    log(f"📇 代號表已是最新 ({age_days} 天前更新，共 {repo.count()} 檔) — 跳過", fh)
                    return
            except (ValueError, AttributeError):
                pass

    log("📇 更新全市場代號表 (上市 + 上櫃)...", fh)
    try:
        stats = MarketRegistry.refresh_db(db)
        log(f"  ✅ 上市 {stats['listed']} 檔 + 上櫃 {stats['otc']} 檔 = {stats['total']} 檔", fh)
    except Exception as e:
        log(f"  ⚠️ 失敗：{type(e).__name__}: {e}", fh)


def update_quotes(fetcher, codes, fh):
    log(f"🔄 預熱 {len(codes)} 檔自選股的價量資料...", fh)
    ok = 0
    for code in codes:
        try:
            df = fetcher.history(code, period="6mo", interval="1d")
            if not df.empty:
                ok += 1
        except Exception as e:
            log(f"  ⚠️ {code} 失敗: {e}", fh)
    log(f"  ✅ {ok}/{len(codes)} 更新成功", fh)


def update_chips(codes, fh):
    """三大法人 + 融資融券 (TWSE 全市場一次撈，再過濾自選股)。"""
    log("💼 抓取三大法人 + 融資融券 (TWSE API)...", fh)
    try:
        from chips import ChipsFetcher
    except ImportError as e:
        log(f"  ⚠️ chips 模組無法載入：{e}", fh)
        return

    cf = ChipsFetcher()
    db = get_db()
    inst_repo = InstitutionalRepo(db)
    margin_repo = MarginRepo(db)

    inst_all = cf.institutional_for_date()
    margin_all = cf.margin_for_date()
    log(f"  TWSE 三大法人：全市場 {len(inst_all)} 檔", fh)
    log(f"  TWSE 融資融券：全市場 {len(margin_all)} 檔", fh)

    saved_inst = 0
    saved_mg = 0
    for code in codes:
        if code in inst_all:
            r = inst_all[code]
            inst_repo.upsert(InstitutionalTrade(
                code=r.code, trade_date=r.trade_date,
                foreign_net=r.foreign_net, inv_trust_net=r.inv_trust_net,
                dealer_net=r.dealer_net, total_net=r.total_net,
            ))
            saved_inst += 1
        if code in margin_all:
            m = margin_all[code]
            margin_repo.upsert(MarginBalance(
                code=m.code, trade_date=m.trade_date,
                margin_used=m.margin_used, margin_chg=m.margin_chg,
                short_used=m.short_used, short_chg=m.short_chg,
                margin_short_ratio=m.margin_short_ratio,
            ))
            saved_mg += 1
    log(f"  💾 自選股寫入：法人 {saved_inst} / 融資 {saved_mg}", fh)


def update_fundamentals(codes, fh):
    """估值快照 (yfinance) + 月營收 (TWSE)。"""
    log("💎 抓取基本面 (yfinance) + 月營收 (TWSE)...", fh)
    try:
        from fundamentals import FundamentalsFetcher
    except ImportError as e:
        log(f"  ⚠️ fundamentals 模組無法載入：{e}", fh)
        return

    f = FundamentalsFetcher()
    db = get_db()
    fund_repo = FundamentalsRepo(db)
    rev_repo = MonthlyRevenueRepo(db)
    today_iso = date.today().isoformat()

    saved_v = 0
    for code in codes:
        try:
            snap = f.valuation_snapshot(code)
            if snap is None:
                continue
            fund_repo.upsert(FundamentalsSnapshot(
                code=code, snapshot_date=today_iso,
                pe_ratio=snap.pe_ratio, pb_ratio=snap.pb_ratio,
                roe=snap.roe, roa=snap.roa,
                dividend_yield=snap.dividend_yield, eps_ttm=snap.eps_ttm,
                book_value=snap.book_value, market_cap=snap.market_cap,
            ))
            saved_v += 1
        except Exception as e:
            log(f"  ⚠️ {code} 估值失敗: {type(e).__name__}", fh)
    log(f"  💾 估值快照寫入：{saved_v}/{len(codes)}", fh)

    # 月營收 (全市場一次撈)
    try:
        all_rev = f.monthly_revenue_all()
        log(f"  TWSE 月營收：全市場 {len(all_rev)} 檔", fh)
        saved_r = 0
        for code in codes:
            if code in all_rev:
                r = all_rev[code]
                rev_repo.upsert(MonthlyRevenue(
                    code=r.code, period=r.period, revenue=r.revenue,
                    yoy_pct=r.yoy_pct, mom_pct=r.mom_pct,
                    cumulative=r.cumulative, cumulative_yoy_pct=r.cumulative_yoy_pct,
                ))
                saved_r += 1
        log(f"  💾 月營收寫入：{saved_r}/{len(codes)}", fh)
    except Exception as e:
        log(f"  ⚠️ 月營收失敗：{type(e).__name__}: {e}", fh)


def update_news(fh):
    log("📰 爬 Yahoo + 鉅亨網新聞...", fh)
    articles = fetch_all_sources(limit_per_source=50)
    log(f"  抓到 {len(articles)} 篇 (去重後)", fh)

    db = get_db()
    news_repo = NewsRepo(db)
    theme_repo = ThemeRepo(db)
    saved = 0
    for it in articles:
        try:
            news_repo.upsert(NewsItem(
                id=None, source=it.source, title=it.title, url=it.url,
                summary=it.summary, published=it.published,
                keywords=",".join(it.keywords or []),
            ))
            saved += 1
        except Exception:
            pass
    log(f"  💾 寫入 DB：{saved} 則", fh)

    graph = SupplyChainGraph.load_default()
    scorer = ThemeScorer(themes=DEFAULT_THEMES, graph=graph)
    results = scorer.score(articles)
    today_iso = date.today().isoformat()
    for r in results:
        theme_repo.upsert(ThemeScore(
            theme=r.theme, score_date=today_iso, mentions=r.mentions,
            score=r.score, related_stocks=",".join(r.related_stocks),
        ))
    log(f"  Top 5 題材：", fh)
    for r in results[:5]:
        log(f"    {r.theme:<10} 分數 {r.score:>5.1f}  提及 {r.mentions:>3}", fh)


def update_predictions(codes, fetcher, fh):
    log(f"🤖 跑 AI 預測 ({len(codes)} 檔，含基本面/籌碼面特徵)...", fh)
    try:
        from features import FeatureBuilder
        from ml import RandomForestModel, ModelEvaluator
    except ImportError as e:
        log(f"  ⚠️ scikit-learn 未安裝，跳過：{e}", fh)
        return

    db = get_db()
    for code in codes:
        try:
            df = fetcher.history(code, period="2y", interval="1d")
            if df.empty or len(df) < 200:
                continue
            fb = FeatureBuilder(
                include_institutional=False,
                include_fundamentals=True,
                include_chips=True,
                db_conn=db,
                label_type="direction", horizon=1,
            )
            result = fb.build(df, code=code)
            if len(result.X) < 100:
                continue
            X_tr, X_te, y_tr, y_te = ModelEvaluator.time_split(
                result.X, result.y, test_ratio=0.2
            )
            model = RandomForestModel(n_estimators=150)
            model.fit(X_tr, y_tr)
            rep = ModelEvaluator.evaluate_classification(
                y_te.values, model.predict(X_te), model.predict_proba(X_te)
            )
            last = model.predict_proba(result.X.iloc[[-1]])[0]
            log(f"  {code} ({fetcher.name_of(code)}): "
                f"看多 {last[1]*100:.1f}%  準確率 {rep.accuracy*100:.1f}%  "
                f"特徵 {len(result.feature_cols)}", fh)
        except Exception as e:
            log(f"  ⚠️ {code} 失敗: {type(e).__name__}: {e}", fh)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-ai", action="store_true")
    parser.add_argument("--no-news", action="store_true")
    parser.add_argument("--no-chips", action="store_true")
    parser.add_argument("--no-fund", action="store_true")
    parser.add_argument("--update-master", action="store_true",
                        help="強制更新全市場代號表 (預設每 7 天才更新)")
    args = parser.parse_args()

    LOG_DIR.mkdir(exist_ok=True)
    log_file = LOG_DIR / f"daily_{date.today().isoformat()}.log"

    with open(log_file, "a", encoding="utf-8") as fh:
        log("=" * 60, fh)
        log(f"每日更新開始 — {datetime.now().isoformat(timespec='seconds')}", fh)
        log("=" * 60, fh)

        db = get_db()

        # 0) 全市場代號表 (預設每 7 天才更新一次)
        update_market_master(fh, force=args.update_master)

        codes = WatchlistRepo(db).codes()
        log(f"📋 自選股 {len(codes)} 檔: {', '.join(codes) if codes else '(空清單)'}", fh)

        fetcher = TWStockFetcher()
        if codes:
            update_quotes(fetcher, codes, fh)

        if not args.no_chips and codes:
            update_chips(codes, fh)

        if not args.no_fund and codes:
            update_fundamentals(codes, fh)

        if not args.no_news:
            update_news(fh)

        if not args.no_ai and codes:
            update_predictions(codes, fetcher, fh)

        log("✅ 每日更新完成", fh)
        log("=" * 60 + "\n", fh)


if __name__ == "__main__":
    main()
