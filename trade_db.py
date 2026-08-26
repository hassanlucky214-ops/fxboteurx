"""
================================================================================
  trade_db.py — Shared SQLite trade database for ForexBot + the dashboard.

  Responsibilities
  ----------------
  1. Store every trade the bot opens/closes, together with the entry-time
     indicator readings (EMA fast/slow, ATR, hour of day, direction) so
     later trades can be compared against history.
  2. Provide `find_similar_trades()` — a nearest-neighbor lookup (scikit-
     learn) over CLOSED trades' entry-condition vectors, returning the k
     most similar past trades and their outcomes. This is what "identify
     similar trade patterns" means here: given a fresh signal, look up
     historically similar setups and how they turned out.
  3. Hold a single-row `bot_control` table that the Streamlit dashboard
     writes to and the bot polls every loop iteration — this is the
     "better control of the bot" channel (pause/resume, live risk %).

  Both forex_bot_db.py (the bot) and dashboard.py (the Streamlit app) import
  this module and point it at the same trading_data.db file, so they always
  see a consistent, live view of the same data.
================================================================================
"""

import sqlite3
import logging
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Optional, List, Dict, Any

import numpy as np

DEFAULT_DB_PATH = "trading_data.db"

log = logging.getLogger("TradeDB")


# ============================================================
# SCHEMA
# ============================================================

