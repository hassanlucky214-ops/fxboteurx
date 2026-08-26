"""
================================================================================
  trade_replay.py — Trade Replay page.

  Allows selecting any historical trade and replaying it candle by candle:
  - Entry, exit, SL, TP, profit, trade duration
  - Price movement, indicator values
  - Entry/exit markers on chart
================================================================================
"""

import streamlit as st
import pandas as pd
from datetime import datetime, timedelta

from dashboard_pages.page_config import (
    DB_PATH, db, mt5_utils, analytics, COLORS,
    metric_card, metric_grid, section_header, notice_box, empty_state,
    load_closed_trades, load_all_trades,
    fmt_pnl, fmt_price, fmt_duration,
)
from dashboard_analytics import trade_replay_chart


def render():
    """Render the Trade Replay page."""
    st.markdown("# 🎬 Trade Replay")
    st.markdown("*Replay historical trades candle by candle*")
    st.markdown("---")

    all_trades = load_all_trades()

    if not all_trades:
        empty_state("🎬", "No trades to replay yet. Trades will appear here once the bot has trade history.")
        return

    # --- Trade Selection ---
    section_header("Select Trade to Replay", "🔍")

    options = {}
    for t in all_trades:
        status = "🟢" if t.get("status") == "OPEN" else "🔴"
        pnl = t.get("pnl", 0) or 0
        pnl_str = f"{pnl:+.2f}" if pnl else "—"
        label = f"{status} #{t.get('ticket')} {t.get('direction', '')} {t.get('symbol', '')} P/L: {pnl_str}"
        options[label] = t

    selected_label = st.selectbox("Choose a trade", list(options.keys()))
    trade = options[selected_label]

    st.markdown("---")

    # --- Trade Details ---
    section_header("Trade Details", "📋")

    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("Ticket", str(trade.get("ticket", "—")))
        st.metric("Direction", trade.get("direction", "—"))
    with col2:
        st.metric("Entry Price", fmt_price(trade.get("entry_price", 0)))
        st.metric("Exit Price", fmt_price(trade.get("exit_price", 0) or 0))
    with col3:
        st.metric("SL Price", fmt_price(trade.get("sl_price", 0) or 0))
        st.metric("TP Price", fmt_price(trade.get("tp_price", 0) or 0))
    with col4:
        st.metric("P/L", fmt_pnl(trade.get("pnl", 0) or 0))
        st.metric("Status", trade.get("status", "—"))

    # Trade duration
    entry_time = trade.get("entry_time_utc", "")
    exit_time = trade.get("exit_time_utc", "")
    if entry_time and exit_time:
        try:
            entry_dt = datetime.fromisoformat(entry_time)
            exit_dt = datetime.fromisoformat(exit_time)
            duration = (exit_dt - entry_dt).total_seconds()
            st.metric("Trade Duration", fmt_duration(duration))
        except (ValueError, TypeError):
            pass

    st.markdown("---")

    # --- Indicator Values at Entry ---
    section_header("Indicator Values at Entry", "📐")

    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("EMA Fast", fmt_price(trade.get("ema_fast", 0) or 0))
    with col2:
        st.metric("EMA Slow", fmt_price(trade.get("ema_slow", 0) or 0))
    with col3:
        st.metric("ATR", fmt_price(trade.get("atr", 0) or 0))
    with col4:
        swr = trade.get("similar_win_rate")
        st.metric("Similar Win Rate", f"{swr*100:.0f}%" if swr else "N/A")

    st.markdown("---")

    # --- Replay Chart ---
    section_header("Replay Chart", "📊")

    symbol = trade.get("symbol", "EURUSD")

    # Determine timeframe and bar count based on trade duration
    bars = 200
    timeframe = "M15"

    # Get price history around the trade
    price_df = mt5_utils.get_ohlc(symbol, timeframe, bars)

    if price_df is not None and not price_df.empty:
        # Filter to show bars around the trade
        try:
            entry_dt = pd.to_datetime(trade.get("entry_time_utc"))
            # Show bars from before entry to after exit
            mask = (price_df["time"] >= entry_dt - timedelta(hours=6)) & \
                   (price_df["time"] <= (pd.to_datetime(exit_time) if exit_time else datetime.utcnow()) + timedelta(hours=2))
            replay_df = price_df[mask]
            if replay_df.empty:
                replay_df = price_df.tail(100)
        except Exception:
            replay_df = price_df.tail(100)
    else:
        replay_df = None

    fig = trade_replay_chart(replay_df, trade)
    st.plotly_chart(fig, use_container_width=True)

    st.caption("🔵 Dotted line = Entry, 🔴 Dashed = SL, 🟢 Dashed = TP, ▲ = Entry marker, ✕ = Exit marker")

    st.markdown("---")

    # --- Candle-by-Candle Replay ---
    section_header("Candle-by-Candle Replay", "🕯️")

    if replay_df is not None and not replay_df.empty:
        num_candles = len(replay_df)
        candle_idx = st.slider("Replay Position", 0, num_candles - 1, num_candles // 2)

        # Show candles up to the selected position
        visible_df = replay_df.iloc[:candle_idx + 1]

        fig_replay = trade_replay_chart(visible_df, trade)
        st.plotly_chart(fig_replay, use_container_width=True)

        # Show current candle info
        if not visible_df.empty:
            current_candle = visible_df.iloc[-1]
            col1, col2, col3, col4 = st.columns(4)
            with col1:
                st.metric("Candle Time", str(current_candle["time"]))
            with col2:
                st.metric("Open", fmt_price(current_candle["open"]))
            with col3:
                st.metric("High", fmt_price(current_candle["high"]))
            with col4:
                st.metric("Low", fmt_price(current_candle["low"]))

            st.metric("Close", fmt_price(current_candle["close"]))

            # Price movement from entry
            entry = trade.get("entry_price", 0)
            if entry:
                movement = current_candle["close"] - entry
                direction = trade.get("direction", "BUY")
                if direction == "SELL":
                    movement = -movement
                st.metric("Price Movement from Entry", f"{movement:+.5f}")
    else:
        notice_box("No price data available for replay. MT5 connection required.", "warning")