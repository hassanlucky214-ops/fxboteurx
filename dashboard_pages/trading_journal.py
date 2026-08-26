"""
================================================================================
  trading_journal.py — Trading Journal page.

  Each completed trade can have:
  - Screenshot placeholder, notes, entry/exit reason
  - Emotion, mistakes, lessons learned
  - Confidence, market conditions, tags
  - Editable and saveable journal entries
================================================================================
"""

import streamlit as st
import pandas as pd
from datetime import datetime

from dashboard_pages.page_config import (
    DB_PATH, db, COLORS,
    metric_card, metric_grid, section_header, notice_box, empty_state,
    load_closed_trades, load_journal_entries,
    fmt_pnl, fmt_price, fmt_time_ago,
)


def render():
    """Render the Trading Journal page."""
    st.markdown("# 📝 Trading Journal")
    st.markdown("*Document your trades, emotions, and lessons*")
    st.markdown("---")

    closed_trades = load_closed_trades()
    journal_entries = load_journal_entries()

    if not closed_trades:
        empty_state("📝", "No closed trades yet. Journal entries can be added once trades are closed.")
        return

    # --- Journal Summary ---
    section_header("Journal Summary", "📊")

    journaled_tickets = {j.get("ticket") for j in journal_entries if j.get("ticket")}
    journaled_count = len(journaled_tickets)
    total = len(closed_trades)

    metrics = [
        {"label": "Total Closed Trades", "value": str(total), "icon": "📜", "color_class": "neutral"},
        {"label": "Journaled Trades", "value": str(journaled_count), "icon": "📝", "color_class": "positive"},
        {"label": "Pending Journal", "value": str(total - journaled_count), "icon": "⏳", "color_class": "warning"},
        {"label": "Journal Coverage", "value": f"{(journaled_count/total*100):.0f}%" if total else "0%", "icon": "📊", "color_class": "neutral"},
    ]
    metric_grid(metrics, columns=4)

    st.markdown("---")

    # --- Select Trade to Journal ---
    section_header("Select Trade", "🔍")

    options = {}
    for t in closed_trades:
        ticket = t.get("ticket")
        has_journal = "📝" if ticket in journaled_tickets else "⬜"
        label = f"{has_journal} #{ticket} {t.get('direction', '')} {t.get('symbol', '')} {str(t.get('entry_time_utc', ''))[:16]}"
        options[label] = t

    selected_label = st.selectbox("Choose a trade to view/edit journal", list(options.keys()))
    trade = options[selected_label]
    ticket = trade.get("ticket")

    # Load existing journal entry
    existing = db.get_journal_entry(ticket, DB_PATH)

    st.markdown("---")

    # --- Trade Info ---
    section_header("Trade Information", "📋")

    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("Ticket", str(ticket))
        st.metric("Direction", trade.get("direction", "—"))
    with col2:
        st.metric("Entry", fmt_price(trade.get("entry_price", 0)))
        st.metric("Exit", fmt_price(trade.get("exit_price", 0)))
    with col3:
        st.metric("P/L", fmt_pnl(trade.get("pnl", 0)))
        st.metric("Symbol", trade.get("symbol", "—"))
    with col4:
        st.metric("Entry Time", str(trade.get("entry_time_utc", ""))[:19])
        st.metric("Exit Time", str(trade.get("exit_time_utc", ""))[:19])

    st.markdown("---")

    # --- Journal Entry Form ---
    section_header("Journal Entry", "✍️")

    with st.form(f"journal_form_{ticket}"):
        col1, col2 = st.columns(2)
        with col1:
            entry_reason = st.text_area("Reason for Entry",
                                         value=existing.get("entry_reason", "") if existing else "",
                                         height=80)
            exit_reason = st.text_area("Reason for Exit",
                                        value=existing.get("exit_reason", "") if existing else "",
                                        height=80)
            emotion = st.selectbox("Emotion", [
                "Confident", "Anxious", "FOMO", "Calm", "Greedy", "Fearful",
                "Disciplined", "Impatient", "Patient", "Other",
            ], index=0 if not existing or not existing.get("emotion") else
               ["Confident", "Anxious", "FOMO", "Calm", "Greedy", "Fearful",
                "Disciplined", "Impatient", "Patient", "Other"].index(existing.get("emotion", "Confident")))

        with col2:
            mistakes = st.text_area("Mistakes",
                                     value=existing.get("mistakes", "") if existing else "",
                                     height=80)
            lessons = st.text_area("Lessons Learned",
                                    value=existing.get("lessons", "") if existing else "",
                                    height=80)
            market_conditions = st.selectbox("Market Conditions", [
                "Trending", "Ranging", "Volatile", "Quiet", "News-Driven", "Reversal", "Breakout",
            ], index=0 if not existing or not existing.get("market_conditions") else
               ["Trending", "Ranging", "Volatile", "Quiet", "News-Driven", "Reversal", "Breakout"].index(
                   existing.get("market_conditions", "Trending")))

        col1, col2, col3 = st.columns(3)
        with col1:
            confidence = st.slider("Confidence (1-10)", 1, 10,
                                    existing.get("confidence", 5) if existing else 5)
        with col2:
            tags = st.text_input("Tags (comma-separated)",
                                  value=existing.get("tags", "") if existing else "")
        with col3:
            screenshot = st.text_input("Screenshot Path",
                                        value=existing.get("screenshot_path", "") if existing else "")

        notes = st.text_area("General Notes",
                              value=existing.get("notes", "") if existing else "",
                              height=100)

        if st.form_submit_button("Save Journal Entry", type="primary"):
            db.upsert_journal_entry(
                DB_PATH, ticket=ticket, notes=notes, entry_reason=entry_reason,
                exit_reason=exit_reason, emotion=emotion, mistakes=mistakes,
                lessons=lessons, confidence=confidence, market_conditions=market_conditions,
                tags=tags, screenshot_path=screenshot,
            )
            st.success("✅ Journal entry saved!")
            st.cache_data.clear()

    st.markdown("---")

    # --- All Journal Entries ---
    section_header("All Journal Entries", "📚")

    if journal_entries:
        df_journal = pd.DataFrame(journal_entries)
        display_cols = ["ticket", "emotion", "market_conditions", "confidence", "tags", "updated_at_utc"]
        available = [c for c in display_cols if c in df_journal.columns]
        st.dataframe(df_journal[available], use_container_width=True, hide_index=True)
    else:
        empty_state("📚", "No journal entries yet. Start documenting your trades above!")