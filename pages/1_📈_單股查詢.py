"""
個股深度分析頁 (Tab 版)
======================
參考 aistockmap.com 的版面，6 個分頁：
    基本資料 / 產業分析 / 籌碼分析 / 技術分析 / 相關新聞 / SWOT
"""

from __future__ import annotations

from datetime import date
import math

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

from utils import TWStockFetcher, TechnicalIndicators, apply_cream_theme
from utils.indicators import IndicatorSummary
from industry import SupplyChainGraph
from storage import (
    get_db, FundamentalsRepo, MonthlyRevenueRepo,
    InstitutionalRepo, MarginRepo, NewsRepo,
)


st.set_page_config(page_title="單股查詢", page_icon="📈", layout="wide")
apply_cream_theme()

st.title("📈 個股深度分析")
st.caption("六大面向綜合 — 基本面 / 產業 / 籌碼 / 技術 / 新聞 / SWOT。")


# ---------- 共用資源 ----------
@st.cache_resource
def _db():
    return get_db()


@st.cache_resource
def _graph():
    return SupplyChainGraph.load_default()


db = _db()
graph = _graph()
fetcher = TWStockFetcher()

# ---------- 控制區 ----------
col_in, col_pd, col_btn = st.columns([3, 2, 1])
with col_in:
    code = st.text_input("股票代號", value="2330", placeholder="例如 2330")
with col_pd:
    period = st.selectbox(
        "查詢區間",
        options=["1mo", "3mo", "6mo", "1y", "2y", "5y"],
        index=2,
    )
with col_btn:
    st.write("")
    st.write("")
    st.button("🔍 查詢", use_container_width=True)


if not code:
    st.info("請輸入股票代號")
    st.stop()

df = fetcher.history(code, period=period, interval="1d")
if df.empty:
    st.error(f"❌ 找不到代號 `{code}` 的資料")
    st.stop()

enriched = TechnicalIndicators.enrich(df)
summary = IndicatorSummary.from_enriched(enriched)
snap = fetcher.snapshot(code)

# ---------- 頂部摘要列 ----------
if snap:
    raw = snap.symbol.replace(".TW", "").replace(".TWO", "")
    attrs = graph.g.nodes.get(raw, {})
    industry = attrs.get("industry", "—")
    role = attrs.get("role", "")
    themes = attrs.get("themes") or []

    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("代號", snap.symbol)
    c2.metric("名稱", snap.name)
    c3.metric("現價", f"{snap.last_price:,.2f}",
              delta=f"{snap.change:+.2f} ({snap.change_pct:+.2f}%)")
    c4.metric("成交量", f"{snap.volume:,}")
    c5.metric("RSI(14)", f"{summary.rsi:.1f}" if summary.rsi else "—")

    if themes:
        st.markdown(
            "<div style='margin-top:6px;'>"
            + "".join(f'<span class="cream-tag">{t}</span>' for t in themes)
            + f'<span style="margin-left:8px; color:#8C7B5C;">{industry} · {role}</span></div>',
            unsafe_allow_html=True,
        )

st.write("")

# ---------- Tabs ----------
tab_basic, tab_industry, tab_chip, tab_tech, tab_news, tab_swot = st.tabs([
    "📋 基本資料",
    "🌐 產業分析",
    "💼 籌碼分析",
    "📊 技術分析",
    "📰 相關新聞",
    "💎 SWOT",
])


