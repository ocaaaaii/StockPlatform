"""
AI 預測頁 (v3 - Plotly 混淆矩陣，不依賴 matplotlib)
=====================================================
選股票 + 模型 → 訓練 → 顯示準確率 / 混淆矩陣 / 特徵重要性 / 預測 vs 實際走勢。
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

from utils import TWStockFetcher, apply_cream_theme
from features import FeatureBuilder
from ml import RandomForestModel, LSTMModel, ModelEvaluator, HAS_TORCH


st.set_page_config(page_title="AI 預測", page_icon="🤖", layout="wide")
apply_cream_theme()

st.title("🤖 AI 股價預測")
st.caption("特徵工程 + Random Forest / LSTM 模型 + 時間序列回測。")


# 控制區
ctrl1, ctrl2, ctrl3 = st.columns([2, 2, 2])
with ctrl1:
    code = st.text_input("股票代號", value="2330")
with ctrl2:
    period = st.selectbox("訓練資料期間", ["1y", "2y", "5y", "max"], index=2)
with ctrl3:
    model_choice = st.selectbox(
        "模型",
        options=["Random Forest (分類)",
                 "LSTM (迴歸)" if HAS_TORCH else "LSTM (需安裝 PyTorch)"],
        index=0,
    )

with st.expander("⚙️ 進階參數"):
    a1, a2, a3 = st.columns(3)
    with a1:
        horizon = st.number_input("預測時間視窗 (日)", 1, 20, 1, step=1,
                                  help="1 = 隔日；5 = 一週後")
    with a2:
        test_ratio = st.slider("測試集比例", 0.1, 0.4, 0.2, 0.05)
    with a3:
        include_inst = st.checkbox("含三大法人特徵 (twstock)", value=False,
                                   help="需要 twstock 套件，未安裝時自動跳過")

    n_est = max_depth = min_leaf = 0
    lookback = hidden = epochs = 0
    if model_choice.startswith("Random Forest"):
        b1, b2, b3 = st.columns(3)
        with b1:
            n_est = st.slider("樹數量", 50, 500, 200, step=50)
        with b2:
            max_depth = st.slider("最大深度", 3, 20, 8, step=1)
        with b3:
            min_leaf = st.slider("葉節點最小樣本", 1, 20, 4, step=1)
    elif model_choice.startswith("LSTM"):
        c1, c2, c3 = st.columns(3)
        with c1:
            lookback = st.slider("Lookback (天)", 10, 90, 30, step=5)
        with c2:
            hidden = st.slider("Hidden Size", 16, 128, 32, step=8)
        with c3:
            epochs = st.slider("Epochs", 10, 100, 40, step=5)

run_btn = st.button("🚀 開始訓練", use_container_width=True, type="primary")
if not run_btn:
    st.info("👆 設定好參數後按「開始訓練」")
    st.stop()


# 抓資料
fetcher = TWStockFetcher()
with st.spinner("抓取歷史資料..."):
    df = fetcher.history(code, period=period, interval="1d")
if df.empty:
    st.error(f"❌ 找不到 `{code}` 的資料")
    st.stop()

st.success(f"✅ 取得 {len(df)} 根日線 ({df.index[0].date()} ~ {df.index[-1].date()})")


# ==================================================
# Random Forest 分支
# ==================================================
if model_choice.startswith("Random Forest"):
    fb = FeatureBuilder(include_institutional=include_inst,
                        label_type="direction", horizon=int(horizon))
    result = fb.build(df, code=code)

    if len(result.X) < 60:
        st.error(f"❌ 有效樣本太少 ({len(result.X)} 筆)，請拉長資料期間")
        st.stop()

    X_tr, X_te, y_tr, y_te = ModelEvaluator.time_split(
        result.X, result.y, test_ratio=test_ratio
    )

    model = RandomForestModel(n_estimators=n_est, max_depth=max_depth,
                              min_samples_leaf=min_leaf)
    with st.spinner(f"訓練 Random Forest (n_estimators={n_est})..."):
        model.fit(X_tr, y_tr)

    y_pred = model.predict(X_te)
    y_proba = model.predict_proba(X_te)
    rep = ModelEvaluator.evaluate_classification(y_te.values, y_pred, y_proba)

    # 績效卡片
    st.subheader("📊 模型表現")
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("準確率", f"{rep.accuracy * 100:.1f}%",
              help="猜對的比例。>52% 才有資訊量")
    m2.metric("Precision", f"{rep.precision * 100:.1f}%",
              help="說會漲的裡面，真的漲的比例")
    m3.metric("Recall", f"{rep.recall * 100:.1f}%",
              help="真的漲的裡面，被抓出來的比例")
    m4.metric("AUC", f"{rep.auc:.3f}" if rep.auc else "—",
              help="0.5 = 隨機；>0.6 有預測力；>0.7 很好")

    # 混淆矩陣 - 用 Plotly heatmap (不需要 matplotlib)
    cm = rep.confusion or [[0, 0], [0, 0]]
    st.markdown("**🔢 混淆矩陣**",
                help="左上=實際跌預測跌 (TN)、右下=實際漲預測漲 (TP)。對角線越大越好")
    cm_fig = go.Figure(data=go.Heatmap(
        z=cm,
        x=["預測→ 跌", "預測→ 漲"],
        y=["實際↓ 跌", "實際↓ 漲"],
        text=cm,
        texttemplate="%{text}",
        textfont={"size": 18, "color": "#4A3F2C"},
        colorscale=[[0, "#F5EDDC"], [0.5, "#C28E3F"], [1, "#C0392B"]],
        showscale=False,
    ))
    cm_fig.update_layout(
        height=280, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="#FAF6EE",
        font=dict(color="#4A3F2C"),
        margin=dict(l=10, r=10, t=10, b=10),
    )
    st.plotly_chart(cm_fig, use_container_width=False)

    # 特徵重要性
    imp = model.feature_importance()
    imp_df = pd.DataFrame({"feature": list(imp.keys()),
                           "importance": list(imp.values())})         .sort_values("importance", ascending=False).head(15)
    fig_imp = px.bar(
        imp_df, x="importance", y="feature", orientation="h",
        color="importance",
        color_continuous_scale=["#F5EDDC", "#C28E3F", "#C0392B"],
    )
    fig_imp.update_layout(
        height=420, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="#FAF6EE",
        font=dict(color="#4A3F2C"), margin=dict(l=10, r=10, t=20, b=10),
        yaxis=dict(autorange="reversed"),
    )
    st.subheader("🔍 Top 15 特徵重要性")
    st.plotly_chart(fig_imp, use_container_width=True)

    # 預測機率 vs 實際走勢
    st.subheader("📈 預測機率 vs 實際走勢")
    proba_up_te = y_proba[:, 1]
    plot_df = pd.DataFrame({
        "date": X_te.index,
        "close": df.loc[X_te.index, "Close"].values,
        "prob_up": proba_up_te,
    })

    fig2 = make_subplots(rows=2, cols=1, shared_xaxes=True,
                         vertical_spacing=0.05, row_heights=[0.6, 0.4],
                         subplot_titles=("收盤價 + 模型看多訊號", "模型機率"))
    fig2.add_trace(go.Scatter(x=plot_df["date"], y=plot_df["close"],
                              name="Close", line=dict(color="#4A3F2C", width=1.5)),
                   row=1, col=1)
    bull_mask = plot_df["prob_up"] > 0.6
    bear_mask = plot_df["prob_up"] < 0.4
    fig2.add_trace(go.Scatter(
        x=plot_df["date"][bull_mask], y=plot_df["close"][bull_mask],
        mode="markers", name="預測看多 (>60%)",
        marker=dict(symbol="triangle-up", color="#C0392B", size=10,
                    line=dict(color="#FFF8EA", width=1)),
    ), row=1, col=1)
    fig2.add_trace(go.Scatter(
        x=plot_df["date"][bear_mask], y=plot_df["close"][bear_mask],
        mode="markers", name="預測看空 (<40%)",
        marker=dict(symbol="triangle-down", color="#2C7A4E", size=10,
                    line=dict(color="#FFF8EA", width=1)),
    ), row=1, col=1)
    fig2.add_trace(go.Scatter(x=plot_df["date"], y=plot_df["prob_up"],
                              name="P(漲)", line=dict(color="#C28E3F", width=1.4)),
                   row=2, col=1)
    fig2.add_hline(y=0.5, line=dict(color="#8C7B5C", width=0.6, dash="dash"),
                   row=2, col=1)
    fig2.update_layout(
        height=620, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="#FAF6EE",
        font=dict(color="#4A3F2C"), margin=dict(l=10, r=10, t=40, b=10),
        legend=dict(orientation="h", y=1.06, x=0),
    )
    fig2.update_xaxes(gridcolor="rgba(74,63,44,0.08)")
    fig2.update_yaxes(gridcolor="rgba(74,63,44,0.08)")
    st.plotly_chart(fig2, use_container_width=True)

    # 最新預測
    last_row = result.X.iloc[[-1]]
    last_proba = model.predict_proba(last_row)[0]
    st.subheader("🎯 下一日預測")
    pc1, pc2, pc3 = st.columns(3)
    pc1.metric("看多機率", f"{last_proba[1] * 100:.1f}%")
    pc2.metric("看空機率", f"{last_proba[0] * 100:.1f}%")
    pred_label = "📈 上漲" if last_proba[1] > 0.5 else "📉 下跌"
    pc3.metric("模型判斷", pred_label)


# ==================================================
# LSTM 分支
# ==================================================
elif model_choice.startswith("LSTM"):
    if not HAS_TORCH:
        st.error("❌ 需要 PyTorch。請執行：`pip install torch`")
        st.stop()

    fb = FeatureBuilder(include_institutional=include_inst,
                        label_type="return", horizon=int(horizon))
    result = fb.build(df, code=code)
    if len(result.X) < 100:
        st.error(
            f"❌ LSTM 需要至少 100 筆有效樣本，目前只有 **{len(result.X)}** 筆\n\n"
            f"原始日線 {len(df)} 筆，特徵工程後 drop NaN 掉了 {result.dropped_na} 筆。\n\n"
            f"建議：把「訓練資料期間」拉到 **2y 或 5y**。"
        )
        st.stop()

    X_tr, X_te, y_tr, y_te = ModelEvaluator.time_split(
        result.X, result.y, test_ratio=test_ratio
    )
    model = LSTMModel(lookback=lookback, hidden_size=hidden, epochs=epochs)

    with st.spinner(f"訓練 LSTM (lookback={lookback}, epochs={epochs})..."):
        model.fit(X_tr, y_tr)

    y_pred = model.predict(X_te)
    rep = ModelEvaluator.evaluate_regression(y_te.values, y_pred)

    st.subheader("📊 模型表現")
    m1, m2, m3 = st.columns(3)
    m1.metric("MAE (%)", f"{rep.mae:.3f}")
    m2.metric("RMSE (%)", f"{rep.rmse:.3f}")
    m3.metric("方向命中率", f"{rep.direction_hit_pct:.1f}%")

    valid = ~np.isnan(y_pred)
    plot_df = pd.DataFrame({
        "date": X_te.index[valid],
        "y_true": y_te.values[valid],
        "y_pred": y_pred[valid],
    })

    st.subheader("📈 預測報酬 vs 實際報酬")
    fig3 = go.Figure()
    fig3.add_trace(go.Scatter(x=plot_df["date"], y=plot_df["y_true"],
                              name="實際 %",
                              line=dict(color="#4A3F2C", width=1.4)))
    fig3.add_trace(go.Scatter(x=plot_df["date"], y=plot_df["y_pred"],
                              name="預測 %",
                              line=dict(color="#C28E3F", width=1.4, dash="dot")))
    fig3.update_layout(
        height=420, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="#FAF6EE",
        font=dict(color="#4A3F2C"), margin=dict(l=10, r=10, t=20, b=10),
        yaxis_title=f"{horizon}日報酬率 (%)",
    )
    fig3.update_xaxes(gridcolor="rgba(74,63,44,0.08)")
    fig3.update_yaxes(gridcolor="rgba(74,63,44,0.08)")
    st.plotly_chart(fig3, use_container_width=True)


st.caption("⚠️ 模型預測有極高不確定性，僅供研究參考，不可作為交易依據。"
           "金融市場本質非平穩，過去績效不保證未來。")
