"""
技術指標頁
==========
RSI / MACD / 布林通道 / 乖離率 多指標同框比較。
"""

from __future__ import annotations

import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

from utils import TWStockFetcher, TechnicalIndicators, apply_cream_theme


st.set_page_config(page_title="技術指標", page_icon="📊", layout="wide")
apply_cream_theme()

st.title("📊 技術指標分析")
st.caption("RSI / MACD / 布林通道 / 乖離率 多指標同框比較。")

fetcher = TWStockFetcher()

col1, col2 = st.columns([2, 2])
with col1:
    code = st.text_input("股票代號", value="2330")
with col2:
    period = st.selectbox("查詢區間", options=["3mo", "6mo", "1y", "2y", "5y"], index=1)

df = fetcher.history(code, period=period, interval="1d")
if df.empty:
    st.error(f"找不到代號 `{code}` 的資料。")
    st.stop()

enriched = TechnicalIndicators.enrich(df)

fig = make_subplots(
    rows=4, cols=1, shared_xaxes=True,
    vertical_spacing=0.05, row_heights=[0.4, 0.2, 0.2, 0.2],
    subplot_titles=("", "RSI(14)", "MACD", "20日乖離率 (%)"),
)

# 第一格：收盤 + 布林
fig.add_trace(go.Scatter(x=enriched.index, y=enriched["Close"],
                         name="Close", line=dict(color="#4A3F2C", width=1.5)), row=1, col=1)
fig.add_trace(go.Scatter(x=enriched.index, y=enriched["BB_Upper"],
                         name="BB Upper", line=dict(color="#C28E3F", width=0.7, dash="dot")), row=1, col=1)
fig.add_trace(go.Scatter(x=enriched.index, y=enriched["BB_Mid"],
                         name="BB Mid", line=dict(color="#8C7B5C", width=0.7)), row=1, col=1)
fig.add_trace(go.Scatter(x=enriched.index, y=enriched["BB_Lower"],
                         name="BB Lower", line=dict(color="#C28E3F", width=0.7, dash="dot"),
                         fill="tonexty", fillcolor="rgba(194,142,63,0.08)"), row=1, col=1)

# RSI
fig.add_trace(go.Scatter(x=enriched.index, y=enriched["RSI14"],
                         name="RSI(14)", line=dict(color="#C28E3F", width=1.4)), row=2, col=1)
fig.add_hline(y=70, line=dict(color="#C0392B", width=0.6, dash="dash"), row=2, col=1)
fig.add_hline(y=30, line=dict(color="#2C7A4E", width=0.6, dash="dash"), row=2, col=1)

# MACD
fig.add_trace(go.Bar(x=enriched.index, y=enriched["MACD_Hist"],
                     name="MACD Hist",
                     marker_color=[("#C0392B" if v >= 0 else "#2C7A4E")
                                   for v in enriched["MACD_Hist"]],
                     showlegend=False), row=3, col=1)
fig.add_trace(go.Scatter(x=enriched.index, y=enriched["MACD"],
                         name="MACD", line=dict(color="#4A3F2C", width=1.2)), row=3, col=1)
fig.add_trace(go.Scatter(x=enriched.index, y=enriched["MACD_Signal"],
                         name="Signal", line=dict(color="#C28E3F", width=1.2)), row=3, col=1)

# Bias
fig.add_trace(go.Bar(x=enriched.index, y=enriched["Bias20"],
                     name="Bias20",
                     marker_color=[("#C0392B" if v >= 0 else "#2C7A4E")
                                   for v in enriched["Bias20"]],
                     showlegend=False), row=4, col=1)
fig.add_hline(y=10, line=dict(color="#C0392B", width=0.6, dash="dash"), row=4, col=1)
fig.add_hline(y=-10, line=dict(color="#2C7A4E", width=0.6, dash="dash"), row=4, col=1)

fig.update_layout(
    height=820,
    margin=dict(l=10, r=10, t=80, b=10),
    paper_bgcolor="rgba(0,0,0,0)",
    plot_bgcolor="#FAF6EE",
    font=dict(color="#4A3F2C", family="Noto Sans TC, sans-serif"),
    legend=dict(orientation="h", y=1.08, x=0,
                bgcolor="rgba(250,246,238,0.85)", bordercolor="#E8DCC0"),
)
fig.update_xaxes(gridcolor="rgba(74,63,44,0.08)")
fig.update_yaxes(gridcolor="rgba(74,63,44,0.08)")

st.plotly_chart(fig, use_container_width=True)

st.caption("💡 RSI > 70 / < 30 為超買超賣警戒；乖離率 ±10% 通常代表短線過熱。")
