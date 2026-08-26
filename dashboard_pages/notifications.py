"""
================================================================================
  notifications.py — Notification Center page.

  Displays all notifications:
  - Trade opened/closed, TP/SL hit
  - Max drawdown, daily target/loss
  - Connection lost, database error
  - High impact news, risk warning, bot restarted
  - Mark as read, mark all as read
================================================================================
"""

import streamlit as st
import pandas as pd
from datetime import datetime

from dashboard_pages.page_config import (
    DB_PATH, db, COLORS,
    metric_card, metric_grid, section_header, notification_item,
    notice_box, empty_state, status_indicator,
    load_notifications, load_unread_count, fmt_time_ago,
)


def render():
    """Render the Notifications Center page."""
    st.markdown("# 🔔 Notifications")
    st.markdown("*Trading alerts and system notifications*")
    st.markdown("---")

    # --- Notification Summary ---
    section_header("Notification Summary", "📊")

    all_notifs = load_notifications(limit=200)
    unread = load_unread_count()

    # Count by severity
    severity_counts = {}
    for n in all_notifs:
        sev = n.get("severity", "info")
        severity_counts[sev] = severity_counts.get(sev, 0) + 1

    metrics = [
        {"label": "Total Notifications", "value": str(len(all_notifs)), "icon": "🔔", "color_class": "neutral"},
        {"label": "Unread", "value": str(unread), "icon": "📬", "color_class": "warning" if unread > 0 else "neutral"},
        {"label": "Errors", "value": str(severity_counts.get("error", 0)), "icon": "❌", "color_class": "negative"},
        {"label": "Warnings", "value": str(severity_counts.get("warning", 0)), "icon": "⚠️", "color_class": "warning"},
    ]
    metric_grid(metrics, columns=4)

    st.markdown("---")

    # --- Actions ---
    section_header("Actions", "⚙️")

    col1, col2, col3 = st.columns(3)
    with col1:
        if st.button("✅ Mark All as Read", use_container_width=True):
            db.mark_all_notifications_read(DB_PATH)
            st.success("All notifications marked as read!")
            st.cache_data.clear()
            st.rerun()
    with col2:
        if st.button("🧹 Clear All", use_container_width=True):
            conn = db._connect(DB_PATH)
            try:
                conn.execute("DELETE FROM notifications")
                conn.commit()
                st.success("All notifications cleared!")
                st.cache_data.clear()
                st.rerun()
            finally:
                conn.close()
    with col3:
        if st.button("🔄 Refresh", use_container_width=True):
            st.cache_data.clear()
            st.rerun()

    st.markdown("---")

    # --- Filter ---
    section_header("Filter Notifications", "🔍")

    filter_col1, filter_col2 = st.columns(2)
    with filter_col1:
        severity_filter = st.selectbox("Severity", ["All", "info", "success", "warning", "error"])
    with filter_col2:
        unread_only = st.toggle("Unread Only", value=False)

    st.markdown("---")

    # --- Notifications List ---
    section_header("Notifications", "📬")

    if not all_notifs:
        empty_state("📭", "No notifications yet. Notifications will appear here as the bot trades and events occur.")
    else:
        # Apply filters
        filtered = all_notifs
        if severity_filter != "All":
            filtered = [n for n in filtered if n.get("severity") == severity_filter]
        if unread_only:
            filtered = [n for n in filtered if not n.get("read", 0)]

        if not filtered:
            empty_state("📭", "No notifications match the current filter.")
        else:
            for notif in filtered:
                col_notif, col_action = st.columns([5, 1])
                with col_notif:
                    notification_item(notif)
                with col_action:
                    if not notif.get("read", 0):
                        if st.button("Mark Read", key=f"read_{notif.get('id')}"):
                            db.mark_notification_read(notif.get("id"), DB_PATH)
                            st.cache_data.clear()
                            st.rerun()

    st.markdown("---")

    # --- Test Notification ---
    section_header("Create Test Notification", "🧪")

    with st.expander("Create a test notification"):
        with st.form("test_notif_form"):
            col1, col2 = st.columns(2)
            with col1:
                test_type = st.text_input("Type", "TEST")
                test_title = st.text_input("Title", "Test Notification")
            with col2:
                test_severity = st.selectbox("Severity", ["info", "success", "warning", "error"])
                test_message = st.text_input("Message", "This is a test notification.")

            if st.form_submit_button("Create Notification"):
                db.add_notification(DB_PATH, type=test_type, title=test_title,
                                    message=test_message, severity=test_severity)
                st.success("✅ Test notification created!")
                st.cache_data.clear()