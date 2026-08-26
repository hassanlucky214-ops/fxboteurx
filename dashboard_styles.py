"""
================================================================================
  dashboard_styles.py — Professional CSS theming for the trading dashboard.

  Provides a comprehensive dark/light theme system with:
  - Institutional color palette (Bloomberg/TradingView inspired)
  - Modern metric cards with icons and color coding
  - Status badges, progress bars, circular gauges
  - Smooth animations and transitions
  - Professional typography
  - Responsive layout helpers

  Usage:
      from dashboard_styles import inject_theme, COLORS
      inject_theme(theme='dark')
================================================================================
"""

import streamlit as st

# ============================================================
# COLOR PALETTE — Institutional trading terminal colors
# ============================================================

COLORS = {
    # Primary brand colors
    "bg_dark":        "#0a0e17",
    "bg_dark_card":   "#111827",
    "bg_dark_hover":  "#1a2332",
    "bg_light":       "#f8fafc",
    "bg_light_card":  "#ffffff",
    "bg_light_hover":"#f1f5f9",

    # Accent colors
    "primary":        "#3b82f6",   # Blue — neutral/info
    "success":        "#10b981",   # Green — positive
    "danger":         "#ef4444",   # Red — negative
    "warning":        "#f59e0b",   # Amber — caution
    "info":           "#06b6d4",   # Cyan — info
    "purple":         "#8b5cf6",   # Purple — AI/special

    # Text colors
    "text_dark":      "#e2e8f0",
    "text_dark_mute": "#94a3b8",
    "text_light":     "#1e293b",
    "text_light_mute":"#64748b",

    # Border colors
    "border_dark":    "#1e293b",
    "border_light":   "#e2e8f0",
}

# ============================================================
# CSS THEME — Dark mode (default) and Light mode
# ============================================================

