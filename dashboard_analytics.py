"""
================================================================================
  dashboard_analytics.py — Performance analytics and chart generation.

  Provides functions to compute and visualize trading performance:
  - Balance & equity curves
  - Drawdown curve
  - Daily/weekly/monthly profit breakdowns
  - Profit distribution
  - Win rate trend
  - Profit by hour, day, symbol, direction
  - Profit calendar heatmap
  - Monthly/yearly returns
  - Expectancy curve

  All charts use Plotly for interactive, professional visualizations.
================================================================================
"""

from typing import List, Dict, Any, Optional, Tuple
from datetime import datetime, timedelta
import pandas as pd
import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import plotly.express as px

from dashboard_styles import COLORS

# ============================================================
# CHART THEME — consistent dark styling for all Plotly charts
# ============================================================

CHART_LAYOUT = dict(
    paper_bgcolor="rgba(0,0,0,0)",
    plot_bgcolor="rgba(0,0,0,0)",
    font=dict(color="#e2e8f0", size=12),
    margin=dict(t=40, b=20, l=20, r=20),
    hovermode="x unified",
    hoverlabel=dict(bgcolor="#1a2332", bordercolor="#3b82f6", font=dict(color="#e2e8f0")),
    legend=dict(orientation="h", y=-0.15, font=dict(size=11)),
    xaxis=dict(gridcolor="#1e293b", zerolinecolor="#1e293b"),
    yaxis=dict(gridcolor="#1e293b", zerolinecolor="#1e293b"),
)


def _apply_theme(fig: go.Figure, height: int = 400) -> go.Figure:
    """Apply the standard dark theme to a Plotly figure."""
    fig.update_layout(**CHART_LAYOUT, height=height)
    return fig


# ============================================================
# DATA PREPARATION
# ============================================================

def prepare_trade_data(closed_trades: List[Dict[str, Any]]) -> pd.DataFrame:
    """Convert closed trades list to a clean DataFrame with parsed dates."""
    if not closed_trades:
        return pd.DataFrame()
    df = pd.DataFrame(closed_trades)
    for col in ["entry_time_utc", "exit_time_utc"]:
        if col in df.columns:
            df[col] = pd.to_datetime(df[col], errors="coerce")
    if "pnl" in df.columns:
        df["pnl"] = df["pnl"].fillna(0)
    return df


# ============================================================
# BALANCE & EQUITY CURVES
# ============================================================

def balance_equity_curve(closed_trades: List[Dict[str, Any]],
                          starting_balance: float = 10000.0) -> go.Figure:
    """Create balance and equity curve chart."""
    df = prepare_trade_data(closed_trades)
    if df.empty:
        fig = go.Figure()
        fig.add_annotation(text="No trade data available", xref="paper", yref="paper",
                          x=0.5, y=0.5, showarrow=False, font=dict(size=16, color="#94a3b8"))
        return _apply_theme(fig)

    df = df.sort_values("exit_time_utc")
    df["cumulative_pnl"] = df["pnl"].cumsum()
    df["balance"] = starting_balance + df["cumulative_pnl"]

    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=df["exit_time_utc"], y=df["balance"],
        mode="lines", name="Balance",
        line=dict(color=COLORS["primary"], width=2),
        fill="tozeroy", fillcolor="rgba(59,130,246,0.05)",
    ))
    fig.add_trace(go.Scatter(
        x=df["exit_time_utc"], y=df["cumulative_pnl"] + starting_balance,
        mode="lines", name="Equity",
        line=dict(color=COLORS["info"], width=1.5, dash="dot"),
    ))
    fig.update_layout(title="Balance & Equity Curve", xaxis_title="Date", yaxis_title="Value")
    return _apply_theme(fig)


# ============================================================
# DRAWDOWN CURVE
# ============================================================

