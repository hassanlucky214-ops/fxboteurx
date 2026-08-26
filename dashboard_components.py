"""
================================================================================
  dashboard_components.py — Reusable UI components for the trading dashboard.

  Provides professional, institutional-grade UI building blocks:
  - Metric cards with icons and color coding
  - Status badges (online/offline/warning)
  - Progress bars
  - Circular gauges (Plotly)
  - Section headers
  - Position cards
  - Notification items
  - Data tables with styling
  - Loading indicators

  All components are designed to work with the CSS theme from
  dashboard_styles.py and degrade gracefully when data is missing.
================================================================================
"""

from typing import Optional, Dict, Any
import streamlit as st
import plotly.graph_objects as go
from dashboard_styles import COLORS, get_color_class


# ============================================================
# METRIC CARDS
# ============================================================

def metric_card(
    label: str,
    value: str,
    icon: str = "📊",
    color_class: str = "neutral",
    delta: str = "",
    help_text: str = "",
) -> None:
    """
    Render a professional metric card with icon, label, value, and optional delta.

    Parameters
    ----------
    label : str       — The metric name (e.g. "Current Balance")
    value : str       — The formatted value (e.g. "$10,000.00")
    icon  : str       — Emoji icon
    color_class : str — "positive", "negative", "neutral", or "warning"
    delta : str       — Optional change indicator (e.g. "+2.5%")
    help_text : str   — Optional tooltip text
    """
    delta_html = f'<div class="metric-delta">{delta}</div>' if delta else ""
    help_attr = f' title="{help_text}"' if help_text else ""
    html = f"""
    <div class="metric-card {color_class}"{help_attr}>
        <div class="metric-icon">{icon}</div>
        <div class="metric-label">{label}</div>
        <div class="metric-value">{value}</div>
        {delta_html}
    </div>
    """
    st.markdown(html, unsafe_allow_html=True)


def metric_card_auto(label: str, value: float, icon: str = "📊",
                     fmt: str = "{:.2f}", prefix: str = "", suffix: str = "",
                     help_text: str = "") -> None:
    """
    Auto-color a metric card based on the sign of the value.
    Green for positive, red for negative, blue for zero.
    """
    color_cls = get_color_class(value)
    formatted = f"{prefix}{fmt.format(value)}{suffix}"
    metric_card(label, formatted, icon, color_cls, help_text=help_text)


def metric_grid(metrics: list, columns: int = 4) -> None:
    """
    Render a grid of metric cards.
    Each item in `metrics` is a dict with keys: label, value, icon, color_class, delta, help.
    """
    cols = st.columns(columns)
    for i, m in enumerate(metrics):
        with cols[i % columns]:
            metric_card(
                label=m.get("label", ""),
                value=m.get("value", "—"),
                icon=m.get("icon", "📊"),
                color_class=m.get("color_class", "neutral"),
                delta=m.get("delta", ""),
                help_text=m.get("help", ""),
            )


# ============================================================
# STATUS BADGES
# ============================================================

def status_badge(text: str, status: str = "online") -> str:
    """
    Return HTML for a status badge.
    status: "online", "offline", "warning", "info"
    """
    return f'<span class="status-badge {status}">{text}</span>'


def status_badge_st(text: str, status: str = "online") -> None:
    """Render a status badge directly in Streamlit."""
    st.markdown(status_badge(text, status), unsafe_allow_html=True)


def status_indicator(label: str, is_ok: bool, ok_text: str = "Connected",
                     bad_text: str = "Disconnected") -> None:
    """Render a labeled status indicator with badge."""
    status = "online" if is_ok else "offline"
    text = ok_text if is_ok else bad_text
    html = f"""
    <div style="display:flex; align-items:center; justify-content:space-between; padding:8px 0;">
        <span style="color: var(--text-muted); font-size:0.85rem;">{label}</span>
        {status_badge(text, status)}
    </div>
    """
    st.markdown(html, unsafe_allow_html=True)


# ============================================================
# PROGRESS BARS
# ============================================================

