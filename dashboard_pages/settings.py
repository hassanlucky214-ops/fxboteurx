"""
================================================================================
  settings.py — Settings page.

  Includes:
  - Theme (dark/light), refresh interval
  - Database location, default symbol/timeframe
  - Language, notification settings
  - API keys, broker information
  - Backup/export/import/reset database
================================================================================
"""

import streamlit as st
import os
import shutil
from datetime import datetime

from dashboard_pages.page_config import (
    DB_PATH, db, COLORS,
    metric_card, metric_grid, section_header, notice_box, empty_state,
    load_app_settings, load_control,
)


def render():
    """Render the Settings page."""
    st.markdown("# ⚙️ Settings")
    st.markdown("*Dashboard configuration and data management*")
    st.markdown("---")

    settings = load_app_settings()
    control = load_control()

    # --- Appearance ---
    section_header("Appearance", "🎨")

    with st.form("appearance_form"):
        col1, col2 = st.columns(2)
        with col1:
            theme = st.selectbox("Theme", ["dark", "light"],
                                  index=0 if settings.get("theme", "dark") == "dark" else 1)
        with col2:
            refresh = st.slider("Refresh Interval (seconds)", 1, 60, settings.get("refresh_interval", 5))

        if st.form_submit_button("Save Appearance"):
            db.set_app_settings(DB_PATH, theme=theme, refresh_interval=refresh)
            st.success("✅ Appearance settings saved! Refresh the page to apply theme changes.")
            st.cache_data.clear()

    st.markdown("---")

    # --- Trading Defaults ---
    section_header("Trading Defaults", "📈")

    with st.form("trading_defaults_form"):
        col1, col2 = st.columns(2)
        with col1:
            default_symbol = st.selectbox("Default Symbol",
                                          ["EURUSD", "GBPUSD", "USDJPY", "USDCHF", "USDCAD",
                                           "AUDUSD", "NZDUSD", "XAUUSD", "BTCUSD", "ETHUSD"],
                                          index=0)
        with col2:
            default_tf = st.selectbox("Default Timeframe", ["M1", "M5", "M15", "M30", "H1", "H4", "D1"],
                                       index=2)

        if st.form_submit_button("Save Defaults"):
            db.set_app_settings(DB_PATH, default_symbol=default_symbol, default_timeframe=default_tf)
            st.success("✅ Trading defaults saved!")
            st.cache_data.clear()

    st.markdown("---")

    # --- Language & Notifications ---
    section_header("Language & Notifications", "🌐")

    with st.form("lang_notif_form"):
        col1, col2 = st.columns(2)
        with col1:
            language = st.selectbox("Language", ["en", "es", "fr", "de", "ar", "ja", "zh"],
                                     index=0)
        with col2:
            notif_enabled = st.toggle("Enable Notifications",
                                       value=bool(settings.get("notifications_enabled", True)))

        if st.form_submit_button("Save"):
            db.set_app_settings(DB_PATH, language=language, notifications_enabled=notif_enabled)
            st.success("✅ Settings saved!")
            st.cache_data.clear()

    st.markdown("---")

    # --- Broker Information ---
    section_header("Broker Information", "🏦")

    with st.form("broker_form"):
        broker_name = st.text_input("Broker Name", value=settings.get("broker_name", ""))
        col1, col2 = st.columns(2)
        with col1:
            api_key = st.text_input("API Key (optional)", type="password")
        with col2:
            api_secret = st.text_input("API Secret (optional)", type="password")

        if st.form_submit_button("Save Broker Info"):
            db.set_app_settings(DB_PATH, broker_name=broker_name)
            st.success("✅ Broker info saved!")
            st.cache_data.clear()

    st.markdown("---")

    # --- Data Management ---
    section_header("Data Management", "💾")

    col1, col2 = st.columns(2)
    with col1:
        st.markdown("#### Backup & Export")
        if st.button("📦 Backup Database"):
            backup_path = f"trading_data_backup_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.db"
            try:
                shutil.copy2(DB_PATH, backup_path)
                st.success(f"✅ Database backed up to `{backup_path}`")
            except Exception as e:
                st.error(f"Backup failed: {e}")

        if st.button("📤 Export Trades to CSV"):
            try:
                import pandas as pd
                trades = db.get_all_trades(DB_PATH)
                if trades:
                    df = pd.DataFrame(trades)
                    csv_path = "trades_export.csv"
                    df.to_csv(csv_path, index=False)
                    st.success(f"✅ Exported {len(trades)} trades to `{csv_path}`")
                else:
                    st.info("No trades to export.")
            except Exception as e:
                st.error(f"Export failed: {e}")

    with col2:
        st.markdown("#### Reset & Maintenance")
        if st.button("🗑 Clear Notifications"):
            conn = db._connect(DB_PATH)
            try:
                conn.execute("DELETE FROM notifications")
                conn.commit()
                st.success("✅ Notifications cleared!")
                st.cache_data.clear()
            finally:
                conn.close()

        if st.button("⚠️ Reset Dashboard Settings"):
            db.set_app_settings(DB_PATH, theme="dark", refresh_interval=5,
                                 default_symbol="EURUSD", default_timeframe="M15",
                                 language="en", notifications_enabled=True, broker_name="")
            st.success("✅ Dashboard settings reset to defaults!")
            st.cache_data.clear()

    st.markdown("---")

    # --- Database Info ---
    section_header("Database Information", "🗄️")

    try:
        db_size = os.path.getsize(DB_PATH)
        db_size_mb = db_size / (1024 * 1024)
    except OSError:
        db_size_mb = 0

    # Count records
    conn = db._connect(DB_PATH)
    try:
        trade_count = conn.execute("SELECT COUNT(*) FROM trades").fetchone()[0]
        open_count = conn.execute("SELECT COUNT(*) FROM trades WHERE status='OPEN'").fetchone()[0]
        closed_count = conn.execute("SELECT COUNT(*) FROM trades WHERE status='CLOSED'").fetchone()[0]
        notif_count = conn.execute("SELECT COUNT(*) FROM notifications").fetchone()[0]
        journal_count = conn.execute("SELECT COUNT(*) FROM journal").fetchone()[0]
    finally:
        conn.close()

    metrics = [
        {"label": "Database Size", "value": f"{db_size_mb:.2f} MB", "icon": "💾", "color_class": "neutral"},
        {"label": "Total Trades", "value": str(trade_count), "icon": "📊", "color_class": "neutral"},
        {"label": "Open Trades", "value": str(open_count), "icon": "📂", "color_class": "neutral"},
        {"label": "Closed Trades", "value": str(closed_count), "icon": "✅", "color_class": "neutral"},
        {"label": "Notifications", "value": str(notif_count), "icon": "🔔", "color_class": "neutral"},
        {"label": "Journal Entries", "value": str(journal_count), "icon": "📝", "color_class": "neutral"},
    ]
    metric_grid(metrics, columns=3)

    st.markdown("---")

    # --- About ---
    section_header("About", "ℹ️")
    st.info(
        "**Professional AI Trading Dashboard**\n\n"
        "A modular, institutional-grade trading workstation built with Streamlit.\n\n"
        "Architecture:\n"
        "- `dashboard.py` — Main entry point with navigation\n"
        "- `trade_db.py` — Shared SQLite database layer\n"
        "- `forex_bot_db.py` — Forex trading bot\n"
        "- `dashboard_styles.py` — CSS theming\n"
        "- `dashboard_components.py` — Reusable UI components\n"
        "- `dashboard_mt5.py` — MT5 utilities (read-only)\n"
        "- `dashboard_analytics.py` — Performance analytics & charts\n"
        "- `dashboard_pages/` — Page modules\n\n"
        f"Database: `{DB_PATH}`"
    )