SCHEMA = """
CREATE TABLE IF NOT EXISTS trades (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    ticket          INTEGER UNIQUE,
    magic           INTEGER,
    symbol          TEXT NOT NULL,
    direction       TEXT NOT NULL,          -- BUY / SELL
    lot_size        REAL NOT NULL,
    entry_price     REAL NOT NULL,
    sl_price        REAL,
    tp_price        REAL,
    exit_price      REAL,
    entry_time_utc  TEXT NOT NULL,
    exit_time_utc   TEXT,
    status          TEXT NOT NULL DEFAULT 'OPEN',   -- OPEN / CLOSED
    pnl             REAL,
    pnl_pips        REAL,
    ema_fast        REAL,
    ema_slow        REAL,
    atr             REAL,
    ema_diff_pct    REAL,                    -- (ema_fast - ema_slow) / close, entry-time feature
    atr_pct         REAL,                    -- atr / close, entry-time feature
    hour_of_day     INTEGER,                 -- UTC hour, entry-time feature
    similar_win_rate REAL,                   -- win rate among similar past trades, logged at entry time
    notes           TEXT
);

CREATE TABLE IF NOT EXISTS bot_control (
    id              INTEGER PRIMARY KEY CHECK (id = 1),
    running         INTEGER NOT NULL DEFAULT 1,   -- 1 = trade normally, 0 = paused (monitor only)
    risk_pct        REAL NOT NULL DEFAULT 0.01,
    atr_sl_mult     REAL NOT NULL DEFAULT 2.0,
    atr_tp_mult     REAL NOT NULL DEFAULT 2.0,
    updated_at_utc  TEXT
);

-- ============================================================
-- EXTENDED TABLES (added for the professional dashboard upgrade)
-- All new tables are additive — they do not alter existing
-- tables, so the bot and the original dashboard keep working.
-- ============================================================

-- Trade journal: notes, emotions, lessons for each closed trade
CREATE TABLE IF NOT EXISTS journal (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    ticket          INTEGER,                  -- links to trades.ticket
    screenshot_path TEXT,
    notes           TEXT,
    entry_reason    TEXT,
    exit_reason     TEXT,
    emotion         TEXT,                     -- e.g. Confident, Anxious, FOMO
    mistakes        TEXT,
    lessons         TEXT,
    confidence      INTEGER,                  -- 1-10 scale
    market_conditions TEXT,                  -- e.g. Trending, Ranging, Volatile
    tags            TEXT,                     -- comma-separated tags
    created_at_utc  TEXT,
    updated_at_utc  TEXT
);

-- Extended risk-management settings (dashboard writes, bot can poll)
CREATE TABLE IF NOT EXISTS risk_settings (
    id                      INTEGER PRIMARY KEY CHECK (id = 1),
    max_daily_loss          REAL DEFAULT 500.0,
    max_weekly_loss         REAL DEFAULT 2000.0,
    max_monthly_loss        REAL DEFAULT 5000.0,
    max_drawdown            REAL DEFAULT 0.10,   -- 10% of equity
    max_open_trades         INTEGER DEFAULT 3,
    max_lot_size            REAL DEFAULT 0.50,
    max_trades_per_day      INTEGER DEFAULT 5,
    max_consecutive_losses  INTEGER DEFAULT 3,
    pause_after_losses      INTEGER DEFAULT 1,
    resume_automatically    INTEGER DEFAULT 1,
    trading_sessions        TEXT DEFAULT 'London,New York',
    weekend_filter          INTEGER DEFAULT 1,
    news_filter             INTEGER DEFAULT 1,
    max_spread_filter       REAL DEFAULT 5.0,
    min_volatility_filter   REAL DEFAULT 0.0001,
    kill_switch             INTEGER DEFAULT 0,
    updated_at_utc          TEXT
);

-- Notification center log
CREATE TABLE IF NOT EXISTS notifications (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    type            TEXT NOT NULL,             -- TRADE_OPENED, TRADE_CLOSED, etc.
    title           TEXT NOT NULL,
    message         TEXT,
    severity        TEXT DEFAULT 'info',       -- info, warning, error, success
    read            INTEGER DEFAULT 0,
    created_at_utc  TEXT NOT NULL
);

-- Bot health monitoring (heartbeat + system metrics)
CREATE TABLE IF NOT EXISTS bot_health (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp_utc   TEXT NOT NULL,
    bot_online       INTEGER,
    mt5_connected    INTEGER,
    db_connected     INTEGER,
    internet_connected INTEGER,
    cpu_usage        REAL,
    memory_usage     REAL,
    disk_usage       REAL,
    uptime_seconds   REAL,
    last_trade_time  TEXT,
    last_signal_time  TEXT,
    heartbeat        TEXT,
    loop_execution_time REAL,
    db_write_speed   REAL,
    api_latency      REAL
);

-- Economic calendar events (for future API integration)
CREATE TABLE IF NOT EXISTS economic_events (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    event_time_utc  TEXT NOT NULL,
    country         TEXT,
    currency         TEXT,
    impact           TEXT,                      -- high, medium, low
    event_title      TEXT,
    forecast         TEXT,
    previous         TEXT,
    actual           TEXT,
    created_at_utc   TEXT
);

-- Market scanner cache (latest indicator snapshot per symbol)
CREATE TABLE IF NOT EXISTS scanner_cache (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    symbol          TEXT UNIQUE NOT NULL,
    trend            TEXT,
    signal           TEXT,
    confidence       REAL,
    spread           REAL,
    atr              REAL,
    rsi              REAL,
    last_signal_time TEXT,
    updated_at_utc   TEXT
);

-- App settings (theme, refresh interval, etc.)
CREATE TABLE IF NOT EXISTS app_settings (
    id              INTEGER PRIMARY KEY CHECK (id = 1),
    theme            TEXT DEFAULT 'dark',
    refresh_interval INTEGER DEFAULT 5,
    default_symbol   TEXT DEFAULT 'EURUSD',
    default_timeframe TEXT DEFAULT 'M1',
    language         TEXT DEFAULT 'en',
    notifications_enabled INTEGER DEFAULT 1,
    broker_name      TEXT DEFAULT '',
    updated_at_utc   TEXT
);
"""


def _connect(db_path: str = DEFAULT_DB_PATH) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")  # allow bot + dashboard to read/write concurrently
    return conn


def init_db(db_path: str = DEFAULT_DB_PATH) -> None:
    """Create tables if they don't exist, and seed the single bot_control row."""
    conn = _connect(db_path)
    try:
        conn.executescript(SCHEMA)
        conn.execute(
            "INSERT OR IGNORE INTO bot_control (id, running, risk_pct, atr_sl_mult, atr_tp_mult, updated_at_utc) "
            "VALUES (1, 1, 0.01, 2.0, 2.0, ?)",
            (datetime.utcnow().isoformat(),),
        )
        # Seed the extended single-row tables so the dashboard always has defaults
        conn.execute(
            "INSERT OR IGNORE INTO risk_settings (id, updated_at_utc) VALUES (1, ?)",
            (datetime.utcnow().isoformat(),),
        )
        conn.execute(
            "INSERT OR IGNORE INTO app_settings (id, updated_at_utc) VALUES (1, ?)",
            (datetime.utcnow().isoformat(),),
        )
        conn.commit()
    finally:
        conn.close()


