"""
基本面看板
==========
顯示估值 / 獲利 / 月營收 / 季報 EPS。
資料由 daily_update.py 每日更新，或這頁的「立即更新」按鈕觸發。
"""

from __future__ import annotations

from datetime import date

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from utils import apply_cream_theme
from fundamentals import FundamentalsFetcher
from storage import get_db, FundamentalsRepo, MonthlyRevenueRepo
from storage.repository import FundamentalsSnapshot, MonthlyRevenue


st.set_page_config(page_title="基本面", page_icon="💎", layout="wide")
apply_cream_theme()

st.title("💎 基本面看板")
st.caption("估值 / 獲利 / 月營收 / 季報 EPS — 資料由 yfinance + TWSE 公開資訊。")


@st.cache_resource
def _db():
    return get_db()


db = _db()
fund_repo = FundamentalsRepo(db)
rev_repo = MonthlyRevenueRepo(db)

# 控制
c1, c2 = st.columns([3, 1])
with c1:
    code = st.text_input("股票代號", value="2330")
with c2:
    st.write("")
    st.write("")
    refresh = st.button("🔄 立即更新", use_container_width=True)


fetcher = FundamentalsFetcher()


if refresh:
    with st.spinner("正在從 yfinance / TWSE 抓取..."):
        # 1) 估值快照
        snap = fetcher.valuation_snapshot(code)
        if snap:
            fund_repo.upsert(FundamentalsSnapshot(
                code=code,
                snapshot_date=date.today().isoformat(),
                pe_ratio=snap.pe_ratio, pb_ratio=snap.pb_ratio,
                roe=snap.roe, roa=snap.roa,
                dividend_yield=snap.dividend_yield, eps_ttm=snap.eps_ttm,
                book_value=snap.book_value, market_cap=snap.market_cap,
            ))
            st.success("✅ 估值快照已更新")

        # 2) 月營收
        rev = fetcher.monthly_revenue(code)
        if rev:
            rev_repo.upsert(MonthlyRevenue(
                code=rev.code, period=rev.period, revenue=rev.revenue,
                yoy_pct=rev.yoy_pct, mom_pct=rev.mom_pct,
                cumulative=rev.cumulative, cumulative_yoy_pct=rev.cumulative_yoy_pct,
            ))
            st.success(f"✅ 月營收已更新 ({rev.period})")


# === 估值快照 ===
st.subheader("📊 估值 / 獲利指標")
snap = fund_repo.latest(code)
if snap is None:
    st.info("DB 中沒有資料 — 按上方「🔄 立即更新」抓取一次")
else:
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("本益比 P/E", f"{snap.pe_ratio:.2f}" if snap.pe_ratio else "—")
    m2.metric("股價淨值 P/B", f"{snap.pb_ratio:.2f}" if snap.pb_ratio else "—")
    m3.metric("ROE", f"{snap.roe:.2f}%" if snap.roe else "—")
    m4.metric("殖利率", f"{snap.dividend_yield:.2f}%" if snap.dividend_yield else "—")

    m5, m6, m7, m8 = st.columns(4)
    m5.metric("ROA", f"{snap.roa:.2f}%" if snap.roa else "—")
    m6.metric("EPS (TTM)", f"{snap.eps_ttm:.2f}" if snap.eps_ttm else "—")
    m7.metric("每股淨值", f"{snap.book_value:.2f}" if snap.book_value else "—")
    m8.metric("市值 (億)", f"{snap.market_cap/1e8:.0f}" if snap.market_cap else "—")
    st.caption(f"📅 快照日期：{snap.snapshot_date}")


# === 月營收 ===
st.divider()
st.subheader("📈 月營收趨勢")
recent_rev = rev_repo.recent(code, months=12)
if not recent_rev:
    st.info("沒有月營收資料 — 按上方「🔄 立即更新」")
else:
    # 反轉為時間順序
    recent_rev = list(reversed(recent_rev))
    rev_df = pd.DataFrame([{
        "月份": r.period,
        "營收 (千元)": r.revenue,
        "YoY %": r.yoy_pct,
        "MoM %": r.mom_pct,
    } for r in recent_rev])

    # 雙軸圖：營收長條 + YoY 折線
    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=rev_df["月份"], y=rev_df["營收 (千元)"],
        name="月營收 (千元)",
        marker_color="#C28E3F",
        yaxis="y",
    ))
    if rev_df["YoY %"].notna().any():
        fig.add_trace(go.Scatter(
            x=rev_df["月份"], y=rev_df["YoY %"],
            name="YoY %", line=dict(color="#C0392B", width=2),
            yaxis="y2", mode="lines+markers",
        ))
    fig.update_layout(
        height=420,
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="#FAF6EE",
        font=dict(color="#4A3F2C"),
        margin=dict(l=10, r=10, t=20, b=10),
        yaxis=dict(title="營收 (千元)", gridcolor="rgba(74,63,44,0.08)"),
        yaxis2=dict(title="YoY %", overlaying="y", side="right", gridcolor="rgba(192,57,43,0.1)"),
        legend=dict(orientation="h", y=1.05),
    )
    fig.update_xaxes(gridcolor="rgba(74,63,44,0.08)")
    st.plotly_chart(fig, use_container_width=True)

    st.dataframe(rev_df, use_container_width=True, hide_index=True)

# === 季報 EPS ===
st.divider()
st.subheader("📋 季報 EPS / 毛利率")
eps_data = fetcher.quarterly_earnings(code, limit=8)
if not eps_data:
    st.info("yfinance 沒有提供此檔的季報資料（台股部分資料缺失，屬正常）")
else:
    def _safe_int_div(v, divisor=1000):
        if v is None or pd.isna(v):
            return None
        try:
            return int(float(v) / divisor)
        except (TypeError, ValueError):
            return None

    def _safe_round(v, d=2):
        if v is None or pd.isna(v):
            return None
        try:
            return round(float(v), d)
        except (TypeError, ValueError):
            return None

    eps_df = pd.DataFrame([{
        "季別": e.period,
        "營收 (千元)": _safe_int_div(e.revenue, 1000),
        "毛利率%": _safe_round(e.gross_margin),
        "營益率%": _safe_round(e.op_margin),
        "淨利率%": _safe_round(e.net_margin),
    } for e in eps_data])
    st.dataframe(eps_df, use_container_width=True, hide_index=True)

st.caption("💡 每日自動更新：在工作排程器設定 scripts/run_daily.bat (見「📖 使用說明」)")
