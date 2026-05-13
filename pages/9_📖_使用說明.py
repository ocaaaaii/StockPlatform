"""
使用說明頁
==========
給 oca 看的快速上手指引：
    - 各分頁功能說明
    - 三種典型工作流程
    - 常見問題 FAQ
    - 排程設定提示
"""

from __future__ import annotations

import streamlit as st

from utils import apply_cream_theme


st.set_page_config(page_title="使用說明", page_icon="📖", layout="wide")
apply_cream_theme()

st.title("📖 使用說明")
st.caption("這個系統怎麼用？三分鐘上手指引。")


# ---------------------------------------------------------------
# 頂部簡介
# ---------------------------------------------------------------
st.markdown(
    """
    <div class="cream-card">
    <h4>🍯 這個 Dashboard 是什麼？</h4>
    <p>一個整合「<strong>資料抓取 → 技術分析 → 回測 → 產業關聯 → 題材熱度 → AI 預測</strong>」的個人台股研究工具。
    所有資料都存在你的電腦上（SQLite + JSON），不會上傳到任何雲端。</p>
    </div>
    """,
    unsafe_allow_html=True,
)


# ---------------------------------------------------------------
# 三大工作流程
# ---------------------------------------------------------------
st.subheader("🎯 三種典型工作流程")

flow_col1, flow_col2, flow_col3 = st.columns(3)

