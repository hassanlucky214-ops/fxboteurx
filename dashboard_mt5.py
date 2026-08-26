"""
================================================================================
  dashboard_mt5.py — MetaTrader 5 utilities for the dashboard.

  Provides safe, non-trading MT5 access for the dashboard:
  - Live price/tick data
  - OHLC history for charts
  - Account info (balance, equity, margin)
  - Symbol info (spread, digits, contract size)
  - Indicator calculations (EMA, ATR, RSI, MACD, Bollinger, ADX)
  - Market session detection
  - Multi-symbol scanner

  All functions degrade gracefully (return None/empty) when MT5 is not
  available, so the dashboard works on any machine. No trading functions
  are called here — this module is read-only.
================================================================================
"""

from typing import Optional, Dict, Any, List
from datetime import datetime, timedelta
import pandas as pd
import numpy as np

# ============================================================
# SAFE MT5 IMPORT — works without MT5 installed
# ============================================================

_mt5 = None
try:
    import MetaTrader5 as mt5
    _mt5 = mt5
except ImportError:
    pass


def is_mt5_available() -> bool:
    """Check if MetaTrader5 package is importable."""
    return _mt5 is not None


def is_mt5_connected() -> bool:
    """Check if MT5 terminal is connected and responding."""
    if not is_mt5_available():
        return False
    try:
        info = _mt5.terminal_info()
        return info is not None and info.connected
    except Exception:
        return False


def ensure_initialized() -> bool:
    """Initialize MT5 connection if needed. Returns True if connected."""
    if not is_mt5_available():
        return False
    try:
        if not _mt5.initialize():
            return False
        return is_mt5_connected()
    except Exception:
        return False


# ============================================================
# TIMEFRAME MAPPING
# ============================================================

TIMEFRAME_MAP = {
    "M1":  "TIMEFRAME_M1",
    "M5":  "TIMEFRAME_M5",
    "M15": "TIMEFRAME_M15",
    "M30": "TIMEFRAME_M30",
    "H1":  "TIMEFRAME_H1",
    "H4":  "TIMEFRAME_H4",
    "D1":  "TIMEFRAME_D1",
    "W1":  "TIMEFRAME_W1",
}


def get_timeframe(tf_str: str):
    """Convert string timeframe to MT5 constant."""
    if not is_mt5_available():
        return None
    attr = TIMEFRAME_MAP.get(tf_str, "TIMEFRAME_M1")
    return getattr(_mt5, attr, _mt5.TIMEFRAME_M1)


# ============================================================
# ACCOUNT INFO
# ============================================================

def get_account_info() -> Optional[Dict[str, Any]]:
    """
    Retrieve live account information from MT5.
    Returns dict with balance, equity, margin, free_margin, margin_level, etc.
    Returns None if MT5 is not available.
    """
    if not ensure_initialized():
        return None
    try:
        acc = _mt5.account_info()
        if acc is None:
            return None
        return {
            "login": acc.login,
            "name": acc.name,
            "server": acc.server,
            "currency": acc.currency,
            "leverage": acc.leverage,
            "balance": acc.balance,
            "equity": acc.equity,
            "margin": acc.margin,
            "free_margin": acc.margin_free,
            "margin_level": acc.margin_level,
            "profit": acc.profit,
        }
    except Exception:
        return None


# ============================================================
# TICK / PRICE DATA
# ============================================================

def get_tick(symbol: str) -> Optional[Dict[str, Any]]:
    """Get the latest bid/ask tick for a symbol."""
    if not ensure_initialized():
        return None
    try:
        tick = _mt5.symbol_info_tick(symbol)
        if tick is None:
            return None
        return {
            "bid": tick.bid,
            "ask": tick.ask,
            "spread": tick.ask - tick.bid,
            "time": datetime.utcfromtimestamp(tick.time),
            "last": getattr(tick, "last", 0),
            "volume": getattr(tick, "volume", 0),
        }
    except Exception:
        return None


def get_symbol_info(symbol: str) -> Optional[Dict[str, Any]]:
    """Get symbol information (digits, spread, contract size, etc.)."""
    if not ensure_initialized():
        return None
    try:
        info = _mt5.symbol_info(symbol)
        if info is None:
            return None
        return {
            "name": info.name,
            "digits": info.digits,
            "spread": info.spread,
            "point": info.point,
            "contract_size": info.trade_contract_size,
            "volume_min": info.volume_min,
            "volume_max": info.volume_max,
            "volume_step": info.volume_step,
            "visible": info.visible,
        }
    except Exception:
        return None


