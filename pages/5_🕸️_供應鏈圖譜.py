"""
供應鏈圖譜頁
=============
互動式產業關聯圖：
    1. 選一檔中心節點 → 高亮上下游
    2. 或選一個題材 → 高亮整條鏈
"""

from __future__ import annotations

import plotly.graph_objects as go
import streamlit as st

from utils import apply_cream_theme
from industry import SupplyChainGraph


st.set_page_config(page_title="供應鏈圖譜", page_icon="🕸️", layout="wide")
apply_cream_theme()

st.title("🕸️ 產業供應鏈圖譜")
st.caption("選擇一檔股票或題材 → 自動高亮上下游連動。")


# ---------------------------------------------------------------
@st.cache_resource
def _load_graph() -> SupplyChainGraph:
    return SupplyChainGraph.load_default()


graph = _load_graph()

st.write(
    f'<span class="cream-tag">節點 {graph.node_count()}</span>'
    f'<span class="cream-tag">關係 {graph.edge_count()}</span>'
    f'<span class="cream-tag">題材 {len(graph.all_themes())}</span>',
    unsafe_allow_html=True,
)
st.write("")

# ---------- 控制區 ----------
mode_col, sel_col, depth_col = st.columns([1.5, 3, 1.5])
with mode_col:
    mode = st.radio("篩選方式", ["以個股為中心", "以題材為核心"], horizontal=False)
with sel_col:
    if mode == "以個股為中心":
        options = sorted(graph.companies())
        focus = st.selectbox("選擇中心節點", options, index=options.index("2330") if "2330" in options else 0)
    else:
        themes = graph.all_themes()
        focus = st.selectbox("選擇題材", themes,
                             index=themes.index("AI 伺服器") if "AI 伺服器" in themes else 0)
with depth_col:
    depth = st.slider("延伸深度", 1, 3, 1, help="延伸幾層上下游")


# ---------- 計算 highlight 集合 ----------
highlight_nodes: set[str]
center_node = None
if mode == "以個股為中心":
    center_node = focus
    highlight_nodes = {focus} | graph.neighbors(focus, depth=depth)
else:
    highlight_nodes = set(graph.by_theme(focus))


# ---------- 計算座標 ----------
@st.cache_data(ttl=600)
def _layout_cached(_node_count, _edge_count):
    return _load_graph().layout(seed=42, k=0.5)


pos = _layout_cached(graph.node_count(), graph.edge_count())


# ---------- 繪圖 ----------
# 邊
edge_x, edge_y = [], []
hl_edge_x, hl_edge_y = [], []
for u, v, attrs in graph.g.edges(data=True):
    if u not in pos or v not in pos:
        continue
    x0, y0 = pos[u]
    x1, y1 = pos[v]
    if u in highlight_nodes and v in highlight_nodes:
        hl_edge_x.extend([x0, x1, None])
        hl_edge_y.extend([y0, y1, None])
    else:
        edge_x.extend([x0, x1, None])
        edge_y.extend([y0, y1, None])

# 節點
node_x, node_y, node_text, node_color, node_size, node_hover = [], [], [], [], [], []
for code in graph.g.nodes():
    x, y = pos.get(code, (0, 0))
    node_x.append(x)
    node_y.append(y)
    attrs = graph.g.nodes[code]
    name = attrs.get("name", code)
    industry = attrs.get("industry", "")
    role = attrs.get("role", "")
    themes_list = attrs.get("themes") or []
    node_text.append(f"{code}<br>{name}")
    hover_html = (
        f"<b>{code} {name}</b><br>"
        f"產業: {industry}<br>"
        f"角色: {role}<br>"
        f"題材: {', '.join(themes_list)}"
    )
    node_hover.append(hover_html)

    if code == center_node:
        node_color.append("#C0392B")
        node_size.append(34)
    elif code in highlight_nodes:
        node_color.append("#C28E3F")
        node_size.append(24)
    else:
        node_color.append("#D6CBB3")
        node_size.append(16)