# === Tab 1：基本資料 ===
with tab_basic:
    raw_code = code.replace(".TW", "").replace(".TWO", "")
    fund_repo = FundamentalsRepo(db)
    fs = fund_repo.latest(raw_code)

    if fs:
        st.markdown("#### 📊 估值 / 獲利")
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("本益比", f"{fs.pe_ratio:.2f}" if fs.pe_ratio else "—")
        m2.metric("P/B", f"{fs.pb_ratio:.2f}" if fs.pb_ratio else "—")
        m3.metric("ROE", f"{fs.roe:.2f}%" if fs.roe else "—")
        m4.metric("殖利率", f"{fs.dividend_yield:.2f}%" if fs.dividend_yield else "—")

        m5, m6, m7, m8 = st.columns(4)
        m5.metric("ROA", f"{fs.roa:.2f}%" if fs.roa else "—")
        m6.metric("EPS (TTM)", f"{fs.eps_ttm:.2f}" if fs.eps_ttm else "—")
        m7.metric("每股淨值", f"{fs.book_value:.2f}" if fs.book_value else "—")
        m8.metric("市值 (億)", f"{fs.market_cap/1e8:.0f}" if fs.market_cap else "—")
        st.caption(f"📅 快照日期：{fs.snapshot_date}")
    else:
        st.info("💡 DB 中沒有基本面資料 — 請到「💎 基本面」頁按「立即更新」")

    # 月營收
    rev_repo = MonthlyRevenueRepo(db)
    rev_rows = rev_repo.recent(raw_code, months=12)
    if rev_rows:
        st.markdown("#### 📈 近 12 月營收")
        rev_rows = list(reversed(rev_rows))
        rev_df = pd.DataFrame([{
            "月份": r.period,
            "營收(千元)": r.revenue,
            "YoY%": r.yoy_pct, "MoM%": r.mom_pct,
        } for r in rev_rows])
        fig = go.Figure()
        fig.add_trace(go.Bar(x=rev_df["月份"], y=rev_df["營收(千元)"],
                             name="月營收", marker_color="#C28E3F"))
        fig.add_trace(go.Scatter(x=rev_df["月份"], y=rev_df["YoY%"],
                                 name="YoY%", yaxis="y2",
                                 line=dict(color="#C0392B", width=2),
                                 mode="lines+markers"))
        fig.update_layout(
            height=300, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="#FAF6EE",
            font=dict(color="#4A3F2C"),
            margin=dict(l=10, r=10, t=10, b=10),
            yaxis=dict(title="營收"),
            yaxis2=dict(title="YoY%", overlaying="y", side="right"),
            legend=dict(orientation="h", y=1.1),
        )
        st.plotly_chart(fig, use_container_width=True)


# === Tab 2：產業分析 ===
with tab_industry:
    raw_code = code.replace(".TW", "").replace(".TWO", "")
    if raw_code in graph.g:
        info = graph.info(raw_code)
        st.markdown(f"#### 🏭 {info['code']} {info['name']}")
        st.markdown(
            f'<div class="cream-card">'
            f'<p><strong>產業：</strong>{info["industry"]}</p>'
            f'<p><strong>角色定位：</strong>{info["role"]}</p>'
            f'<p><strong>所屬題材：</strong>{", ".join(info["themes"]) or "—"}</p>'
            f'</div>', unsafe_allow_html=True,
        )

        # 上下游
        ups = graph.upstream(raw_code, depth=1)
        downs = graph.downstream(raw_code, depth=1)
        c1, c2 = st.columns(2)
        with c1:
            st.markdown(f"#### ⬆️ 上游 ({len(ups)})")
            if ups:
                for u in ups:
                    a = graph.g.nodes[u]
                    edge = graph.g.get_edge_data(u, raw_code, default={})
                    st.markdown(
                        f'<div class="cream-card" style="padding:10px 14px; margin-bottom:6px;">'
                        f'<strong>{u} {a.get("name", "")}</strong> '
                        f'<span class="cream-tag">{edge.get("theme", "")}</span><br>'
                        f'<span style="color:#8C7B5C; font-size:0.85rem;">{edge.get("note", "")}</span>'
                        f'</div>', unsafe_allow_html=True,
                    )
            else:
                st.caption("無上游關係")
        with c2:
            st.markdown(f"#### ⬇️ 下游 ({len(downs)})")
            if downs:
                for d in downs:
                    a = graph.g.nodes[d]
                    edge = graph.g.get_edge_data(raw_code, d, default={})
                    st.markdown(
                        f'<div class="cream-card" style="padding:10px 14px; margin-bottom:6px;">'
                        f'<strong>{d} {a.get("name", "")}</strong> '
                        f'<span class="cream-tag">{edge.get("theme", "")}</span><br>'
                        f'<span style="color:#8C7B5C; font-size:0.85rem;">{edge.get("note", "")}</span>'
                        f'</div>', unsafe_allow_html=True,
                    )
            else:
                st.caption("無下游關係")
    else:
        st.info(f"`{code}` 不在供應鏈圖譜中。可在 data/supply_chain.json 加入。")