# ============================================================
# OHLC HISTORY
# ============================================================

def get_ohlc(symbol: str, timeframe: str = "M15", bars: int = 500) -> Optional[pd.DataFrame]:
    """
    Fetch OHLC bars for a symbol/timeframe.
    Returns DataFrame with columns: time, open, high, low, close, tick_volume.
    Returns None if MT5 is not available.
    """
    if not ensure_initialized():
        return None
    try:
        tf = get_timeframe(timeframe)
        rates = _mt5.copy_rates_from_pos(symbol, tf, 0, bars)
        if rates is None or len(rates) == 0:
            return None
        df = pd.DataFrame(rates)
        df["time"] = pd.to_datetime(df["time"], unit="s")
        return df
    except Exception:
        return None


# ============================================================
# INDICATOR CALCULATIONS
# ============================================================

def calc_ema(series: pd.Series, period: int) -> pd.Series:
    """Exponential Moving Average."""
    return series.ewm(span=period, adjust=False).mean()


def calc_atr(df: pd.DataFrame, period: int = 14) -> pd.Series:
    """Average True Range (Wilder smoothing)."""
    high, low, close = df["high"], df["low"], df["close"]
    prev_close = close.shift(1)
    tr = pd.concat([
        high - low,
        (high - prev_close).abs(),
        (low - prev_close).abs(),
    ], axis=1).max(axis=1)
    return tr.ewm(span=period, adjust=False).mean()


def calc_rsi(series: pd.Series, period: int = 14) -> pd.Series:
    """Relative Strength Index (Wilder's method)."""
    delta = series.diff()
    gain = delta.clip(lower=0)
    loss = (-delta).clip(lower=0)
    avg_gain = gain.ewm(alpha=1/period, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1/period, adjust=False).mean()
    rs = avg_gain / avg_loss.replace(0, np.nan)
    rsi = 100 - (100 / (1 + rs))
    return rsi.fillna(50)


def calc_macd(series: pd.Series, fast: int = 12, slow: int = 26, signal: int = 9):
    """MACD line, signal line, and histogram."""
    ema_fast = calc_ema(series, fast)
    ema_slow = calc_ema(series, slow)
    macd_line = ema_fast - ema_slow
    signal_line = calc_ema(macd_line, signal)
    histogram = macd_line - signal_line
    return macd_line, signal_line, histogram


def calc_bollinger(series: pd.Series, period: int = 20, std_dev: float = 2.0):
    """Bollinger Bands — returns (upper, middle, lower)."""
    middle = series.rolling(window=period).mean()
    std = series.rolling(window=period).std()
    upper = middle + std_dev * std
    lower = middle - std_dev * std
    return upper, middle, lower


def calc_adx(df: pd.DataFrame, period: int = 14) -> pd.Series:
    """Average Directional Index (trend strength)."""
    high, low, close = df["high"], df["low"], df["close"]
    plus_dm = high.diff()
    minus_dm = -low.diff()
    plus_dm[plus_dm < 0] = 0
    minus_dm[minus_dm < 0] = 0
    plus_dm[plus_dm < minus_dm] = 0
    minus_dm[minus_dm < plus_dm] = 0

    atr = calc_atr(df, period)
    plus_di = 100 * (plus_dm.ewm(alpha=1/period, adjust=False).mean() / atr.replace(0, np.nan))
    minus_di = 100 * (minus_dm.ewm(alpha=1/period, adjust=False).mean() / atr.replace(0, np.nan))
    dx = 100 * ((plus_di - minus_di).abs() / (plus_di + minus_di).replace(0, np.nan))
    adx = dx.ewm(alpha=1/period, adjust=False).mean()
    return adx.fillna(0)


