# 台股智能 Dashboard - AI Agent Instructions

## Project Overview
This is a Taiwan stock analysis dashboard built with Streamlit, using yfinance for data fetching and custom technical indicators. The project follows a phased development approach, currently in Phase 1 (skeleton with basic dashboard).

## Quick Start
- Install dependencies: `pip install -r requirements.txt`
- Run the app: `streamlit run app.py`
- Access at `http://localhost:8501`

## Architecture
- **Main Entry**: `app.py` - Sets up Streamlit config, sidebar navigation, and cream theme
- **Pages**: `pages/` directory contains multi-page Streamlit apps (1_📈_單股查詢.py, etc.)
- **Utils**: `utils/` contains shared modules:
  - `data_fetcher.py`: TWStockFetcher class for yfinance data with Taiwan stock handling
  - `indicators.py`: TechnicalIndicators class with numpy/pandas calculations
  - `styles.py`: Cream theme CSS styling

## Key Conventions
- **Language**: Chinese comments and UI strings (traditional Chinese)
- **Stock Symbols**: Taiwan stocks use .TW (listed) or .TWO (OTC) suffixes
- **Data Handling**: Automatic fallback between listed/OTC markets
- **Styling**: Custom cream color theme for reduced eye strain
- **Caching**: Streamlit @st.cache_data used for performance
- **Type Hints**: Full type annotations with `from __future__ import annotations`

## Development Notes
- Use `TWStockFetcher` for all stock data retrieval
- Technical indicators implemented in pure numpy/pandas (no TA-Lib dependency)
- Phase-based development: Current Phase 1, future phases add backtesting, supply chain analysis, ML predictions
- UI follows Streamlit multi-page pattern with sidebar navigation

## Common Pitfalls
- Taiwan stock codes must include .TW/.TWO suffix for yfinance
- Handle both listed (上市) and OTC (上櫃) markets with fallback logic
- Use relative imports for utils modules
- Apply `apply_cream_theme()` in all page files

For detailed documentation, see [README.md](README.md).