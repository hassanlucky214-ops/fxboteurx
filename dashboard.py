"""
================================================================================
  dashboard.py — Professional AI Trading Control Center

  Main entry point for the institutional-grade trading dashboard.
  Uses Streamlit's native multi-page navigation (st.navigation) to organize
  the application into dedicated pages.

  Run with:
      streamlit run dashboard.py

  Architecture
  ------------
  - dashboard.py              — This file: entry point + navigation
  - trade_db.py               — Shared SQLite database layer (bot + dashboard)
  - forex_bot_db.py           — Forex trading bot (unchanged)
  - dashboard_styles.py       — CSS theming (dark/light)
  - dashboard_components.py   — Reusable UI components (cards, gauges, etc.)
  - dashboard_mt5.py          — MT5 utilities (read-only, safe imports)
  - dashboard_analytics.py    — Performance analytics & Plotly charts
  - dashboard_pages/          — Page modules (one file per page)

  The dashboard reads from the same trading_data.db that the bot writes to.
  It never sends orders — only reads price history (optional) and reads/writes
  the SQLite DB for control settings, journal entries, and notifications.

  All original functionality is preserved:
  - Pause/Resume the bot
  - Change Risk %, ATR SL/TP multipliers
  - Show performance metrics, open positions, trade history
  - Show price chart with trade markers
  - Show similar trade pattern matching
================================================================================
"""

import os
import sys
from datetime import datetime

import streamlit as st

# ============================================================
# Ensure project root is on the path for imports
# ============================================================
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import trade_db as db
from dashboard_styles import inject_theme, COLORS
from dashboard_pages.page_config import init_session_state, DB_PATH

# ============================================================
# PAGE CONFIG — must be the first Streamlit call
# ============================================================
st.set_page_config(
    page_title="AI Trading Dashboard",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ============================================================
# INITIALIZE DATABASE — ensure all tables exist
# ============================================================
db.init_db(DB_PATH)

# ============================================================
# INITIALIZE SESSION STATE
# ============================================================
init_session_state()

# ============================================================
# INJECT THEME — dark mode by default
# ============================================================
settings = db.get_app_settings(DB_PATH)
theme = settings.get("theme", "dark")
inject_theme(theme)

# ============================================================
# SIDEBAR — Global controls (available on all pages)
# ============================================================
with st.sidebar:
    st.markdown("# 🤖 AI Trading Bot")
    st.markdown(f"*{datetime.now().strftime('%Y-%m-%d %H:%M')}*")
    st.divider()

    # Quick bot status
    control = db.get_control(DB_PATH)
    bot_running = control.get("running", False)

    if bot_running:
        st.success("🟢 Bot Trading: ACTIVE")
    else:
        st.warning("⏸️ Bot Trading: PAUSED")

    # Quick toggle
    if st.toggle("Enable Trading", value=bot_running, key="sidebar_bot_toggle"):
        if not bot_running:
            db.set_control(running=True, db_path=DB_PATH)
            db.add_notification(DB_PATH, type="BOT_RESTARTED",
                                title="Bot Resumed",
                                message="Trading has been resumed from the sidebar.",
                                severity="success")
            st.cache_data.clear()
            st.rerun()
    else:
        if bot_running:
            db.set_control(running=False, db_path=DB_PATH)
            db.add_notification(DB_PATH, type="BOT_RESTARTED",
                                title="Bot Paused",
                                message="Trading has been paused from the sidebar.",
                                severity="warning")
            st.cache_data.clear()
            st.rerun()

    st.divider()

    # Quick risk control
    st.markdown("### Quick Risk Control")
    quick_risk = st.slider("Risk %", 0.1, 5.0, control.get("risk_pct", 0.01) * 100, step=0.1,
                            key="sidebar_risk") / 100
    quick_sl = st.slider("SL Mult", 0.5, 5.0, control.get("atr_sl_mult", 2.0), step=0.1,
                          key="sidebar_sl")
    quick_tp = st.slider("TP Mult", 0.5, 5.0, control.get("atr_tp_mult", 2.0), step=0.1,
                          key="sidebar_tp")

    if st.button("Apply", use_container_width=True, key="sidebar_apply"):
        db.set_control(running=bot_running, risk_pct=quick_risk,
                       atr_sl_mult=quick_sl, atr_tp_mult=quick_tp, db_path=DB_PATH)
        st.success("✅ Applied!")
        st.cache_data.clear()

    st.divider()

    # Unread notifications indicator
    unread = db.unread_notification_count(DB_PATH)
    if unread > 0:
        st.warning(f"🔔 {unread} unread notification(s)")

    st.caption(f"Database: `{DB_PATH}`")
    st.caption("Changes are polled by the bot every loop iteration.")


# ============================================================
# MULTI-PAGE NAVIGATION
# ============================================================
# Define pages with their icons and render functions
from dashboard_pages import (
    home, live_trading, portfolio, performance, ai_analysis,
    pattern_matching, risk_management, economic_calendar,
    market_scanner, trading_journal, trade_replay,
    bot_health, settings, notifications,
)

pg = st.navigation([
    st.Page(home.render, title="Dashboard", icon="🏠", url_path="home", default=True),
    st.Page(live_trading.render, title="Live Trading", icon="📈", url_path="live_trading"),
    st.Page(portfolio.render, title="Portfolio", icon="💼", url_path="portfolio"),
    st.Page(performance.render, title="Performance", icon="📊", url_path="performance"),
    st.Page(ai_analysis.render, title="AI Analysis", icon="🤖", url_path="ai_analysis"),
    st.Page(pattern_matching.render, title="Pattern Matching", icon="🔍", url_path="pattern_matching"),
    st.Page(risk_management.render, title="Risk Management", icon="⚠️", url_path="risk_management"),
    st.Page(economic_calendar.render, title="Economic Calendar", icon="📰", url_path="economic_calendar"),
    st.Page(market_scanner.render, title="Market Scanner", icon="📡", url_path="market_scanner"),
    st.Page(trading_journal.render, title="Trading Journal", icon="📝", url_path="trading_journal"),
    st.Page(trade_replay.render, title="Trade Replay", icon="🎬", url_path="trade_replay"),
    st.Page(bot_health.render, title="Bot Health", icon="🏥", url_path="bot_health"),
    st.Page(notifications.render, title="Notifications", icon="🔔", url_path="notifications"),
    st.Page(settings.render, title="Settings", icon="⚙️", url_path="settings"),
])

# Run the selected page
pg.run()