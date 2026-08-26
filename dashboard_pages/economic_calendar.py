"""
================================================================================
  economic_calendar.py — Economic Calendar page.

  Displays upcoming economic events:
  - Event time, country, currency, impact
  - Countdown, forecast, previous, actual
  - Add custom events
  - Architecture for future API integration

  Designed so an API (e.g., ForexFactory, Investing.com) can be plugged in.
================================================================================
"""

import streamlit as st
import pandas as pd
from datetime import datetime, timedelta

from dashboard_pages.page_config import (
    DB_PATH, db, COLORS,
    metric_card, metric_grid, section_header, notice_box, empty_state,
    load_economic_events, fmt_time_ago,
)


def render():
    """Render the Economic Calendar page."""
    st.markdown("# 📰 Economic Calendar")
    st.markdown("*Upcoming economic events and news impact*")
    st.markdown("---")

    events = load_economic_events(upcoming=True)

    # --- Add Custom Event ---
    section_header("Add Custom Event", "➕")

    with st.expander("Add a new economic event", expanded=False):
        with st.form("add_event_form"):
            col1, col2, col3 = st.columns(3)
            with col1:
                ev_date = st.date_input("Event Date", datetime.utcnow().date())
                ev_time = st.time_input("Event Time (UTC)", datetime.utcnow().time())
            with col2:
                ev_country = st.text_input("Country", "US")
                ev_currency = st.text_input("Currency", "USD")
            with col3:
                ev_impact = st.selectbox("Impact", ["high", "medium", "low"])
                ev_title = st.text_input("Event Title", "Non-Farm Payrolls")

            col1, col2, col3 = st.columns(3)
            with col1:
                ev_forecast = st.text_input("Forecast", "")
            with col2:
                ev_previous = st.text_input("Previous", "")
            with col3:
                ev_actual = st.text_input("Actual", "")

            if st.form_submit_button("Add Event", type="primary"):
                event_time = datetime.combine(ev_date, ev_time).isoformat()
                db.add_economic_event(
                    DB_PATH, event_time_utc=event_time, country=ev_country,
                    currency=ev_currency, impact=ev_impact, event_title=ev_title,
                    forecast=ev_forecast, previous=ev_previous, actual=ev_actual,
                )
                st.success("✅ Event added!")
                st.cache_data.clear()

    st.markdown("---")

    # --- Upcoming Events ---
    section_header("Upcoming Events", "📅")

    if not events:
        empty_state("📅", "No upcoming economic events. Add custom events above or connect an API.")
    else:
        # Color-code by impact
        impact_colors = {"high": COLORS["danger"], "medium": COLORS["warning"], "low": COLORS["success"]}
        impact_icons = {"high": "🔴", "medium": "🟡", "low": "🟢"}

        for ev in events:
            impact = ev.get("impact", "low")
            color = impact_colors.get(impact, COLORS["success"])
            icon = impact_icons.get(impact, "🟢")

            # Countdown
            try:
                ev_time = datetime.fromisoformat(ev.get("event_time_utc", ""))
                countdown = ev_time - datetime.utcnow()
                if countdown.total_seconds() > 0:
                    cd_str = f"{int(countdown.total_seconds()/3600)}h {int((countdown.total_seconds()%3600)/60)}m"
                else:
                    cd_str = "Passed"
            except (ValueError, TypeError):
                cd_str = "—"

            st.markdown(f"""
            <div class="notification-item" style="border-left: 3px solid {color};">
                <div style="display:flex; justify-content:space-between; align-items:center;">
                    <div>
                        <span style="font-size:1.2rem;">{icon}</span>
                        <span style="font-weight:600; margin-left:8px;">{ev.get('event_title', '—')}</span>
                        <span style="margin-left:8px; color:var(--text-muted); font-size:0.8rem;">
                            {ev.get('country', '—')} • {ev.get('currency', '—')} • {impact.upper()}
                        </span>
                    </div>
                    <div style="text-align:right;">
                        <div style="font-size:0.8rem; color:var(--text-muted);">Countdown</div>
                        <div style="font-weight:600; color:{color};">{cd_str}</div>
                    </div>
                </div>
                <div style="display:grid; grid-template-columns: repeat(4, 1fr); gap:8px; margin-top:8px; font-size:0.8rem;">
                    <div><span style="color:var(--text-muted);">Time:</span> {str(ev.get('event_time_utc', ''))[:19]}</div>
                    <div><span style="color:var(--text-muted);">Forecast:</span> {ev.get('forecast', '—')}</div>
                    <div><span style="color:var(--text-muted);">Previous:</span> {ev.get('previous', '—')}</div>
                    <div><span style="color:var(--text-muted);">Actual:</span> {ev.get('actual', '—')}</div>
                </div>
            </div>
            """, unsafe_allow_html=True)

    st.markdown("---")

    # --- API Integration Info ---
    section_header("API Integration", "🔌")

    st.info(
        "This economic calendar supports manual event entry. To connect a live API:\n\n"
        "1. Choose a provider (ForexFactory, Investing.com, TradingEconomics, etc.)\n"
        "2. Create an API client module (e.g., `economic_api.py`)\n"
        "3. Fetch events on a schedule and insert via `db.add_economic_event()`\n"
        "4. The bot can then check `db.get_economic_events(upcoming_only=True)` before trading\n\n"
        "The architecture is ready — just plug in the data source."
    )