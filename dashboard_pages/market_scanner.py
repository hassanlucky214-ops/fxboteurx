"""
================================================================================
  market_scanner.py — Market Scanner page.

  Scans multiple symbols and displays:
  - Trend, signal, confidence, spread, ATR, RSI
  - Color-coded Buy/Sell/Neutral signals
  - Last signal time
================================================================================
"""

import streamlit as st
from datetime import datetime

from dashboard_pages.page_config import (
    DB_PATH, db, mt5_utils, COLORS,
    metric_card, metric_grid, section_header, scanner_row,
    notice_box, empty_state, status_indicator,
    load_scanner_cache,
    fmt_pct, fmt_time_ago,
)


def render():
    """Render the Market Scanner page."""
    st.markdown("# 📡 Market Scanner")
    st.markdown("*Multi-symbol market scanning and signal detection*")
    st.markdown("---")

    # --- Scan Controls ---
    col1, col2, col3 = st.columns(3)
    with col1:
        timeframe = st.selectbox("Timeframe", ["M5", "M15", "M30", "H1", "H4"], index=1)
    with col2:
        if st.button("🔄 Scan Now", type="primary"):
            st.cache_data.clear()
            st.rerun()
    with col3:
        auto_refresh = st.toggle("Auto-refresh", value=False)

    if auto_refresh:
        try:
            from streamlit_autorefresh import st_autorefresh
            st_autorefresh(interval=5000, key="scanner_refresh")
        except ImportError:
            pass

    st.markdown("---")

    # --- Scan Symbols ---
    symbols = mt5_utils.DEFAULT_SCANNER_SYMBOLS
    results = mt5_utils.scan_symbols(symbols, timeframe)

    if not results:
        # Fallback to cached data
        cached = load_scanner_cache()
        if cached:
            notice_box("Live MT5 scan unavailable — showing cached scanner data from database.", "info")
            results = cached
        else:
            notice_box(
                "Market scanner requires a connected MT5 terminal. "
                "Ensure MT5 is running and connected to view live scanner data.",
                "warning",
            )
            return

    # --- Scanner Summary ---
    section_header("Scanner Summary", "📊")

    buy_signals = sum(1 for r in results if r.get("signal") == "BUY")
    sell_signals = sum(1 for r in results if r.get("signal") == "SELL")
    neutral = sum(1 for r in results if r.get("signal") == "NEUTRAL")

    metrics = [
        {"label": "Total Symbols", "value": str(len(results)), "icon": "📡", "color_class": "neutral"},
        {"label": "Buy Signals", "value": str(buy_signals), "icon": "🟢", "color_class": "positive"},
        {"label": "Sell Signals", "value": str(sell_signals), "icon": "🔴", "color_class": "negative"},
        {"label": "Neutral", "value": str(neutral), "icon": "⚪", "color_class": "neutral"},
    ]
    metric_grid(metrics, columns=4)

    st.markdown("---")

    # --- Scanner Table ---
    section_header("Scanner Results", "📋")

    # Header
    st.markdown("""
    <div style="display:grid; grid-template-columns: 1fr 1fr 1fr 1fr 1fr 1fr 1fr; gap:4px; padding:10px 12px;
                border-bottom:2px solid var(--border-color); font-size:0.75rem; font-weight:600;
                color:var(--text-muted); text-transform:uppercase; letter-spacing:0.05em;">
        <div>Symbol</div>
        <div>Trend</div>
        <div style="text-align:center;">Signal</div>
        <div style="text-align:center;">Confidence</div>
        <div style="text-align:center;">Spread</div>
        <div style="text-align:center;">ATR</div>
        <div style="text-align:center;">RSI</div>
    </div>
    """, unsafe_allow_html=True)

    for r in results:
        scanner_row(
            symbol=r.get("symbol", "—"),
            trend=r.get("trend", "—"),
            signal=r.get("signal", "NEUTRAL"),
            confidence=r.get("confidence", 0),
            spread=r.get("spread", 0) or 0,
            atr=r.get("atr", 0) or 0,
            rsi=r.get("rsi", 50) or 50,
        )

    # Save to cache
    for r in results:
        db.upsert_scanner_cache(
            DB_PATH,
            symbol=r.get("symbol"),
            trend=r.get("trend", ""),
            signal=r.get("signal", ""),
            confidence=r.get("confidence", 0),
            spread=r.get("spread", 0),
            atr=r.get("atr", 0),
            rsi=r.get("rsi", 0),
            last_signal_time=r.get("last_signal_time", datetime.utcnow().isoformat()),
        )