DARK_THEME_CSS = """
<style>
/* ===== ROOT VARIABLES ===== */
:root {
    --bg-main: #0a0e17;
    --bg-card: #111827;
    --bg-hover: #1a2332;
    --text-primary: #e2e8f0;
    --text-muted: #94a3b8;
    --border-color: #1e293b;
    --color-green: #10b981;
    --color-red: #ef4444;
    --color-blue: #3b82f6;
    --color-amber: #f59e0b;
    --color-cyan: #06b6d4;
    --color-purple: #8b5cf6;
}

/* ===== GLOBAL BACKGROUND ===== */
.stApp {
    background: linear-gradient(180deg, #0a0e17 0%, #0d1117 100%);
    color: var(--text-primary);
}

/* ===== SIDEBAR ===== */
[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #0d1117 0%, #111827 100%);
    border-right: 1px solid var(--border-color);
}

[data-testid="stSidebar"] > div:first-child {
    padding-top: 1rem;
}

/* Sidebar nav items */
[data-testid="stSidebar"] [data-testid="stPageLink"] {
    border-radius: 8px;
    margin: 2px 8px;
    transition: all 0.2s ease;
}

[data-testid="stSidebar"] [data-testid="stPageLink"]:hover {
    background: rgba(59, 130, 246, 0.1);
}

/* ===== METRIC CARDS ===== */
.metric-card {
    background: linear-gradient(135deg, #111827 0%, #1a2332 100%);
    border: 1px solid var(--border-color);
    border-radius: 12px;
    padding: 16px 20px;
    transition: all 0.3s ease;
    position: relative;
    overflow: hidden;
}

.metric-card::before {
    content: '';
    position: absolute;
    top: 0;
    left: 0;
    right: 0;
    height: 3px;
    border-radius: 12px 12px 0 0;
}

.metric-card.positive::before { background: var(--color-green); }
.metric-card.negative::before { background: var(--color-red); }
.metric-card.neutral::before  { background: var(--color-blue); }
.metric-card.warning::before  { background: var(--color-amber); }

.metric-card:hover {
    transform: translateY(-2px);
    box-shadow: 0 8px 25px rgba(0, 0, 0, 0.3);
    border-color: var(--color-blue);
}

.metric-card .metric-icon {
    font-size: 1.5rem;
    margin-bottom: 8px;
}

.metric-card .metric-label {
    font-size: 0.75rem;
    color: var(--text-muted);
    text-transform: uppercase;
    letter-spacing: 0.05em;
    margin-bottom: 4px;
}

.metric-card .metric-value {
    font-size: 1.5rem;
    font-weight: 700;
    color: var(--text-primary);
}

.metric-card .metric-delta {
    font-size: 0.8rem;
    margin-top: 4px;
}

.metric-card.positive .metric-value { color: var(--color-green); }
.metric-card.negative .metric-value { color: var(--color-red); }
.metric-card.neutral .metric-value  { color: var(--color-blue); }

/* ===== STATUS BADGES ===== */
.status-badge {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    padding: 4px 12px;
    border-radius: 20px;
    font-size: 0.75rem;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.03em;
}

.status-badge.online {
    background: rgba(16, 185, 129, 0.15);
    color: var(--color-green);
    border: 1px solid rgba(16, 185, 129, 0.3);
}

.status-badge.offline {
    background: rgba(239, 68, 68, 0.15);
    color: var(--color-red);
    border: 1px solid rgba(239, 68, 68, 0.3);
}

.status-badge.warning {
    background: rgba(245, 158, 11, 0.15);
    color: var(--color-amber);
    border: 1px solid rgba(245, 158, 11, 0.3);
}

.status-badge.info {
    background: rgba(59, 130, 246, 0.15);
    color: var(--color-blue);
    border: 1px solid rgba(59, 130, 246, 0.3);
}

/* Pulse animation for live status */
.status-badge.online::before {
    content: '';
    width: 8px;
    height: 8px;
    border-radius: 50%;
    background: var(--color-green);
    animation: pulse 2s infinite;
}

@keyframes pulse {
    0%, 100% { opacity: 1; }
    50% { opacity: 0.4; }
}

/* ===== PROGRESS BARS ===== */
.progress-bar-container {
    background: var(--bg-hover);
    border-radius: 8px;
    height: 8px;
    overflow: hidden;
    margin: 4px 0;
}

.progress-bar-fill {
    height: 100%;
    border-radius: 8px;
    transition: width 0.5s ease;
}

/* ===== SECTION HEADERS ===== */
.section-header {
    display: flex;
    align-items: center;
    gap: 10px;
    margin: 20px 0 12px 0;
    padding-bottom: 8px;
    border-bottom: 1px solid var(--border-color);
}

.section-header h2, .section-header h3 {
    margin: 0;
    color: var(--text-primary);
}

.section-header .section-icon {
    font-size: 1.3rem;
}

/* ===== DATA TABLES ===== */
.dataframe {
    border-radius: 8px;
    overflow: hidden;
}

.dataframe th {
    background: var(--bg-hover) !important;
    color: var(--text-muted) !important;
    text-transform: uppercase;
    font-size: 0.75rem;
    letter-spacing: 0.03em;
}

.dataframe td {
    color: var(--text-primary) !important;
}

/* ===== STREAMLIT NATIVE OVERRIDES ===== */
/* Metric containers */
[data-testid="stMetric"] {
    background: var(--bg-card);
    border: 1px solid var(--border-color);
    border-radius: 10px;
    padding: 12px 16px;
}

/* Buttons */
.stButton > button {
    border-radius: 8px;
    font-weight: 600;
    transition: all 0.2s ease;
}

.stButton > button:hover {
    transform: translateY(-1px);
    box-shadow: 0 4px 12px rgba(0, 0, 0, 0.2);
}

/* Select boxes */
[data-testid="stSelectbox"] > div > div {
    border-radius: 8px;
    border-color: var(--border-color);
}

/* Tabs */
.stTabs [data-baseweb="tab-list"] {
    gap: 4px;
}

.stTabs [data-baseweb="tab"] {
    border-radius: 8px 8px 0 0;
    padding: 8px 16px;
    background: var(--bg-card);
}

/* Dividers */
hr {
    border-color: var(--border-color) !important;
    margin: 16px 0 !important;
}

/* Expander */
.streamlit-expander {
    border: 1px solid var(--border-color);
    border-radius: 10px;
    overflow: hidden;
}

/* ===== ANIMATIONS ===== */
@keyframes fadeIn {
    from { opacity: 0; transform: translateY(10px); }
    to { opacity: 1; transform: translateY(0); }
}

.fade-in {
    animation: fadeIn 0.4s ease;
}

/* ===== SCROLLBAR ===== */
::-webkit-scrollbar {
    width: 8px;
    height: 8px;
}

::-webkit-scrollbar-track {
    background: var(--bg-main);
}

::-webkit-scrollbar-thumb {
    background: var(--border-color);
    border-radius: 4px;
}

::-webkit-scrollbar-thumb:hover {
    background: var(--text-muted);
}

/* ===== POSITION CARDS ===== */
.position-card {
    background: var(--bg-card);
    border: 1px solid var(--border-color);
    border-radius: 12px;
    padding: 16px;
    margin-bottom: 12px;
    transition: all 0.3s ease;
}

.position-card:hover {
    border-color: var(--color-blue);
    box-shadow: 0 4px 20px rgba(59, 130, 246, 0.1);
}

.position-card.buy {
    border-left: 4px solid var(--color-green);
}

.position-card.sell {
    border-left: 4px solid var(--color-red);
}

/* ===== NOTIFICATION ITEMS ===== */
.notification-item {
    background: var(--bg-card);
    border: 1px solid var(--border-color);
    border-radius: 8px;
    padding: 12px 16px;
    margin-bottom: 8px;
    transition: all 0.2s ease;
}

.notification-item:hover {
    background: var(--bg-hover);
}

.notification-item.unread {
    border-left: 3px solid var(--color-blue);
}

/* ===== GAUGE CIRCLES ===== */
.gauge-circle {
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
}

/* ===== HEATMAP CELLS ===== */
.heatmap-cell {
    border-radius: 4px;
    padding: 8px;
    text-align: center;
    font-size: 0.75rem;
    font-weight: 600;
    transition: all 0.2s ease;
}

.heatmap-cell:hover {
    transform: scale(1.1);
    z-index: 10;
}

/* ===== MAIN CONTENT PADDING ===== */
.main .block-container {
    padding-top: 1.5rem;
    max-width: 1400px;
}

/* ===== TITLE STYLING ===== */
h1 {
    background: linear-gradient(135deg, #3b82f6, #06b6d4);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    background-clip: text;
}

/* ===== ALERT/NOTICE BOXES ===== */
.notice-box {
    border-radius: 10px;
    padding: 12px 16px;
    margin: 8px 0;
    display: flex;
    align-items: center;
    gap: 10px;
}

.notice-box.info {
    background: rgba(59, 130, 246, 0.1);
    border: 1px solid rgba(59, 130, 246, 0.3);
}

.notice-box.success {
    background: rgba(16, 185, 129, 0.1);
    border: 1px solid rgba(16, 185, 129, 0.3);
}

.notice-box.warning {
    background: rgba(245, 158, 11, 0.1);
    border: 1px solid rgba(245, 158, 11, 0.3);
}

.notice-box.error {
    background: rgba(239, 68, 68, 0.1);
    border: 1px solid rgba(239, 68, 68, 0.3);
}
</style>
"""

