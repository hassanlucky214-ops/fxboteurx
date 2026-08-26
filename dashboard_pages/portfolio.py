"""
================================================================================
  portfolio.py — Live Positions / Portfolio page.

  Displays professional position cards for each open trade with:
  - Ticket, direction, symbol, entry/current price, SL, TP
  - Current profit, profit in pips, lot size, trade duration
  - Risk-reward ratio, trade status, floating drawdown/profit
  - Action buttons: Close, Modify SL, Modify TP, Break Even, Trailing Stop

  Also includes the original trade history table and price chart.
================================================================================
"""

import streamlit as st
from datetime import datetime
import pandas as pd

from dashboard_pages.page_config import (
    DB_PATH, db, mt5_utils, COLORS, get_color_class,
    metric_card, metric_grid, section_header, position_card,
    status_indicator, notice_box, empty_state,
    load_open_trades, load_closed_trades, load_account_info,
    fmt_money, fmt_pnl, fmt_price, fmt_duration,
)
from dashboard_analytics import price_chart_with_trades


def render():
    """Render the Portfolio / Live Positions page."""
    st.markdown("# 💼 Portfolio & Live Positions")
    st.markdown("*Professional position management*")
    st.markdown("---")

    open_trades = load_open_trades()
    closed_trades = load_closed_trades()
    account = load_account_info()

    # --- Account Summary ---
    section_header("Account Summary", "💰")

    balance = account.get("balance", 10000.0) if account else 10000.0
    equity = account.get("equity", balance) if account else balance
    margin = account.get("margin", 0) if account else 0
    free_margin = account.get("free_margin", equity - margin) if account else (equity - margin)
    floating = account.get("profit", 0) if account else 0

    metrics = [
        {"label": "Balance", "value": fmt_money(balance), "icon": "💵", "color_class": "neutral"},
        {"label": "Equity", "value": fmt_money(equity), "icon": "📊", "color_class": "neutral"},
        {"label": "Used Margin", "value": fmt_money(margin), "icon": "🔒", "color_class": "neutral"},
        {"label": "Free Margin", "value": fmt_money(free_margin), "icon": "🔓", "color_class": "neutral"},
        {"label": "Floating P/L", "value": fmt_pnl(floating), "icon": "📈",
         "color_class": get_color_class(floating)},
        {"label": "Open Positions", "value": str(len(open_trades)), "icon": "📂", "color_class": "neutral"},
    ]
    metric_grid(metrics, columns=3)

    st.markdown("---")

    # --- Open Positions Cards ---
    section_header("Open Positions", "📂", f"{len(open_trades)} active")

    if not open_trades:
        empty_state("📭", "No open positions. The bot will open positions when signals fire.")
    else:
        for trade in open_trades:
            # Try to get current price from MT5
            current_price = None
            tick = mt5_utils.get_tick(trade.get("symbol", ""))
            if tick:
                current_price = tick["bid"] if trade.get("direction") == "SELL" else tick["ask"]

            # Render position card
            position_card(trade, current_price)

            # Action buttons
            col1, col2, col3, col4, col5, col6 = st.columns(6)
            with col1:
                if st.button(f"Close #{trade.get('ticket', '')}", key=f"close_{trade.get('ticket')}"):
                    st.session_state[f"action_{trade.get('ticket')}"] = "close"
                    st.warning(f"Close position #{trade.get('ticket')}? This requires MT5 trading functions.")
            with col2:
                if st.button("Modify SL", key=f"sl_{trade.get('ticket')}"):
                    st.session_state[f"action_{trade.get('ticket')}"] = "modify_sl"
            with col3:
                if st.button("Modify TP", key=f"tp_{trade.get('ticket')}"):
                    st.session_state[f"action_{trade.get('ticket')}"] = "modify_tp"
            with col4:
                if st.button("Break Even", key=f"be_{trade.get('ticket')}"):
                    st.session_state[f"action_{trade.get('ticket')}"] = "break_even"
            with col5:
                if st.button("Trailing Stop", key=f"ts_{trade.get('ticket')}"):
                    st.session_state[f"action_{trade.get('ticket')}"] = "trailing"
            with col6:
                if st.button("Details", key=f"det_{trade.get('ticket')}"):
                    st.session_state[f"show_detail_{trade.get('ticket')}"] = True

            # Show detail expander
            with st.expander(f"Details — #{trade.get('ticket', '')}"):
                detail_cols = st.columns(4)
                with detail_cols[0]:
                    st.metric("Entry Price", fmt_price(trade.get("entry_price", 0)))
                    st.metric("Lot Size", f"{trade.get('lot_size', 0):.2f}")
                with detail_cols[1]:
                    st.metric("SL Price", fmt_price(trade.get("sl_price", 0)))
                    st.metric("TP Price", fmt_price(trade.get("tp_price", 0)))
                with detail_cols[2]:
                    st.metric("EMA Fast", fmt_price(trade.get("ema_fast", 0)))
                    st.metric("EMA Slow", fmt_price(trade.get("ema_slow", 0)))
                with detail_cols[3]:
                    st.metric("ATR", fmt_price(trade.get("atr", 0)))
                    st.metric("Similar Win Rate",
                              f"{trade.get('similar_win_rate', 0)*100:.0f}%" if trade.get("similar_win_rate") else "N/A")

                # Trade duration
                entry_time = trade.get("entry_time_utc", "")
                if entry_time:
                    try:
                        entry_dt = datetime.fromisoformat(entry_time)
                        duration = (datetime.utcnow() - entry_dt).total_seconds()
                        st.metric("Trade Duration", fmt_duration(duration))
                    except (ValueError, TypeError):
                        pass

            st.markdown("")

    st.markdown("---")

    # --- Price Chart with Trade Markers ---
    section_header("Price Chart — Profit/Loss Regions", "📊")

    all_trades = open_trades + closed_trades
    symbols = sorted({t["symbol"] for t in all_trades if t.get("symbol")}) or ["EURUSD"]
    chart_symbol = st.selectbox("Symbol", symbols, key="portfolio_chart_symbol")

    # Get price history
    price_df = mt5_utils.get_ohlc(chart_symbol, "M15", 500)
    trades_for_symbol = [t for t in all_trades if t.get("symbol") == chart_symbol]

    fig = price_chart_with_trades(price_df, trades_for_symbol, chart_symbol)
    st.plotly_chart(fig, use_container_width=True)

    st.caption("🟢 = BUY entry, 🔴 = SELL entry, ✕ = exit. Green line = profit, Red line = loss.")

    st.markdown("---")

    # --- Trade History Table ---
    section_header("Trade History", "📜", f"{len(closed_trades)} closed trades")

    if not closed_trades:
        empty_state("📭", "No closed trades yet.")
    else:
        df_closed = pd.DataFrame(closed_trades)
        display_cols = ["ticket", "symbol", "direction", "lot_size", "entry_price",
                        "exit_price", "pnl", "entry_time_utc", "exit_time_utc"]
        available_cols = [c for c in display_cols if c in df_closed.columns]
        df_display = df_closed[available_cols].copy()

        # Format P/L with color
        if "pnl" in df_display.columns:
            df_display["pnl"] = df_display["pnl"].apply(lambda v: f"{v:+.2f}" if pd.notna(v) else "—")

        st.dataframe(
            df_display,
            use_container_width=True,
            hide_index=True,
            column_config={
                "ticket": st.column_config.NumberColumn("Ticket"),
                "symbol": st.column_config.TextColumn("Symbol"),
                "direction": st.column_config.TextColumn("Direction"),
                "lot_size": st.column_config.NumberColumn("Lots", format="%.2f"),
                "entry_price": st.column_config.NumberColumn("Entry", format="%.5f"),
                "exit_price": st.column_config.NumberColumn("Exit", format="%.5f"),
                "pnl": st.column_config.TextColumn("P/L"),
                "entry_time_utc": st.column_config.TextColumn("Entry Time"),
                "exit_time_utc": st.column_config.TextColumn("Exit Time"),
            },
        )