def progress_bar(label: str, value: float, max_val: float = 100.0,
                 color: str = None, show_pct: bool = True) -> None:
    """
    Render a labeled progress bar.
    value/max_val determines fill width.
    """
    if max_val <= 0:
        pct = 0
    else:
        pct = min(100, (value / max_val) * 100)

    if color is None:
        if pct < 33:
            color = COLORS["success"]
        elif pct < 66:
            color = COLORS["warning"]
        else:
            color = COLORS["danger"]

    pct_text = f"{pct:.1f}%" if show_pct else ""
    html = f"""
    <div style="margin: 8px 0;">
        <div style="display:flex; justify-content:space-between; margin-bottom:4px;">
            <span style="font-size:0.8rem; color: var(--text-muted);">{label}</span>
            <span style="font-size:0.8rem; color: var(--text-primary);">{pct_text}</span>
        </div>
        <div class="progress-bar-container">
            <div class="progress-bar-fill" style="width:{pct}%; background:{color};"></div>
        </div>
    </div>
    """
    st.markdown(html, unsafe_allow_html=True)


# ============================================================
# CIRCULAR GAUGE (Plotly)
# ============================================================

def circular_gauge(
    value: float, title: str, min_val: float = 0, max_val: float = 100,
    threshold_color: bool = True, height: int = 250,
) -> go.Figure:
    """
    Create a Plotly circular gauge chart.
    Auto-colors based on value position in range when threshold_color=True.
    """
    if threshold_color:
        ratio = (value - min_val) / (max_val - min_val) if max_val != min_val else 0
        if ratio < 0.33:
            bar_color = COLORS["success"]
        elif ratio < 0.66:
            bar_color = COLORS["warning"]
        else:
            bar_color = COLORS["danger"]
    else:
        bar_color = COLORS["primary"]

    fig = go.Figure(go.Indicator(
        mode="gauge+number",
        value=value,
        title={"text": title, "font": {"size": 14, "color": "#94a3b8"}},
        number={"font": {"size": 28, "color": "#e2e8f0"}},
        gauge={
            "axis": {"range": [min_val, max_val], "tickcolor": "#475569"},
            "bar": {"color": bar_color, "thickness": 0.3},
            "bgcolor": "rgba(0,0,0,0)",
            "borderwidth": 1,
            "bordercolor": "#1e293b",
            "steps": [
                {"range": [min_val, min_val + (max_val - min_val) / 3], "color": "rgba(16,185,129,0.1)"},
                {"range": [min_val + (max_val - min_val) / 3, min_val + 2 * (max_val - min_val) / 3], "color": "rgba(245,158,11,0.1)"},
                {"range": [min_val + 2 * (max_val - min_val) / 3, max_val], "color": "rgba(239,68,68,0.1)"},
            ],
            "threshold": {
                "line": {"color": "#e2e8f0", "width": 2},
                "thickness": 0.8,
                "value": value,
            },
        },
    ))
    fig.update_layout(
        height=height,
        margin=dict(t=40, b=10, l=20, r=20),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font={"color": "#e2e8f0"},
    )
    return fig


# ============================================================
# SECTION HEADERS
# ============================================================

def section_header(title: str, icon: str = "📊", subtitle: str = "") -> None:
    """Render a professional section header with icon and optional subtitle."""
    subtitle_html = f'<span style="font-size:0.8rem; color:var(--text-muted); margin-left:8px;">{subtitle}</span>' if subtitle else ""
    html = f"""
    <div class="section-header">
        <span class="section-icon">{icon}</span>
        <h3>{title}</h3>
        {subtitle_html}
    </div>
    """
    st.markdown(html, unsafe_allow_html=True)


# ============================================================
# POSITION CARDS
# ============================================================

