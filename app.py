"""
台股智能 Dashboard - 主入口 (Phase 1 + 2 + 3 + 4 完整版)
========================================================
啟動方式：
    streamlit run app.py
"""

from __future__ import annotations

import random
from datetime import datetime, time as dtime
from zoneinfo import ZoneInfo

import streamlit as st

from utils import TWStockFetcher, apply_cream_theme


# ---------------------------------------------------------------
# Streamlit 基本設定
# ---------------------------------------------------------------
st.set_page_config(
    page_title="台股智能 Dashboard",
    page_icon="🍯",
    layout="wide",
    initial_sidebar_state="expanded",
)

apply_cream_theme()


# ---------------------------------------------------------------
# 時段問候 + 市場狀態
# ---------------------------------------------------------------
TPE = ZoneInfo("Asia/Taipei")
now = datetime.now(TPE)
hour = now.hour
weekday = now.weekday()  # 0 = Monday, 6 = Sunday

if 5 <= hour < 11:
    greeting = "☀️ 早安"
    mood = "新的一天從觀察大盤開始吧"
elif 11 <= hour < 14:
    greeting = "🌤️ 午安"
    mood = "盤中起伏多，記得保持平常心"
elif 14 <= hour < 18:
    greeting = "🌇 午後好"
    mood = "盤後正是覆盤的好時機"
elif 18 <= hour < 23:
    greeting = "🌙 晚安"
    mood = "今天辛苦了，看看週報整理一下吧"
else:
    greeting = "🌌 夜深了"
    mood = "夜深了還在看盤呀？早點休息"


# 台股交易時間：週一到週五 09:00–13:30
def market_status() -> tuple[str, str]:
    if weekday >= 5:  # 週末
        return "💤 週末休市", "下次開盤：週一 09:00"
    market_open = dtime(9, 0)
    market_close = dtime(13, 30)
    cur = now.time()
    if market_open <= cur < market_close:
        return "🟢 開盤中", f"今日收盤：13:30  (還有 {((13 - hour) * 60 + (30 - now.minute))} 分)"
    if cur < market_open:
        return "🟡 盤前", "今日開盤：09:00"
    return "🔴 盤後", "下次開盤：明日 09:00" if weekday < 4 else "下次開盤：週一 09:00"

market_state, market_subtitle = market_status()


# ---------------------------------------------------------------
# 今日小提醒（依星期幾）
# ---------------------------------------------------------------
DAILY_TIPS = {
    0: ("📊 週一", "新的一週開始 — 先看「📰 週報摘要」整理上週重點"),
    1: ("🔍 週二", "盤中觀察「📋 自選股清單」的訊號統計"),
    2: ("🕸️ 週三", "週中可以更新「🕸️ 供應鏈圖譜」的關聯，看看主要客戶最近的法說會"),
    3: ("⚙️ 週四", "明天就是週五，提早跑「⚙️ 策略回測」確認上週表現"),
    4: ("🎯 週五", "盤後是黃金時間 — 跑「📰 週報摘要」+ 下載 .md 留存"),
    5: ("☕ 週六", "休市日，順道看看「🤖 AI 預測」的歷史準確率"),
    6: ("🌿 週日", "下週要關注哪些題材？「🔥 題材熱度」可以幫你找方向"),
}
tip_label, tip_text = DAILY_TIPS[weekday]