fig = go.Figure()
fig.add_trace(go.Scatter(
    x=edge_x, y=edge_y, mode="lines",
    line=dict(color="rgba(140,123,92,0.25)", width=0.8),
    hoverinfo="skip", name="關係",
))
fig.add_trace(go.Scatter(
    x=hl_edge_x, y=hl_edge_y, mode="lines",
    line=dict(color="#C28E3F", width=2),
    hoverinfo="skip", name="高亮關係",
))
fig.add_trace(go.Scatter(
    x=node_x, y=node_y, mode="markers+text",
    text=node_text, textposition="top center",
    textfont=dict(size=10, color="#4A3F2C"),
    marker=dict(
        size=node_size, color=node_color,
        line=dict(width=1.3, color="#FFF8EA"),
    ),
    hovertext=node_hover, hoverinfo="text",
    name="公司",
))

fig.update_layout(
    height=620,
    showlegend=False,
    margin=dict(l=10, r=10, t=10, b=10),
    paper_bgcolor="rgba(0,0,0,0)",
    plot_bgcolor="#FAF6EE",
    xaxis=dict(showgrid=False, zeroline=False, showticklabels=False),
    yaxis=dict(showgrid=False, zeroline=False, showticklabels=False),
)
st.plotly_chart(fig, use_container_width=True)

# ---------- 詳細資料 ----------
if mode == "以個股為中心" and center_node:
    info = graph.info(center_node)
    if info:
        c1, c2 = st.columns([1, 1])
        with c1:
            st.markdown(
                f"""
                <div class="cream-card">
                    <h4>📍 中心節點：{info['code']} {info['name']}</h4>
                    <p><strong>產業：</strong>{info['industry']}</p>
                    <p><strong>角色：</strong>{info['role']}</p>
                    <p><strong>題材：</strong>{', '.join(info.get('themes', []))}</p>
                </div>
                """,
                unsafe_allow_html=True,
            )

        ups = graph.upstream(center_node, depth=depth)
        downs = graph.downstream(center_node, depth=depth)
        with c2:
            st.markdown(
                f"""
                <div class="cream-card">
                    <h4>🔗 上下游</h4>
                    <p><strong>上游 ({len(ups)})：</strong>{', '.join(ups) or '—'}</p>
                    <p><strong>下游 ({len(downs)})：</strong>{', '.join(downs) or '—'}</p>
                </div>
                """,
                unsafe_allow_html=True,
            )

        # 列出邊的細節
        st.markdown("**📋 連動關係明細**")
        rows = []
        # 上游 (供應給 center 的)
        for u in ups:
            attrs = graph.g.get_edge_data(u, center_node, default={})
            if attrs:
                rows.append({
                    "方向": "⬆️ 上游",
                    "對象": f"{u} {graph.g.nodes[u].get('name', '')}",
                    "關係": attrs.get("relation", ""),
                    "題材": attrs.get("theme", ""),
                    "備註": attrs.get("note", ""),
                })
        for d in downs:
            attrs = graph.g.get_edge_data(center_node, d, default={})
            if attrs:
                rows.append({
                    "方向": "⬇️ 下游",
                    "對象": f"{d} {graph.g.nodes[d].get('name', '')}",
                    "關係": attrs.get("relation", ""),
                    "題材": attrs.get("theme", ""),
                    "備註": attrs.get("note", ""),
                })
        if rows:
            import pandas as pd
            st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
        else:
            st.info("此節點目前沒有連動關係。")

else:
    if mode != "以個股為中心":
        st.markdown(f"### 🎯 「{focus}」題材相關個股 ({len(highlight_nodes)})")
        if highlight_nodes:
            rows = []
            for code in sorted(highlight_nodes):
                attrs = graph.g.nodes[code]
                rows.append({
                    "代號": code,
                    "名稱": attrs.get("name", code),
                    "產業": attrs.get("industry", ""),
                    "角色": attrs.get("role", ""),
                    "題材": ", ".join(attrs.get("themes", [])),
                })
            import pandas as pd
            st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

st.caption("💡 想新增或修改關係？編輯 data/supply_chain.json，或用未來的「圖譜編輯」功能（規劃中）。")