# === Tab 3：籌碼分析 ===
with tab_chip:
    raw_code = code.replace(".TW", "").replace(".TWO", "")
    inst_repo = InstitutionalRepo(db)
    mg_repo = MarginRepo(db)
    inst_rows = inst_repo.recent(raw_code, days=30)
    mg_rows = mg_repo.recent(raw_code, days=30)

    if not inst_rows and not mg_rows:
        st.info("💡 DB 中沒有籌碼資料 — 請到「📊 籌碼面」頁按「立即更新」")
    else:
        # 三大法人最新
        if inst_rows:
            last = inst_rows[0]
            def _fmt(v):
                if v is None: return "—"
                sign = "+" if v >= 0 else ""
                return f"{sign}{int(v/1000):,} 張"
            st.markdown("#### 💼 三大法人 (最新)")
            m1, m2, m3, m4 = st.columns(4)
            m1.metric("外資", _fmt(last.foreign_net))
            m2.metric("投信", _fmt(last.inv_trust_net))
            m3.metric("自營", _fmt(last.dealer_net))
            m4.metric("合計", _fmt(last.total_net))
            st.caption(f"📅 {last.trade_date}")

            # 累計圖
            inst_rows_asc = list(reversed(inst_rows))
            inst_df = pd.DataFrame([{
                "日期": r.trade_date, "外資": r.foreign_net,
                "投信": r.inv_trust_net, "自營": r.dealer_net,
            } for r in inst_rows_asc])
            fig = go.Figure()
            colors = {"外資": "#C28E3F", "投信": "#C0392B", "自營": "#2C7A4E"}
            for col in ("外資", "投信", "自營"):
                cum = (inst_df[col].fillna(0).cumsum() / 1000).round()
                fig.add_trace(go.Scatter(x=inst_df["日期"], y=cum, name=col,
                                         line=dict(color=colors[col], width=2)))
            fig.update_layout(
                height=300, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="#FAF6EE",
                font=dict(color="#4A3F2C"),
                margin=dict(l=10, r=10, t=10, b=10),
                yaxis_title="累計買賣超 (張)",
                legend=dict(orientation="h", y=1.1),
            )
            st.plotly_chart(fig, use_container_width=True)

        if mg_rows:
            last_mg = mg_rows[0]
            st.markdown("#### 💰 融資融券")
            m1, m2, m3 = st.columns(3)
            m1.metric("融資餘額", f"{int(last_mg.margin_used):,}" if last_mg.margin_used else "—",
                      delta=f"{int(last_mg.margin_chg):+,}" if last_mg.margin_chg else None)
            m2.metric("融券餘額", f"{int(last_mg.short_used):,}" if last_mg.short_used else "—",
                      delta=f"{int(last_mg.short_chg):+,}" if last_mg.short_chg else None)
            m3.metric("資券比",
                      f"{last_mg.margin_short_ratio:.2f}%" if last_mg.margin_short_ratio else "—")


# === Tab 4：技術分析 ===
with tab_tech:
    # K 線 + 量能
    fig = make_subplots(
        rows=2, cols=1, shared_xaxes=True,
        vertical_spacing=0.04, row_heights=[0.72, 0.28],
    )
    fig.add_trace(go.Candlestick(
        x=enriched.index,
        open=enriched["Open"], high=enriched["High"],
        low=enriched["Low"], close=enriched["Close"],
        increasing_line_color="#C0392B", decreasing_line_color="#2C7A4E",
        name="K 線", showlegend=False,
    ), row=1, col=1)

    for ma_col, color in [("MA5", "#C28E3F"), ("MA20", "#8C7B5C"), ("MA60", "#4A3F2C")]:
        if ma_col in enriched.columns:
            fig.add_trace(go.Scatter(
                x=enriched.index, y=enriched[ma_col],
                mode="lines", name=ma_col,
                line=dict(width=1.2, color=color),
            ), row=1, col=1)

    fig.add_trace(go.Scatter(
        x=enriched.index, y=enriched["BB_Upper"],
        line=dict(width=0.6, color="rgba(194,142,63,0.4)", dash="dot"),
        name="BB Upper", showlegend=False,
    ), row=1, col=1)
    fig.add_trace(go.Scatter(
        x=enriched.index, y=enriched["BB_Lower"],
        line=dict(width=0.6, color="rgba(194,142,63,0.4)", dash="dot"),
        name="BB Lower", showlegend=False,
        fill="tonexty", fillcolor="rgba(194,142,63,0.08)",
    ), row=1, col=1)

    vol_colors = [
        "#C0392B" if c >= o else "#2C7A4E"
        for c, o in zip(enriched["Close"], enriched["Open"])
    ]
    fig.add_trace(go.Bar(
        x=enriched.index, y=enriched["Volume"],
        marker_color=vol_colors, name="成交量", showlegend=False,
    ), row=2, col=1)

    fig.update_layout(
        height=580,
        margin=dict(l=10, r=10, t=20, b=10),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="#FAF6EE",
        font=dict(color="#4A3F2C"),
        xaxis_rangeslider_visible=False,
        legend=dict(orientation="h", y=1.05, x=0),
    )
    fig.update_xaxes(gridcolor="rgba(74,63,44,0.08)")
    fig.update_yaxes(gridcolor="rgba(74,63,44,0.08)")
    st.plotly_chart(fig, use_container_width=True)

    # 技術指標摘要卡
    mc1, mc2, mc3, mc4 = st.columns(4)
    rsi_text = "—"
    if summary.rsi is not None:
        if summary.rsi >= 70:
            rsi_text = f"{summary.rsi:.1f} ⚠️ 超買"
        elif summary.rsi <= 30:
            rsi_text = f"{summary.rsi:.1f} ⚠️ 超賣"
        else:
            rsi_text = f"{summary.rsi:.1f} 中性"
    mc1.metric("RSI(14)", rsi_text)

    macd_text = "—"
    if summary.macd_hist is not None:
        macd_text = f"{summary.macd_hist:+.3f} ({'紅柱' if summary.macd_hist > 0 else '綠柱'})"
    mc2.metric("MACD 柱", macd_text)

    bias_text = "—"
    if summary.bias20 is not None:
        flag = "⚠️ 過熱" if summary.bias20 > 10 else ("⚠️ 過冷" if summary.bias20 < -10 else "正常")
        bias_text = f"{summary.bias20:+.2f}%  {flag}"
    mc3.metric("20日乖離率", bias_text)

    trend_map = {"bull": "🐂 多頭排列", "bear": "🐻 空頭排列", "mixed": "↔️ 盤整"}
    mc4.metric("均線排列", trend_map.get(summary.trend, summary.trend))


