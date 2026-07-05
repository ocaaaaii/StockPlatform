"""
個股深度分析頁 (v3 — 台股慣例配色 + KPI 解釋 + 自動 SWOT)
==========================================================
6 個分頁：基本資料 / 產業分析 / 籌碼分析 / 技術分析 / 相關新聞 / SWOT
"""

from __future__ import annotations

from datetime import date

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


@st.cache_resource
def _db():
    return get_db()


@st.cache_resource
def _graph():
    return SupplyChainGraph.load_default()


db = _db()
graph = _graph()
fetcher = TWStockFetcher()

col_in, col_pd, col_btn = st.columns([3, 2, 1])
with col_in:
    code = st.text_input("股票代號", value="2330", placeholder="例如 2330")
with col_pd:
    period = st.selectbox("查詢區間",
                          options=["1mo", "3mo", "6mo", "1y", "2y", "5y"],
                          index=2)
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
raw_code = code.replace(".TW", "").replace(".TWO", "")

if snap:
    attrs = graph.g.nodes.get(raw_code, {})
    industry = attrs.get("industry", "—")
    role = attrs.get("role", "")
    themes = attrs.get("themes") or []

    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("代號", snap.symbol)
    c2.metric("名稱", snap.name)
    c3.metric("現價", f"{snap.last_price:,.2f}",
              delta=f"{snap.change:+.2f} ({snap.change_pct:+.2f}%)",
              delta_color="inverse")  # 台股：紅漲綠跌
    c4.metric("成交量", f"{snap.volume:,}")
    c5.metric("RSI(14)", f"{summary.rsi:.1f}" if summary.rsi else "—",
              help="0-100 之間。>70 超買（可能過熱回檔），<30 超賣（可能反彈）")

    if themes:
        st.markdown(
            "<div style='margin-top:6px;'>"
            + "".join(f'<span class="cream-tag">{t}</span>' for t in themes)
            + f'<span style="margin-left:8px; color:#8C7B5C;">{industry} · {role}</span></div>',
            unsafe_allow_html=True,
        )

st.write("")

tab_basic, tab_industry, tab_chip, tab_tech, tab_news, tab_swot = st.tabs([
    "📋 基本資料", "🌐 產業分析", "💼 籌碼分析",
    "📊 技術分析", "📰 相關新聞", "💎 SWOT",
])