def drawdown_curve(closed_trades: List[Dict[str, Any]],
                   starting_balance: float = 10000.0) -> go.Figure:
    """Create drawdown curve chart."""
    df = prepare_trade_data(closed_trades)
    if df.empty:
        fig = go.Figure()
        fig.add_annotation(text="No trade data available", xref="paper", yref="paper",
                          x=0.5, y=0.5, showarrow=False, font=dict(size=16, color="#94a3b8"))
        return _apply_theme(fig)

    df = df.sort_values("exit_time_utc")
    df["cumulative_pnl"] = df["pnl"].cumsum()
    df["balance"] = starting_balance + df["cumulative_pnl"]
    df["peak"] = df["balance"].cummax()
    df["drawdown"] = df["balance"] - df["peak"]
    df["drawdown_pct"] = (df["drawdown"] / df["peak"]) * 100

    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=df["exit_time_utc"], y=df["drawdown_pct"],
        mode="lines", name="Drawdown %",
        line=dict(color=COLORS["danger"], width=2),
        fill="tozeroy", fillcolor="rgba(239,68,68,0.1)",
    ))
    fig.update_layout(title="Drawdown Curve", xaxis_title="Date", yaxis_title="Drawdown %")
    return _apply_theme(fig)


# ============================================================
# DAILY / WEEKLY / MONTHLY PROFIT
# ============================================================

def daily_profit_chart(closed_trades: List[Dict[str, Any]]) -> go.Figure:
    """Daily profit bar chart."""
    df = prepare_trade_data(closed_trades)
    if df.empty:
        fig = go.Figure()
        fig.add_annotation(text="No trade data available", xref="paper", yref="paper",
                          x=0.5, y=0.5, showarrow=False, font=dict(size=16, color="#94a3b8"))
        return _apply_theme(fig)

    df["date"] = df["exit_time_utc"].dt.date
    daily = df.groupby("date")["pnl"].sum().reset_index()

    colors = [COLORS["success"] if p > 0 else COLORS["danger"] for p in daily["pnl"]]

    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=daily["date"], y=daily["pnl"],
        marker_color=colors, name="Daily P/L",
    ))
    fig.update_layout(title="Daily Profit/Loss", xaxis_title="Date", yaxis_title="P/L")
    return _apply_theme(fig)


def weekly_profit_chart(closed_trades: List[Dict[str, Any]]) -> go.Figure:
    """Weekly profit bar chart."""
    df = prepare_trade_data(closed_trades)
    if df.empty:
        fig = go.Figure()
        fig.add_annotation(text="No trade data available", xref="paper", yref="paper",
                          x=0.5, y=0.5, showarrow=False, font=dict(size=16, color="#94a3b8"))
        return _apply_theme(fig)

    df["week"] = df["exit_time_utc"].dt.to_period("W").astype(str)
    weekly = df.groupby("week")["pnl"].sum().reset_index()

    colors = [COLORS["success"] if p > 0 else COLORS["danger"] for p in weekly["pnl"]]

    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=weekly["week"], y=weekly["pnl"],
        marker_color=colors, name="Weekly P/L",
    ))
    fig.update_layout(title="Weekly Profit/Loss", xaxis_title="Week", yaxis_title="P/L")
    return _apply_theme(fig)


def monthly_profit_chart(closed_trades: List[Dict[str, Any]]) -> go.Figure:
    """Monthly profit bar chart."""
    df = prepare_trade_data(closed_trades)
    if df.empty:
        fig = go.Figure()
        fig.add_annotation(text="No trade data available", xref="paper", yref="paper",
                          x=0.5, y=0.5, showarrow=False, font=dict(size=16, color="#94a3b8"))
        return _apply_theme(fig)

    df["month"] = df["exit_time_utc"].dt.to_period("M").astype(str)
    monthly = df.groupby("month")["pnl"].sum().reset_index()

    colors = [COLORS["success"] if p > 0 else COLORS["danger"] for p in monthly["pnl"]]

    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=monthly["month"], y=monthly["pnl"],
        marker_color=colors, name="Monthly P/L",
    ))
    fig.update_layout(title="Monthly Profit/Loss", xaxis_title="Month", yaxis_title="P/L")
    return _apply_theme(fig)


