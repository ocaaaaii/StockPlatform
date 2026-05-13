"""
自選股清單頁 (Phase 3：SQLite 持久化版)
==========================================
批次監控多檔股票，顯示現價、漲跌幅、RSI、均線排列。
資料寫入 data/stocks.db，跨重啟保留。
"""

from __future__ import annotations

import pandas as pd
import streamlit as st

from utils import TWStockFetcher, TechnicalIndicators, apply_cream_theme
from storage import get_db, WatchlistRepo


st.set_page_config(page_title="自選股清單", page_icon="📋", layout="wide")
apply_cream_theme()

st.title("📋 自選股清單")
st.caption("批次監控多檔股票的即時表現與技術指標訊號 — 持久化於 SQLite。")


@st.cache_resource
def _db():
    return get_db()


db = _db()
repo = WatchlistRepo(db)

# 第一次使用就塞預設清單
if not repo.codes():
    for default_code in ["2330", "2317", "2454", "2882", "0050"]:
        repo.add(default_code)


# 編輯區 — 支援名稱搜尋
edit_col1, edit_col2, edit_col3 = st.columns([3, 2, 1])
with edit_col1:
    search_query = st.text_input(
        "搜尋股票 (輸入代號或中文名稱)",
        placeholder="例如 3711 或 日月光",
        key="watchlist_search",
    )
with edit_col2:
    new_note = st.text_input("備註 (選填)", placeholder="例如：散熱題材觀察")
with edit_col3:
    st.write("")
    st.write("")
    add_btn = st.button("➕ 新增", use_container_width=True)

fetcher = TWStockFetcher()

# 顯示搜尋結果讓使用者點選
selected_code = None
if search_query and len(search_query.strip()) >= 1:
    results = fetcher.search(search_query.strip(), limit=12)
    if results:
        options = [f"{c} {n} ({m})" for c, n, _, m in results]
        chosen = st.radio(
            f"找到 {len(results)} 檔，請選擇：",
            options=options,
            horizontal=True,
            key="watchlist_chosen",
            label_visibility="visible",
        )
        # 從選項解出 code
        selected_code = chosen.split()[0] if chosen else None
    else:
        st.warning(f"❌ 找不到「{search_query}」— 請先到「📖 使用說明」按下方法更新代號表")

if add_btn:
    code_to_add = selected_code or (search_query.strip() if search_query else None)
    if code_to_add:
        name = fetcher.name_of(code_to_add)
        ok = repo.add(code_to_add, name=name, note=new_note.strip())
        if ok:
            st.success(f"已加入 {code_to_add} ({name})")
            st.rerun()
        else:
            st.warning(f"{code_to_add} 已在清單中")
    else:
        st.warning("請先輸入或選擇要新增的股票")

items = repo.all()
st.markdown(f"**目前清單 ({len(items)} 檔)：**")
if items:
    chip_cols = st.columns(min(8, max(1, len(items))))
    for i, item in enumerate(items):
        with chip_cols[i % len(chip_cols)]:
            label = f"❌ {item.code}"
            if st.button(label, key=f"rm_{item.code}", use_container_width=True):
                repo.remove(item.code)
                st.rerun()

st.divider()


# 抓資料 + 顯示
codes = [it.code for it in items]
if not codes:
    st.info("清單中沒有任何股票，請從上方新增。")
    st.stop()

with st.spinner("正在抓取最新報價..."):
    snaps = fetcher.snapshots(codes)

if not snaps:
    st.warning("沒有抓到任何報價資料。")
    st.stop()

note_map = {it.code: (it.note or "") for it in items}

rows = []
for snap in snaps:
    df = fetcher.history(snap.symbol, period="3mo", interval="1d")
    if df.empty:
        continue
    enriched = TechnicalIndicators.enrich(df)
    last = enriched.iloc[-1]
    raw = snap.symbol.replace(".TW", "").replace(".TWO", "")
    trend_map = {"bull": "🐂 多頭", "bear": "🐻 空頭", "mixed": "↔️ 盤整"}
    rows.append({
        "代號": snap.symbol,
        "名稱": snap.name,
        "現價": round(snap.last_price, 2),
        "漲跌": round(snap.change, 2),
        "漲跌%": round(snap.change_pct, 2),
        "成交量": snap.volume,
        "RSI14": round(float(last["RSI14"]), 1) if pd.notna(last["RSI14"]) else None,
        "MACD柱": round(float(last["MACD_Hist"]), 3) if pd.notna(last["MACD_Hist"]) else None,
        "Bias20%": round(float(last["Bias20"]), 2) if pd.notna(last["Bias20"]) else None,
        "排列": trend_map.get(str(last["Trend"]), "—"),
        "備註": note_map.get(raw, ""),
    })

watch_df = pd.DataFrame(rows)


def color_change(val):
    try:
        v = float(val)
    except (TypeError, ValueError):
        return ""
    if v > 0:
        return "color: #C0392B; font-weight: 600;"
    if v < 0:
        return "color: #2C7A4E; font-weight: 600;"
    return ""


styled = watch_df.style.map(color_change, subset=["漲跌", "漲跌%"]).format({"成交量": "{:,}"})
st.dataframe(styled, use_container_width=True, hide_index=True)


# 訊號統計
st.subheader("📡 訊號統計")
s1, s2, s3, s4 = st.columns(4)
bull_count = sum(1 for r in rows if "多頭" in r["排列"])
bear_count = sum(1 for r in rows if "空頭" in r["排列"])
overbought = sum(1 for r in rows if r["RSI14"] is not None and r["RSI14"] >= 70)
oversold = sum(1 for r in rows if r["RSI14"] is not None and r["RSI14"] <= 30)

s1.metric("多頭排列", f"{bull_count} 檔")
s2.metric("空頭排列", f"{bear_count} 檔")
s3.metric("RSI 超買", f"{overbought} 檔")
s4.metric("RSI 超賣", f"{oversold} 檔")

st.caption("💾 此清單儲存在 `data/stocks.db`，重啟 App 後仍會保留。")
