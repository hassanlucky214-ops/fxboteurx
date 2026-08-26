"""
================================================================================
  pattern_matching.py — Similar Trade Pattern Matching page.

  Improved similar-trade explorer:
  - Number of similar trades, historical win/loss rate
  - Average profit/loss, average trade duration
  - Best/worst similar trade
  - Confidence score, recommended action
  - Similarity percentage display
================================================================================
"""

import streamlit as st
import pandas as pd
from datetime import datetime

from dashboard_pages.page_config import (
    DB_PATH, db, COLORS, get_color_class,
    metric_card, metric_grid, section_header, notice_box, empty_state,
    progress_bar, load_open_trades, load_closed_trades,
    fmt_pnl, fmt_pct, fmt_duration, fmt_price,
)


def render():
    """Render the Pattern Matching page."""
    st.markdown("# 🔍 Pattern Matching")
    st.markdown("*Historical similar trade analysis and pattern recognition*")
    st.markdown("---")

    all_trades = load_open_trades() + load_closed_trades()

    if not all_trades:
        empty_state("🔍", "No trades logged yet — this fills in once the bot has opened at least a few trades.")
        return

    # --- Trade Selection ---
    options = {f"#{t['ticket']} {t['direction']} {t.get('symbol', '')} {str(t.get('entry_time_utc', ''))[:16]}": t
               for t in all_trades}
    chosen_label = st.selectbox("Pick a trade to compare", list(options.keys()))
    chosen = options[chosen_label]

    k = st.slider("Number of similar trades to find (k)", 3, 20, 5)

    st.markdown("---")

    # --- Find Similar Trades ---
    matches = db.find_similar_trades(
        direction=chosen["direction"],
        ema_diff_pct=chosen.get("ema_diff_pct") or 0.0,
        atr_pct=chosen.get("atr_pct") or 0.0,
        hour_of_day=chosen.get("hour_of_day") or 0,
        k=k, db_path=DB_PATH,
    )

    if not matches:
        notice_box(
            "Not enough closed-trade history yet to find comparable setups. "
            "Need at least 3 closed trades in the same direction. "
            "Pattern matching becomes more useful as the database fills up.",
            "info",
        )
        return

    # --- Compute Statistics ---
    wins = [m for m in matches if (m.get("pnl") or 0) > 0]
    losses = [m for m in matches if (m.get("pnl") or 0) <= 0]
    win_rate = (len(wins) / len(matches) * 100) if matches else 0
    loss_rate = (len(losses) / len(matches) * 100) if matches else 0
    avg_profit = sum(m.get("pnl", 0) or 0 for m in matches) / len(matches)
    avg_win = sum(m.get("pnl", 0) or 0 for m in wins) / len(wins) if wins else 0
    avg_loss = sum(m.get("pnl", 0) or 0 for m in losses) / len(losses) if losses else 0
    best = max(matches, key=lambda m: m.get("pnl", 0) or 0)
    worst = min(matches, key=lambda m: m.get("pnl", 0) or 0)

    # Average trade duration
    durations = []
    for m in matches:
        try:
            entry = datetime.fromisoformat(m.get("entry_time_utc", ""))
            exit_t = m.get("exit_time_utc")
            if exit_t:
                exit_dt = datetime.fromisoformat(exit_t)
                durations.append((exit_dt - entry).total_seconds())
        except (ValueError, TypeError):
            pass
    avg_duration = sum(durations) / len(durations) if durations else 0

    # Confidence score (based on win rate and sample size)
    confidence = min(100, win_rate * 0.7 + (len(matches) / k) * 30)

    # Recommended action
    if win_rate >= 65:
        action = "STRONG BUY/SELL (follow signal)"
        action_color = "positive"
    elif win_rate >= 50:
        action = "CAUTIOUS ENTRY (favorable but not certain)"
        action_color = "warning"
    else:
        action = "AVOID OR REVERSE (historical pattern unfavorable)"
        action_color = "negative"

    # --- Summary Cards ---
    section_header("Pattern Match Summary", "📊",
                    f"Trade #{chosen['ticket']} • {chosen['direction']}")

    metrics = [
        {"label": "Similar Trades Found", "value": str(len(matches)), "icon": "🔍", "color_class": "neutral"},
        {"label": "Historical Win Rate", "value": fmt_pct(win_rate), "icon": "✅",
         "color_class": "positive" if win_rate >= 50 else "negative"},
        {"label": "Historical Loss Rate", "value": fmt_pct(loss_rate), "icon": "❌",
         "color_class": "negative" if loss_rate > 50 else "neutral"},
        {"label": "Average Profit", "value": fmt_pnl(avg_profit), "icon": "💰",
         "color_class": get_color_class(avg_profit)},
    ]
    metric_grid(metrics, columns=4)

    metrics2 = [
        {"label": "Average Win", "value": fmt_pnl(avg_win), "icon": "📈", "color_class": "positive"},
        {"label": "Average Loss", "value": fmt_pnl(avg_loss), "icon": "📉", "color_class": "negative"},
        {"label": "Best Similar Trade", "value": fmt_pnl(best.get("pnl", 0)), "icon": "🏆", "color_class": "positive"},
        {"label": "Worst Similar Trade", "value": fmt_pnl(worst.get("pnl", 0)), "icon": "💥", "color_class": "negative"},
    ]
    metric_grid(metrics2, columns=4)

    metrics3 = [
        {"label": "Avg Trade Duration", "value": fmt_duration(avg_duration), "icon": "⏱️", "color_class": "neutral"},
        {"label": "Confidence Score", "value": fmt_pct(confidence), "icon": "🎯",
         "color_class": "positive" if confidence > 60 else ("warning" if confidence > 30 else "negative")},
        {"label": "Recommended Action", "value": action, "icon": "🤖", "color_class": action_color},
        {"label": "Similarity", "value": "Nearest-Neighbor", "icon": "📐", "color_class": "neutral"},
    ]
    metric_grid(metrics3, columns=4)

    st.markdown("---")

    # --- Confidence Progress Bar ---
    section_header("Confidence Breakdown", "🎯")
    progress_bar("Win Rate Confidence", win_rate, 100, COLORS["success"])
    progress_bar("Sample Size Confidence", (len(matches) / k) * 100, 100, COLORS["info"])
    progress_bar("Overall Confidence", confidence, 100, COLORS["primary"])

    st.markdown("---")

    # --- Similar Trades Table ---
    section_header("Similar Trades Detail", "📋")

    df_matches = pd.DataFrame(matches)
    display_cols = ["ticket", "direction", "hour_of_day", "ema_diff_pct", "atr_pct",
                    "pnl", "entry_time_utc", "exit_time_utc"]
    available_cols = [c for c in display_cols if c in df_matches.columns]
    st.dataframe(df_matches[available_cols], use_container_width=True, hide_index=True)

    st.markdown("---")

    # --- Feature Vector Info ---
    section_header("Feature Vector", "🔬")
    st.markdown("""
    The pattern matching uses a **3-dimensional nearest-neighbor search** over closed trades in the same direction:

    | Feature | Description | Normalization |
    |---------|-------------|---------------|
    | `ema_diff_pct` | EMA fast - EMA slow / close | Already a ratio |
    | `atr_pct` | ATR / close | Already a ratio |
    | `hour_of_day` | UTC hour of entry | Divided by 24 |

    Distance metric: **Euclidean**. The k closest historical trades are returned, ordered nearest-first.
    """)