# ============================================================
# PROFIT DISTRIBUTION
# ============================================================

def profit_distribution(closed_trades: List[Dict[str, Any]]) -> go.Figure:
    """Histogram of trade P/L distribution."""
    df = prepare_trade_data(closed_trades)
    if df.empty:
        fig = go.Figure()
        fig.add_annotation(text="No trade data available", xref="paper", yref="paper",
                          x=0.5, y=0.5, showarrow=False, font=dict(size=16, color="#94a3b8"))
        return _apply_theme(fig)

    fig = go.Figure()
    fig.add_trace(go.Histogram(
        x=df["pnl"], nbinsx=30, name="P/L Distribution",
        marker_color=COLORS["primary"],
        marker_line_color=COLORS["info"], marker_line_width=1,
    ))
    fig.update_layout(title="Profit Distribution", xaxis_title="P/L", yaxis_title="Count")
    return _apply_theme(fig)


# ============================================================
# WIN RATE TREND
# ============================================================

def win_rate_trend(closed_trades: List[Dict[str, Any]], window: int = 10) -> go.Figure:
    """Rolling win rate trend chart."""
    df = prepare_trade_data(closed_trades)
    if df.empty or len(df) < 2:
        fig = go.Figure()
        fig.add_annotation(text="Not enough trades for win rate trend", xref="paper", yref="paper",
                          x=0.5, y=0.5, showarrow=False, font=dict(size=16, color="#94a3b8"))
        return _apply_theme(fig)

    df = df.sort_values("exit_time_utc")
    df["is_win"] = (df["pnl"] > 0).astype(int)
    df["rolling_win_rate"] = df["is_win"].rolling(window=window, min_periods=1).mean() * 100

    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=df["exit_time_utc"], y=df["rolling_win_rate"],
        mode="lines", name=f"Win Rate ({window}-trade rolling)",
        line=dict(color=COLORS["success"], width=2),
    ))
    fig.add_hline(y=50, line_dash="dash", line_color=COLORS["text_dark_mute"],
                  annotation_text="50% baseline")
    fig.update_layout(title="Win Rate Trend", xaxis_title="Date", yaxis_title="Win Rate %")
    return _apply_theme(fig)


# ============================================================
# PROFIT BY HOUR / DAY / SYMBOL / DIRECTION
# ============================================================

def profit_by_hour(closed_trades: List[Dict[str, Any]]) -> go.Figure:
    """Profit by hour of day."""
    df = prepare_trade_data(closed_trades)
    if df.empty:
        fig = go.Figure()
        fig.add_annotation(text="No trade data available", xref="paper", yref="paper",
                          x=0.5, y=0.5, showarrow=False, font=dict(size=16, color="#94a3b8"))
        return _apply_theme(fig)

    df["hour"] = df["entry_time_utc"].dt.hour
    hourly = df.groupby("hour")["pnl"].sum().reset_index()

    colors = [COLORS["success"] if p > 0 else COLORS["danger"] for p in hourly["pnl"]]

    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=hourly["hour"], y=hourly["pnl"],
        marker_color=colors, name="P/L by Hour",
    ))
    fig.update_layout(title="Profit by Hour of Day (UTC)", xaxis_title="Hour", yaxis_title="P/L")
    return _apply_theme(fig)


