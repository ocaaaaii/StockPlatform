"""
題材熱度頁 (v2 - 多來源 + 偵錯)
================================
1. 同時抓 Yahoo + 鉅亨網 (CNYES)
2. 用關鍵字熱度評分
3. 氣泡圖 + 題材排行
4. 偵錯區塊：直接顯示抓到的標題，方便確認爬蟲有沒有正常運作
"""

from __future__ import annotations

from datetime import date

import pandas as pd
import plotly.express as px
import streamlit as st

from utils import apply_cream_theme
from industry import SupplyChainGraph
from scraper import (
    YahooFinanceScraper,
    CnyesScraper,
    ThemeScorer,
    DEFAULT_THEMES,
    SOURCE_REGISTRY,
    fetch_all_sources,
)
from storage import get_db, NewsRepo, ThemeRepo
from storage.repository import NewsItem, ThemeScore


st.set_page_config(page_title="題材熱度", page_icon="🔥", layout="wide")
apply_cream_theme()

st.title("🔥 題材熱度雷達")
st.caption("Yahoo + 鉅亨網雙來源 → 關鍵字熱度評分 → 反查供應鏈相關個股。")


# ---------------------------------------------------------------
@st.cache_resource
def _graph() -> SupplyChainGraph:
    return SupplyChainGraph.load_default()


@st.cache_resource
def _db():
    return get_db()


graph = _graph()
db = _db()
news_repo = NewsRepo(db)
theme_repo = ThemeRepo(db)


# ---------------------------------------------------------------
# 控制區
# ---------------------------------------------------------------
ctrl1, ctrl2, ctrl3 = st.columns([2.5, 1.5, 1.5])
with ctrl1:
    theme_input = st.text_input(
        "監測題材 (逗號分隔，留空使用預設)",
        value=", ".join(DEFAULT_THEMES[:10]),
    )
with ctrl2:
    sources = st.multiselect(
        "新聞來源",
        options=list(SOURCE_REGISTRY.keys()),
        default=["yahoo", "cnyes"],
    )
with ctrl3:
    limit = st.number_input("每來源抓取篇數", 20, 200, 50, step=10)


fetch_col, cache_col, dbg_col = st.columns([1, 1, 3])
with fetch_col:
    refresh_btn = st.button("🔄 重新爬取", use_container_width=True, type="primary")
with cache_col:
    use_cache = st.toggle("優先用快取", value=True,
                          help="勾選會先用 DB 中近 2 天的快取，不夠才打外網")
with dbg_col:
    debug_mode = st.toggle("🐞 偵錯模式", value=True,
                           help="開啟後顯示抓到的標題，幫忙確認爬蟲狀況")


themes = [t.strip() for t in theme_input.split(",") if t.strip()]
if not themes:
    themes = DEFAULT_THEMES


# ---------------------------------------------------------------
# 抓資料
# ---------------------------------------------------------------
def _fetch_from_source(name: str, n: int):
    cls = SOURCE_REGISTRY.get(name)
    if cls is None:
        return [], f"來源 {name} 不存在"
    try:
        items = cls().fetch_latest(limit=n)
        return items, ""
    except Exception as e:
        return [], f"{type(e).__name__}: {e}"


def fetch_articles(force: bool):
    # 試 DB 快取
    if use_cache and not force:
        cached = []
        for src in sources:
            cached += news_repo.recent(days=2, source=src)
        if cached:
            from scraper.base import ScrapedArticle
            return [ScrapedArticle(
                title=c.title, url=c.url, summary=c.summary or "",
                published=c.published, source=c.source,
                keywords=(c.keywords.split(",") if c.keywords else []),
            ) for c in cached], {s: ("cache", "OK") for s in sources}

    # 真的去爬
    items_by_source: dict = {}
    all_articles: list = []
    with st.spinner("正在抓取最新新聞..."):
        for src in sources:
            items, err = _fetch_from_source(src, int(limit))
            items_by_source[src] = (len(items), err or "OK")
            all_articles.extend(items)

    # 寫入 DB
    for it in all_articles:
        try:
            news_repo.upsert(NewsItem(
                id=None, source=it.source, title=it.title, url=it.url,
                summary=it.summary, published=it.published,
                keywords=",".join(it.keywords or []),
            ))
        except Exception:
            pass

    return all_articles, items_by_source


articles, source_info = fetch_articles(force=refresh_btn)

# ---------------------------------------------------------------
# 偵錯區塊
# ---------------------------------------------------------------
if debug_mode:
    st.markdown("### 🐞 抓取狀態")
    info_rows = []
    if isinstance(source_info, dict):
        for src, info in source_info.items():
            if info[0] == "cache":
                info_rows.append({"來源": src, "篇數": "(來自快取)", "狀態": "OK"})
            else:
                info_rows.append({"來源": src, "篇數": info[0], "狀態": info[1]})
    info_rows.append({"來源": "合計 (去重後)", "篇數": len(articles), "狀態": "—"})
    st.dataframe(pd.DataFrame(info_rows), use_container_width=False, hide_index=True)

    if articles:
        with st.expander(f"👀 看前 8 篇抓到的標題 (共 {len(articles)} 篇)"):
            for i, a in enumerate(articles[:8], 1):
                title_link = f"[{a.title}]({a.url})" if a.url else a.title
                st.markdown(f"**{i}. ({a.source})** {title_link}")
                if a.summary:
                    st.caption(a.summary[:140])
    else:
        st.error(
            "⚠️ **完全沒抓到新聞**。可能原因：\n"
            "1. 網路被擋（公司網路、VPN）→ 換個網路試試\n"
            "2. Yahoo / 鉅亨 改了 DOM → 跟我說一聲，我來更新解析器\n"
            "3. 防火牆 / proxy 設定 → 看 OS 設定"
        )
        st.stop()
