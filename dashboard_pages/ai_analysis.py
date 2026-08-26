"""
================================================================================
  ai_analysis.py — AI Market Analysis page.

  Displays AI-powered market analysis:
  - Current trend, market structure, momentum, trend strength
  - Volatility, support/resistance levels
  - Recommended direction, confidence, risk level
  - Reasoning, expected TP/SL, trade probability
  - Historical similar trade win rate

  Designed for future LLM/local AI model integration.
================================================================================
"""

import streamlit as st
from datetime import datetime

from dashboard_pages.page_config import (
    DB_PATH, db, mt5_utils, COLORS, get_color_class,
    metric_card, metric_grid, section_header, ai_analysis_card,
    status_indicator, notice_box, empty_state, circular_gauge,
    progress_bar, load_closed_trades, load_open_trades,
    fmt_price, fmt_pct, fmt_pnl,
)


def render():
    """Render the AI Analysis page."""
    st.markdown("# 🤖 AI Analysis")
    st.markdown("*AI-powered market analysis and trade recommendations*")
    st.markdown("---")

    # --- Symbol Selection ---
    symbol = st.selectbox(
        "Symbol for Analysis", ["EURUSD", "GBPUSD", "USDJPY", "USDCHF", "USDCAD",
                                "AUDUSD", "NZDUSD", "XAUUSD", "BTCUSD", "ETHUSD"],
    )
    timeframe = st.selectbox("Timeframe", ["M5", "M15", "M30", "H1", "H4"], index=1)

    st.markdown("---")

    # --- Get indicator snapshot ---
    snapshot = mt5_utils.get_full_indicator_snapshot(symbol, timeframe, bars=200)

    if snapshot is None:
        notice_box(
            f"Live MT5 data is not available for {symbol}. AI analysis requires a connected MT5 terminal.",
            "warning",
        )
        return

    # --- AI Analysis Header ---
    section_header("AI Market Analysis", "🧠", f"{symbol} • {timeframe}")

    # Compute analysis values from indicators
    trend = snapshot.get("trend", "RANGING")
    signal = snapshot.get("signal", "NEUTRAL")
    confidence = snapshot.get("confidence", 0)
    rsi = snapshot.get("rsi", 50)
    adx = snapshot.get("adx", 0)
    atr = snapshot.get("atr", 0)
    close = snapshot.get("close", 0)
    ema9 = snapshot.get("ema9", 0)
    ema21 = snapshot.get("ema21", 0)
    bb_upper = snapshot.get("bb_upper", 0)
    bb_lower = snapshot.get("bb_lower", 0)
    macd_hist = snapshot.get("macd_hist", 0)

    # Market structure
    if adx > 25 and ema9 != ema21:
        market_structure = "Trending" if trend != "RANGING" else "Transitioning"
    else:
        market_structure = "Ranging"

    # Momentum
    if rsi > 70:
        momentum = "Overbought"
    elif rsi < 30:
        momentum = "Oversold"
    elif rsi > 55:
        momentum = "Bullish"
    elif rsi < 45:
        momentum = "Bearish"
    else:
        momentum = "Neutral"

    # Trend strength
    if adx > 40:
        trend_strength = "Very Strong"
    elif adx > 25:
        trend_strength = "Strong"
    elif adx > 20:
        trend_strength = "Developing"
    else:
        trend_strength = "Weak"

    # Volatility level
    vol = snapshot.get("volatility", 0)
    vol_pct = vol * 100
    if vol_pct < 0.3:
        volatility_level = "Low"
    elif vol_pct < 0.7:
        volatility_level = "Medium"
    else:
        volatility_level = "High"

    # Support/Resistance from Bollinger Bands
    support = bb_lower
    resistance = bb_upper

    # Risk level
    if confidence > 70 and adx > 25:
        risk_level = "Low"
        risk_color = "positive"
    elif confidence > 40:
        risk_level = "Medium"
        risk_color = "warning"
    else:
        risk_level = "High"
        risk_color = "negative"

    # Trade probability (simplified heuristic)
    trade_prob = min(95, confidence * 0.8 + (adx * 0.3))

    # Expected TP/SL
    if signal == "BUY":
        expected_tp = close + (atr * 2)
        expected_sl = close - (atr * 2)
    elif signal == "SELL":
        expected_tp = close - (atr * 2)
        expected_sl = close + (atr * 2)
    else:
        expected_tp = close + (atr * 1)
        expected_sl = close - (atr * 1)

    # --- Analysis Cards ---
    col1, col2, col3 = st.columns(3)
    with col1:
        ai_analysis_card("Current Trend", trend, "📊", confidence if trend != "RANGING" else 30,
                         "positive" if trend == "UPTREND" else ("negative" if trend == "DOWNTREND" else "neutral"))
    with col2:
        ai_analysis_card("Market Structure", market_structure, "🏗️", None, "neutral")
    with col3:
        ai_analysis_card("Momentum", momentum, "⚡", None,
                         "positive" if "Bullish" in momentum else ("negative" if "Bearish" in momentum else "warning"))

    col1, col2, col3 = st.columns(3)
    with col1:
        ai_analysis_card("Trend Strength", trend_strength, "💪", adx, "positive" if adx > 25 else "warning")
    with col2:
        ai_analysis_card("Volatility", volatility_level, "🌊", None,
                         "positive" if volatility_level == "Low" else ("warning" if volatility_level == "Medium" else "negative"))
    with col3:
        ai_analysis_card("Risk Level", risk_level, "⚠️", None, risk_color)

    st.markdown("---")

    # --- Recommendation ---
    section_header("AI Recommendation", "🎯")

    rec_color = "positive" if signal == "BUY" else ("negative" if signal == "SELL" else "neutral")
    rec_icon = "🟢" if signal == "BUY" else ("🔴" if signal == "SELL" else "⚪")

    col1, col2 = st.columns([2, 1])
    with col1:
        st.markdown(f"""
        <div class="metric-card {rec_color}" style="text-align:center; padding:30px;">
            <div class="metric-icon" style="font-size:2rem;">{rec_icon}</div>
            <div class="metric-label">Recommended Direction</div>
            <div class="metric-value" style="font-size:2rem;">{signal}</div>
            <div style="margin-top:10px; font-size:0.9rem; color:var(--text-muted);">
                Confidence: <b style="color:{COLORS['primary']}">{confidence:.0f}%</b>
                • Probability: <b style="color:{COLORS['info']}">{trade_prob:.0f}%</b>
            </div>
        </div>
        """, unsafe_allow_html=True)
    with col2:
        st.plotly_chart(circular_gauge(confidence, "Confidence", 0, 100, height=200),
                        use_container_width=True)

    st.markdown("---")

    # --- Support/Resistance & TP/SL ---
    section_header("Key Levels", "📐")

    col1, col2, col3, col4 = st.columns(4)
    with col1:
        metric_card("Resistance", fmt_price(resistance), "🔴", "negative")
    with col2:
        metric_card("Support", fmt_price(support), "🟢", "positive")
    with col3:
        metric_card("Expected TP", fmt_price(expected_tp), "🎯", "positive")
    with col4:
        metric_card("Expected SL", fmt_price(expected_sl), "🛑", "negative")

    st.markdown("---")

    # --- AI Reasoning ---
    section_header("AI Reasoning", "💭")

    reasoning_parts = []
    if trend == "UPTREND":
        reasoning_parts.append(f"EMA9 ({fmt_price(ema9)}) is above EMA21 ({fmt_price(ema21)}), indicating an **uptrend**.")
    elif trend == "DOWNTREND":
        reasoning_parts.append(f"EMA9 ({fmt_price(ema9)}) is below EMA21 ({fmt_price(ema21)}), indicating a **downtrend**.")
    else:
        reasoning_parts.append(f"EMA9 and EMA21 are closely aligned, suggesting a **ranging market**.")

    reasoning_parts.append(f"RSI is at {rsi:.1f}, indicating {momentum.lower()} conditions.")
    reasoning_parts.append(f"ADX is at {adx:.1f}, showing {trend_strength.lower()} trend strength.")
    reasoning_parts.append(f"ATR-based volatility is {vol_pct:.3f}%, classified as {volatility_level.lower()}.")
    reasoning_parts.append(f"MACD histogram is {macd_hist:.6f}, suggesting {'bullish' if macd_hist > 0 else 'bearish'} momentum.")

    if signal == "BUY":
        reasoning_parts.append("**Recommendation: BUY** — Trend alignment and momentum support a long entry.")
    elif signal == "SELL":
        reasoning_parts.append("**Recommendation: SELL** — Trend alignment and momentum support a short entry.")
    else:
        reasoning_parts.append("**Recommendation: NEUTRAL** — Mixed signals, wait for clearer setup.")

    for part in reasoning_parts:
        st.markdown(f"• {part}")

    st.markdown("---")

    # --- Historical Similar Trade Win Rate ---
    section_header("Historical Similar Trade Analysis", "🔮")

    open_trades = load_open_trades()
    closed_trades = load_closed_trades()

    # Find similar trades for current signal
    if signal != "NEUTRAL" and close:
        ema_diff_pct = (ema9 - ema21) / close if close else 0
        atr_pct = atr / close if close else 0
        hour_now = datetime.utcnow().hour

        similar = db.find_similar_trades(
            direction=signal, ema_diff_pct=ema_diff_pct, atr_pct=atr_pct,
            hour_of_day=hour_now, k=10, db_path=DB_PATH,
        )

        if similar:
            wins = sum(1 for m in similar if (m.get("pnl") or 0) > 0)
            win_rate = (wins / len(similar) * 100) if similar else 0
            avg_profit = sum(m.get("pnl", 0) or 0 for m in similar) / len(similar)

            col1, col2, col3, col4 = st.columns(4)
            with col1:
                metric_card("Similar Trades Found", str(len(similar)), "🔍", "neutral")
            with col2:
                metric_card("Historical Win Rate", fmt_pct(win_rate), "✅",
                            "positive" if win_rate >= 50 else "negative")
            with col3:
                metric_card("Avg Profit", fmt_pnl(avg_profit), "💰", get_color_class(avg_profit))
            with col4:
                best = max(similar, key=lambda m: m.get("pnl", 0) or 0)
                metric_card("Best Similar Trade", fmt_pnl(best.get("pnl", 0)), "🏆", "positive")
        else:
            notice_box("Not enough closed-trade history yet to find comparable setups (need at least 3 closed trades in this direction).", "info")
    else:
        notice_box("No actionable signal detected — historical analysis requires a BUY or SELL signal.", "info")

    st.markdown("---")

    # --- Future AI Integration Placeholder ---
    section_header("AI Model Integration", "🔌")

    st.info(
        "This page is designed for future integration with an LLM (e.g., ChatGPT) or a local AI model. "
        "The analysis above is currently computed from technical indicators. To connect an AI model:\n\n"
        "1. Add an API client in a new module (e.g., `ai_client.py`)\n"
        "2. Send the indicator snapshot + historical context as a prompt\n"
        "3. Parse the AI response into the same card structure shown above\n\n"
        "The architecture supports this — just replace the heuristic analysis with an AI call."
    )