"""
策略回測頁
==========
選策略 → 設參數 → 跑回測 → 顯示淨值曲線 + 績效卡片 + 交易明細。
"""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

from utils import TWStockFetcher, TechnicalIndicators, apply_cream_theme
from strategies import STRATEGY_REGISTRY
from backtest import BacktestEngine, performance_metrics


st.set_page_config(page_title="策略回測", page_icon="⚙️", layout="wide")
apply_cream_theme()

st.title("⚙️ 策略回測")
st.caption("選擇策略 → 設定參數 → 跑歷史回測 → 看績效與淨值曲線。")


# ---------------------------------------------------------------
# 上方控制區
# ---------------------------------------------------------------
ctrl1, ctrl2, ctrl3 = st.columns([2, 2, 2])
with ctrl1:
    code = st.text_input("股票代號", value="2330")
with ctrl2:
    period = st.selectbox(
        "回測區間",
        options=["6mo", "1y", "2y", "5y", "max"],
        index=2,
    )
with ctrl3:
    strategy_name = st.selectbox(
        "策略",
        options=list(STRATEGY_REGISTRY.keys()),
        index=0,
    )

strategy_cls = STRATEGY_REGISTRY[strategy_name]
st.info(f"📘 **{strategy_cls.name}** — {strategy_cls.description}")

# ---------- 參數區 ----------
st.markdown("**🔧 策略參數**")
param_cols = st.columns(max(1, len(strategy_cls.param_schema)))
strategy_params = {}
for col, (pname, schema) in zip(param_cols, strategy_cls.param_schema.items()):
    with col:
        if schema["type"] == "int":
            val = st.number_input(
                pname,
                min_value=int(schema.get("min", 1)),
                max_value=int(schema.get("max", 100)),
                value=int(schema["default"]),
                step=1,
                help=schema.get("help", ""),
            )
        else:  # float
            val = st.number_input(
                pname,
                min_value=float(schema.get("min", 0.0)),
                max_value=float(schema.get("max", 100.0)),
                value=float(schema["default"]),
                step=0.1,
                help=schema.get("help", ""),
            )
        strategy_params[pname] = val

# ---------- 回測引擎參數 ----------
with st.expander("💰 交易成本與資金設定"):
    fc1, fc2, fc3, fc4 = st.columns(4)
    with fc1:
        initial_cash = st.number_input("初始資金 (元)", value=1_000_000, step=100_000)
    with fc2:
        commission_discount = st.slider("手續費折扣", 0.1, 1.0, 0.6, 0.05,
                                        help="券商手續費折扣 (1.0=不打折, 0.6=六折)")
    with fc3:
        round_lot = st.checkbox("整張交易 (1000 股)", value=False,
                                help="勾選則只能整張買賣，未勾選為零股")
    with fc4:
        execute_on = st.selectbox("成交價", ["next_open", "close"], index=0,
                                  help="next_open=訊號隔日開盤成交（避免未來資料）")

run_btn = st.button("🚀 開始回測", use_container_width=True, type="primary")

if not run_btn:
    st.stop()


# ---------------------------------------------------------------
# 跑回測
# ---------------------------------------------------------------
fetcher = TWStockFetcher()
with st.spinner("抓取歷史資料..."):
    df = fetcher.history(code, period=period, interval="1d")

if df.empty:
    st.error(f"❌ 找不到代號 `{code}` 的資料。")
    st.stop()

enriched = TechnicalIndicators.enrich(df)
strategy = strategy_cls(**strategy_params)
signals = strategy.generate_signals(enriched)

engine = BacktestEngine(
    initial_cash=initial_cash,
    commission_discount=commission_discount,
    execute_on=execute_on,
    round_lot=round_lot,
)
result = engine.run(df, signals)
report = performance_metrics(result)

# ---------------------------------------------------------------
# 績效卡片
# ---------------------------------------------------------------
st.subheader(f"📈 績效摘要 — {strategy.describe()}")

m1, m2, m3, m4 = st.columns(4)
m1.metric("總報酬", f"{report.total_return_pct:+.2f}%",
          delta=f"vs 買持 {report.excess_return_pct:+.2f}%" if report.excess_return_pct is not None else None)
m2.metric("年化報酬", f"{report.annual_return_pct:+.2f}%")
m3.metric("Sharpe", f"{report.sharpe_ratio:.2f}")
m4.metric("最大回檔", f"{report.max_drawdown_pct:.2f}%")

m5, m6, m7, m8 = st.columns(4)
m5.metric("交易次數", f"{report.num_trades}")
m6.metric("勝率", f"{report.win_rate_pct:.1f}%")
m7.metric("平均盈/虧", f"{report.avg_win_pct:.2f}% / {report.avg_loss_pct:.2f}%")
pf = report.profit_factor
m8.metric("Profit Factor", f"{pf:.2f}" if pf != float('inf') else "∞")