def position_card(trade: Dict[str, Any], current_price: Optional[float] = None) -> None:
    """
    Render a professional position card for an open trade.
    Shows ticket, direction, symbol, entry, SL, TP, profit, duration, etc.
    """
    direction = trade.get("direction", "BUY")
    card_class = "buy" if direction == "BUY" else "sell"
    dir_icon = "🟢 BUY" if direction == "BUY" else "🔴 SELL"
    dir_color = COLORS["success"] if direction == "BUY" else COLORS["danger"]

    # Calculate floating P/L if current price is available
    entry = trade.get("entry_price", 0) or 0
    if current_price and entry:
        if direction == "BUY":
            floating_pnl = (current_price - entry) * (trade.get("lot_size", 0) or 0) * 100000
        else:
            floating_pnl = (entry - current_price) * (trade.get("lot_size", 0) or 0) * 100000
    else:
        floating_pnl = 0

    pnl_color = COLORS["success"] if floating_pnl >= 0 else COLORS["danger"]

    # Risk-reward ratio
    sl = trade.get("sl_price") or 0
    tp = trade.get("tp_price") or 0
    if sl and tp and entry:
        sl_dist = abs(entry - sl)
        tp_dist = abs(tp - entry)
        rr = f"{tp_dist / sl_dist:.2f}" if sl_dist > 0 else "—"
    else:
        rr = "—"

    html = f"""
    <div class="position-card {card_class}">
        <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:10px;">
            <div>
                <span style="font-weight:700; font-size:1.1rem;">#{trade.get('ticket', '—')}</span>
                <span style="margin-left:8px; color:{dir_color}; font-weight:600;">{dir_icon}</span>
                <span style="margin-left:8px; font-size:1rem;">{trade.get('symbol', '—')}</span>
            </div>
            <div style="text-align:right;">
                <div style="font-size:0.75rem; color:var(--text-muted);">Floating P/L</div>
                <div style="font-size:1.2rem; font-weight:700; color:{pnl_color};">{floating_pnl:+.2f}</div>
            </div>
        </div>
        <div style="display:grid; grid-template-columns: repeat(4, 1fr); gap:8px; font-size:0.8rem;">
            <div><span style="color:var(--text-muted);">Entry:</span> <b>{entry:.5f}</b></div>
            <div><span style="color:var(--text-muted);">Current:</span> <b>{current_price or '—'}</b></div>
            <div><span style="color:var(--text-muted);">SL:</span> <b>{sl:.5f}</b></div>
            <div><span style="color:var(--text-muted);">TP:</span> <b>{tp:.5f}</b></div>
            <div><span style="color:var(--text-muted);">Lots:</span> <b>{trade.get('lot_size', 0):.2f}</b></div>
            <div><span style="color:var(--text-muted);">R/R:</span> <b>{rr}</b></div>
            <div><span style="color:var(--text-muted);">Entry Time:</span> <b>{str(trade.get('entry_time_utc', '—'))[:19]}</b></div>
            <div><span style="color:var(--text-muted);">Status:</span> <b style="color:{COLORS['warning']};">OPEN</b></div>
        </div>
    </div>
    """
    st.markdown(html, unsafe_allow_html=True)


# ============================================================
# NOTIFICATION ITEMS
# ============================================================

def notification_item(notif: Dict[str, Any]) -> None:
    """Render a single notification item."""
    severity = notif.get("severity", "info")
    read = notif.get("read", 0)
    unread_class = "unread" if not read else ""

    icon_map = {
        "success": "✅", "warning": "⚠️", "error": "❌", "info": "ℹ️",
    }
    icon = icon_map.get(severity, "ℹ️")

    html = f"""
    <div class="notification-item {unread_class}">
        <div style="display:flex; align-items:flex-start; gap:10px;">
            <span style="font-size:1.2rem;">{icon}</span>
            <div style="flex:1;">
                <div style="font-weight:600; font-size:0.9rem;">{notif.get('title', '')}</div>
                <div style="font-size:0.8rem; color:var(--text-muted); margin-top:2px;">{notif.get('message', '')}</div>
                <div style="font-size:0.7rem; color:var(--text-muted); margin-top:4px;">{str(notif.get('created_at_utc', ''))[:19]}</div>
            </div>
        </div>
    </div>
    """
    st.markdown(html, unsafe_allow_html=True)


# ============================================================
# LOADING INDICATOR
# ============================================================

def loading_spinner(text: str = "Loading...") -> None:
    """Display a loading indicator with text."""
    html = f"""
    <div style="text-align:center; padding:20px;">
        <div style="display:inline-block; width:30px; height:30px; border:3px solid var(--border-color);
                    border-top-color: var(--color-blue); border-radius:50%;
                    animation: spin 1s linear infinite;"></div>
        <div style="margin-top:10px; color:var(--text-muted); font-size:0.85rem;">{text}</div>
    </div>
    <style>
    @keyframes spin {{ to {{ transform: rotate(360deg); }} }}
    </style>
    """
    st.markdown(html, unsafe_allow_html=True)


# ============================================================
# EMPTY STATE
# ============================================================

def empty_state(icon: str = "📭", message: str = "No data available") -> None:
    """Display a professional empty state message."""
    html = f"""
    <div style="text-align:center; padding:40px; color:var(--text-muted);">
        <div style="font-size:3rem; margin-bottom:10px;">{icon}</div>
        <div style="font-size:0.9rem;">{message}</div>
    </div>
    """
    st.markdown(html, unsafe_allow_html=True)


# ============================================================
# NOTICE BOX
# ============================================================

