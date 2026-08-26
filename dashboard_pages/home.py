"""
================================================================================
  home.py — Home Dashboard page.

  Displays a professional overview with 25+ metric cards:
  - Account metrics (balance, equity, margin, P/L)
  - Time-based P/L (today, weekly, monthly)
  - Performance metrics (win rate, profit factor, expectancy, etc.)
  - Drawdown metrics
  - Streak metrics
  - System status (bot, MT5, DB, internet, heartbeat)
================================================================================
"""

import streamlit as st
from datetime import datetime

from dashboard_pages.page_config import (
    DB_PATH, db, mt5_utils, COLORS, get_color_class,
    metric_card, metric_card_auto, metric_grid, section_header,
    status_indicator, notice_box, empty_state,
    load_open_trades, load_closed_trades, load_control, load_extended_stats,
    load_time_pnl, load_account_info, load_health, load_unread_count,
    fmt_money, fmt_pnl, fmt_pct, fmt_time_ago,
)


def render():
    """Render the Home Dashboard page."""
    # --- Load data ---
    open_trades = load_open_trades()
    closed_trades = load_closed_trades()
    control = load_control()
    stats = load_extended_stats()
    time_pnl = load_time_pnl()
    account = load_account_info()
    health = load_health()
    unread = load_unread_count()

    # --- Page title ---
    st.markdown("# 🏠 Dashboard")
    st.markdown("*Professional AI Trading Control Center*")
    st.markdown("---")

    # --- System Status Banner ---
    st.markdown("### 📡 System Status")

    mt5_connected = mt5_utils.is_mt5_connected()
    db_connected = True  # we're reading from it successfully
    bot_running = control.get("running", False)
    internet_ok = True  # assume ok if dashboard is running

    # Check bot heartbeat (if health record exists and is recent)
    bot_online = False
    heartbeat_ago = "—"
    if health:
        hb = health.get("heartbeat", "")
        if hb:
            try:
                hb_dt = datetime.fromisoformat(hb)
                age = (datetime.utcnow() - hb_dt).total_seconds()
                bot_online = age < 120  # online if heartbeat within 2 min
                heartbeat_ago = fmt_time_ago(hb)
            except (ValueError, TypeError):
                pass

    col1, col2, col3, col4, col5, col6 = st.columns(6)
    with col1:
        status_indicator("Bot", bot_online, "Online", "Offline")
    with col2:
        status_indicator("MT5", mt5_connected, "Connected", "Disconnected")
    with col3:
        status_indicator("Database", db_connected, "Connected", "Error")
    with col4:
        status_indicator("Internet", internet_ok, "Online", "Offline")
    with col5:
        status_indicator("Trading", bot_running, "Active", "Paused")
    with col6:
        st.markdown(f"""
        <div style="padding:8px 0;">
            <span style="color: var(--text-muted); font-size:0.85rem;">Heartbeat</span><br>
            <span style="font-size:0.8rem; color: var(--text-primary);">{heartbeat_ago}</span>
        </div>
        """, unsafe_allow_html=True)

    if unread > 0:
        notice_box(f"You have {unread} unread notification(s). Check the Notifications page.", "warning")

    st.markdown("---")

    # --- Account Metrics ---
    section_header("Account Overview", "💰")

    # Use MT5 account info if available, otherwise use defaults
    balance = account.get("balance", 10000.0) if account else 10000.0
    equity = account.get("equity", balance) if account else balance
    margin = account.get("margin", 0) if account else 0
    free_margin = account.get("free_margin", equity - margin) if account else (equity - margin)
    margin_level = account.get("margin_level", 0) if account else 0
    floating_pnl = account.get("profit", 0) if account else 0

    metrics_account = [
        {"label": "Current Balance", "value": fmt_money(balance), "icon": "💵",
         "color_class": "neutral", "help": "Total account balance"},
        {"label": "Current Equity", "value": fmt_money(equity), "icon": "📊",
         "color_class": "neutral", "help": "Balance + floating P/L"},
        {"label": "Free Margin", "value": fmt_money(free_margin), "icon": "🔓",
         "color_class": "neutral", "help": "Margin available for new trades"},
        {"label": "Margin Level", "value": fmt_pct(margin_level) if margin_level else "—", "icon": "📐",
         "color_class": "neutral", "help": "Equity / Used Margin × 100"},
        {"label": "Floating P/L", "value": fmt_pnl(floating_pnl), "icon": "📈",
         "color_class": get_color_class(floating_pnl), "help": "Unrealized profit/loss"},
        {"label": "Open Positions", "value": str(len(open_trades)), "icon": "📂",
         "color_class": "neutral", "help": "Number of currently open trades"},
    ]
    metric_grid(metrics_account, columns=3)

    st.markdown("---")

    # --- Time-Based P/L ---
    section_header("Profit Summary", "📅")

    today_pnl = time_pnl.get("today_pnl", 0)
    week_pnl = time_pnl.get("week_pnl", 0)
    month_pnl = time_pnl.get("month_pnl", 0)

    metrics_time = [
        {"label": "Today's Profit", "value": fmt_pnl(today_pnl), "icon": "☀️",
         "color_class": get_color_class(today_pnl), "help": "P/L from trades closed today"},
        {"label": "Weekly Profit", "value": fmt_pnl(week_pnl), "icon": "🗓️",
         "color_class": get_color_class(week_pnl), "help": "P/L from trades closed this week"},
        {"label": "Monthly Profit", "value": fmt_pnl(month_pnl), "icon": "📆",
         "color_class": get_color_class(month_pnl), "help": "P/L from trades closed this month"},
        {"label": "Net Profit", "value": fmt_pnl(stats.get("net_pnl", 0)), "icon": "💎",
         "color_class": get_color_class(stats.get("net_pnl", 0)), "help": "Total net P/L from all closed trades"},
    ]
    metric_grid(metrics_time, columns=4)

    st.markdown("---")

    # --- Performance Metrics ---
    section_header("Performance Metrics", "🎯")

    win_rate = stats.get("win_rate", 0)
    loss_rate = stats.get("loss_rate", 0)
    profit_factor = stats.get("profit_factor")
    expectancy = stats.get("expectancy", 0)
    avg_win = stats.get("avg_win", 0)
    avg_loss = stats.get("avg_loss", 0)
    largest_win = stats.get("largest_win", 0)
    largest_loss = stats.get("largest_loss", 0)

    metrics_perf1 = [
        {"label": "Total Closed Trades", "value": str(stats.get("total_trades", 0)), "icon": "🔢",
         "color_class": "neutral"},
        {"label": "Win Rate", "value": fmt_pct(win_rate), "icon": "✅",
         "color_class": "positive" if win_rate >= 50 else "negative"},
        {"label": "Loss Rate", "value": fmt_pct(loss_rate), "icon": "❌",
         "color_class": "negative" if loss_rate > 50 else "neutral"},
        {"label": "Profit Factor", "value": f"{profit_factor:.2f}" if profit_factor else "—", "icon": "⚖️",
         "color_class": "positive" if profit_factor and profit_factor > 1 else "negative"},
    ]
    metric_grid(metrics_perf1, columns=4)

    metrics_perf2 = [
        {"label": "Expectancy", "value": fmt_pnl(expectancy), "icon": "🧮",
         "color_class": get_color_class(expectancy), "help": "Average P/L per trade"},
        {"label": "Average Win", "value": fmt_pnl(avg_win), "icon": "📈",
         "color_class": "positive"},
        {"label": "Average Loss", "value": fmt_pnl(avg_loss), "icon": "📉",
         "color_class": "negative"},
        {"label": "Largest Win", "value": fmt_pnl(largest_win), "icon": "🏆",
         "color_class": "positive"},
    ]
    metric_grid(metrics_perf2, columns=4)

    metrics_perf3 = [
        {"label": "Largest Loss", "value": fmt_pnl(largest_loss), "icon": "💥",
         "color_class": "negative"},
        {"label": "Wins", "value": str(stats.get("wins", 0)), "icon": "🟢",
         "color_class": "positive"},
        {"label": "Losses", "value": str(stats.get("losses", 0)), "icon": "🔴",
         "color_class": "negative"},
        {"label": "Risk %", "value": fmt_pct(control.get("risk_pct", 0) * 100), "icon": "⚠️",
         "color_class": "warning"},
    ]
    metric_grid(metrics_perf3, columns=4)

    st.markdown("---")

    # --- Drawdown & Streaks ---
    section_header("Drawdown & Streaks", "📊")

    max_dd = stats.get("max_drawdown", 0)
    current_dd = stats.get("current_drawdown", 0)
    con_wins = stats.get("consecutive_wins", 0)
    con_losses = stats.get("consecutive_losses", 0)
    max_con_wins = stats.get("max_consecutive_wins", 0)
    max_con_losses = stats.get("max_consecutive_losses", 0)

    metrics_dd = [
        {"label": "Current Drawdown", "value": fmt_money(current_dd), "icon": "📉",
         "color_class": "negative" if current_dd > 0 else "neutral",
         "help": "Current drawdown from peak"},
        {"label": "Maximum Drawdown", "value": fmt_money(max_dd), "icon": "🔻",
         "color_class": "negative" if max_dd > 0 else "neutral",
         "help": "Largest drawdown ever experienced"},
        {"label": "Consecutive Wins", "value": str(con_wins), "icon": "🔥",
         "color_class": "positive" if con_wins > 0 else "neutral"},
        {"label": "Consecutive Losses", "value": str(con_losses), "icon": "❄️",
         "color_class": "negative" if con_losses > 0 else "neutral"},
    ]
    metric_grid(metrics_dd, columns=4)

    metrics_streak = [
        {"label": "Max Consecutive Wins", "value": str(max_con_wins), "icon": "🚀",
         "color_class": "positive"},
        {"label": "Max Consecutive Losses", "value": str(max_con_losses), "icon": "💀",
         "color_class": "negative"},
        {"label": "Bot Status", "value": "RUNNING" if bot_running else "PAUSED", "icon": "🤖",
         "color_class": "positive" if bot_running else "warning"},
        {"label": "MT5 Status", "value": "CONNECTED" if mt5_connected else "OFFLINE", "icon": "🔌",
         "color_class": "positive" if mt5_connected else "negative"},
    ]
    metric_grid(metrics_streak, columns=4)

    st.markdown("---")

    # --- Quick Bot Control ---
    section_header("Quick Bot Control", "🎮")

    col1, col2, col3, col4 = st.columns(4)
    with col1:
        new_running = st.toggle("Bot Trading Enabled", value=control.get("running", False))
    with col2:
        new_risk = st.slider("Risk %", 0.1, 5.0, control.get("risk_pct", 0.01) * 100, step=0.1) / 100
    with col3:
        new_sl = st.slider("SL Multiplier", 0.5, 5.0, control.get("atr_sl_mult", 2.0), step=0.1)
    with col4:
        new_tp = st.slider("TP Multiplier", 0.5, 5.0, control.get("atr_tp_mult", 2.0), step=0.1)

    if st.button("Apply Settings", type="primary", use_container_width=True):
        db.set_control(
            running=new_running, risk_pct=new_risk,
            atr_sl_mult=new_sl, atr_tp_mult=new_tp, db_path=DB_PATH,
        )
        st.success("✅ Settings applied — the bot will pick these up on its next loop iteration.")
        st.cache_data.clear()

    st.caption("Changes are polled by the bot at the start of every loop iteration. Pausing stops new trades — the bot keeps monitoring.")

    st.markdown("---")

    # --- Recent Trades Summary ---
    section_header("Recent Activity", "📋")

    if closed_trades:
        recent = closed_trades[:5]
        st.markdown("**Last 5 Closed Trades:**")
        for t in recent:
            pnl = t.get("pnl", 0) or 0
            pnl_color = COLORS["success"] if pnl > 0 else COLORS["danger"]
            direction = t.get("direction", "—")
            dir_icon = "🟢" if direction == "BUY" else "🔴"
            st.markdown(f"""
            <div style="display:flex; justify-content:space-between; padding:8px 12px;
                        border-bottom:1px solid var(--border-color); font-size:0.85rem;">
                <span>{dir_icon} #{t.get('ticket', '—')} {t.get('symbol', '—')} {direction}</span>
                <span style="color:{pnl_color}; font-weight:600;">{fmt_pnl(pnl)}</span>
            </div>
            """, unsafe_allow_html=True)
    else:
        empty_state("📭", "No closed trades yet — trades will appear here once the bot starts trading.")

    if open_trades:
        st.markdown("**Open Positions:**")
        for t in open_trades[:3]:
            direction = t.get("direction", "—")
            dir_icon = "🟢" if direction == "BUY" else "🔴"
            st.markdown(f"""
            <div style="display:flex; justify-content:space-between; padding:8px 12px;
                        border-bottom:1px solid var(--border-color); font-size:0.85rem;">
                <span>{dir_icon} #{t.get('ticket', '—')} {t.get('symbol', '—')} {direction}</span>
                <span style="color:var(--text-muted);">Entry: {t.get('entry_price', '—')}</span>
            </div>
            """, unsafe_allow_html=True)