def profit_by_day(closed_trades: List[Dict[str, Any]]) -> go.Figure:
    """Profit by day of week."""
    df = prepare_trade_data(closed_trades)
    if df.empty:
        fig = go.Figure()
        fig.add_annotation(text="No trade data available", xref="paper", yref="paper",
                          x=0.5, y=0.5, showarrow=False, font=dict(size=16, color="#94a3b8"))
        return _apply_theme(fig)

    day_names = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    df["day"] = df["entry_time_utc"].dt.dayofweek
    daily = df.groupby("day")["pnl"].sum().reset_index()
    daily["day_name"] = daily["day"].map(lambda x: day_names[x] if x < 7 else "?")

    colors = [COLORS["success"] if p > 0 else COLORS["danger"] for p in daily["pnl"]]

    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=daily["day_name"], y=daily["pnl"],
        marker_color=colors, name="P/L by Day",
    ))
    fig.update_layout(title="Profit by Day of Week", xaxis_title="Day", yaxis_title="P/L")
    return _apply_theme(fig)


def profit_by_symbol(closed_trades: List[Dict[str, Any]]) -> go.Figure:
    """Profit by symbol."""
    df = prepare_trade_data(closed_trades)
    if df.empty:
        fig = go.Figure()
        fig.add_annotation(text="No trade data available", xref="paper", yref="paper",
                          x=0.5, y=0.5, showarrow=False, font=dict(size=16, color="#94a3b8"))
        return _apply_theme(fig)

    by_symbol = df.groupby("symbol")["pnl"].sum().sort_values(ascending=False).reset_index()
    colors = [COLORS["success"] if p > 0 else COLORS["danger"] for p in by_symbol["pnl"]]

    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=by_symbol["symbol"], y=by_symbol["pnl"],
        marker_color=colors, name="P/L by Symbol",
    ))
    fig.update_layout(title="Profit by Symbol", xaxis_title="Symbol", yaxis_title="P/L")
    return _apply_theme(fig)


def profit_by_direction(closed_trades: List[Dict[str, Any]]) -> go.Figure:
    """Profit by direction (BUY/SELL)."""
    df = prepare_trade_data(closed_trades)
    if df.empty:
        fig = go.Figure()
        fig.add_annotation(text="No trade data available", xref="paper", yref="paper",
                          x=0.5, y=0.5, showarrow=False, font=dict(size=16, color="#94a3b8"))
        return _apply_theme(fig)

    by_dir = df.groupby("direction")["pnl"].sum().reset_index()
    colors = [COLORS["success"] if d == "BUY" else COLORS["danger"] for d in by_dir["direction"]]

    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=by_dir["direction"], y=by_dir["pnl"],
        marker_color=colors, name="P/L by Direction",
    ))
    fig.update_layout(title="Profit by Direction", xaxis_title="Direction", yaxis_title="P/L")
    return _apply_theme(fig)


# ============================================================
# PROFIT CALENDAR HEATMAP
# ============================================================

def profit_calendar_heatmap(closed_trades: List[Dict[str, Any]]) -> go.Figure:
    """Calendar heatmap of daily P/L."""
    df = prepare_trade_data(closed_trades)
    if df.empty:
        fig = go.Figure()
        fig.add_annotation(text="No trade data available", xref="paper", yref="paper",
                          x=0.5, y=0.5, showarrow=False, font=dict(size=16, color="#94a3b8"))
        return _apply_theme(fig)

    df["date"] = df["exit_time_utc"].dt.date
    daily = df.groupby("date")["pnl"].sum().reset_index()
    daily["date"] = pd.to_datetime(daily["date"])

    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=daily["date"], y=daily["pnl"],
        mode="markers",
        marker=dict(
            size=abs(daily["pnl"]) * 20 + 10,
            color=[COLORS["success"] if p > 0 else COLORS["danger"] for p in daily["pnl"]],
            opacity=0.7,
            line=dict(width=1, color="rgba(255,255,255,0.2)"),
        ),
        text=[f"{d.strftime('%Y-%m-%d')}: {p:+.2f}" for d, p in zip(daily["date"], daily["pnl"])],
        name="Daily P/L",
    ))
    fig.update_layout(
        title="Profit Calendar Heatmap",
        xaxis_title="Date", yaxis_title="P/L",
    )
    return _apply_theme(fig)


