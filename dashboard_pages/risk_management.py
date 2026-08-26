"""
================================================================================
  risk_management.py — Risk Management Center page.

  Dedicated risk management page with:
  - Risk %, max daily/weekly/monthly loss controls
  - Max drawdown, max open trades, max lot size
  - Max trades per day, max consecutive losses
  - Pause after losses, resume automatically
  - Trading sessions, weekend/news/spread/volatility filters
  - Kill switch, emergency stop
  - Live risk gauges
================================================================================
"""

import streamlit as st

from dashboard_pages.page_config import (
    DB_PATH, db, COLORS,
    metric_card, metric_grid, section_header, notice_box,
    circular_gauge, progress_bar, status_indicator,
    load_risk_settings, load_control, load_extended_stats, load_time_pnl,
    fmt_money, fmt_pct, fmt_pnl,
)


def render():
    """Render the Risk Management page."""
    st.markdown("# ⚠️ Risk Management")
    st.markdown("*Comprehensive risk control center*")
    st.markdown("---")

    risk = load_risk_settings()
    control = load_control()
    stats = load_extended_stats()
    time_pnl = load_time_pnl()

    # --- Kill Switch / Emergency Stop ---
    section_header("Emergency Controls", "🚨")

    kill_switch = risk.get("kill_switch", False)

    col1, col2 = st.columns(2)
    with col1:
        if kill_switch:
            st.error("🚨 KILL SWITCH ACTIVE — All trading is halted!")
            if st.button("Deactivate Kill Switch", type="primary"):
                db.set_risk_settings(DB_PATH, kill_switch=False)
                db.set_control(DB_PATH, running=True)
                db.add_notification(DB_PATH, type="RISK_WARNING",
                                    title="Kill Switch Deactivated",
                                    message="Trading has been re-enabled.", severity="success")
                st.cache_data.clear()
                st.rerun()
        else:
            st.info("Kill switch is inactive. Trading is operational.")
            if st.button("🚨 ACTIVATE KILL SWITCH", type="primary"):
                db.set_risk_settings(DB_PATH, kill_switch=True)
                db.set_control(DB_PATH, running=False)
                db.add_notification(DB_PATH, type="RISK_WARNING",
                                    title="Kill Switch Activated",
                                    message="All trading has been halted immediately!", severity="error")
                st.cache_data.clear()
                st.rerun()
    with col2:
        if st.button("⏸ EMERGENCY PAUSE BOT", use_container_width=True):
            db.set_control(DB_PATH, running=False)
            db.add_notification(DB_PATH, type="RISK_WARNING",
                                title="Emergency Pause",
                                message="Bot has been emergency paused.", severity="warning")
            st.cache_data.clear()
            st.rerun()

    st.markdown("---")

    # --- Live Risk Gauges ---
    section_header("Live Risk Gauges", "📊")

    today_pnl = time_pnl.get("today_pnl", 0)
    max_daily = risk.get("max_daily_loss", 500)
    daily_loss_used = abs(min(0, today_pnl)) / max_daily * 100 if max_daily > 0 else 0

    current_dd = stats.get("current_drawdown", 0)
    max_dd_limit = risk.get("max_drawdown", 0.10) * 10000  # approximate
    dd_used = (current_dd / max_dd_limit * 100) if max_dd_limit > 0 else 0

    col1, col2, col3 = st.columns(3)
    with col1:
        st.plotly_chart(circular_gauge(daily_loss_used, "Daily Loss Used %", 0, 100, height=220),
                        use_container_width=True)
    with col2:
        st.plotly_chart(circular_gauge(dd_used, "Drawdown Used %", 0, 100, height=220),
                        use_container_width=True)
    with col3:
        risk_pct = control.get("risk_pct", 0.01) * 100
        st.plotly_chart(circular_gauge(risk_pct, "Risk Per Trade %", 0, 5, height=220),
                        use_container_width=True)

    st.markdown("---")

    # --- Risk Settings Form ---
    section_header("Risk Parameters", "⚙️")

    with st.form("risk_settings_form"):
        st.markdown("#### Loss Limits")

        col1, col2, col3, col4 = st.columns(4)
        with col1:
            new_max_daily = st.number_input("Max Daily Loss ($)", 10.0, 100000.0,
                                             float(risk.get("max_daily_loss", 500)), step=10.0)
        with col2:
            new_max_weekly = st.number_input("Max Weekly Loss ($)", 50.0, 500000.0,
                                              float(risk.get("max_weekly_loss", 2000)), step=50.0)
        with col3:
            new_max_monthly = st.number_input("Max Monthly Loss ($)", 100.0, 1000000.0,
                                               float(risk.get("max_monthly_loss", 5000)), step=100.0)
        with col4:
            new_max_dd = st.number_input("Max Drawdown (%)", 1.0, 100.0,
                                          float(risk.get("max_drawdown", 0.10)) * 100, step=1.0) / 100

        st.markdown("#### Position Limits")

        col1, col2, col3, col4 = st.columns(4)
        with col1:
            new_max_open = st.number_input("Max Open Trades", 1, 50,
                                            int(risk.get("max_open_trades", 3)))
        with col2:
            new_max_lot = st.number_input("Max Lot Size", 0.01, 100.0,
                                           float(risk.get("max_lot_size", 0.50)), step=0.01)
        with col3:
            new_max_trades_day = st.number_input("Max Trades Per Day", 1, 100,
                                                  int(risk.get("max_trades_per_day", 5)))
        with col4:
            new_max_consec = st.number_input("Max Consecutive Losses", 1, 20,
                                              int(risk.get("max_consecutive_losses", 3)))

        st.markdown("#### Automation & Filters")

        col1, col2 = st.columns(2)
        with col1:
            new_pause_after = st.toggle("Pause After Losses",
                                         value=bool(risk.get("pause_after_losses", True)))
            new_resume_auto = st.toggle("Resume Automatically",
                                         value=bool(risk.get("resume_automatically", True)))
        with col2:
            new_weekend = st.toggle("Weekend Filter (no trading Sat/Sun)",
                                     value=bool(risk.get("weekend_filter", True)))
            new_news = st.toggle("News Filter (pause before high-impact news)",
                                  value=bool(risk.get("news_filter", True)))

        col1, col2 = st.columns(2)
        with col1:
            new_max_spread = st.number_input("Max Spread (points)", 0.1, 100.0,
                                              float(risk.get("max_spread_filter", 5.0)), step=0.5)
        with col2:
            new_min_vol = st.number_input("Min Volatility Filter", 0.0, 0.1,
                                           float(risk.get("min_volatility_filter", 0.0001)), step=0.0001, format="%.4f")

        new_sessions = st.text_input("Trading Sessions (comma-separated)",
                                      value=risk.get("trading_sessions", "London,New York"))

        submitted = st.form_submit_button("Save Risk Settings", type="primary")

        if submitted:
            db.set_risk_settings(
                DB_PATH,
                max_daily_loss=new_max_daily, max_weekly_loss=new_max_weekly,
                max_monthly_loss=new_max_monthly, max_drawdown=new_max_dd,
                max_open_trades=new_max_open, max_lot_size=new_max_lot,
                max_trades_per_day=new_max_trades_day, max_consecutive_losses=new_max_consec,
                pause_after_losses=new_pause_after, resume_automatically=new_resume_auto,
                trading_sessions=new_sessions, weekend_filter=new_weekend,
                news_filter=new_news, max_spread_filter=new_max_spread,
                min_volatility_filter=new_min_vol,
            )
            db.add_notification(DB_PATH, type="RISK_WARNING",
                                title="Risk Settings Updated",
                                message="Risk management parameters have been updated.", severity="info")
            st.success("✅ Risk settings saved!")
            st.cache_data.clear()

    st.markdown("---")

    # --- Current Risk Status ---
    section_header("Current Risk Status", "📡")

    col1, col2, col3, col4 = st.columns(4)
    with col1:
        metric_card("Today's P/L", fmt_pnl(today_pnl), "☀️", get_color_class_safe(today_pnl))
    with col2:
        metric_card("Daily Loss Limit", fmt_money(max_daily), "🛑", "negative")
    with col3:
        metric_card("Current Drawdown", fmt_money(current_dd), "📉", "negative")
    with col4:
        metric_card("Risk Per Trade", fmt_pct(control.get("risk_pct", 0.01) * 100), "⚠️", "warning")

    # Progress bars for risk usage
    st.markdown("#### Risk Usage")
    progress_bar("Daily Loss Limit", daily_loss_used, 100,
                 COLORS["danger"] if daily_loss_used > 80 else COLORS["warning"])
    progress_bar("Drawdown Limit", dd_used, 100,
                 COLORS["danger"] if dd_used > 80 else COLORS["warning"])


def get_color_class_safe(value):
    """Helper to avoid import issues."""
    if value > 0:
        return "positive"
    elif value < 0:
        return "negative"
    return "neutral"