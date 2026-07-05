"""
產業熱力圖 (Treemap)
====================
依「題材 / 產業」分群，方塊大小 = 成交量，顏色 = 漲跌幅。
支援切換範圍：供應鏈 / 上市 / 上櫃 / 全市場。
"""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from utils import TWStockFetcher, apply_cream_theme
from industry import SupplyChainGraph


st.set_page_config(page_title="產業熱力圖", page_icon="🔥", layout="wide")
apply_cream_theme()

st.title("🔥 產業熱力圖")
st.caption("依題材分群、依漲跌幅染色。一眼看出今日哪個族群最熱、誰在領漲領跌。")


@st.cache_resource
def _graph():
    return SupplyChainGraph.load_default()


graph = _graph()
fetcher = TWStockFetcher()

# 控制區
ctrl1, ctrl2, ctrl3, ctrl4 = st.columns([2, 2, 2, 1])
with ctrl1:
    timeframe = st.radio("時間維度", options=["單日", "5 日", "20 日"],
                         horizontal=True, index=0)
with ctrl2:
    group_by = st.radio("分群方式", options=["依題材", "依產業"],
                        horizontal=True, index=0)
with ctrl3:
    scope = st.radio("範圍",
                     options=["供應鏈 (101)", "上市", "上櫃", "全市場"],
                     index=0,
                     help="全市場第一次跑會慢")
with ctrl4:
    st.write("")
    st.write("")
    refresh = st.button("🔄 重新抓取", use_container_width=True)


def _get_codes_for_scope(scope_key):
    if scope_key.startswith("供應鏈"):
        return [c for c in graph.companies() if c.replace(".", "").isdigit()]
    try:
        from storage import get_db, MasterRepo
        repo = MasterRepo(get_db())
        if scope_key == "上市":
            return repo.all_codes(market="TWSE")
        if scope_key == "上櫃":
            return repo.all_codes(market="TPEX")
        return repo.all_codes()
    except Exception:
        return []


target_codes = _get_codes_for_scope(scope)
if not target_codes:
    st.error("⚠️ 代號表是空的 — 請先到「📖 使用說明」按「更新代號表」")
    st.stop()

st.caption(f"📊 範圍：**{scope}** · 共 {len(target_codes)} 檔")

PERIOD_MAP = {"單日": ("5d", 1), "5 日": ("1mo", 5), "20 日": ("3mo", 20)}
period_str, lookback = PERIOD_MAP[timeframe]


@st.cache_data(ttl=600 if not refresh else 1, show_spinner=False)
def _build_data(codes_tuple, period, lookback_days):
    try:
        from storage import get_db, MasterRepo
        master_repo = MasterRepo(get_db())
    except Exception:
        master_repo = None

    rows = []
    for code in codes_tuple:
        if not code.replace(".", "").isdigit():
            continue
        try:
            df = fetcher.history(code, period=period, interval="1d",
                                 try_otc_fallback=True)
            if df.empty or len(df) < lookback_days + 1:
                continue
            last = float(df["Close"].iloc[-1])
            prev = float(df["Close"].iloc[-1 - lookback_days])
            chg_pct = (last / prev - 1) * 100 if prev else 0.0
            volume = float(df["Volume"].iloc[-lookback_days:].sum())

            attrs = graph.g.nodes.get(code, {})
            themes = attrs.get("themes") or []
            primary_theme = themes[0] if themes else "其他"
            industry = attrs.get("industry") or "其他"
            name = attrs.get("name") or code

            if master_repo and (name == code or industry == "其他"):
                sm = master_repo.get(code)
                if sm:
                    if name == code:
                        name = sm.name
                    if industry == "其他" and sm.industry:
                        industry = sm.industry
                        primary_theme = sm.industry

            rows.append({
                "代號": code, "名稱": name,
                "顯示": f"{name}<br>{chg_pct:+.2f}%",
                "題材": primary_theme, "產業": industry,
                "漲跌%": chg_pct, "成交量": volume, "現價": last,
            })
        except Exception:
            continue
    return pd.DataFrame(rows)