# ============================================================
# TRADE WRITES
# ============================================================

def insert_open_trade(
    ticket: int, magic: int, symbol: str, direction: str, lot_size: float,
    entry_price: float, sl_price: float, tp_price: float,
    ema_fast: float, ema_slow: float, atr: float,
    entry_time_utc: Optional[datetime] = None, db_path: str = DEFAULT_DB_PATH,
) -> Optional[float]:
    """
    Insert a newly-opened trade with its entry-time indicator snapshot.
    Returns the similar-trade win rate computed BEFORE this trade was
    inserted (so it reflects prior history only), or None if there wasn't
    enough closed-trade history yet.
    """
    entry_time_utc = entry_time_utc or datetime.utcnow()
    ema_diff_pct = (ema_fast - ema_slow) / entry_price if entry_price else 0.0
    atr_pct = atr / entry_price if entry_price else 0.0
    hour_of_day = entry_time_utc.hour

    similar_win_rate = None
    try:
        matches = find_similar_trades(
            direction=direction, ema_diff_pct=ema_diff_pct, atr_pct=atr_pct,
            hour_of_day=hour_of_day, k=5, db_path=db_path,
        )
        if matches:
            wins = sum(1 for m in matches if (m["pnl"] or 0) > 0)
            similar_win_rate = wins / len(matches)
    except Exception as exc:
        log.warning("find_similar_trades failed during insert (continuing): %s", exc)

    conn = _connect(db_path)
    try:
        conn.execute(
            """INSERT OR REPLACE INTO trades
               (ticket, magic, symbol, direction, lot_size, entry_price, sl_price, tp_price,
                entry_time_utc, status, ema_fast, ema_slow, atr, ema_diff_pct, atr_pct,
                hour_of_day, similar_win_rate)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'OPEN', ?, ?, ?, ?, ?, ?, ?)""",
            (ticket, magic, symbol, direction, lot_size, entry_price, sl_price, tp_price,
             entry_time_utc.isoformat(), ema_fast, ema_slow, atr, ema_diff_pct, atr_pct,
             hour_of_day, similar_win_rate),
        )
        conn.commit()
    finally:
        conn.close()

    return similar_win_rate


def mark_trade_closed(
    ticket: int, exit_price: float, pnl: float, pnl_pips: Optional[float] = None,
    exit_time_utc: Optional[datetime] = None, db_path: str = DEFAULT_DB_PATH,
) -> None:
    exit_time_utc = exit_time_utc or datetime.utcnow()
    conn = _connect(db_path)
    try:
        conn.execute(
            """UPDATE trades SET status='CLOSED', exit_price=?, exit_time_utc=?, pnl=?, pnl_pips=?
               WHERE ticket=?""",
            (exit_price, exit_time_utc.isoformat(), pnl, pnl_pips, ticket),
        )
        conn.commit()
    finally:
        conn.close()


# ============================================================
# TRADE READS
# ============================================================