# ================================================================
# Tab 1：基本資料
# ================================================================
with tab_basic:
    fund_repo = FundamentalsRepo(db)
    rev_repo = MonthlyRevenueRepo(db)
    fs = fund_repo.latest(raw_code)

    # 「立即更新此檔」按鈕
    u1, u2 = st.columns([1, 4])
    with u1:
        update_fund = st.button("🔄 立即更新此檔",
                                use_container_width=True,
                                key="update_fund_here")
    with u2:
        st.caption("按下後會即時抓 yfinance 估值 + TWSE 月營收")

    if update_fund:
        with st.spinner("從 yfinance + TWSE 抓取中..."):
            try:
                from fundamentals import FundamentalsFetcher
                from storage.repository import FundamentalsSnapshot, MonthlyRevenue

                ff = FundamentalsFetcher()
                snap_v = ff.valuation_snapshot(code)
                if snap_v:
                    fund_repo.upsert(FundamentalsSnapshot(
                        code=raw_code,
                        snapshot_date=date.today().isoformat(),
                        pe_ratio=snap_v.pe_ratio, pb_ratio=snap_v.pb_ratio,
                        roe=snap_v.roe, roa=snap_v.roa,
                        dividend_yield=snap_v.dividend_yield,
                        eps_ttm=snap_v.eps_ttm,
                        book_value=snap_v.book_value,
                        market_cap=snap_v.market_cap,
                    ))
                    st.success("✅ 估值快照已更新")

                rev = ff.monthly_revenue(raw_code)
                if rev:
                    rev_repo.upsert(MonthlyRevenue(
                        code=rev.code, period=rev.period,
                        revenue=rev.revenue, yoy_pct=rev.yoy_pct,
                        mom_pct=rev.mom_pct, cumulative=rev.cumulative,
                        cumulative_yoy_pct=rev.cumulative_yoy_pct,
                    ))
                    st.success(f"✅ 月營收已更新 ({rev.period})")
                st.rerun()
            except Exception as e:
                st.error(f"❌ 抓取失敗：{type(e).__name__}: {e}")

    # 顯示估值
    if fs:
        st.markdown("#### 📊 估值 / 獲利")
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("本益比 (P/E)",
                  f"{fs.pe_ratio:.2f}" if fs.pe_ratio else "—",
                  help="股價 / EPS。越低越便宜；台股大盤約 15-20，個股差異大。>30 通常算貴")
        m2.metric("P/B",
                  f"{fs.pb_ratio:.2f}" if fs.pb_ratio else "—",
                  help="股價 / 每股淨值。<1 表股價低於帳面價值；金融股常 <1，科技股常 >2")
        m3.metric("ROE",
                  f"{fs.roe:.2f}%" if fs.roe else "—",
                  help="股東權益報酬率。>15% 算不錯，>20% 通常是優等生")
        m4.metric("殖利率",
                  f"{fs.dividend_yield:.2f}%" if fs.dividend_yield else "—",
                  help="現金股利 / 股價。高股息 ETF 通常 4-6%；成長股常 <2%")

        m5, m6, m7, m8 = st.columns(4)
        m5.metric("ROA", f"{fs.roa:.2f}%" if fs.roa else "—",
                  help="資產報酬率。用來看公司利用資產賺錢的效率")
        m6.metric("EPS (TTM)", f"{fs.eps_ttm:.2f}" if fs.eps_ttm else "—",
                  help="過去 12 個月每股盈餘。越高代表公司賺越多錢")
        m7.metric("每股淨值", f"{fs.book_value:.2f}" if fs.book_value else "—",
                  help="每股帳面價值（總資產-負債除以總股數）")
        m8.metric("市值 (億)",
                  f"{fs.market_cap/1e8:.0f}" if fs.market_cap else "—",
                  help="總市值 = 股價 × 股數。1000億以上通常算大型股")
        st.caption(f"📅 快照日期：{fs.snapshot_date}")

        with st.expander("📖 這些指標怎麼看？"):
            st.markdown("""
            - **本益比 (P/E)**：花多少年可以賺回你買股票的錢。**越低越便宜**，但太低也可能代表市場不看好
            - **P/B**：股價相對於公司「帳面資產」的倍數。**<1 通常算便宜**
            - **ROE**：公司拿股東的錢賺錢的效率。**>15% 是好公司的門檻**
            - **殖利率**：股東每年可以拿到的股息比例。**存股族最愛看這個**
            - **EPS (TTM)**：每一股賺多少錢。**成長中 = 好；衰退中 = 警訊**
            - **市值**：大到 1000 億以上算「權值股」，會影響指數
            """)
    else:
        st.info("💡 DB 中沒有基本面資料 — 按上方「🔄 立即更新此檔」抓一份")

    # 月營收圖
    rev_rows = rev_repo.recent(raw_code, months=12)
    if rev_rows:
        st.markdown("#### 📈 近 12 月營收",
                    help="YoY = 年增率（跟去年同月比）；MoM = 月增率（跟上個月比）")
        rev_rows = list(reversed(rev_rows))
        rev_df = pd.DataFrame([{
            "月份": r.period, "營收(千元)": r.revenue,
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


# ================================================================
# Tab 2：產業分析
# ================================================================
with tab_industry:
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

        ups = graph.upstream(raw_code, depth=1)
        downs = graph.downstream(raw_code, depth=1)
        c1, c2 = st.columns(2)
        with c1:
            st.markdown(f"#### ⬆️ 上游 ({len(ups)})",
                        help="上游 = 供應原料 / 零組件 給我的廠商")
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
            st.markdown(f"#### ⬇️ 下游 ({len(downs)})",
                        help="下游 = 買我東西的客戶。下游強，我通常也會旺")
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


# ================================================================
# Tab 3：籌碼分析
# ================================================================
with tab_chip:
    inst_repo = InstitutionalRepo(db)
    mg_repo = MarginRepo(db)

    # 立即更新此檔按鈕
    u1, u2 = st.columns([1, 4])
    with u1:
        update_chip = st.button("🔄 立即抓最新一日",
                                use_container_width=True,
                                key="update_chip_here")
    with u2:
        st.caption("按下後會即時抓 TWSE 全市場三大法人 + 融資融券")

    if update_chip:
        with st.spinner("從 TWSE 抓取中..."):
            try:
                from chips import ChipsFetcher
                from storage.repository import InstitutionalTrade, MarginBalance

                cf = ChipsFetcher()
                inst_dict = cf.institutional_for_date()
                mg_dict = cf.margin_for_date()

                if raw_code in inst_dict:
                    r = inst_dict[raw_code]
                    inst_repo.upsert(InstitutionalTrade(
                        code=r.code, trade_date=r.trade_date,
                        foreign_net=r.foreign_net,
                        inv_trust_net=r.inv_trust_net,
                        dealer_net=r.dealer_net, total_net=r.total_net,
                    ))
                    st.success(f"✅ 三大法人已更新 ({r.trade_date})")
                if raw_code in mg_dict:
                    m = mg_dict[raw_code]
                    mg_repo.upsert(MarginBalance(
                        code=m.code, trade_date=m.trade_date,
                        margin_used=m.margin_used, margin_chg=m.margin_chg,
                        short_used=m.short_used, short_chg=m.short_chg,
                        margin_short_ratio=m.margin_short_ratio,
                    ))
                    st.success(f"✅ 融資融券已更新 ({m.trade_date})")
                st.rerun()
            except Exception as e:
                st.error(f"❌ 抓取失敗：{type(e).__name__}: {e}")

    inst_rows = inst_repo.recent(raw_code, days=30)
    mg_rows = mg_repo.recent(raw_code, days=30)

    if not inst_rows and not mg_rows:
        st.info("💡 DB 中沒有籌碼資料 — 按上方「🔄 立即抓最新一日」")
    else:
        if inst_rows:
            last = inst_rows[0]
            def _fmt(v):
                if v is None: return "—"
                sign = "+" if v >= 0 else ""
                return f"{sign}{int(v/1000):,} 張"
            st.markdown("#### 💼 三大法人 (最新)",
                        help="外資 = 國外機構投資人；投信 = 台灣基金公司；自營 = 券商自己買賣")
            m1, m2, m3, m4 = st.columns(4)
            m1.metric("外資", _fmt(last.foreign_net),
                      help="外資買 = 通常算大利多；連續買超要留意")
            m2.metric("投信", _fmt(last.inv_trust_net),
                      help="投信持股常會拉尾盤，季底做帳有明顯效應")
            m3.metric("自營", _fmt(last.dealer_net),
                      help="自營商通常做短線；金額較小")
            m4.metric("合計", _fmt(last.total_net),
                      help="三大法人合計，正 = 買超（看多）；負 = 賣超（看空）")
            st.caption(f"📅 最新交易日：{last.trade_date}")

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
            st.markdown("#### 💰 融資融券",
                        help="融資 = 散戶借錢買股票；融資增 = 散戶樂觀。融券 = 借股票放空")
            m1, m2, m3 = st.columns(3)
            m1.metric("融資餘額",
                      f"{int(last_mg.margin_used):,}" if last_mg.margin_used else "—",
                      delta=f"{int(last_mg.margin_chg):+,}" if last_mg.margin_chg else None,
                      help="散戶借錢部位；急速增加可能是短線過熱訊號")
            m2.metric("融券餘額",
                      f"{int(last_mg.short_used):,}" if last_mg.short_used else "—",
                      delta=f"{int(last_mg.short_chg):+,}" if last_mg.short_chg else None,
                      help="放空部位；融券高 = 有軋空空間")
            m3.metric("資券比",
                      f"{last_mg.margin_short_ratio:.2f}%" if last_mg.margin_short_ratio else "—",
                      help="融券/融資。<10% 通常是散戶偏多的股票")


# ================================================================
# Tab 4：技術分析
# ================================================================
with tab_tech:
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
        margin=dict(l=10, r=10, t=30, b=10),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="#FAF6EE",
        font=dict(color="#4A3F2C"),
        xaxis_rangeslider_visible=False,
        legend=dict(orientation="h", y=1.05, x=0),
    )
    fig.update_xaxes(gridcolor="rgba(74,63,44,0.08)")
    fig.update_yaxes(gridcolor="rgba(74,63,44,0.08)")
    st.plotly_chart(fig, use_container_width=True)

    mc1, mc2, mc3, mc4 = st.columns(4)
    rsi_text = "—"
    if summary.rsi is not None:
        if summary.rsi >= 70:
            rsi_text = f"{summary.rsi:.1f} ⚠️ 超買"
        elif summary.rsi <= 30:
            rsi_text = f"{summary.rsi:.1f} ⚠️ 超賣"
        else:
            rsi_text = f"{summary.rsi:.1f} 中性"
    mc1.metric("RSI(14)", rsi_text,
               help=">70 短線超買可能回檔；<30 超賣可能反彈；50 附近中性")

    macd_text = "—"
    if summary.macd_hist is not None:
        macd_text = f"{summary.macd_hist:+.3f} ({'紅柱' if summary.macd_hist > 0 else '綠柱'})"
    mc2.metric("MACD 柱", macd_text,
               help="MACD 動能。紅柱 = 上漲動能；綠柱 = 下跌動能；柱體變短 = 動能減弱")

    bias_text = "—"
    if summary.bias20 is not None:
        flag = "⚠️ 過熱" if summary.bias20 > 10 else ("⚠️ 過冷" if summary.bias20 < -10 else "正常")
        bias_text = f"{summary.bias20:+.2f}%  {flag}"
    mc3.metric("20日乖離率", bias_text,
               help="現價偏離 20 日均價的百分比。±10% 通常算短線過熱/過冷")

    trend_map = {"bull": "🐂 多頭排列", "bear": "🐻 空頭排列", "mixed": "↔️ 盤整"}
    mc4.metric("均線排列", trend_map.get(summary.trend, summary.trend),
               help="5MA > 20MA > 60MA = 多頭（強勢）；反過來 = 空頭（弱勢）")

    with st.expander("📖 技術指標簡介"):
        st.markdown("""
        - **K 線**：紅漲綠跌（台股慣例）。實體 = 開盤到收盤範圍；影線 = 盤中最高最低
        - **MA (均線)**：過去 N 天的平均價。**均線由下往上排** = 多頭趨勢
        - **布林通道**：股價的「常態波動區間」。**觸上軌** 通常代表短線偏熱
        - **RSI**：0-100 之間。**衡量漲跌力道**；>70 超買、<30 超賣
        - **MACD 柱**：**上漲/下跌的加速度**。柱變短 = 動能衰竭
        - **乖離率**：偏離均線多遠。**超過 ±10%** 通常會有回歸均線的壓力
        """)


# ================================================================
# Tab 5：相關新聞
# ================================================================
with tab_news:
    news_repo = NewsRepo(db)
    name_kw = snap.name if snap else ""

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


# ================================================================
# Tab 6：SWOT — 自動產生
# ================================================================
with tab_swot:
    st.markdown(
        f"""
        <div class="cream-card">
        <h4>💎 {code} 自動 SWOT 分析</h4>
        <p style="color:#8C7B5C; font-size:0.9rem;">
        系統從基本面 / 技術面 / 供應鏈自動推論出的 SWOT 摘要。
        不能替代人工判斷，但可以幫你快速掌握重點。
        </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # === 規則式 SWOT 生成 ===
    strengths, weaknesses, opportunities, threats = [], [], [], []

    fs = FundamentalsRepo(db).latest(raw_code)
    graph_info = graph.info(raw_code) if raw_code in graph.g else None

    # ---- Strengths（優勢）----
    if fs:
        if fs.roe and fs.roe > 20:
            strengths.append(f"ROE {fs.roe:.1f}% 高於同業，賺錢效率佳")
        elif fs.roe and fs.roe > 15:
            strengths.append(f"ROE {fs.roe:.1f}% 體質不錯（>15%）")
        if fs.dividend_yield and fs.dividend_yield > 4:
            strengths.append(f"殖利率 {fs.dividend_yield:.1f}%，適合存股族")

    if graph_info:
        role = graph_info.get("role", "")
        if any(k in role for k in ["龍頭", "全球", "領導"]):
            strengths.append(f"產業地位：{role}")
        downs = graph.downstream(raw_code, depth=1)
        if len(downs) >= 3:
            strengths.append(f"下游客戶分散（{len(downs)} 個），不過度依賴單一客戶")

    if summary.trend == "bull":
        strengths.append("均線多頭排列，趨勢向上")
    if summary.rsi and 45 < summary.rsi < 65:
        strengths.append(f"RSI {summary.rsi:.0f} 位於健康中性區")

    if not strengths:
        strengths.append("目前 DB 資料不足，無法自動判定明確優勢")

    # ---- Weaknesses（劣勢）----
    if fs:
        if fs.pe_ratio and fs.pe_ratio > 30:
            weaknesses.append(f"本益比 {fs.pe_ratio:.1f} 偏高（>30），估值不便宜")
        if fs.roe and fs.roe < 10:
            weaknesses.append(f"ROE {fs.roe:.1f}% 偏低（<10%），獲利效率有進步空間")

    if summary.bias20 and summary.bias20 > 10:
        weaknesses.append(f"20 日乖離 {summary.bias20:+.1f}% 過熱，短線可能回檔")
    if summary.trend == "bear":
        weaknesses.append("均線空頭排列，趨勢向下")
    if summary.rsi and summary.rsi > 75:
        weaknesses.append(f"RSI {summary.rsi:.0f} 嚴重超買，回檔壓力大")

    if not weaknesses:
        weaknesses.append("目前無明顯技術面或估值面弱點")

    # ---- Opportunities（機會）----
    if graph_info:
        themes = graph_info.get("themes") or []
        hot_themes = ["AI 伺服器", "CoWoS", "HBM", "低軌衛星", "電動車", "資料中心"]
        matched = [t for t in themes if any(h in t for h in hot_themes)]
        if matched:
            opportunities.append(f"卡到熱門題材：{', '.join(matched)}")

        downs = graph.downstream(raw_code, depth=1)
        big_customers = [d for d in downs if d in ("NVDA", "AAPL", "TSLA", "AMD", "MSFT")]
        if big_customers:
            opportunities.append(f"下游有國際大廠：{', '.join(big_customers)}")

    if summary.rsi and summary.rsi < 30:
        opportunities.append(f"RSI {summary.rsi:.0f} 超賣，可能技術反彈")
    if summary.bias20 and summary.bias20 < -10:
        opportunities.append(f"20 日乖離 {summary.bias20:+.1f}% 過冷，均值回歸機會")

    if not opportunities:
        opportunities.append("留意基本面 / 產業題材催化劑")

    # ---- Threats（威脅）----
    if graph_info:
        industry = graph_info.get("industry", "")
        if industry in ("航運", "航空", "鋼鐵", "石化"):
            threats.append(f"{industry}為景氣循環股，需留意需求變化")
        if "封測" in industry or "晶圓代工" in industry:
            threats.append("半導體循環：留意庫存與資本支出訊號")
        downs = graph.downstream(raw_code, depth=1)
        if len(downs) == 1:
            threats.append(f"高度依賴單一客戶 ({downs[0]})，客戶調整訂單影響大")

    if summary.rsi and summary.rsi > 80:
        threats.append("極度超買，任何利空可能觸發快速修正")
    if summary.trend == "bear":
        threats.append("長期均線趨勢向下，反彈易被解讀為逃命波")
    if fs and fs.pb_ratio and fs.pb_ratio > 5:
        threats.append(f"P/B {fs.pb_ratio:.1f} 高，市場預期若下修估值壓力大")

    threats.append("市場系統性風險（升息、地緣政治、匯率）永遠存在")

    # ---- 顯示 ----
    def _list_html(items, color, title, emoji):
        li = "".join(f"<li>{i}</li>" for i in items)
        return f"""
        <div class="cream-card" style="border-left: 4px solid {color};">
        <h5>{emoji} {title}</h5>
        <ul style="line-height:1.8; margin-bottom:0;">{li}</ul>
        </div>
        """

    c1, c2 = st.columns(2)
    with c1:
        st.markdown(_list_html(strengths, "#2C7A4E", "Strengths 優勢", "🟢"),
                    unsafe_allow_html=True)
        st.markdown(_list_html(opportunities, "#C28E3F", "Opportunities 機會", "🟡"),
                    unsafe_allow_html=True)
    with c2:
        st.markdown(_list_html(weaknesses, "#8C7B5C", "Weaknesses 劣勢", "🟠"),
                    unsafe_allow_html=True)
        st.markdown(_list_html(threats, "#C0392B", "Threats 威脅", "🔴"),
                    unsafe_allow_html=True)

    # 下載 Markdown
    md = f"""# {code} SWOT 分析
_{date.today().isoformat()} 自動生成_

## 🟢 Strengths 優勢
"""
    md += "".join(f"- {s}\n" for s in strengths)
    md += "\n## 🟠 Weaknesses 劣勢\n"
    md += "".join(f"- {s}\n" for s in weaknesses)
    md += "\n## 🟡 Opportunities 機會\n"
    md += "".join(f"- {s}\n" for s in opportunities)
    md += "\n## 🔴 Threats 威脅\n"
    md += "".join(f"- {s}\n" for s in threats)

    st.download_button(
        "💾 下載 SWOT 摘要 (.md)",
        data=md.encode("utf-8"),
        file_name=f"swot_{code}_{date.today().isoformat()}.md",
        mime="text/markdown",
    )

    st.caption("💡 這是**規則式自動摘要**，資料越齊全（記得先更新基本面/籌碼面）"
               "，判斷會越精準。**不是投資建議**，最後決策仍需人工思考。")