# === Tab 5：相關新聞 ===
with tab_news:
    raw_code = code.replace(".TW", "").replace(".TWO", "")
    news_repo = NewsRepo(db)
    name_kw = snap.name if snap else ""

    # 撈最近 7 天，過濾標題/摘要含代號或名稱
    cached = news_repo.recent(days=7)
    matching = []
    for n in cached:
        text = (n.title or "") + " " + (n.summary or "")
        if raw_code in text or (name_kw and name_kw in text):
            matching.append(n)

    if not matching:
        st.info(f"沒有找到包含「{raw_code}」或「{name_kw}」的近期新聞。"
                "可到「🔥 題材熱度」頁先抓一批。")
    else:
        st.markdown(f"#### 找到 {len(matching)} 則相關新聞")
        for n in matching[:15]:
            link = f"[{n.title}]({n.url})" if n.url else n.title
            st.markdown(f"- **({n.source})** {link}")
            if n.summary:
                st.caption(n.summary[:120])


# === Tab 6：SWOT 個人筆記 ===
with tab_swot:
    st.markdown(
        f"""
        <div class="cream-card">
        <h4>📝 {code} 的 SWOT 筆記</h4>
        <p style="color:#8C7B5C; font-size:0.9rem;">
        SWOT (優勢 / 劣勢 / 機會 / 威脅) 是評估個股的經典框架。
        以下提供你自己填寫的範本，可以複製到筆記軟體。
        </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    c1, c2 = st.columns(2)
    with c1:
        st.markdown("##### 🟢 Strengths 優勢")
        st.text_area("優勢", height=140, key="swot_s",
                     placeholder="例如：技術領先、市佔率高、現金部位充裕…",
                     label_visibility="collapsed")
        st.markdown("##### 🟡 Opportunities 機會")
        st.text_area("機會", height=140, key="swot_o",
                     placeholder="例如：AI 浪潮、新市場進入…",
                     label_visibility="collapsed")
    with c2:
        st.markdown("##### 🟠 Weaknesses 劣勢")
        st.text_area("劣勢", height=140, key="swot_w",
                     placeholder="例如：產品線過於集中、毛利率下滑…",
                     label_visibility="collapsed")
        st.markdown("##### 🔴 Threats 威脅")
        st.text_area("威脅", height=140, key="swot_t",
                     placeholder="例如：地緣政治、競爭對手、產業循環…",
                     label_visibility="collapsed")

    if st.button("📋 一鍵組合 SWOT (Markdown)", use_container_width=False):
        md = f"""# {code} SWOT 分析
_{date.today().isoformat()}_

## 🟢 Strengths 優勢
{st.session_state.get("swot_s", "")}

## 🟠 Weaknesses 劣勢
{st.session_state.get("swot_w", "")}

## 🟡 Opportunities 機會
{st.session_state.get("swot_o", "")}

## 🔴 Threats 威脅
{st.session_state.get("swot_t", "")}
"""
        st.code(md, language="markdown")
        st.download_button(
            "💾 下載 .md",
            data=md.encode("utf-8"),
            file_name=f"swot_{code}_{date.today().isoformat()}.md",
            mime="text/markdown",
        )

    st.caption("💡 SWOT 筆記目前不儲存在 DB（保留隱私），重整頁面會清除。"
               "建議按「下載 .md」存到本機。")
