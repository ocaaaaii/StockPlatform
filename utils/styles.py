"""
奶油色系 CSS 主題 (Cream Theme)
+ 右上角浮動使用說明按鈕
"""

import streamlit as st


CREAM_CSS = """
<style>
    :root {
        --cream-bg:     #FAF6EE;
        --cream-card:   #F5EDDC;
        --cream-border: #E8DCC0;
        --cream-text:   #4A3F2C;
        --cream-muted:  #8C7B5C;
        --cream-accent: #C28E3F;
        --cream-up:     #C0392B;
        --cream-down:   #2C7A4E;
    }

    .stApp {
        background-color: var(--cream-bg);
        color: var(--cream-text);
        font-family: "Noto Sans TC", "PingFang TC", "Microsoft JhengHei", sans-serif;
    }

    section[data-testid="stSidebar"] {
        background-color: var(--cream-card);
        border-right: 1px solid var(--cream-border);
    }
    section[data-testid="stSidebar"] * {
        color: var(--cream-text) !important;
    }

    h1, h2, h3, h4, h5, h6 {
        color: var(--cream-text) !important;
        font-weight: 600;
    }

    div[data-testid="stMetric"] {
        background-color: var(--cream-card);
        border: 1px solid var(--cream-border);
        border-radius: 12px;
        padding: 16px 18px;
        box-shadow: 0 1px 3px rgba(74,63,44,0.06);
    }
    div[data-testid="stMetricLabel"] {
        color: var(--cream-muted) !important;
        font-size: 0.85rem;
    }
    div[data-testid="stMetricValue"] {
        color: var(--cream-text) !important;
        font-weight: 700;
    }

    .stButton > button {
        background-color: var(--cream-accent);
        color: #FFF8EA;
        border: none;
        border-radius: 8px;
        padding: 0.4rem 1rem;
        font-weight: 600;
        transition: filter 0.15s ease;
    }
    .stButton > button:hover { filter: brightness(1.08); }

    .stTextInput input, .stNumberInput input, .stSelectbox div[data-baseweb="select"] {
        background-color: #FFFBF1 !important;
        border: 1px solid var(--cream-border) !important;
        border-radius: 8px !important;
        color: var(--cream-text) !important;
    }

    .stDataFrame, .stTable {
        background-color: var(--cream-card);
        border-radius: 8px;
    }

    .stTabs [data-baseweb="tab-list"] { gap: 6px; }
    .stTabs [data-baseweb="tab"] {
        background-color: var(--cream-card);
        color: var(--cream-text);
        border-radius: 8px 8px 0 0;
        padding: 8px 16px;
    }
    .stTabs [aria-selected="true"] {
        background-color: var(--cream-accent) !important;
        color: #FFF8EA !important;
    }

    .cream-card {
        background-color: var(--cream-card);
        border: 1px solid var(--cream-border);
        border-radius: 12px;
        padding: 18px 20px;
        margin-bottom: 14px;
    }
    .cream-tag {
        display: inline-block;
        background-color: var(--cream-accent);
        color: #FFF8EA;
        padding: 2px 10px;
        border-radius: 999px;
        font-size: 0.75rem;
        margin-right: 6px;
    }

    .price-up   { color: var(--cream-up)   !important; font-weight: 700; }
    .price-down { color: var(--cream-down) !important; font-weight: 700; }

    /* 右上角浮動使用說明按鈕 */
    .help-fab {
        position: fixed;
        top: 60px;
        right: 22px;
        z-index: 9999;
        background-color: var(--cream-accent);
        color: #FFF8EA !important;
        padding: 8px 14px;
        border-radius: 999px;
        font-size: 0.85rem;
        font-weight: 600;
        text-decoration: none !important;
        box-shadow: 0 2px 8px rgba(74,63,44,0.18);
        transition: transform 0.15s ease, filter 0.15s ease;
    }
    .help-fab:hover {
        transform: translateY(-1px);
        filter: brightness(1.08);
        color: #FFF8EA !important;
    }
</style>

<a class="help-fab" href="使用說明" target="_self">❓ 使用說明</a>
"""


def apply_cream_theme() -> None:
    """每頁開頭呼叫一次，套用奶油色主題 + 右上角浮動按鈕。"""
    st.markdown(CREAM_CSS, unsafe_allow_html=True)