# ============================================================
# MONTHLY RETURNS TABLE
# ============================================================

def monthly_returns_table(closed_trades: List[Dict[str, Any]]) -> pd.DataFrame:
    """Compute monthly returns as a DataFrame."""
    df = prepare_trade_data(closed_trades)
    if df.empty:
        return pd.DataFrame()

    df["year"] = df["exit_time_utc"].dt.year
    df["month"] = df["exit_time_utc"].dt.month
    monthly = df.groupby(["year", "month"])["pnl"].agg(["sum", "count"]).reset_index()
    monthly.columns = ["Year", "Month", "P/L", "Trades"]
    month_names = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
                    "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    monthly["Month"] = monthly["Month"].map(lambda x: month_names[x-1] if 1 <= x <= 12 else "?")
    return monthly


# ============================================================
# EXPECTANCY CURVE
# ============================================================

def expectancy_curve(closed_trades: List[Dict[str, Any]], window: int = 20) -> go.Figure:
    """Rolling expectancy curve."""
    df = prepare_trade_data(closed_trades)
    if df.empty or len(df) < 2:
        fig = go.Figure()
        fig.add_annotation(text="Not enough trades for expectancy curve", xref="paper", yref="paper",
                          x=0.5, y=0.5, showarrow=False, font=dict(size=16, color="#94a3b8"))
        return _apply_theme(fig)

    df = df.sort_values("exit_time_utc")
    df["rolling_expectancy"] = df["pnl"].rolling(window=window, min_periods=1).mean()

    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=df["exit_time_utc"], y=df["rolling_expectancy"],
        mode="lines", name=f"Expectancy ({window}-trade rolling)",
        line=dict(color=COLORS["purple"], width=2),
        fill="tozeroy", fillcolor="rgba(139,92,246,0.05)",
    ))
    fig.add_hline(y=0, line_dash="dash", line_color=COLORS["text_dark_mute"])
    fig.update_layout(title="Expectancy Curve", xaxis_title="Date", yaxis_title="Expectancy")
    return _apply_theme(fig)


# ============================================================
# PRICE CHART WITH TRADE MARKERS
# ============================================================

def price_chart_with_trades(
    price_df: pd.DataFrame, trades: List[Dict[str, Any]], symbol: str,
) -> go.Figure:
    """
    Create a candlestick or line chart with trade entry/exit markers.
    """
    fig = go.Figure()

    if price_df is not None and not price_df.empty:
        # Candlestick chart
        fig.add_trace(go.Candlestick(
            x=price_df["time"],
            open=price_df["open"], high=price_df["high"],
            low=price_df["low"], close=price_df["close"],
            name=symbol, increasing_line_color=COLORS["success"],
            decreasing_line_color=COLORS["danger"],
        ))
    else:
        # Fallback: just plot trade entry/exit points
        for t in trades:
            if t.get("symbol") != symbol:
                continue
            entry_time = pd.to_datetime(t.get("entry_time_utc"))
            exit_time = pd.to_datetime(t.get("exit_time_utc")) if t.get("exit_time_utc") else None
            fig.add_trace(go.Scatter(
                x=[entry_time], y=[t.get("entry_price")],
                mode="markers", marker=dict(size=10, color=COLORS["primary"]),
                name=f"#{t.get('ticket')} Entry",
            ))
            if exit_time and t.get("exit_price"):
                fig.add_trace(go.Scatter(
                    x=[exit_time], y=[t.get("exit_price")],
                    mode="markers", marker=dict(size=10, color=COLORS["warning"]),
                    name=f"#{t.get('ticket')} Exit",
                ))

    # Add trade markers on top of price
    for t in trades:
        if t.get("symbol") != symbol:
            continue
        entry_time = pd.to_datetime(t.get("entry_time_utc"))
        pnl = t.get("pnl", 0) or 0
        is_open = t.get("status") == "OPEN"

        # Entry marker
        marker_color = COLORS["success"] if t.get("direction") == "BUY" else COLORS["danger"]
        fig.add_trace(go.Scatter(
            x=[entry_time], y=[t.get("entry_price")],
            mode="markers", marker=dict(size=12, color=marker_color, symbol="triangle-up"),
            name=f"#{t.get('ticket')} {t.get('direction')}",
            showlegend=False,
        ))

        # Exit marker
        if not is_open and t.get("exit_time_utc") and t.get("exit_price"):
            exit_time = pd.to_datetime(t.get("exit_time_utc"))
            exit_color = COLORS["success"] if pnl > 0 else COLORS["danger"]
            fig.add_trace(go.Scatter(
                x=[exit_time], y=[t.get("exit_price")],
                mode="markers", marker=dict(size=12, color=exit_color, symbol="x"),
                name=f"#{t.get('ticket')} Exit",
                showlegend=False,
            ))

    fig.update_layout(
        title=f"{symbol} — Price Chart with Trade Markers",
        xaxis_title="Time", yaxis_title="Price",
        xaxis_rangeslider_visible=False,
    )
    return _apply_theme(fig, height=500)