def get_full_indicator_snapshot(symbol: str, timeframe: str = "M15",
                                  bars: int = 200) -> Optional[Dict[str, Any]]:
    """
    Compute all indicators for a symbol and return the latest values.
    Used by the Live Trading page and Market Scanner.
    """
    df = get_ohlc(symbol, timeframe, bars)
    if df is None or len(df) < 30:
        return None

    close = df["close"]
    ema9 = calc_ema(close, 9)
    ema21 = calc_ema(close, 21)
    atr = calc_atr(df, 14)
    rsi = calc_rsi(close, 14)
    macd_line, macd_signal, macd_hist = calc_macd(close)
    bb_upper, bb_mid, bb_lower = calc_bollinger(close)
    adx = calc_adx(df, 14)

    # Determine trend and signal
    last_ema9 = ema9.iloc[-1]
    last_ema21 = ema21.iloc[-1]
    last_close = close.iloc[-1]
    last_rsi = rsi.iloc[-1]
    last_atr = atr.iloc[-1]
    last_adx = adx.iloc[-1]

    if last_ema9 > last_ema21 and last_close > last_ema21:
        trend = "UPTREND"
        signal = "BUY"
    elif last_ema9 < last_ema21 and last_close < last_ema21:
        trend = "DOWNTREND"
        signal = "SELL"
    else:
        trend = "RANGING"
        signal = "NEUTRAL"

    # Confidence based on ADX and EMA separation
    ema_sep = abs(last_ema9 - last_ema21) / last_close * 100 if last_close else 0
    confidence = min(100, (last_adx * 0.5 + ema_sep * 200))

    return {
        "symbol": symbol,
        "timeframe": timeframe,
        "close": last_close,
        "ema9": last_ema9,
        "ema21": last_ema21,
        "atr": last_atr,
        "rsi": last_rsi,
        "macd": macd_line.iloc[-1],
        "macd_signal": macd_signal.iloc[-1],
        "macd_hist": macd_hist.iloc[-1],
        "bb_upper": bb_upper.iloc[-1],
        "bb_middle": bb_mid.iloc[-1],
        "bb_lower": bb_lower.iloc[-1],
        "adx": last_adx,
        "volume": df["tick_volume"].iloc[-1] if "tick_volume" in df else 0,
        "trend": trend,
        "signal": signal,
        "confidence": confidence,
        "volatility": last_atr / last_close if last_close else 0,
        "df": df,  # full dataframe for charts
    }


# ============================================================
# MARKET SESSIONS
# ============================================================

def get_trading_session() -> Dict[str, Any]:
    """
    Determine the current trading session based on UTC time.
    Returns session name and whether market is open.
    """
    now = datetime.utcnow()
    hour = now.hour
    day = now.weekday()  # 0=Monday, 6=Sunday

    is_weekend = day >= 5

    sessions = []
    # Sydney: 22:00-07:00 UTC
    if 22 <= hour or hour < 7:
        sessions.append("Sydney")
    # Tokyo: 00:00-09:00 UTC
    if 0 <= hour < 9:
        sessions.append("Tokyo")
    # London: 08:00-17:00 UTC
    if 8 <= hour < 17:
        sessions.append("London")
    # New York: 13:00-22:00 UTC
    if 13 <= hour < 22:
        sessions.append("New York")

    market_open = not is_weekend and len(sessions) > 0

    return {
        "sessions": sessions,
        "current_session": ", ".join(sessions) if sessions else "Closed",
        "market_open": market_open,
        "is_weekend": is_weekend,
    }


# ============================================================
# MARKET SCANNER — scan multiple symbols
# ============================================================

DEFAULT_SCANNER_SYMBOLS = [
    "EURUSD", "GBPUSD", "USDJPY", "USDCHF", "USDCAD",
    "AUDUSD", "NZDUSD", "XAUUSD", "BTCUSD", "ETHUSD",
]


def scan_symbols(symbols: List[str] = None, timeframe: str = "M15") -> List[Dict[str, Any]]:
    """
    Scan multiple symbols and return their indicator snapshots.
    Falls back to cached DB data if MT5 is not available.
    """
    if symbols is None:
        symbols = DEFAULT_SCANNER_SYMBOLS

    results = []
    for sym in symbols:
        snap = get_full_indicator_snapshot(sym, timeframe, bars=200)
        if snap:
            tick = get_tick(sym)
            if tick:
                snap["spread"] = tick["spread"]
                snap["bid"] = tick["bid"]
                snap["ask"] = tick["ask"]
            else:
                snap["spread"] = 0
            snap["last_signal_time"] = datetime.utcnow().isoformat()
            results.append(snap)
    return results


# ============================================================
# POSITIONS (read-only — for display)
# ============================================================

def get_live_positions() -> List[Dict[str, Any]]:
    """Get all open MT5 positions (read-only, for display)."""
    if not ensure_initialized():
        return []
    try:
        positions = _mt5.positions_get()
        if positions is None:
            return []
        result = []
        for p in positions:
            result.append({
                "ticket": p.ticket,
                "symbol": p.symbol,
                "type": "BUY" if p.type == 0 else "SELL",
                "volume": p.volume,
                "price_open": p.price_open,
                "price_current": p.price_current,
                "sl": p.sl,
                "tp": p.tp,
                "profit": p.profit,
                "swap": p.swap,
                "magic": p.magic,
                "time": datetime.utcfromtimestamp(p.time),
            })
        return result
    except Exception:
        return []