if len(target_codes) > 200:
    st.warning(f"⏳ {len(target_codes)} 檔，第一次抓需要幾分鐘 (結果會快取 10 分鐘)")

with st.spinner(f"正在抓取 {len(target_codes)} 檔股票的 {timeframe} 漲跌..."):
    df = _build_data(tuple(target_codes), period_str, lookback)

if df.empty:
    st.error("沒抓到任何資料")
    st.stop()

st.success(f"✅ 取得 {len(df)} 檔資料")

total = len(df)
up = (df["漲跌%"] > 0).sum()
down = (df["漲跌%"] < 0).sum()
flat = total - up - down
m1, m2, m3, m4 = st.columns(4)
m1.metric("總檔數", total)
m2.metric("上漲", f"{up} 檔", delta=f"{up/total*100:.0f}%",
          delta_color="inverse")
m3.metric("下跌", f"{down} 檔", delta=f"-{down/total*100:.0f}%",
          delta_color="inverse")
m4.metric("平盤", f"{flat} 檔")

group_col = "題材" if group_by == "依題材" else "產業"
df["size"] = df["成交量"].clip(lower=1)

max_abs = max(abs(df["漲跌%"].min()), abs(df["漲跌%"].max()), 5)

fig = px.treemap(
    df, path=[group_col, "顯示"], values="size",
    color="漲跌%",
    color_continuous_scale=[
        [0.0, "#2C7A4E"], [0.3, "#7CB893"], [0.5, "#F5EDDC"],
        [0.7, "#E8A875"], [1.0, "#C0392B"],
    ],
    color_continuous_midpoint=0,
    range_color=[-max_abs, max_abs],
    hover_data={"代號": True, "現價": ":.2f", "漲跌%": ":.2f", "size": False},
)
fig.update_traces(
    textinfo="label+text",
    textfont=dict(size=13, color="#4A3F2C"),
    marker=dict(line=dict(color="#FAF6EE", width=1.5)),
)
fig.update_layout(
    height=720,
    paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="#FAF6EE",
    margin=dict(l=10, r=10, t=10, b=10),
    font=dict(color="#4A3F2C"),
)
st.plotly_chart(fig, use_container_width=True)


st.divider()
c1, c2 = st.columns(2)
with c1:
    st.subheader("📈 領漲 Top 10")
    top_up = df.nlargest(10, "漲跌%")[["代號", "名稱", group_col, "漲跌%", "現價"]]
    st.dataframe(top_up.style.format({"漲跌%": "{:+.2f}%", "現價": "{:.2f}"}),
                 use_container_width=True, hide_index=True)
with c2:
    st.subheader("📉 領跌 Top 10")
    top_dn = df.nsmallest(10, "漲跌%")[["代號", "名稱", group_col, "漲跌%", "現價"]]
    st.dataframe(top_dn.style.format({"漲跌%": "{:+.2f}%", "現價": "{:.2f}"}),
                 use_container_width=True, hide_index=True)


st.divider()
st.subheader(f"🏆 各{group_col}平均漲跌 ({timeframe})")
group_perf = df.groupby(group_col).agg(
    平均漲跌=("漲跌%", "mean"),
    成員數=("代號", "count"),
).round(2).sort_values("平均漲跌", ascending=False).reset_index()


# 用純 CSS 著色（不需要 matplotlib）
def _color_perf(v):
    try:
        f = float(v)
    except (TypeError, ValueError):
        return ""
    if f > 3:
        return "background-color: #C0392B; color: #FFF8EA; font-weight: 600;"
    if f > 1:
        return "background-color: #E8A875; color: #4A3F2C; font-weight: 600;"
    if f > 0:
        return "background-color: #F5DDBB; color: #4A3F2C;"
    if f > -1:
        return "background-color: #DDE9DA; color: #4A3F2C;"
    if f > -3:
        return "background-color: #7CB893; color: #FFF8EA;"
    return "background-color: #2C7A4E; color: #FFF8EA; font-weight: 600;"


st.dataframe(
    group_perf.style.map(_color_perf, subset=["平均漲跌"]),
    use_container_width=True, hide_index=True,
)

st.caption("💡 方塊大小 = 成交量；顏色 = 漲跌幅。")