def notice_box(message: str, notice_type: str = "info", icon: str = None) -> None:
    """
    Display a notice/alert box.
    notice_type: "info", "success", "warning", "error"
    """
    icon_map = {"info": "ℹ️", "success": "✅", "warning": "⚠️", "error": "❌"}
    if icon is None:
        icon = icon_map.get(notice_type, "ℹ️")
    html = f"""
    <div class="notice-box {notice_type}">
        <span style="font-size:1.2rem;">{icon}</span>
        <span>{message}</span>
    </div>
    """
    st.markdown(html, unsafe_allow_html=True)


# ============================================================
# AI ANALYSIS CARD
# ============================================================

def ai_analysis_card(title: str, value: str, icon: str = "🤖",
                     confidence: float = None, color_class: str = "neutral") -> None:
    """Render a card for AI analysis results."""
    confidence_html = ""
    if confidence is not None:
        conf_color = COLORS["success"] if confidence > 60 else (COLORS["warning"] if confidence > 30 else COLORS["danger"])
        confidence_html = f"""
        <div style="margin-top:8px;">
            <div style="font-size:0.7rem; color:var(--text-muted); margin-bottom:2px;">Confidence</div>
            <div class="progress-bar-container" style="height:6px;">
                <div class="progress-bar-fill" style="width:{confidence}%; background:{conf_color};"></div>
            </div>
            <div style="font-size:0.75rem; color:{conf_color}; margin-top:2px;">{confidence:.0f}%</div>
        </div>
        """

    html = f"""
    <div class="metric-card {color_class}" style="margin-bottom:10px;">
        <div style="display:flex; align-items:center; gap:8px; margin-bottom:6px;">
            <span style="font-size:1.2rem;">{icon}</span>
            <span style="font-size:0.75rem; color:var(--text-muted); text-transform:uppercase; letter-spacing:0.05em;">{title}</span>
        </div>
        <div style="font-size:1.1rem; font-weight:600; color:var(--text-primary);">{value}</div>
        {confidence_html}
    </div>
    """
    st.markdown(html, unsafe_allow_html=True)


# ============================================================
# SCANNER ROW
# ============================================================

def scanner_row(symbol: str, trend: str, signal: str, confidence: float,
                spread: float, atr: float, rsi: float) -> None:
    """Render a market scanner row with color-coded signal."""
    if signal == "BUY":
        signal_color = COLORS["success"]
        signal_bg = "rgba(16,185,129,0.15)"
    elif signal == "SELL":
        signal_color = COLORS["danger"]
        signal_bg = "rgba(239,68,68,0.15)"
    else:
        signal_color = COLORS["text_dark_mute"]
        signal_bg = "rgba(148,163,184,0.1)"

    rsi_color = COLORS["success"] if 30 < rsi < 70 else (COLORS["danger"] if rsi >= 70 else COLORS["primary"])

    html = f"""
    <div style="display:grid; grid-template-columns: 1fr 1fr 1fr 1fr 1fr 1fr 1fr; gap:4px; padding:10px 12px;
                border-bottom:1px solid var(--border-color); align-items:center; font-size:0.85rem;">
        <div style="font-weight:700;">{symbol}</div>
        <div style="color:var(--text-muted);">{trend}</div>
        <div style="background:{signal_bg}; color:{signal_color}; padding:2px 8px; border-radius:6px;
                    text-align:center; font-weight:600;">{signal}</div>
        <div style="text-align:center;">{confidence:.0f}%</div>
        <div style="text-align:center;">{spread:.1f}</div>
        <div style="text-align:center;">{atr:.5f}</div>
        <div style="text-align:center; color:{rsi_color};">{rsi:.1f}</div>
    </div>
    """
    st.markdown(html, unsafe_allow_html=True)


# ============================================================
# HEATMAP CELL
# ============================================================

def heatmap_cell(value: float, max_abs: float = 1.0, text: str = "") -> str:
    """Return HTML for a single heatmap cell. Returns string for use in grid."""
    if max_abs == 0:
        intensity = 0
    else:
        intensity = min(1, abs(value) / max_abs)

    if value > 0:
        bg = f"rgba(16, 185, 129, {0.15 + intensity * 0.6})"
        color = "#10b981" if intensity > 0.5 else "#e2e8f0"
    elif value < 0:
        bg = f"rgba(239, 68, 68, {0.15 + intensity * 0.6})"
        color = "#ef4444" if intensity > 0.5 else "#e2e8f0"
    else:
        bg = "rgba(148,163,184,0.05)"
        color = "#94a3b8"

    display = text if text else f"{value:+.2f}" if value != 0 else "—"
    return f'<div class="heatmap-cell" style="background:{bg}; color:{color};">{display}</div>'