# ---------------------------------------------------------------
# 淨值曲線
# ---------------------------------------------------------------
st.subheader("💹 淨值曲線")
fig = go.Figure()
fig.add_trace(go.Scatter(
    x=result.equity.index, y=result.equity.values,
    mode="lines", name="策略淨值",
    line=dict(color="#C28E3F", width=2),
))
if result.buy_hold_equity is not None:
    fig.add_trace(go.Scatter(
        x=result.buy_hold_equity.index, y=result.buy_hold_equity.values,
        mode="lines", name="買入持有",
        line=dict(color="#8C7B5C", width=1.4, dash="dot"),
    ))
fig.update_layout(
    height=360,
    margin=dict(l=10, r=10, t=20, b=10),
    paper_bgcolor="rgba(0,0,0,0)",
    plot_bgcolor="#FAF6EE",
    font=dict(color="#4A3F2C"),
    legend=dict(orientation="h", y=1.05, x=0),
    yaxis_title="總資產 (TWD)",
)
fig.update_xaxes(gridcolor="rgba(74,63,44,0.08)")
fig.update_yaxes(gridcolor="rgba(74,63,44,0.08)")
st.plotly_chart(fig, use_container_width=True)


# ---------------------------------------------------------------
# K 線 + 進出場標記
# ---------------------------------------------------------------
st.subheader("📍 進出場標記")
trade_fig = make_subplots(rows=1, cols=1)
trade_fig.add_trace(go.Candlestick(
    x=df.index, open=df["Open"], high=df["High"], low=df["Low"], close=df["Close"],
    increasing_line_color="#C0392B", decreasing_line_color="#2C7A4E",
    name="K 線", showlegend=False,
))
# 買賣點
buy_dates = [t.entry_date for t in result.trades]
buy_prices = [t.entry_price for t in result.trades]
sell_dates = [t.exit_date for t in result.trades if t.exit_date is not None]
sell_prices = [t.exit_price for t in result.trades if t.exit_price is not None]

trade_fig.add_trace(go.Scatter(
    x=buy_dates, y=buy_prices,
    mode="markers", name="買進",
    marker=dict(symbol="triangle-up", color="#C0392B", size=12,
                line=dict(color="#FFF8EA", width=1)),
))
trade_fig.add_trace(go.Scatter(
    x=sell_dates, y=sell_prices,
    mode="markers", name="賣出",
    marker=dict(symbol="triangle-down", color="#2C7A4E", size=12,
                line=dict(color="#FFF8EA", width=1)),
))
trade_fig.update_layout(
    height=420,
    margin=dict(l=10, r=10, t=20, b=10),
    paper_bgcolor="rgba(0,0,0,0)",
    plot_bgcolor="#FAF6EE",
    font=dict(color="#4A3F2C"),
    xaxis_rangeslider_visible=False,
    legend=dict(orientation="h", y=1.05, x=0),
)
trade_fig.update_xaxes(gridcolor="rgba(74,63,44,0.08)")
trade_fig.update_yaxes(gridcolor="rgba(74,63,44,0.08)")
st.plotly_chart(trade_fig, use_container_width=True)


# ---------------------------------------------------------------
# 交易明細
# ---------------------------------------------------------------
st.subheader("📋 交易明細")
if result.trades:
    trades_df = pd.DataFrame([{
        "進場日": t.entry_date.strftime("%Y-%m-%d"),
        "進場價": round(t.entry_price, 2),
        "出場日": t.exit_date.strftime("%Y-%m-%d") if t.exit_date else "未平倉",
        "出場價": round(t.exit_price, 2) if t.exit_price else None,
        "股數": t.shares,
        "持有天": t.holding_days,
        "損益": round(t.pnl, 0),
        "報酬%": round(t.return_pct, 2),
    } for t in result.trades])

    def color_pnl(v):
        try:
            v = float(v)
        except (TypeError, ValueError):
            return ""
        if v > 0:
            return "color: #C0392B; font-weight: 600;"
        if v < 0:
            return "color: #2C7A4E; font-weight: 600;"
        return ""

    styled = (trades_df.style
              .map(color_pnl, subset=["損益", "報酬%"])
              .format({"損益": "{:,.0f}"}))
    st.dataframe(styled, use_container_width=True, hide_index=True)
else:
    st.info("此期間沒有產生任何交易訊號。試試調整參數或拉長回測區間。")

st.caption("💡 注意：回測結果僅供研究參考，真實交易還需考慮流動性、滑價、停損等因素。")