def get_open_trades(db_path: str = DEFAULT_DB_PATH) -> List[Dict[str, Any]]:
    conn = _connect(db_path)
    try:
        rows = conn.execute("SELECT * FROM trades WHERE status='OPEN' ORDER BY entry_time_utc DESC").fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def get_closed_trades(db_path: str = DEFAULT_DB_PATH, limit: int = 500) -> List[Dict[str, Any]]:
    conn = _connect(db_path)
    try:
        rows = conn.execute(
            "SELECT * FROM trades WHERE status='CLOSED' ORDER BY exit_time_utc DESC LIMIT ?", (limit,)
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def get_all_trades(db_path: str = DEFAULT_DB_PATH) -> List[Dict[str, Any]]:
    conn = _connect(db_path)
    try:
        rows = conn.execute("SELECT * FROM trades ORDER BY entry_time_utc DESC").fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


# ============================================================
# PATTERN MATCHING — "find trades that looked like this one"
# ============================================================

def find_similar_trades(
    direction: str, ema_diff_pct: float, atr_pct: float, hour_of_day: int,
    k: int = 5, db_path: str = DEFAULT_DB_PATH,
) -> List[Dict[str, Any]]:
    """
    Nearest-neighbor search over CLOSED trades in the same direction.
    Feature vector: [ema_diff_pct, atr_pct, hour_of_day/24] — all roughly
    normalized to comparable scales. Returns up to k closest trades as
    plain dicts (including their pnl), ordered nearest-first.

    Falls back to an empty list if there isn't enough history yet, or if
    scikit-learn isn't installed (import is local so trade_db has no hard
    dependency on it for the write path).
    """
    conn = _connect(db_path)
    try:
        rows = conn.execute(
            "SELECT * FROM trades WHERE status='CLOSED' AND direction=? AND pnl IS NOT NULL",
            (direction,),
        ).fetchall()
    finally:
        conn.close()

    if len(rows) < 3:
        return []

    try:
        from sklearn.neighbors import NearestNeighbors
    except ImportError:
        log.warning("scikit-learn not installed — similar-trade lookup disabled. `pip install scikit-learn`.")
        return []

    data = [dict(r) for r in rows]
    X = np.array([
        [d["ema_diff_pct"] or 0.0, d["atr_pct"] or 0.0, (d["hour_of_day"] or 0) / 24.0]
        for d in data
    ])
    query = np.array([[ema_diff_pct, atr_pct, hour_of_day / 24.0]])

    n_neighbors = min(k, len(data))
    nn = NearestNeighbors(n_neighbors=n_neighbors, metric="euclidean")
    nn.fit(X)
    distances, indices = nn.kneighbors(query)

    return [data[i] for i in indices[0]]


# ============================================================
# BOT CONTROL  (dashboard writes, bot polls)
# ============================================================

def get_control(db_path: str = DEFAULT_DB_PATH) -> Dict[str, Any]:
    conn = _connect(db_path)
    try:
        row = conn.execute("SELECT * FROM bot_control WHERE id=1").fetchone()
        if row is None:
            return {"running": True, "risk_pct": 0.01, "atr_sl_mult": 2.0, "atr_tp_mult": 2.0}
        d = dict(row)
        d["running"] = bool(d["running"])
        return d
    finally:
        conn.close()


def set_control(
    running: Optional[bool] = None, risk_pct: Optional[float] = None,
    atr_sl_mult: Optional[float] = None, atr_tp_mult: Optional[float] = None,
    db_path: str = DEFAULT_DB_PATH,
) -> None:
    """Partial update — only fields that are not None get changed."""
    current = get_control(db_path)
    new_running = current["running"] if running is None else running
    new_risk = current["risk_pct"] if risk_pct is None else risk_pct
    new_sl = current["atr_sl_mult"] if atr_sl_mult is None else atr_sl_mult
    new_tp = current["atr_tp_mult"] if atr_tp_mult is None else atr_tp_mult

    conn = _connect(db_path)
    try:
        conn.execute(
            "UPDATE bot_control SET running=?, risk_pct=?, atr_sl_mult=?, atr_tp_mult=?, updated_at_utc=? WHERE id=1",
            (int(new_running), new_risk, new_sl, new_tp, datetime.utcnow().isoformat()),
        )
        conn.commit()
    finally:
        conn.close()


# ============================================================
# SUMMARY STATS  (used by the dashboard's metrics row)
# ============================================================

def performance_stats(db_path: str = DEFAULT_DB_PATH) -> Dict[str, Any]:
    closed = get_closed_trades(db_path, limit=100000)
    if not closed:
        return {"total_trades": 0, "win_rate": 0.0, "profit_factor": None, "net_pnl": 0.0, "expectancy": 0.0}

    pnls = [t["pnl"] for t in closed if t["pnl"] is not None]
    wins = [p for p in pnls if p > 0]
    losses = [p for p in pnls if p <= 0]
    gross_profit = sum(wins)
    gross_loss = abs(sum(losses))

    return {
        "total_trades": len(pnls),
        "win_rate": (len(wins) / len(pnls) * 100) if pnls else 0.0,
        "profit_factor": (gross_profit / gross_loss) if gross_loss > 0 else None,
        "net_pnl": sum(pnls),
        "expectancy": (sum(pnls) / len(pnls)) if pnls else 0.0,
    }


# ============================================================
# EXTENDED PERFORMANCE STATS (added for professional dashboard)
# ============================================================

def extended_performance_stats(db_path: str = DEFAULT_DB_PATH) -> Dict[str, Any]:
    """
    Comprehensive statistics for the institutional dashboard.
    Includes drawdown, streaks, averages, time-based P/L, and more.
    All values are derived from closed trades in the database.
    """
    closed = get_closed_trades(db_path, limit=100000)
    if not closed:
        return {
            "total_trades": 0, "win_rate": 0.0, "loss_rate": 0.0,
            "profit_factor": None, "net_pnl": 0.0, "expectancy": 0.0,
            "avg_win": 0.0, "avg_loss": 0.0, "largest_win": 0.0,
            "largest_loss": 0.0, "max_drawdown": 0.0, "current_drawdown": 0.0,
            "consecutive_wins": 0, "consecutive_losses": 0,
            "max_consecutive_wins": 0, "max_consecutive_losses": 0,
            "wins": 0, "losses": 0,
        }

    # Sort by exit time ascending for drawdown / streak calculations
    closed_sorted = sorted(
        [t for t in closed if t["pnl"] is not None and t["exit_time_utc"]],
        key=lambda t: t["exit_time_utc"],
    )
    pnls = [t["pnl"] for t in closed if t["pnl"] is not None]
    wins = [p for p in pnls if p > 0]
    losses = [p for p in pnls if p <= 0]
    gross_profit = sum(wins)
    gross_loss = abs(sum(losses))

    # --- Drawdown calculation (running peak method) ---
    equity_curve = []
    running = 0.0
    for t in closed_sorted:
        running += t["pnl"]
        equity_curve.append(running)

    peak = 0.0
    max_dd = 0.0
    current_dd = 0.0
    for eq in equity_curve:
        if eq > peak:
            peak = eq
        dd = peak - eq
        if dd > max_dd:
            max_dd = dd
        current_dd = dd  # last value after loop

    # --- Streaks ---
    max_con_wins = 0
    max_con_losses = 0
    cur_con_wins = 0
    cur_con_losses = 0
    for t in closed_sorted:
        if t["pnl"] > 0:
            cur_con_wins += 1
            cur_con_losses = 0
            max_con_wins = max(max_con_wins, cur_con_wins)
        else:
            cur_con_losses += 1
            cur_con_wins = 0
            max_con_losses = max(max_con_losses, cur_con_losses)

    return {
        "total_trades": len(pnls),
        "wins": len(wins),
        "losses": len(losses),
        "win_rate": (len(wins) / len(pnls) * 100) if pnls else 0.0,
        "loss_rate": (len(losses) / len(pnls) * 100) if pnls else 0.0,
        "profit_factor": (gross_profit / gross_loss) if gross_loss > 0 else None,
        "net_pnl": sum(pnls),
        "expectancy": (sum(pnls) / len(pnls)) if pnls else 0.0,
        "avg_win": (sum(wins) / len(wins)) if wins else 0.0,
        "avg_loss": (sum(losses) / len(losses)) if losses else 0.0,
        "largest_win": max(wins) if wins else 0.0,
        "largest_loss": min(losses) if losses else 0.0,
        "max_drawdown": max_dd,
        "current_drawdown": current_dd,
        "consecutive_wins": cur_con_wins,
        "consecutive_losses": cur_con_losses,
        "max_consecutive_wins": max_con_wins,
        "max_consecutive_losses": max_con_losses,
    }


def time_based_pnl(db_path: str = DEFAULT_DB_PATH) -> Dict[str, Any]:
    """Today's, weekly, and monthly P/L from closed trades."""
    closed = get_closed_trades(db_path, limit=100000)
    now = datetime.utcnow()
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    week_start = today_start - timedelta(days=now.weekday())
    month_start = today_start.replace(day=1)

    today_pnl = 0.0
    week_pnl = 0.0
    month_pnl = 0.0

    for t in closed:
        if t["pnl"] is None or not t["exit_time_utc"]:
            continue
        try:
            exit_dt = datetime.fromisoformat(t["exit_time_utc"])
        except (ValueError, TypeError):
            continue
        if exit_dt >= today_start:
            today_pnl += t["pnl"]
        if exit_dt >= week_start:
            week_pnl += t["pnl"]
        if exit_dt >= month_start:
            month_pnl += t["pnl"]

    return {"today_pnl": today_pnl, "week_pnl": week_pnl, "month_pnl": month_pnl}


# ============================================================
# JOURNAL CRUD
# ============================================================

def get_journal_entry(ticket: int, db_path: str = DEFAULT_DB_PATH) -> Optional[Dict[str, Any]]:
    conn = _connect(db_path)
    try:
        row = conn.execute("SELECT * FROM journal WHERE ticket=?", (ticket,)).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def upsert_journal_entry(
    ticket: int, notes: str = "", entry_reason: str = "", exit_reason: str = "",
    emotion: str = "", mistakes: str = "", lessons: str = "", confidence: int = 5,
    market_conditions: str = "", tags: str = "", screenshot_path: str = "",
    db_path: str = DEFAULT_DB_PATH,
) -> None:
    now = datetime.utcnow().isoformat()
    existing = get_journal_entry(ticket, db_path)
    conn = _connect(db_path)
    try:
        if existing:
            conn.execute(
                """UPDATE journal SET notes=?, entry_reason=?, exit_reason=?, emotion=?,
                   mistakes=?, lessons=?, confidence=?, market_conditions=?, tags=?,
                   screenshot_path=?, updated_at_utc=? WHERE ticket=?""",
                (notes, entry_reason, exit_reason, emotion, mistakes, lessons,
                 confidence, market_conditions, tags, screenshot_path, now, ticket),
            )
        else:
            conn.execute(
                """INSERT INTO journal (ticket, notes, entry_reason, exit_reason, emotion,
                   mistakes, lessons, confidence, market_conditions, tags, screenshot_path,
                   created_at_utc, updated_at_utc)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (ticket, notes, entry_reason, exit_reason, emotion, mistakes, lessons,
                 confidence, market_conditions, tags, screenshot_path, now, now),
            )
        conn.commit()
    finally:
        conn.close()


def get_all_journal_entries(db_path: str = DEFAULT_DB_PATH) -> List[Dict[str, Any]]:
    conn = _connect(db_path)
    try:
        rows = conn.execute("SELECT * FROM journal ORDER BY updated_at_utc DESC").fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


# ============================================================
# RISK SETTINGS
# ============================================================

def get_risk_settings(db_path: str = DEFAULT_DB_PATH) -> Dict[str, Any]:
    conn = _connect(db_path)
    try:
        row = conn.execute("SELECT * FROM risk_settings WHERE id=1").fetchone()
        if row is None:
            return {}
        d = dict(row)
        for k in ("weekend_filter", "news_filter", "pause_after_losses",
                  "resume_automatically", "kill_switch"):
            if k in d:
                d[k] = bool(d[k])
        return d
    finally:
        conn.close()


def set_risk_settings(db_path: str = DEFAULT_DB_PATH, **kwargs) -> None:
    """Partial update of risk settings — only provided fields are changed."""
    current = get_risk_settings(db_path)
    if not current:
        # Seed defaults
        conn = _connect(db_path)
        try:
            conn.execute(
                "INSERT OR IGNORE INTO risk_settings (id, updated_at_utc) VALUES (1, ?)",
                (datetime.utcnow().isoformat(),),
            )
            conn.commit()
        finally:
            conn.close()
        current = get_risk_settings(db_path)

    fields = {
        "max_daily_loss", "max_weekly_loss", "max_monthly_loss", "max_drawdown",
        "max_open_trades", "max_lot_size", "max_trades_per_day",
        "max_consecutive_losses", "pause_after_losses", "resume_automatically",
        "trading_sessions", "weekend_filter", "news_filter",
        "max_spread_filter", "min_volatility_filter", "kill_switch",
    }
    updates = {}
    for k, v in kwargs.items():
        if k in fields and v is not None:
            if k in ("weekend_filter", "news_filter", "pause_after_losses",
                     "resume_automatically", "kill_switch"):
                updates[k] = int(bool(v))
            else:
                updates[k] = v

    if not updates:
        return

    updates["updated_at_utc"] = datetime.utcnow().isoformat()
    set_clause = ", ".join(f"{k}=?" for k in updates)
    values = list(updates.values())

    conn = _connect(db_path)
    try:
        conn.execute(f"UPDATE risk_settings SET {set_clause} WHERE id=1", values)
        conn.commit()
    finally:
        conn.close()


# ============================================================
# NOTIFICATIONS
# ============================================================

def add_notification(
    type: str, title: str, message: str = "", severity: str = "info",
    db_path: str = DEFAULT_DB_PATH,
) -> None:
    conn = _connect(db_path)
    try:
        conn.execute(
            "INSERT INTO notifications (type, title, message, severity, created_at_utc) VALUES (?, ?, ?, ?, ?)",
            (type, title, message, severity, datetime.utcnow().isoformat()),
        )
        conn.commit()
    finally:
        conn.close()


def get_notifications(
    limit: int = 100, unread_only: bool = False, db_path: str = DEFAULT_DB_PATH,
) -> List[Dict[str, Any]]:
    conn = _connect(db_path)
    try:
        if unread_only:
            rows = conn.execute(
                "SELECT * FROM notifications WHERE read=0 ORDER BY created_at_utc DESC LIMIT ?",
                (limit,),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM notifications ORDER BY created_at_utc DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def mark_notification_read(notif_id: int, db_path: str = DEFAULT_DB_PATH) -> None:
    conn = _connect(db_path)
    try:
        conn.execute("UPDATE notifications SET read=1 WHERE id=?", (notif_id,))
        conn.commit()
    finally:
        conn.close()


def mark_all_notifications_read(db_path: str = DEFAULT_DB_PATH) -> None:
    conn = _connect(db_path)
    try:
        conn.execute("UPDATE notifications SET read=1 WHERE read=0")
        conn.commit()
    finally:
        conn.close()


def unread_notification_count(db_path: str = DEFAULT_DB_PATH) -> int:
    conn = _connect(db_path)
    try:
        return conn.execute("SELECT COUNT(*) FROM notifications WHERE read=0").fetchone()[0]
    finally:
        conn.close()


# ============================================================
# BOT HEALTH
# ============================================================

def record_bot_health(
    bot_online: bool = True, mt5_connected: bool = False, db_connected: bool = True,
    internet_connected: bool = True, cpu_usage: float = 0.0, memory_usage: float = 0.0,
    disk_usage: float = 0.0, uptime_seconds: float = 0.0, last_trade_time: str = "",
    last_signal_time: str = "", heartbeat: str = "", loop_execution_time: float = 0.0,
    db_write_speed: float = 0.0, api_latency: float = 0.0,
    db_path: str = DEFAULT_DB_PATH,
) -> None:
    conn = _connect(db_path)
    try:
        conn.execute(
            """INSERT INTO bot_health
               (timestamp_utc, bot_online, mt5_connected, db_connected, internet_connected,
                cpu_usage, memory_usage, disk_usage, uptime_seconds, last_trade_time,
                last_signal_time, heartbeat, loop_execution_time, db_write_speed, api_latency)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (datetime.utcnow().isoformat(), int(bot_online), int(mt5_connected),
             int(db_connected), int(internet_connected), cpu_usage, memory_usage,
             disk_usage, uptime_seconds, last_trade_time, last_signal_time, heartbeat,
             loop_execution_time, db_write_speed, api_latency),
        )
        conn.commit()
    finally:
        conn.close()


def get_latest_health(db_path: str = DEFAULT_DB_PATH) -> Optional[Dict[str, Any]]:
    conn = _connect(db_path)
    try:
        row = conn.execute(
            "SELECT * FROM bot_health ORDER BY timestamp_utc DESC LIMIT 1"
        ).fetchone()
        if row is None:
            return None
        d = dict(row)
        for k in ("bot_online", "mt5_connected", "db_connected", "internet_connected"):
            if k in d and d[k] is not None:
                d[k] = bool(d[k])
        return d
    finally:
        conn.close()


def get_health_history(limit: int = 100, db_path: str = DEFAULT_DB_PATH) -> List[Dict[str, Any]]:
    conn = _connect(db_path)
    try:
        rows = conn.execute(
            "SELECT * FROM bot_health ORDER BY timestamp_utc DESC LIMIT ?", (limit,)
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


# ============================================================
# ECONOMIC CALENDAR
# ============================================================

def add_economic_event(
    event_time_utc: str, country: str, currency: str, impact: str,
    event_title: str, forecast: str = "", previous: str = "", actual: str = "",
    db_path: str = DEFAULT_DB_PATH,
) -> None:
    conn = _connect(db_path)
    try:
        conn.execute(
            """INSERT INTO economic_events
               (event_time_utc, country, currency, impact, event_title, forecast, previous, actual, created_at_utc)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (event_time_utc, country, currency, impact, event_title, forecast, previous, actual,
             datetime.utcnow().isoformat()),
        )
        conn.commit()
    finally:
        conn.close()


def get_economic_events(
    limit: int = 100, upcoming_only: bool = False, db_path: str = DEFAULT_DB_PATH,
) -> List[Dict[str, Any]]:
    conn = _connect(db_path)
    try:
        if upcoming_only:
            now = datetime.utcnow().isoformat()
            rows = conn.execute(
                "SELECT * FROM economic_events WHERE event_time_utc >= ? ORDER BY event_time_utc ASC LIMIT ?",
                (now, limit),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM economic_events ORDER BY event_time_utc DESC LIMIT ?", (limit,)
            ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


# ============================================================
# SCANNER CACHE
# ============================================================

def upsert_scanner_cache(
    symbol: str, trend: str, signal: str, confidence: float, spread: float,
    atr: float, rsi: float, last_signal_time: str = "",
    db_path: str = DEFAULT_DB_PATH,
) -> None:
    now = datetime.utcnow().isoformat()
    conn = _connect(db_path)
    try:
        conn.execute(
            """INSERT INTO scanner_cache (symbol, trend, signal, confidence, spread, atr, rsi, last_signal_time, updated_at_utc)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
               ON CONFLICT(symbol) DO UPDATE SET
                 trend=excluded.trend, signal=excluded.signal, confidence=excluded.confidence,
                 spread=excluded.spread, atr=excluded.atr, rsi=excluded.rsi,
                 last_signal_time=excluded.last_signal_time, updated_at_utc=excluded.updated_at_utc""",
            (symbol, trend, signal, confidence, spread, atr, rsi, last_signal_time, now),
        )
        conn.commit()
    finally:
        conn.close()


def get_scanner_cache(db_path: str = DEFAULT_DB_PATH) -> List[Dict[str, Any]]:
    conn = _connect(db_path)
    try:
        rows = conn.execute("SELECT * FROM scanner_cache ORDER BY symbol").fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


# ============================================================
# APP SETTINGS
# ============================================================

def get_app_settings(db_path: str = DEFAULT_DB_PATH) -> Dict[str, Any]:
    conn = _connect(db_path)
    try:
        row = conn.execute("SELECT * FROM app_settings WHERE id=1").fetchone()
        if row is None:
            return {
                "theme": "dark", "refresh_interval": 5, "default_symbol": "EURUSD",
                "default_timeframe": "M1", "language": "en",
                "notifications_enabled": True, "broker_name": "",
            }
        d = dict(row)
        if "notifications_enabled" in d and d["notifications_enabled"] is not None:
            d["notifications_enabled"] = bool(d["notifications_enabled"])
        return d
    finally:
        conn.close()


def set_app_settings(db_path: str = DEFAULT_DB_PATH, **kwargs) -> None:
    """Partial update of app settings."""
    fields = {
        "theme", "refresh_interval", "default_symbol", "default_timeframe",
        "language", "notifications_enabled", "broker_name",
    }
    updates = {}
    for k, v in kwargs.items():
        if k in fields and v is not None:
            if k == "notifications_enabled":
                updates[k] = int(bool(v))
            else:
                updates[k] = v

    if not updates:
        return

    # Ensure row exists
    conn = _connect(db_path)
    try:
        conn.execute("INSERT OR IGNORE INTO app_settings (id, updated_at_utc) VALUES (1, ?)",
                     (datetime.utcnow().isoformat(),))
        updates["updated_at_utc"] = datetime.utcnow().isoformat()
        set_clause = ", ".join(f"{k}=?" for k in updates)
        values = list(updates.values())
        conn.execute(f"UPDATE app_settings SET {set_clause} WHERE id=1", values)
        conn.commit()
    finally:
        conn.close()
