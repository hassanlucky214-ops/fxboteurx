"""
================================================================================
  performance.py — Performance Analytics page.

  Advanced charts and analytics:
  - Balance & equity curves
  - Drawdown curve
  - Daily/weekly/monthly profit
  - Profit distribution
  - Win rate trend
  - Profit by hour, day, symbol, direction
  - Profit calendar heatmap
  - Monthly returns table
  - Expectancy curve
================================================================================
"""

import streamlit as st
import pandas as pd

from dashboard_pages.page_config import (
    DB_PATH, db, analytics, COLORS,
    metric_card, metric_grid, section_header, empty_state,
    load_closed_trades, load_extended_stats,
    fmt_money, fmt_pnl, fmt_pct,
)


def render():
    """Render the Performance Analytics page."""
    st.markdown("# 📊 Performance Analytics")
    st.markdown("*Advanced trading performance visualization*")
    st.markdown("---")

    closed_trades = load_closed_trades(limit=10000)
    stats = load_extended_stats()

    if not closed_trades:
        empty_state("📊", "No closed trades yet. Analytics will appear once the bot has trade history.")
        return

    # --- Summary Metrics ---
    section_header("Performance Summary", "🎯")

    metrics = [
        {"label": "Total Trades", "value": str(stats.get("total_trades", 0)), "icon": "🔢", "color_class": "neutral"},
        {"label": "Win Rate", "value": fmt_pct(stats.get("win_rate", 0)), "icon": "✅",
         "color_class": "positive" if stats.get("win_rate", 0) >= 50 else "negative"},
        {"label": "Profit Factor", "value": f"{stats.get('profit_factor', 0):.2f}" if stats.get("profit_factor") else "—",
         "icon": "⚖️", "color_class": "positive" if stats.get("profit_factor", 0) > 1 else "negative"},
        {"label": "Net P/L", "value": fmt_pnl(stats.get("net_pnl", 0)), "icon": "💎",
         "color_class": "positive" if stats.get("net_pnl", 0) > 0 else "negative"},
        {"label": "Expectancy", "value": fmt_pnl(stats.get("expectancy", 0)), "icon": "🧮",
         "color_class": "positive" if stats.get("expectancy", 0) > 0 else "negative"},
        {"label": "Max Drawdown", "value": fmt_money(stats.get("max_drawdown", 0)), "icon": "🔻",
         "color_class": "negative"},
    ]
    metric_grid(metrics, columns=3)

    st.markdown("---")

    # --- Chart Selection ---
    chart_options = [
        "Balance & Equity Curve", "Drawdown Curve", "Daily Profit/Loss",
        "Weekly Profit/Loss", "Monthly Profit/Loss", "Profit Distribution",
        "Win Rate Trend", "Profit by Hour", "Profit by Day",
        "Profit by Symbol", "Profit by Direction", "Profit Calendar Heatmap",
        "Expectancy Curve", "Monthly Returns Table",
    ]

    selected = st.selectbox("Select Chart", chart_options)
    st.markdown("---")

    # --- Render Selected Chart ---
    if selected == "Balance & Equity Curve":
        st.plotly_chart(analytics.balance_equity_curve(closed_trades), use_container_width=True)

    elif selected == "Drawdown Curve":
        st.plotly_chart(analytics.drawdown_curve(closed_trades), use_container_width=True)

    elif selected == "Daily Profit/Loss":
        st.plotly_chart(analytics.daily_profit_chart(closed_trades), use_container_width=True)

    elif selected == "Weekly Profit/Loss":
        st.plotly_chart(analytics.weekly_profit_chart(closed_trades), use_container_width=True)

    elif selected == "Monthly Profit/Loss":
        st.plotly_chart(analytics.monthly_profit_chart(closed_trades), use_container_width=True)

    elif selected == "Profit Distribution":
        st.plotly_chart(analytics.profit_distribution(closed_trades), use_container_width=True)

    elif selected == "Win Rate Trend":
        window = st.slider("Rolling Window", 5, 50, 10)
        st.plotly_chart(analytics.win_rate_trend(closed_trades, window), use_container_width=True)

    elif selected == "Profit by Hour":
        st.plotly_chart(analytics.profit_by_hour(closed_trades), use_container_width=True)

    elif selected == "Profit by Day":
        st.plotly_chart(analytics.profit_by_day(closed_trades), use_container_width=True)

    elif selected == "Profit by Symbol":
        st.plotly_chart(analytics.profit_by_symbol(closed_trades), use_container_width=True)

    elif selected == "Profit by Direction":
        st.plotly_chart(analytics.profit_by_direction(closed_trades), use_container_width=True)

    elif selected == "Profit Calendar Heatmap":
        st.plotly_chart(analytics.profit_calendar_heatmap(closed_trades), use_container_width=True)

    elif selected == "Expectancy Curve":
        window = st.slider("Rolling Window", 5, 50, 20)
        st.plotly_chart(analytics.expectancy_curve(closed_trades, window), use_container_width=True)

    elif selected == "Monthly Returns Table":
        monthly_df = analytics.monthly_returns_table(closed_trades)
        if monthly_df.empty:
            empty_state("📋", "No monthly returns data available.")
        else:
            st.dataframe(monthly_df, use_container_width=True, hide_index=True)

    st.markdown("---")

    # --- Additional Stats ---
    section_header("Detailed Statistics", "📋")

    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("Avg Win", fmt_pnl(stats.get("avg_win", 0)))
        st.metric("Largest Win", fmt_pnl(stats.get("largest_win", 0)))
    with col2:
        st.metric("Avg Loss", fmt_pnl(stats.get("avg_loss", 0)))
        st.metric("Largest Loss", fmt_pnl(stats.get("largest_loss", 0)))
    with col3:
        st.metric("Max Consecutive Wins", str(stats.get("max_consecutive_wins", 0)))
        st.metric("Current Drawdown", fmt_money(stats.get("current_drawdown", 0)))
    with col4:
        st.metric("Max Consecutive Losses", str(stats.get("max_consecutive_losses", 0)))
        st.metric("Total Wins", str(stats.get("wins", 0)))

    # --- Average holding time ---
    df = pd.DataFrame(closed_trades)
    if "entry_time_utc" in df.columns and "exit_time_utc" in df.columns:
        df["entry_time_utc"] = pd.to_datetime(df["entry_time_utc"], errors="coerce")
        df["exit_time_utc"] = pd.to_datetime(df["exit_time_utc"], errors="coerce")
        df["duration"] = (df["exit_time_utc"] - df["entry_time_utc"]).dt.total_seconds()
        avg_duration = df["duration"].mean()
        st.metric("Average Trade Duration",
                  f"{int(avg_duration/60)}m {int(avg_duration%60)}s" if avg_duration and avg_duration > 0 else "—")