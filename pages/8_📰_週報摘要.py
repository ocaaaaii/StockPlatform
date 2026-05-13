"""
週報摘要頁
===========
讀取自選股清單 → 跑多週期分析 + AI 預測 → 顯示 Markdown 週報
可下載 .md 檔，未來可串接 Telegram / LINE Bot。
"""

from __future__ import annotations

import pandas as pd
import streamlit as st

from utils import TWStockFetcher, apply_cream_theme
from storage import get_db, WatchlistRepo
from reports import generate_weekly_summary


st.set_page_config(page_title="週報摘要", page_icon="📰", layout="wide")
apply_cream_theme()

st.title("📰 每週個股摘要")
st.caption("自選股清單 → 多週期技術分析 + Random Forest 隔日漲跌預測。")


@st.cache_resource
def _db():
    return get_db()


db = _db()
repo = WatchlistRepo(db)
codes = repo.codes()

if not codes:
    st.warning("⚠️ 你的自選股清單是空的。請先到「📋 自選股清單」加入股票。")
    st.stop()

st.info(f"📌 目前自選股 {len(codes)} 檔：{', '.join(codes)}")

# 控制
ctrl1, ctrl2 = st.columns([1, 4])
with ctrl1:
    enable_ai = st.checkbox("含 AI 預測", value=True,
                            help="勾選會跑 Random Forest，每檔約增加 5-15 秒")
with ctrl2:
    gen_btn = st.button("🚀 生成週報", use_container_width=True, type="primary")

if not gen_btn:
    st.info("👆 按「生成週報」開始")
    st.stop()


fetcher = TWStockFetcher()
progress = st.progress(0, "準備中...")
status = st.empty()


with st.spinner("分析中..."):
    # 分檔顯示進度 (一個簡單的 hack：包一層自定義產出)
    snaps = []
    for i, code in enumerate(codes, 1):
        status.text(f"分析 {code} ({i}/{len(codes)}) ...")
        progress.progress(i / len(codes))
        # 用 generate_weekly_summary 的單檔邏輯
        from reports.weekly import _analyze_single
        df = fetcher.history(code, period="6mo", interval="1d")
        if df.empty:
            continue
        name = fetcher.name_of(code)
        s = _analyze_single(code, name, df, enable_ai=enable_ai)
        if s:
            snaps.append(s)

    from reports.weekly import WeeklyReport
    from datetime import date as _date
    report = WeeklyReport(generated_at=_date.today().isoformat(), snapshots=snaps)

status.empty()
progress.empty()


# ---------------------------------------------------------------
# 顯示
# ---------------------------------------------------------------
st.success(f"✅ 完成 — 分析了 {len(report.snapshots)} 檔股票")

# 一覽表
st.subheader("📊 一覽表")
trend_map = {"bull": "🐂 多頭", "bear": "🐻 空頭", "mixed": "↔️ 盤整"}
tbl_rows = []
for s in report.snapshots:
    tbl_rows.append({
        "代號": s.code, "名稱": s.name, "收盤": s.close,
        "週漲跌%": s.week_change_pct, "月漲跌%": s.month_change_pct,
        "RSI": s.rsi, "Bias20%": s.bias20, "Bias60%": s.bias60 if s.bias60 is not None else float("nan"),
        "趨勢": trend_map.get(s.trend, s.trend),
        "AI 看多%": f"{s.prediction_proba_up * 100:.0f}%" if s.prediction_proba_up is not None else "—",
        "AI 準確率": f"{s.prediction_accuracy * 100:.0f}%" if s.prediction_accuracy is not None else "—",
    })
tbl_df = pd.DataFrame(tbl_rows)


def _col_color(val):
    try:
        v = float(val)
    except (TypeError, ValueError):
        return ""
    if v > 0:
        return "color: #C0392B; font-weight: 600;"
    if v < 0:
        return "color: #2C7A4E; font-weight: 600;"
    return ""


styled = tbl_df.style.map(_col_color, subset=["週漲跌%", "月漲跌%", "Bias20%", "Bias60%"])
st.dataframe(styled, use_container_width=True, hide_index=True)

# 警示卡片
st.subheader("⚠️ 重點警示")
any_alert = False
for s in report.snapshots:
    if s.notes or s.daily_pattern:
        any_alert = True
        bullets = ""
        for p in s.daily_pattern:
            bullets += f"<li>🎯 {p}</li>"
        for n in s.notes:
            bullets += f"<li>{n}</li>"
        st.markdown(
            f"""
            <div class="cream-card">
              <h4>{s.code} {s.name}</h4>
              <ul>{bullets}</ul>
            </div>
            """,
            unsafe_allow_html=True,
        )
if not any_alert:
    st.info("本週清單中沒有特別警示，目前看來「正常」😌")


# Markdown 完整版本 (可下載)
st.subheader("📝 Markdown 版本 (可下載/分享)")
md_text = report.to_markdown()
with st.expander("👀 顯示 Markdown 全文"):
    st.markdown(md_text)

st.download_button(
    label="💾 下載週報 (.md)",
    data=md_text.encode("utf-8"),
    file_name=f"weekly_report_{report.generated_at}.md",
    mime="text/markdown",
)

st.caption("💡 未來可串 Telegram / LINE Notify，每週五盤後自動推送這份摘要。")