else:
    if not articles:
        st.warning("沒有抓到新聞 — 打開「🐞 偵錯模式」看詳細狀況")
        st.stop()


st.success(f"✅ 共 {len(articles)} 篇新聞 (來源: {', '.join(sources)})")
st.divider()


# ---------------------------------------------------------------
# 評分
# ---------------------------------------------------------------
scorer = ThemeScorer(themes=themes, graph=graph)
results = scorer.score(articles)

today_iso = date.today().isoformat()
for r in results:
    theme_repo.upsert(ThemeScore(
        theme=r.theme, score_date=today_iso, mentions=r.mentions,
        score=r.score, related_stocks=",".join(r.related_stocks),
    ))


# ---------------------------------------------------------------
# 氣泡圖
# ---------------------------------------------------------------
st.subheader("📊 題材熱度氣泡圖")

bubble_df = pd.DataFrame([{
    "題材": r.theme, "提及次數": r.mentions, "熱度分數": r.score,
    "相關個股數": len(r.related_stocks),
} for r in results])

if bubble_df["提及次數"].sum() == 0:
    st.info(
        "💡 這批新聞中沒有命中任何題材關鍵字。試試：\n"
        "- 把關鍵字寫短一點（例如「AI 伺服器」→「AI」、「CoWoS」改大小寫）\n"
        "- 打開偵錯模式檢查抓到的內容裡有沒有相關用詞\n"
        "- 點「🔄 重新爬取」更新最新一批新聞"
    )
else:
    plot_df = bubble_df[bubble_df["提及次數"] > 0]
    fig = px.scatter(
        plot_df, x="提及次數", y="熱度分數",
        size=plot_df["提及次數"].clip(lower=1),
        color="熱度分數",
        color_continuous_scale=["#F5EDDC", "#C28E3F", "#C0392B"],
        hover_name="題材",
        hover_data={"相關個股數": True},
        text="題材", size_max=60,
    )
    fig.update_traces(textposition="top center",
                      textfont=dict(size=11, color="#4A3F2C"))
    fig.update_layout(
        height=460, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="#FAF6EE",
        font=dict(color="#4A3F2C"), margin=dict(l=10, r=10, t=10, b=10),
    )
    fig.update_xaxes(gridcolor="rgba(74,63,44,0.08)")
    fig.update_yaxes(gridcolor="rgba(74,63,44,0.08)")
    st.plotly_chart(fig, use_container_width=True)


# ---------------------------------------------------------------
# 題材排行
# ---------------------------------------------------------------
st.subheader("🏆 題材排行")
rank_df = pd.DataFrame([{
    "排名": i + 1, "題材": r.theme, "熱度分數": r.score,
    "新聞篇數": len(r.articles),
    "相關個股": ", ".join(r.related_stocks[:8]) + ("…" if len(r.related_stocks) > 8 else ""),
} for i, r in enumerate(results)])
st.dataframe(rank_df, use_container_width=True, hide_index=True)


# ---------------------------------------------------------------
# 鑽研
# ---------------------------------------------------------------
hit_themes = [r.theme for r in results if r.mentions > 0]
if hit_themes:
    st.subheader("🔍 題材鑽研")
    sel_theme = st.selectbox("選一個題材看細節", options=hit_themes, index=0)
    selected = next((r for r in results if r.theme == sel_theme), None)

    if selected:
        c1, c2 = st.columns([1.2, 1])
        with c1:
            st.markdown(f"#### 📰 命中 {len(selected.articles)} 篇新聞")
            for art in selected.articles[:15]:
                link = f"[{art.title}]({art.url})" if art.url else art.title
                st.markdown(f"- **({art.source})** {link}")
                if art.summary:
                    st.caption(art.summary[:120])
        with c2:
            st.markdown(f"#### 🏷️ 相關個股 ({len(selected.related_stocks)})")
            if selected.related_stocks:
                for code in selected.related_stocks:
                    attrs = graph.g.nodes.get(code, {})
                    name = attrs.get("name", code)
                    role = attrs.get("role", "")
                    st.markdown(
                        f'<div class="cream-card" style="padding:10px 14px; margin-bottom:8px;">'
                        f'<strong>{code} {name}</strong><br>'
                        f'<span style="color:#8C7B5C; font-size:0.85rem;">{role}</span></div>',
                        unsafe_allow_html=True,
                    )
            else:
                st.info("這個題材還沒有對應的個股 — 試試在 data/supply_chain.json 加入相關公司。")

st.caption("💾 評分結果已寫入 SQLite (`data/stocks.db`)，可做歷史熱度追蹤。")