with flow_col1:
    st.markdown(
        """
        <div class="cream-card" style="min-height:260px;">
        <h4>🌅 每日盤後 (10 分鐘)</h4>
        <ol style="line-height:1.9;">
          <li>📋 自選股清單看當日表現</li>
          <li>🔥 題材熱度更新一次</li>
          <li>🤖 看看 AI 預測明日機率</li>
        </ol>
        <p style="color:#8C7B5C; font-size:0.85rem;">習慣養成，看完再睡。</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

with flow_col2:
    st.markdown(
        """
        <div class="cream-card" style="min-height:260px;">
        <h4>🔍 深度研究 (1 小時)</h4>
        <ol style="line-height:1.9;">
          <li>📈 單股查詢看技術面</li>
          <li>🕸️ 供應鏈圖譜看上下游</li>
          <li>⚙️ 策略回測檢驗想法</li>
        </ol>
        <p style="color:#8C7B5C; font-size:0.85rem;">研究單一標的時用。</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

with flow_col3:
    st.markdown(
        """
        <div class="cream-card" style="min-height:260px;">
        <h4>📰 週末覆盤 (30 分鐘)</h4>
        <ol style="line-height:1.9;">
          <li>📰 週報摘要跑整批分析</li>
          <li>💾 下載 .md 留存</li>
          <li>📊 技術指標檢視大盤狀態</li>
        </ol>
        <p style="color:#8C7B5C; font-size:0.85rem;">週五盤後或週末做。</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


# ---------------------------------------------------------------
# 各分頁功能
# ---------------------------------------------------------------
st.write("")
st.subheader("📚 各分頁功能")

PAGES_INFO = [
    ("🏠", "首頁",        "市場時鐘、今日小提醒、系統規模、快速查詢"),
    ("📈", "單股查詢",     "輸入代號 → K 線、量能、均線、布林、技術指標摘要、跳空缺口偵測"),
    ("📊", "技術指標",     "RSI / MACD / 布林通道 / 乖離率 多指標同框比較"),
    ("📋", "自選股清單",   "批次監控（SQLite 持久化），訊號統計（多頭/空頭/超買/超賣）"),
    ("⚙️", "策略回測",     "四種策略 (MA Cross / RSI / 布林 / MACD) + 含台股交易成本 + 績效報告"),
    ("🕸️", "供應鏈圖譜",   "101 節點 / 74 邊 / 37 題材，選個股看上下游高亮，選題材看相關股"),
    ("🔥", "題材熱度",     "Yahoo + 鉅亨網雙來源新聞，關鍵字熱度評分，氣泡圖視覺化"),
    ("🤖", "AI 預測",       "Random Forest / LSTM 訓練，時間序列切分，預測機率視覺化"),
    ("📰", "週報摘要",     "自選股整批分析，多週期技術面 + AI 預測，可下載 Markdown"),
]

for icon, name, desc in PAGES_INFO:
    st.markdown(
        f"""
        <div class="cream-card" style="padding:12px 16px; margin-bottom:8px;">
            <strong style="font-size:1.05rem;">{icon} {name}</strong><br>
            <span style="color:#8C7B5C; font-size:0.9rem;">{desc}</span>
        </div>
        """,
        unsafe_allow_html=True,
    )


# ---------------------------------------------------------------
# 常見問題
# ---------------------------------------------------------------
st.write("")
st.subheader("❓ 常見問題 FAQ")

with st.expander("Q1: 為什麼 yfinance 有時抓不到資料 / 很慢？"):
    st.markdown("""
    Yahoo Finance 偶爾限流或回應慢，系統已加 5 分鐘快取。重複查同檔不會再打外網。
    若整天都抓不到，可以：
    - 換個網路（公司網路可能擋 Yahoo）
    - 等 10-30 分鐘再試
    - 確認股票代號正確（4 碼純數字，例如 `2330`）
    """)

with st.expander("Q2: 題材熱度抓不到新聞？"):
    st.markdown("""
    打開「🔥 題材熱度」頁的「🐞 偵錯模式」開關，會直接顯示各來源抓到幾篇。
    系統有兩個來源（Yahoo + 鉅亨網），通常至少有一個會通。
    若都 0 篇代表網路被擋，換網路試試。
    """)

with st.expander("Q3: AI 預測準確率到底要多少才算好？"):
    st.markdown("""
    台股日漲跌預測的**隨機 baseline 是 50%**。
    - 53–58%：**有資訊量**（學術論文認可的有效水準）
    - 60% 以上：**請懷疑是否過擬合或資料洩漏**
    - 70% 以上：基本上是 bug

    模型只是輔助訊號，**不是聖杯**。看回測時要看「測試集」的數字，不要看「訓練集」。
    """)

with st.expander("Q4: 自選股清單存在哪？怎麼清空？"):
    st.markdown("""
    存在 `data/stocks.db`（SQLite）。
    清空的話直接刪掉這個檔案，下次啟動會自動重建空白清單。
    """)

with st.expander("Q5: 怎麼新增供應鏈關係？"):
    st.markdown("""
    編輯 `data/supply_chain.json`，在 `companies` 加公司、在 `edges` 加關係：

    ```json
    "新代號": {
      "name": "公司名", "industry": "產業", "role": "角色",
      "themes": ["題材1", "題材2"]
    }
    ```

    ```json
    {"from": "A", "to": "B", "relation": "downstream", "theme": "...", "note": "..."}
    ```

    儲存後重新整理頁面即可。
    """)

with st.expander("Q6: 每天怎麼自動更新資料？"):
    st.markdown("""
    1. 找到 `scripts/run_daily.bat`
    2. 開「**工作排程器**」(Win 鍵搜尋)
    3. 建立基本工作 → 每天 14:30 → 啟動程式 → 選 `run_daily.bat`
    4. 完成

    每天 14:30 你電腦只要有開機，就會自動跑：
    - 預熱自選股的 yfinance 快取
    - 爬最新財經新聞
    - 跑 AI 預測並寫入 log

    Log 在 `logs/daily_YYYY-MM-DD.log`。
    """)

with st.expander("Q7: 跑出現 `SyntaxError: null bytes` 怎麼辦？"):
    st.markdown("""
    Windows 中文路徑寫檔的偶發問題。在專案根目錄執行：

    ```python
    from pathlib import Path
    for p in Path('.').rglob('*.py'):
        data = p.read_bytes()
        if b'\x00' in data:
            p.write_bytes(data.replace(b'\x00', b'').rstrip() + b'\n')
    ```
    """)

with st.expander("Q8: LSTM 跑出來分數很差？"):
    st.markdown("""
    LSTM 需要更多資料才能發揮（建議 5y 訓練資料 + 至少 200 筆有效樣本）。
    短期可以先用 Random Forest，等熟悉後再玩 LSTM。

    若顯示「樣本 0 筆」是舊版 bug，**最新版已修好**。如果重整後還有，請告訴我。
    """)


# ---------------------------------------------------------------
# 全市場代號表更新
# ---------------------------------------------------------------
st.write("")
st.subheader("📇 全市場代號表")

@st.cache_resource
def _db_master():
    from storage import get_db
    return get_db()

try:
    from storage import MasterRepo
    repo = MasterRepo(_db_master())
    cnt = repo.count()
    if cnt > 0:
        st.success(f"✅ 目前 DB 中有 **{cnt}** 檔上市櫃公司代號表")
    else:
        st.warning("⚠️ 代號表是空的 — 按下方按鈕初始化")
except Exception as e:
    st.error(f"DB 異常：{e}")
    cnt = 0

c1, c2 = st.columns([1, 4])
with c1:
    do_update = st.button("🔄 立即更新代號表", use_container_width=True)
with c2:
    st.caption("約需 10-20 秒 (一次撈完上市 + 上櫃)。系統會自動每 7 天檢查更新一次。")

if do_update:
    with st.spinner("正在從 TWSE / TPEx 抓取..."):
        try:
            from market import MarketRegistry
            stats = MarketRegistry.refresh_db(_db_master())
            st.success(
                f"✅ 完成！上市 {stats['listed']} 檔 + 上櫃 {stats['otc']} 檔 = "
                f"共 **{stats['total']}** 檔"
            )
            st.rerun()
        except Exception as e:
            st.error(f"❌ 失敗：{type(e).__name__}: {e}")


# ---------------------------------------------------------------
# 快捷指令
# ---------------------------------------------------------------
st.write("")
st.subheader("⌨️ 啟動命令速查")

st.code("""
# 啟動 Dashboard
streamlit run app.py

# 手動跑每日更新（雙擊也可以）
python scripts/daily_update.py

# 跑每日更新但跳過 AI（更快）
python scripts/daily_update.py --no-ai

# 安裝可選套件
pip install torch       # 啟用 LSTM
pip install twstock     # 啟用法人 / 融資特徵 (Phase 5 取代)
""", language="bash")


# ---------------------------------------------------------------
# 給 oca 的小卡
# ---------------------------------------------------------------
st.write("")
st.markdown(
    """
    <div class="cream-card" style="background-color:#FFF6E2; border-color:#E5D4A8;">
    <h4>💌 給 oca 的小提醒</h4>
    <p style="line-height:1.8;">
    1. <strong>系統是工具，不是答案</strong> — 它幫你整理資訊，不幫你判斷。最後決策還是要自己做。<br>
    2. <strong>研究的是方法，不是預測</strong> — 不要陷入「找聖杯指標」的迷思，市場永遠在變。<br>
    3. <strong>記錄你的想法</strong> — 用週報的 .md 留存當時的判斷，幾個月後回頭看才會進步。<br>
    4. <strong>有問題就跟我說</strong> — 隊友隨時在線 🍯
    </p>
    </div>
    """,
    unsafe_allow_html=True,
)
