"""
================================================================================
  bot_health.py — Bot Health Monitor page.

  Displays:
  - Bot online status, MT5/DB/internet connected
  - CPU, memory, disk usage
  - Bot uptime, last trade/signal time, heartbeat
  - Loop execution time, DB write speed, API latency
  - Red warning if bot stops responding
================================================================================
"""

import streamlit as st
from datetime import datetime
import os

from dashboard_pages.page_config import (
    DB_PATH, db, mt5_utils, COLORS,
    metric_card, metric_grid, section_header, notice_box, empty_state,
    status_indicator, progress_bar, circular_gauge,
    load_health, load_control, load_open_trades, load_closed_trades,
    fmt_duration, fmt_time_ago,
)


def render():
    """Render the Bot Health Monitor page."""
    st.markdown("# 🏥 Bot Health Monitor")
    st.markdown("*System monitoring and diagnostics*")
    st.markdown("---")

    health = load_health()
    control = load_control()
    open_trades = load_open_trades()
    closed_trades = load_closed_trades()

    # --- System Status ---
    section_header("System Status", "📡")

    if health is None:
        notice_box(
            "No bot health data available yet. The bot will start reporting health metrics once it's running. "
            "Health records are written to the `bot_health` table by the bot.",
            "info",
        )
    else:
        # Check if bot is responding
        hb = health.get("heartbeat", "")
        bot_online = False
        heartbeat_ago = "—"
        if hb:
            try:
                hb_dt = datetime.fromisoformat(hb)
                age = (datetime.utcnow() - hb_dt).total_seconds()
                bot_online = age < 120
                heartbeat_ago = fmt_time_ago(hb)
            except (ValueError, TypeError):
                pass

        if not bot_online:
            st.error("🚨 WARNING: Bot is not responding! Last heartbeat was too long ago. Check if the bot process is running.")

        col1, col2, col3, col4 = st.columns(4)
        with col1:
            status_indicator("Bot Online", bot_online, "Online", "Offline")
        with col2:
            status_indicator("MT5 Connected", health.get("mt5_connected", False), "Connected", "Disconnected")
        with col3:
            status_indicator("Database", health.get("db_connected", True), "Connected", "Error")
        with col4:
            status_indicator("Internet", health.get("internet_connected", True), "Online", "Offline")

    st.markdown("---")

    # --- System Resources ---
    section_header("System Resources", "💻")

    # Try to get live system metrics with psutil
    try:
        import psutil
        cpu = psutil.cpu_percent(interval=0.5)
        memory = psutil.virtual_memory().percent
        disk = psutil.disk_usage('/').percent
    except ImportError:
        cpu = health.get("cpu_usage", 0) if health else 0
        memory = health.get("memory_usage", 0) if health else 0
        disk = health.get("disk_usage", 0) if health else 0

    col1, col2, col3 = st.columns(3)
    with col1:
        st.plotly_chart(circular_gauge(cpu, "CPU Usage %", 0, 100, height=220), use_container_width=True)
    with col2:
        st.plotly_chart(circular_gauge(memory, "Memory Usage %", 0, 100, height=220), use_container_width=True)
    with col3:
        st.plotly_chart(circular_gauge(disk, "Disk Usage %", 0, 100, height=220), use_container_width=True)

    st.markdown("---")

    # --- Bot Metrics ---
    section_header("Bot Metrics", "🤖")

    if health:
        uptime = health.get("uptime_seconds", 0) or 0
        loop_time = health.get("loop_execution_time", 0) or 0
        db_write = health.get("db_write_speed", 0) or 0
        api_latency = health.get("api_latency", 0) or 0

        metrics = [
            {"label": "Bot Uptime", "value": fmt_duration(uptime), "icon": "⏱️", "color_class": "neutral"},
            {"label": "Loop Exec Time", "value": f"{loop_time:.3f}s", "icon": "🔄", "color_class": "neutral"},
            {"label": "DB Write Speed", "value": f"{db_write:.3f}s", "icon": "💾", "color_class": "neutral"},
            {"label": "API Latency", "value": f"{api_latency:.0f}ms", "icon": "🌐",
             "color_class": "positive" if api_latency < 100 else ("warning" if api_latency < 500 else "negative")},
        ]
        metric_grid(metrics, columns=4)

        st.markdown("---")

        # --- Last Activity ---
        section_header("Last Activity", "🕐")

        col1, col2, col3 = st.columns(3)
        with col1:
            metric_card("Last Trade Time", fmt_time_ago(health.get("last_trade_time", "")), "💼", "neutral")
        with col2:
            metric_card("Last Signal Time", fmt_time_ago(health.get("last_signal_time", "")), "📡", "neutral")
        with col3:
            metric_card("Heartbeat", fmt_time_ago(health.get("heartbeat", "")), "💓",
                        "positive" if bot_online else "negative")

        st.markdown("---")

        # --- Health History ---
        section_header("Health History", "📈")

        history = db.get_health_history(limit=50, db_path=DB_PATH)
        if history:
            import pandas as pd
            df_h = pd.DataFrame(history)
            display_cols = ["timestamp_utc", "bot_online", "mt5_connected", "cpu_usage",
                            "memory_usage", "loop_execution_time"]
            available = [c for c in display_cols if c in df_h.columns]
            st.dataframe(df_h[available].head(20), use_container_width=True, hide_index=True)
    else:
        empty_state("🤖", "No bot health data available. Start the bot to begin monitoring.")

    st.markdown("---")

    # --- Record Health (for testing) ---
    section_header("Manual Health Check", "🔧")

    with st.expander("Record a health check (for testing)"):
        if st.button("Record Health Check"):
            try:
                import psutil
                cpu = psutil.cpu_percent(interval=0.5)
                mem = psutil.virtual_memory().percent
                disk = psutil.disk_usage(os.getcwd()).percent
            except ImportError:
                cpu, mem, disk = 0, 0, 0

            db.record_bot_health(
                DB_PATH,
                bot_online=True,
                mt5_connected=mt5_utils.is_mt5_connected(),
                db_connected=True,
                internet_connected=True,
                cpu_usage=cpu,
                memory_usage=mem,
                disk_usage=disk,
                uptime_seconds=0,
                last_trade_time=str(closed_trades[0].get("exit_time_utc", "")) if closed_trades else "",
                last_signal_time="",
                heartbeat=datetime.utcnow().isoformat(),
                loop_execution_time=0.1,
                db_write_speed=0.01,
                api_latency=50,
            )
            st.success("✅ Health check recorded!")
            st.cache_data.clear()