LIGHT_THEME_CSS = """
<style>
:root {
    --bg-main: #f8fafc;
    --bg-card: #ffffff;
    --bg-hover: #f1f5f9;
    --text-primary: #1e293b;
    --text-muted: #64748b;
    --border-color: #e2e8f0;
    --color-green: #10b981;
    --color-red: #ef4444;
    --color-blue: #3b82f6;
    --color-amber: #f59e0b;
    --color-cyan: #06b6d4;
    --color-purple: #8b5cf6;
}

.stApp {
    background: #f8fafc;
    color: var(--text-primary);
}

[data-testid="stSidebar"] {
    background: #ffffff;
    border-right: 1px solid var(--border-color);
}

.metric-card {
    background: #ffffff;
    border: 1px solid var(--border-color);
    border-radius: 12px;
    padding: 16px 20px;
    box-shadow: 0 1px 3px rgba(0,0,0,0.05);
}

.metric-card.positive::before { background: var(--color-green); }
.metric-card.negative::before { background: var(--color-red); }
.metric-card.neutral::before  { background: var(--color-blue); }

.metric-card .metric-label {
    color: var(--text-muted);
}

.metric-card.positive .metric-value { color: var(--color-green); }
.metric-card.negative .metric-value { color: var(--color-red); }
.metric-card.neutral .metric-value  { color: var(--color-blue); }

.position-card {
    background: #ffffff;
    border: 1px solid var(--border-color);
    border-radius: 12px;
    padding: 16px;
    box-shadow: 0 1px 3px rgba(0,0,0,0.05);
}

.position-card.buy { border-left: 4px solid var(--color-green); }
.position-card.sell { border-left: 4px solid var(--color-red); }

.notification-item {
    background: #ffffff;
    border: 1px solid var(--border-color);
    border-radius: 8px;
    padding: 12px 16px;
}

h1 {
    background: linear-gradient(135deg, #3b82f6, #06b6d4);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    background-clip: text;
}

[data-testid="stMetric"] {
    background: #ffffff;
    border: 1px solid var(--border-color);
    border-radius: 10px;
    padding: 12px 16px;
    box-shadow: 0 1px 3px rgba(0,0,0,0.05);
}
</style>
"""


def inject_theme(theme: str = "dark") -> None:
    """
    Inject the CSS theme into the Streamlit app.
    Call this once at the top of the main dashboard file.
    """
    css = DARK_THEME_CSS if theme == "dark" else LIGHT_THEME_CSS
    st.markdown(css, unsafe_allow_html=True)


def get_color(value: float, positive_color: str = None, negative_color: str = None) -> str:
    """Return a color string based on whether a value is positive or negative."""
    if positive_color is None:
        positive_color = COLORS["success"]
    if negative_color is None:
        negative_color = COLORS["danger"]
    return positive_color if value >= 0 else negative_color


def get_color_class(value: float) -> str:
    """Return a CSS class name based on value sign."""
    if value > 0:
        return "positive"
    elif value < 0:
        return "negative"
    else:
        return "neutral"