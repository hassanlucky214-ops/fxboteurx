"""
================================================================================
  live_trading.py — Live Trading monitoring page.

  Displays real-time market data and indicators:
  - Current symbol, bid, ask, spread
  - Trend, signal, signal confidence
  - ATR, EMA 9, EMA 21, RSI, MACD, Bollinger Bands, ADX
  - Volume, market volatility
  - Trading session, market open/closed
  - Countdown until next candle
  - Auto-refresh every second
================================================================================
"""

import streamlit as st
from datetime import datetime, timedelta
import pandas as pd
import plotly.graph_objects as go

from dashboard_pages.page_config import (
    DB_PATH, db, mt5_utils, COLORS, get_color_class,
    metric_card, metric_grid, section_header, status_indicator,
    status_badge_st, notice_box, empty_state, circular_gauge,
    load_control, load_app_settings,
    fmt_price, fmt_pct,
)


def render():
    """Render the Live Trading page."""
    st.markdown("# 📈 Live Trading")
    st.markdown("*Real-time market monitoring and signal analysis*")
    st.markdown("---")

    # --- Symbol & Timeframe Selection ---
    settings = load_app_settings()
    control = load_control()

    col1, col2, col3 = st.columns([2, 1, 1])
    with col1:
        symbol = st.selectbox(
            "Symbol", ["EURUSD", "GBPUSD", "USDJPY", "USDCHF", "USDCAD",
                       "AUDUSD", "NZDUSD", "XAUUSD", "BTCUSD", "ETHUSD"],
            index=0,
        )
    with col2:
        timeframe = st.selectbox("Timeframe", ["M1", "M5", "M15", "M30", "H1", "H4", "D1"],
                                  index=2)
    with col3:
        auto_refresh = st.toggle("Auto-refresh (1s)", value=False)

    # Auto-refresh using streamlit-autorefresh
    if auto_refresh:
        try:
            from streamlit_autorefresh import st_autorefresh
            st_autorefresh(interval=1000, key="live_trading_refresh")
        except ImportError:
            st.warning("streamlit-autorefresh not installed. Manual refresh only.")

    st.markdown("---")

    # --- Get indicator snapshot ---
    snapshot = mt5_utils.get_full_indicator_snapshot(symbol, timeframe, bars=200)
    tick = mt5_utils.get_tick(symbol)
    session = mt5_utils.get_trading_session()

    if snapshot is None:
        notice_box(
            f"Live MT5 data is not available for {symbol}. Ensure the MT5 terminal is running and connected. "
            "Showing session info only.", "warning",
        )
        # Show session info even without MT5
        section_header("Market Session", "🕐")
        col1, col2, col3 = st.columns(3)
        with col1:
            status_indicator("Market", session["market_open"], "Open", "Closed")
        with col2:
            st.metric("Current Session", session["current_session"])
        with col3:
            st.metric("Weekend", "Yes" if session["is_weekend"] else "No")
        return

    # --- Market Status Banner ---
    section_header("Market Status", "🕐")

    col1, col2, col3, col4 = st.columns(4)
    with col1:
        status_indicator("Market", session["market_open"], "Open", "Closed")
    with col2:
        st.metric("Current Session", session["current_session"])
    with col3:
        st.metric("Weekend", "Yes" if session["is_weekend"] else "No")
    with col4:
        # Countdown to next candle (approximate based on timeframe)
        tf_minutes = {"M1": 1, "M5": 5, "M15": 15, "M30": 30, "H1": 60, "H4": 240, "D1": 1440}
        tf_min = tf_minutes.get(timeframe, 15)
        now = datetime.utcnow()
        next_candle = now.replace(second=0, microsecond=0)
        next_candle = next_candle + timedelta(minutes=tf_min - (next_candle.minute % tf_min))
        countdown = next_candle - now
        st.metric("Next Candle", str(countdown).split(".")[0])

    st.markdown("---")

    # --- Price Data ---
    section_header("Live Price", "💹")

    if tick:
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            metric_card("Bid", fmt_price(tick["bid"]), "📉", "neutral")
        with col2:
            metric_card("Ask", fmt_price(tick["ask"]), "📈", "neutral")
        with col3:
            spread_pips = tick["spread"] * 10000  # approximate pips for 5-digit pairs
            metric_card("Spread", f"{spread_pips:.1f} pips", "📏",
                        "positive" if spread_pips < 3 else ("warning" if spread_pips < 10 else "negative"))
        with col4:
            metric_card("Last Price", fmt_price(snapshot["close"]), "💲", "neutral")
    else:
        st.metric("Current Price", fmt_price(snapshot["close"]))

    st.markdown("---")

    # --- Signal & Trend ---
    section_header("Signal & Trend Analysis", "🎯")

    signal = snapshot.get("signal", "NEUTRAL")
    trend = snapshot.get("trend", "RANGING")
    confidence = snapshot.get("confidence", 0)

    col1, col2, col3 = st.columns(3)
    with col1:
        signal_color = "positive" if signal == "BUY" else ("negative" if signal == "SELL" else "neutral")
        signal_icon = "🟢" if signal == "BUY" else ("🔴" if signal == "SELL" else "⚪")
        metric_card("Signal", f"{signal_icon} {signal}", "📡", signal_color)
    with col2:
        trend_color = "positive" if trend == "UPTREND" else ("negative" if trend == "DOWNTREND" else "neutral")
        metric_card("Trend", trend, "📊", trend_color)
    with col3:
        metric_card("Confidence", fmt_pct(confidence), "🎯",
                    "positive" if confidence > 60 else ("warning" if confidence > 30 else "negative"))

    # Confidence gauge
    st.plotly_chart(circular_gauge(confidence, "Signal Confidence", 0, 100, height=220),
                    use_container_width=True)

    st.markdown("---")

    # --- Technical Indicators ---
    section_header("Technical Indicators", "📐")

    col1, col2, col3, col4 = st.columns(4)
    with col1:
        metric_card("ATR", fmt_price(snapshot.get("atr", 0)), "📏", "neutral")
    with col2:
        metric_card("EMA 9", fmt_price(snapshot.get("ema9", 0)), "📈", "neutral")
    with col3:
        metric_card("EMA 21", fmt_price(snapshot.get("ema21", 0)), "📉", "neutral")
    with col4:
        rsi_val = snapshot.get("rsi", 50)
        rsi_color = "positive" if 30 < rsi_val < 70 else ("negative" if rsi_val >= 70 else "warning")
        metric_card("RSI", f"{rsi_val:.1f}", "🔄", rsi_color)

    col1, col2, col3, col4 = st.columns(4)
    with col1:
        macd_val = snapshot.get("macd", 0)
        metric_card("MACD", f"{macd_val:.6f}", "📊", get_color_class(macd_val))
    with col2:
        macd_sig = snapshot.get("macd_signal", 0)
        metric_card("MACD Signal", f"{macd_sig:.6f}", "📡", "neutral")
    with col3:
        macd_hist = snapshot.get("macd_hist", 0)
        metric_card("MACD Hist", f"{macd_hist:.6f}", "📊", get_color_class(macd_hist))
    with col4:
        adx_val = snapshot.get("adx", 0)
        adx_color = "positive" if adx_val > 25 else ("warning" if adx_val > 20 else "neutral")
        metric_card("ADX", f"{adx_val:.1f}", "💪", adx_color)

    col1, col2, col3, col4 = st.columns(4)
    with col1:
        metric_card("BB Upper", fmt_price(snapshot.get("bb_upper", 0)), "⬆️", "neutral")
    with col2:
        metric_card("BB Middle", fmt_price(snapshot.get("bb_middle", 0)), "➡️", "neutral")
    with col3:
        metric_card("BB Lower", fmt_price(snapshot.get("bb_lower", 0)), "⬇️", "neutral")
    with col4:
        vol = snapshot.get("volume", 0)
        metric_card("Volume", f"{vol:,.0f}", "📦", "neutral")

    st.markdown("---")

    # --- Market Volatility ---
    section_header("Market Volatility", "🌊")

    volatility = snapshot.get("volatility", 0)
    vol_pct = volatility * 100

    col1, col2 = st.columns([2, 1])
    with col1:
        vol_color = COLORS["success"] if vol_pct < 0.5 else (COLORS["warning"] if vol_pct < 1.0 else COLORS["danger"])
        st.markdown(f"""
        <div class="metric-card neutral">
            <div class="metric-label">Volatility (ATR/Price)</div>
            <div class="metric-value" style="color:{vol_color};">{vol_pct:.3f}%</div>
            <div class="progress-bar-container" style="margin-top:8px;">
                <div class="progress-bar-fill" style="width:{min(100, vol_pct * 50)}%; background:{vol_color};"></div>
            </div>
        </div>
        """, unsafe_allow_html=True)
    with col2:
        vol_level = "Low" if vol_pct < 0.3 else ("Medium" if vol_pct < 0.7 else "High")
        vol_cls = "positive" if vol_pct < 0.3 else ("warning" if vol_pct < 0.7 else "negative")
        metric_card("Volatility Level", vol_level, "🌊", vol_cls)

    st.markdown("---")

    # --- Price Chart ---
    section_header("Price Chart", "📊")

    df = snapshot.get("df")
    if df is not None and not df.empty:
        fig = go.Figure()
        fig.add_trace(go.Candlestick(
            x=df["time"],
            open=df["open"], high=df["high"],
            low=df["low"], close=df["close"],
            name=symbol,
            increasing_line_color=COLORS["success"],
            decreasing_line_color=COLORS["danger"],
        ))

        # Add EMA lines
        ema9 = mt5_utils.calc_ema(df["close"], 9)
        ema21 = mt5_utils.calc_ema(df["close"], 21)
        fig.add_trace(go.Scatter(
            x=df["time"], y=ema9, mode="lines",
            name="EMA 9", line=dict(color=COLORS["info"], width=1.5),
        ))
        fig.add_trace(go.Scatter(
            x=df["time"], y=ema21, mode="lines",
            name="EMA 21", line=dict(color=COLORS["warning"], width=1.5),
        ))

        fig.update_layout(
            title=f"{symbol} — {timeframe}",
            xaxis_title="Time", yaxis_title="Price",
            xaxis_rangeslider_visible=False,
            height=450,
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            font=dict(color="#e2e8f0", size=12),
            margin=dict(t=40, b=20, l=20, r=20),
        )
        st.plotly_chart(fig, use_container_width=True)
    else:
        empty_state("📊", "No price data available")