# ============================================================
# TRADE REPLAY CHART
# ============================================================

def trade_replay_chart(
    price_df: pd.DataFrame, trade: Dict[str, Any],
) -> go.Figure:
    """
    Create a chart for replaying a single trade candle by candle.
    Shows entry, exit, SL, TP markers on the price chart.
    """
    fig = go.Figure()

    if price_df is not None and not price_df.empty:
        fig.add_trace(go.Candlestick(
            x=price_df["time"],
            open=price_df["open"], high=price_df["high"],
            low=price_df["low"], close=price_df["close"],
            name="Price", increasing_line_color=COLORS["success"],
            decreasing_line_color=COLORS["danger"],
        ))

    entry_time = pd.to_datetime(trade.get("entry_time_utc"))
    entry_price = trade.get("entry_price", 0)
    sl = trade.get("sl_price")
    tp = trade.get("tp_price")
    direction = trade.get("direction", "BUY")

    # Entry line
    fig.add_hline(y=entry_price, line_dash="dot", line_color=COLORS["primary"],
                  annotation_text=f"Entry: {entry_price:.5f}")

    # SL line
    if sl:
        fig.add_hline(y=sl, line_dash="dash", line_color=COLORS["danger"],
                      annotation_text=f"SL: {sl:.5f}")

    # TP line
    if tp:
        fig.add_hline(y=tp, line_dash="dash", line_color=COLORS["success"],
                      annotation_text=f"TP: {tp:.5f}")

    # Entry marker
    fig.add_trace(go.Scatter(
        x=[entry_time], y=[entry_price],
        mode="markers", marker=dict(size=15, color=COLORS["primary"], symbol="triangle-up" if direction == "BUY" else "triangle-down"),
        name=f"Entry ({direction})",
    ))

    # Exit marker
    if trade.get("exit_time_utc") and trade.get("exit_price"):
        exit_time = pd.to_datetime(trade.get("exit_time_utc"))
        exit_price = trade.get("exit_price")
        pnl = trade.get("pnl", 0) or 0
        exit_color = COLORS["success"] if pnl > 0 else COLORS["danger"]
        fig.add_trace(go.Scatter(
            x=[exit_time], y=[exit_price],
            mode="markers", marker=dict(size=15, color=exit_color, symbol="x"),
            name=f"Exit ({'+' if pnl > 0 else ''}{pnl:.2f})",
        ))

    fig.update_layout(
        title=f"Trade Replay — #{trade.get('ticket', '?')} {trade.get('symbol', '')}",
        xaxis_title="Time", yaxis_title="Price",
        xaxis_rangeslider_visible=False,
    )
    return _apply_theme(fig, height=500)