# ---------------------------------------------------------------
# 隨機投資諺語 (每次重整會換一句)
# ---------------------------------------------------------------
WISDOM = [
    "趨勢是你的朋友，直到它轉變的那一天",
    "投資是把時間轉換成複利的藝術",
    "風險來自於你不知道自己在做什麼",
    "市場是一台短期投票機，長期是磅秤  ── 葛拉漢",
    "選股不如選時，選時不如選對心態",
    "持有最好的時機，就是擁有它的當下",
    "不懂的東西，再便宜都不要碰",
    "賺錢的方法千百種，但虧錢的方法都很像",
    "如果你不能在下跌 50% 時還握得住，那你就不該擁有它",
    "便宜不是買進的理由，貴也不是賣出的理由",
    "投資最大的敵人不是市場，是自己的情緒",
    "看對行情而沒下單，跟看錯一樣，都是 0 報酬",
]
random.seed(int(now.timestamp() // 600))  # 每 10 分鐘換一句
wisdom_today = random.choice(WISDOM)


# ---------------------------------------------------------------
# Sidebar
# ---------------------------------------------------------------
with st.sidebar:
    st.markdown("### 🍯 台股智能 Dashboard")
    st.caption("Phase 1 + 2 + 3 + 4 · 完整版")
    st.divider()

    st.markdown("**📍 導覽**")
    st.markdown(
        """
        - 🏠 **首頁** — 系統總覽
        - 📈 **單股查詢** — K 線 / 指標
        - 📊 **技術指標** — 多指標同框
        - 📋 **自選股清單** — 批次監控
        - ⚙️ **策略回測** — 4 策略 + 含成本
        - 🕸️ **供應鏈圖譜** — 101 節點
        - 🔥 **題材熱度** — 新聞爬蟲
        - 🤖 **AI 預測** — RF / LSTM
        - 📰 **週報摘要** — 整合分析
        """
    )
    st.divider()

    st.markdown("**⚙️ 全域設定**")
    period = st.selectbox(
        "預設查詢區間",
        options=["1mo", "3mo", "6mo", "1y", "2y", "5y"],
        index=2,
        key="global_period",
    )
    st.session_state["period"] = period

    st.caption(f"📅 {now.strftime('%Y-%m-%d %H:%M')}")
    st.caption("資料來源：Yahoo Finance + 鉅亨網")


# ---------------------------------------------------------------
# 主頁：個人化問候
# ---------------------------------------------------------------
st.title(f"🍯 台股智能 Dashboard")

greet_col, status_col = st.columns([2, 1])
with greet_col:
    st.markdown(
        f"### {greeting}，今天是 {now.strftime('%Y-%m-%d')} ({['一','二','三','四','五','六','日'][weekday]})"
    )
    st.caption(f"_{mood}_")
with status_col:
    st.markdown(
        f"""
        <div class="cream-card" style="text-align:center; padding:14px 16px;">
            <div style="font-size:1.5rem; font-weight:600;">{market_state}</div>
            <div style="color:#8C7B5C; font-size:0.85rem;">{market_subtitle}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


# 完成標籤
st.markdown(
    """
    <div style="margin: 12px 0;">
      <span class="cream-tag">✅ Phase 1</span>
      <span class="cream-tag">✅ Phase 2</span>
      <span class="cream-tag">✅ Phase 3</span>
      <span class="cream-tag">✅ Phase 4</span>
      <span class="cream-tag">奶油色系</span>
    </div>
    """,
    unsafe_allow_html=True,
)


# ---------------------------------------------------------------
# 大盤指數
# ---------------------------------------------------------------
fetcher = TWStockFetcher()

INDEX_LIST = [
    ("^TWII", "加權指數"),
    ("^TWOII", "櫃買指數"),
    ("0050.TW", "元大台灣50"),
]

cols = st.columns(len(INDEX_LIST))
for col, (symbol, name) in zip(cols, INDEX_LIST):
    with col:
        try:
            df = TWStockFetcher._cached_history(symbol, "5d", "1d")
            if df is not None and not df.empty and len(df) >= 2:
                last = float(df["Close"].iloc[-1])
                prev = float(df["Close"].iloc[-2])
                change = last - prev
                pct = change / prev * 100 if prev else 0.0
                st.metric(
                    label=name,
                    value=f"{last:,.2f}",
                    delta=f"{change:+.2f} ({pct:+.2f}%)",
                    delta_color="inverse",  # 台股慣例：紅漲綠跌
                )
            else:
                st.metric(label=name, value="—", delta="無資料")
        except Exception:
            st.metric(label=name, value="—", delta="抓取失敗")


# ---------------------------------------------------------------
# 系統統計 (動態數字)
# ---------------------------------------------------------------
st.write("")
st.subheader("📊 系統規模")

def _load_stats():
    """讀全市場代號表 + 供應鏈 + 自選股 + 策略註冊表的數量。"""
    stats = {
        "market_total": 0, "market_listed": 0, "market_otc": 0,
        "nodes": 0, "edges": 0, "themes": 0,
        "strategies": 0, "watchlist": 0,
    }
    try:
        from industry import SupplyChainGraph
        g = SupplyChainGraph.load_default()
        stats["nodes"] = g.node_count()
        stats["edges"] = g.edge_count()
        stats["themes"] = len(g.all_themes())
    except Exception:
        pass
    try:
        from strategies import STRATEGY_REGISTRY
        stats["strategies"] = len(STRATEGY_REGISTRY)
    except Exception:
        pass
    try:
        from storage import get_db, WatchlistRepo, MasterRepo
        db = get_db()
        stats["watchlist"] = len(WatchlistRepo(db).codes())
        master = MasterRepo(db)
        stats["market_listed"] = len(master.all_codes(market="TWSE"))
        stats["market_otc"] = len(master.all_codes(market="TPEX"))
        stats["market_total"] = stats["market_listed"] + stats["market_otc"]
    except Exception:
        pass
    return stats

stats = _load_stats()

# 全市場沒資料 → 提示更新
if stats["market_total"] == 0:
    st.warning(
        "⚠️ 全市場代號表是空的 — "
        "請到「📖 使用說明」按「🔄 立即更新代號表」（10-20 秒撈完 ~1700 檔）"
    )

s1, s2, s3, s4, s5, s6 = st.columns(6)
s1.metric("🌏 全市場",
          f"{stats['market_total']:,}" if stats['market_total'] else "—",
          help=f"上市 {stats['market_listed']} + 上櫃 {stats['market_otc']} 檔。"
               "資料來自 TWSE / TPEx 公開 OpenAPI，每 7 天自動更新")
s2.metric("🕸️ 供應鏈精選", stats["nodes"],
          help="data/supply_chain.json 中的公司數（供應鏈圖譜手工整理的精選重點股）")
s3.metric("🔗 供應關係", stats["edges"], help="上下游 / 合作邊數")
s4.metric("🏷️ 題材種類", stats["themes"], help="涵蓋的產業題材")
s5.metric("⚙️ 可用策略", stats["strategies"], help="strategies/ 中註冊的策略數")
s6.metric("📋 自選股", stats["watchlist"], help="個人清單 (SQLite)")


# ---------------------------------------------------------------
# 今日小提醒 + 投資諺語
# ---------------------------------------------------------------
st.write("")
tip_col, wisdom_col = st.columns(2)
with tip_col:
    st.markdown(
        f"""
        <div class="cream-card">
          <h4>{tip_label} 今日小提醒</h4>
          <p style="font-size:1.05rem; line-height:1.7;">{tip_text}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )
with wisdom_col:
    st.markdown(
        f"""
        <div class="cream-card" style="background-color:#FFF6E2; border-color:#E5D4A8;">
          <h4>💭 今日諺語</h4>
          <p style="font-size:1.05rem; line-height:1.7; font-style:italic; color:#4A3F2C;">
              「{wisdom_today}」
          </p>
        </div>
        """,
        unsafe_allow_html=True,
    )


# ---------------------------------------------------------------
# 快速跳轉
# ---------------------------------------------------------------
st.write("")
st.subheader("⚡ 快速操作")

QUICK_ACTIONS = [
    ("📈", "單股查詢",   "看 K 線、技術指標、跳空缺口"),
    ("📋", "自選股清單", "批次監控 + 訊號統計"),
    ("⚙️", "策略回測",   "MA / RSI / 布林 / MACD 四種策略"),
    ("🕸️", "供應鏈圖譜", "選個股看上下游連動"),
    ("🔥", "題材熱度",   "Yahoo + 鉅亨 雙來源新聞"),
    ("🤖", "AI 預測",     "Random Forest 隔日漲跌"),
    ("📰", "週報摘要",   "整批分析 + 可下載"),
    ("📊", "技術指標",   "RSI / MACD / 布林 多指標"),
]

cols = st.columns(4)
for i, (icon, title, desc) in enumerate(QUICK_ACTIONS):
    with cols[i % 4]:
        st.markdown(
            f"""
            <div class="cream-card" style="padding:14px 16px; min-height:96px;">
                <div style="font-size:1.4rem; margin-bottom:4px;">{icon} <strong>{title}</strong></div>
                <div style="color:#8C7B5C; font-size:0.85rem;">{desc}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )


# ---------------------------------------------------------------
# 系統路線圖 (所有 Phase 全 ✅)
# ---------------------------------------------------------------
st.write("")
st.subheader("📌 系統路線圖")

col1, col2 = st.columns(2)
with col1:
    st.markdown(
        """
        <div class="cream-card">
        <h4>✅ Phase 1：骨架建立</h4>
        <ul>
          <li>Streamlit + yfinance + 奶油色 CSS</li>
          <li>單股查詢 / K 線圖 / 自選股</li>
          <li>NumPy 技術指標 (RSI/MACD/布林/KD/ATR/OBV)</li>
        </ul>
        </div>

        <div class="cream-card">
        <h4>✅ Phase 2：運算強化</h4>
        <ul>
          <li>Strategy Class (OOP) + 4 種策略</li>
          <li>歷史回測 + 含台股交易成本</li>
          <li>績效指標 (Sharpe / MDD / 勝率 / PF)</li>
        </ul>
        </div>
        """,
        unsafe_allow_html=True,
    )

with col2:
    st.markdown(
        """
        <div class="cream-card">
        <h4>✅ Phase 3：產業延伸</h4>
        <ul>
          <li>NetworkX 供應鏈圖譜 (101 節點)</li>
          <li>Yahoo + 鉅亨網雙來源爬蟲</li>
          <li>SQLite 持久化 + 題材熱度評分</li>
        </ul>
        </div>

        <div class="cream-card">
        <h4>✅ Phase 4：智能化</h4>
        <ul>
          <li>Random Forest 隔日漲跌預測</li>
          <li>LSTM 區間預測 (PyTorch 可選)</li>
          <li>週報引擎 + 每日定時更新腳本</li>
        </ul>
        </div>
        """,
        unsafe_allow_html=True,
    )


# ---------------------------------------------------------------
# 快速查詢
# ---------------------------------------------------------------
st.divider()
st.subheader("⚡ 快速查詢")
c1, c2 = st.columns([3, 1])
with c1:
    quick_code = st.text_input(
        "輸入股票代號 (例如 2330)",
        value="2330",
        key="home_quick_code",
        label_visibility="collapsed",
        placeholder="輸入股票代號 (例如 2330)",
    )
with c2:
    go = st.button("🔍 查詢", use_container_width=True)

if go and quick_code:
    snap = fetcher.snapshot(quick_code)
    if snap is None:
        st.error(f"❌ 找不到代號 `{quick_code}` 的資料，請確認後重試。")
    else:
        cc1, cc2, cc3, cc4 = st.columns(4)
        cc1.metric("代號", snap.symbol)
        cc2.metric("名稱", snap.name)
        cc3.metric(
            "現價",
            f"{snap.last_price:,.2f}",
            delta=f"{snap.change:+.2f} ({snap.change_pct:+.2f}%)",
            delta_color="inverse",
        )
        cc4.metric("成交量", f"{snap.volume:,}")
        st.info("💡 想看完整 K 線與技術指標？請從左側選單進入「📈 單股查詢」。")


# ---------------------------------------------------------------
# 頁尾彩蛋
# ---------------------------------------------------------------
st.write("")
st.markdown(
    f"""
    <div style="text-align:center; color:#8C7B5C; font-size:0.85rem;
                margin-top:32px; padding:16px;
                border-top:1px solid #E8DCC0;">
        🍯 為 oca 量身打造的台股研究系統 · v1.0 · {now.year}<br>
        <span style="font-size:0.78rem;">本系統僅供個人學術研究與投資紀錄使用，不構成任何投資建議。</span>
    </div>
    """,
    unsafe_allow_html=True,
)
