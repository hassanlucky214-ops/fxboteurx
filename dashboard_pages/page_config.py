"""
================================================================================
  page_config.py — Shared configuration for all dashboard pages.

  Provides:
  - DB_PATH constant (shared database path)
  - Common imports re-exported for convenience
  - Helper functions for data loading used across pages
  - Session state initialization

  Every page module imports from here to stay consistent.
================================================================================
"""

import os
import sys
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional

import pandas as pd
import streamlit as st

# Ensure the parent directory is on the path so we can import sibling modules
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import trade_db as db
from dashboard_styles import COLORS, inject_theme, get_color_class
from dashboard_components import (
    metric_card, metric_card_auto, metric_grid, status_badge, status_badge_st,
    status_indicator, progress_bar, circular_gauge, section_header,
    position_card, notification_item, loading_spinner, empty_state,
    notice_box, ai_analysis_card, scanner_row, heatmap_cell,
)
import dashboard_mt5 as mt5_utils
import dashboard_analytics as analytics

# ============================================================
# CONSTANTS
# ============================================================

DB_PATH = os.getenv("FOREXBOT_DB_PATH", "trading_data.db")


# ============================================================
# DATA LOADERS — cached helpers used across pages
# ============================================================

@st.cache_data(ttl=5)
def load_open_trades() -> List[Dict[str, Any]]:
    """Load open trades from DB (cached 5s)."""
    return db.get_open_trades(DB_PATH)


@st.cache_data(ttl=5)
def load_closed_trades(limit: int = 1000) -> List[Dict[str, Any]]:
    """Load closed trades from DB (cached 5s)."""
    return db.get_closed_trades(DB_PATH, limit=limit)


@st.cache_data(ttl=5)
def load_all_trades() -> List[Dict[str, Any]]:
    """Load all trades from DB (cached 5s)."""
    return db.get_all_trades(DB_PATH)


@st.cache_data(ttl=5)
def load_control() -> Dict[str, Any]:
    """Load bot control settings (cached 5s)."""
    return db.get_control(DB_PATH)


@st.cache_data(ttl=5)
def load_extended_stats() -> Dict[str, Any]:
    """Load extended performance stats (cached 5s)."""
    return db.extended_performance_stats(DB_PATH)


@st.cache_data(ttl=5)
def load_time_pnl() -> Dict[str, Any]:
    """Load time-based P/L (cached 5s)."""
    return db.time_based_pnl(DB_PATH)


@st.cache_data(ttl=5)
def load_risk_settings() -> Dict[str, Any]:
    """Load risk settings (cached 5s)."""
    return db.get_risk_settings(DB_PATH)


@st.cache_data(ttl=5)
def load_app_settings() -> Dict[str, Any]:
    """Load app settings (cached 5s)."""
    return db.get_app_settings(DB_PATH)


@st.cache_data(ttl=5)
def load_notifications(limit: int = 50) -> List[Dict[str, Any]]:
    """Load notifications (cached 5s)."""
    return db.get_notifications(db_path=DB_PATH, limit=limit)


@st.cache_data(ttl=5)
def load_unread_count() -> int:
    """Load unread notification count (cached 5s)."""
    return db.unread_notification_count(DB_PATH)


@st.cache_data(ttl=10)
def load_account_info() -> Optional[Dict[str, Any]]:
    """Load MT5 account info (cached 10s)."""
    return mt5_utils.get_account_info()


@st.cache_data(ttl=10)
def load_scanner_cache() -> List[Dict[str, Any]]:
    """Load scanner cache from DB (cached 10s)."""
    return db.get_scanner_cache(DB_PATH)


@st.cache_data(ttl=10)
def load_health() -> Optional[Dict[str, Any]]:
    """Load latest bot health (cached 10s)."""
    return db.get_latest_health(DB_PATH)


@st.cache_data(ttl=10)
def load_economic_events(upcoming: bool = True) -> List[Dict[str, Any]]:
    """Load economic events (cached 10s)."""
    return db.get_economic_events(limit=50, upcoming_only=upcoming, db_path=DB_PATH)


@st.cache_data(ttl=10)
def load_journal_entries() -> List[Dict[str, Any]]:
    """Load all journal entries (cached 10s)."""
    return db.get_all_journal_entries(DB_PATH)


# ============================================================
# FORMATTING HELPERS
# ============================================================

def fmt_money(value: float, prefix: str = "$") -> str:
    """Format a monetary value."""
    if value is None:
        return "—"
    return f"{prefix}{value:,.2f}"


def fmt_pnl(value: float, prefix: str = "$") -> str:
    """Format P/L with sign."""
    if value is None:
        return "—"
    sign = "+" if value >= 0 else ""
    return f"{sign}{prefix}{value:,.2f}"


def fmt_pct(value: float, decimals: int = 1) -> str:
    """Format a percentage."""
    if value is None:
        return "—"
    return f"{value:.{decimals}f}%"


def fmt_price(value: float, digits: int = 5) -> str:
    """Format a price."""
    if value is None:
        return "—"
    return f"{value:.{digits}f}"


def fmt_duration(seconds: float) -> str:
    """Format a duration in seconds to human readable."""
    if seconds is None or seconds <= 0:
        return "—"
    if seconds < 60:
        return f"{int(seconds)}s"
    elif seconds < 3600:
        return f"{int(seconds/60)}m {int(seconds%60)}s"
    elif seconds < 86400:
        h = int(seconds / 3600)
        m = int((seconds % 3600) / 60)
        return f"{h}h {m}m"
    else:
        d = int(seconds / 86400)
        h = int((seconds % 86400) / 3600)
        return f"{d}d {h}h"


def fmt_time_ago(dt_str: str) -> str:
    """Format a datetime string as 'X minutes ago'."""
    if not dt_str:
        return "—"
    try:
        dt = datetime.fromisoformat(dt_str)
        delta = datetime.utcnow() - dt
        if delta.total_seconds() < 60:
            return "just now"
        elif delta.total_seconds() < 3600:
            return f"{int(delta.total_seconds()/60)}m ago"
        elif delta.total_seconds() < 86400:
            return f"{int(delta.total_seconds()/3600)}h ago"
        else:
            return f"{int(delta.total_seconds()/86400)}d ago"
    except (ValueError, TypeError):
        return "—"


# ============================================================
# SESSION STATE INIT
# ============================================================

def init_session_state():
    """Initialize session state defaults."""
    if "theme" not in st.session_state:
        settings = db.get_app_settings(DB_PATH)
        st.session_state.theme = settings.get("theme", "dark")
    if "refresh_interval" not in st.session_state:
        st.session_state.refresh_interval = 5
    if "default_symbol" not in st.session_state:
        st.session_state.default_symbol = "EURUSD"
    if "default_timeframe" not in st.session_state:
        st.session_state.default_timeframe = "M15"