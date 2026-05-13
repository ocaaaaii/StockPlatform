"""
籌碼面看板
==========
顯示三大法人買賣超 / 融資融券變化 / 主力訊號。
"""

from __future__ import annotations

from datetime import date, datetime

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

from utils import apply_cream_theme
from chips import ChipsFetcher
from storage import get_db, InstitutionalRepo, MarginRepo
from storage.repository import InstitutionalTrade, MarginBalance


st.set_page_config(page_title="籌碼面", page_icon="📊", layout="wide")
apply_cream_theme()

st.title("📊 籌碼面看板")
st.caption("三大法人 / 融資融券 / 主力動向 — 資料來自 TWSE 公開 API。")


@st.cache_resource
def _db():
    return get_db()


db = _db()
inst_repo = InstitutionalRepo(db)
margin_repo = MarginRepo(db)


# 控制
c1, c2 = st.columns([3, 1])
with c1:
    code = st.text_input("股票代號", value="2330")
with c2:
    st.write("")
    st.write("")
    refresh = st.button("🔄 抓取最新一日", use_container_width=True)


if refresh:
    with st.spinner("正在從 TWSE 抓取..."):
        cf = ChipsFetcher()
        inst_dict = cf.institutional_for_date()
        margin_dict = cf.margin_for_date()

        if code in inst_dict:
            r = inst_dict[code]
            inst_repo.upsert(InstitutionalTrade(
                code=r.code, trade_date=r.trade_date,
                foreign_net=r.foreign_net, inv_trust_net=r.inv_trust_net,
                dealer_net=r.dealer_net, total_net=r.total_net,
            ))
            st.success(f"✅ 三大法人已更新 ({r.trade_date})")
        if code in margin_dict:
            m = margin_dict[code]
            margin_repo.upsert(MarginBalance(
                code=m.code, trade_date=m.trade_date,
                margin_used=m.margin_used, margin_chg=m.margin_chg,
                short_used=m.short_used, short_chg=m.short_chg,
                margin_short_ratio=m.margin_short_ratio,
            ))
            st.success(f"✅ 融資融券已更新 ({m.trade_date})")


# === 三大法人 ===
st.subheader("💼 三大法人買賣超")
inst_rows = inst_repo.recent(code, days=60)
if not inst_rows:
    st.info("DB 中沒有三大法人資料 — 按上方「🔄 抓取最新一日」")
else:
    inst_rows = list(reversed(inst_rows))
    df = pd.DataFrame([{
        "日期": r.trade_date,
        "外資": r.foreign_net,
        "投信": r.inv_trust_net,
        "自營": r.dealer_net,
        "合計": r.total_net,
    } for r in inst_rows])

    # 顯示最近一日
    last = inst_rows[-1]
    m1, m2, m3, m4 = st.columns(4)
    def fmt(v):
        if v is None: return "—"
        sign = "+" if v >= 0 else ""
        return f"{sign}{int(v/1000):,} 張"
    m1.metric("外資", fmt(last.foreign_net))
    m2.metric("投信", fmt(last.inv_trust_net))
    m3.metric("自營", fmt(last.dealer_net))
    m4.metric("合計", fmt(last.total_net))
    st.caption(f"📅 最新交易日：{last.trade_date}")

    # 圖
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True,
                        vertical_spacing=0.06, row_heights=[0.55, 0.45],
                        subplot_titles=("每日買賣超 (張)", "累計買賣超 (張)"))
    colors_bar = {"外資": "#C28E3F", "投信": "#C0392B", "自營": "#2C7A4E"}
    for col in ("外資", "投信", "自營"):
        vals = (df[col] / 1000).round()
        fig.add_trace(go.Bar(x=df["日期"], y=vals, name=col,
                             marker_color=colors_bar[col]), row=1, col=1)
    fig.update_layout(barmode="relative")

    for col in ("外資", "投信", "自營"):
        cum = (df[col].fillna(0).cumsum() / 1000).round()
        fig.add_trace(go.Scatter(x=df["日期"], y=cum, name=f"{col} (累計)",
                                 line=dict(color=colors_bar[col], width=1.6),
                                 showlegend=False), row=2, col=1)

    fig.update_layout(
        height=560, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="#FAF6EE",
        font=dict(color="#4A3F2C"), margin=dict(l=10, r=10, t=40, b=10),
        legend=dict(orientation="h", y=1.08),
    )
    fig.update_xaxes(gridcolor="rgba(74,63,44,0.08)")
    fig.update_yaxes(gridcolor="rgba(74,63,44,0.08)")
    st.plotly_chart(fig, use_container_width=True)


# === 融資融券 ===
st.divider()
st.subheader("💰 融資融券")
mg_rows = margin_repo.recent(code, days=60)
if not mg_rows:
    st.info("DB 中沒有融資融券資料")
else:
    mg_rows = list(reversed(mg_rows))
    mg_df = pd.DataFrame([{
        "日期": r.trade_date,
        "融資餘額 (張)": r.margin_used,
        "融資變化": r.margin_chg,
        "融券餘額 (張)": r.short_used,
        "融券變化": r.short_chg,
        "資券比%": r.margin_short_ratio,
    } for r in mg_rows])

    last = mg_rows[-1]
    m1, m2, m3 = st.columns(3)
    m1.metric("融資餘額", f"{int(last.margin_used):,}" if last.margin_used else "—",
              delta=f"{int(last.margin_chg):+,}" if last.margin_chg else None)
    m2.metric("融券餘額", f"{int(last.short_used):,}" if last.short_used else "—",
              delta=f"{int(last.short_chg):+,}" if last.short_chg else None)
    m3.metric("資券比", f"{last.margin_short_ratio:.2f}%" if last.margin_short_ratio else "—")
    st.caption(f"📅 最新交易日：{last.trade_date}")

    fig2 = go.Figure()
    fig2.add_trace(go.Scatter(x=mg_df["日期"], y=mg_df["融資餘額 (張)"],
                              name="融資餘額", line=dict(color="#C28E3F", width=2)))
    fig2.add_trace(go.Scatter(x=mg_df["日期"], y=mg_df["融券餘額 (張)"],
                              name="融券餘額", line=dict(color="#2C7A4E", width=2),
                              yaxis="y2"))
    fig2.update_layout(
        height=360, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="#FAF6EE",
        font=dict(color="#4A3F2C"), margin=dict(l=10, r=10, t=10, b=10),
        yaxis=dict(title="融資餘額"),
        yaxis2=dict(title="融券餘額", overlaying="y", side="right"),
        legend=dict(orientation="h", y=1.05),
    )
    fig2.update_xaxes(gridcolor="rgba(74,63,44,0.08)")
    fig2.update_yaxes(gridcolor="rgba(74,63,44,0.08)")
    st.plotly_chart(fig2, use_container_width=True)


st.divider()
st.caption("📌 三大法人單位通常為「股」，本頁圖表自動換算為「張」(÷1000) 方便閱讀。")
st.caption("💡 每日自動更新：scripts/daily_update.py 已包含籌碼面撈取，配工作排程器即可。")
