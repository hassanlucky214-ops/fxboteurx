"""
================================================================================
  Forex Trading Bot — MetaTrader 5 | EMA 9/21 + ATR Risk Management
  Author  : Quantitative Developer
  Version : 1.0.0
  Platform: MetaTrader 5 (Windows) via `MetaTrader5` Python library
================================================================================

ARCHITECTURE
  ┌─────────────────────────────────────────────┐
  │  MT5Initializer   – connection & validation  │
  │  DataModule       – OHLC bars + tick data    │
  │  StrategyModule   – EMA crossover + ATR      │
  │  RiskModule       – lot sizing, SL/TP calc   │
  │  ExecutionModule  – order_send + fill mode   │
  │  ForexBot         – main orchestrator loop   │
  └─────────────────────────────────────────────┘

USAGE
  1. Fill in LOGIN, PASSWORD, SERVER below (or pass via env vars).
  2. Run:  python forex_bot.py
  3. Terminate with Ctrl+C — mt5.shutdown() fires automatically via atexit.

REQUIREMENTS
  pip install MetaTrader5 numpy pandas
  Python >= 3.8, Windows OS, MT5 terminal installed & running.
================================================================================
"""

import atexit
import logging
import os
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional, Tuple

import numpy as np
import pandas as pd

import trade_db as db

# ---------------------------------------------------------------------------
# Optional Telegram notification integration
# ---------------------------------------------------------------------------
_telegram_controller = None
_telegram_notifier = None
try:
    from telegram_bot import create_telegram_components, TelegramNotifier
    _telegram_controller, _telegram_notifier = create_telegram_components()
    if _telegram_controller is not None:
        _telegram_controller.start()
except Exception as exc:
    logging.getLogger("ForexBot").warning("Telegram init failed: %s", exc)


# ---------------------------------------------------------------------------
# Guard: MetaTrader5 is Windows-only; fail fast on other platforms.
# ---------------------------------------------------------------------------
# Guard: MetaTrader5 is Windows-only; fail fast on other platforms.
# ---------------------------------------------------------------------------
try:
    import MetaTrader5 as mt5
except ImportError as exc:
    sys.exit(
        f"[FATAL] Could not import MetaTrader5: {exc}\n"
        "Ensure the package is installed (`pip install MetaTrader5`) "
        "and you are running on Windows with MT5 installed."
    )


# ============================================================
# 0. CONFIGURATION  (edit these values or set as env vars)
# ============================================================

@dataclass
class BotConfig:
    """Central configuration object for the trading bot."""

    # --- Broker credentials ---
    login: int   = int(os.getenv("MT5_LOGIN",    "0"))          # <-- your account number
    password: str = os.getenv("MT5_PASSWORD",    "YOUR_PASSWORD")
    server: str   = os.getenv("MT5_SERVER",      "YOUR_BROKER_SERVER")

    # --- Instrument ---
    symbol: str   = "EURUSDm"
    timeframe: int = mt5.TIMEFRAME_M1          # 1-minute bars

    # --- Strategy parameters ---
    ema_fast: int  = 9
    ema_slow: int  = 21
    atr_period: int = 14
    bars_needed: int = 200                     # history bars to load

    # --- Risk parameters ---
    risk_pct: float   = 0.01                   # 1 % of equity per trade
    atr_sl_mult: float = 2.0                   # SL = 2 × ATR
    atr_tp_mult: float = 2.0                   # TP = 2 × ATR  (1 : 1 R/R)

    # --- Operational ---
    loop_sleep_sec: int = 60                   # seconds between iterations
    max_retries: int    = 3                    # re-init attempts on failure
    mt5_timeout_ms: int = 120000              # MT5 initialize timeout (ms), default 60s
    log_file: str       = "forex_bot.log"

    # --- Magic number (unique identifier for this bot's orders) ---
    magic: int = 202401

    # --- Trade database (shared with dashboard.py) ---
    db_path: str = "trading_data.db"
    reconcile_every_n_iterations: int = 1     # how often to check for closed trades


# ============================================================
# 1. LOGGING SETUP
# ============================================================

def setup_logging(log_file: str) -> logging.Logger:
    """
    Configure the root logger to write to both console and a rotating log file.
    Returns the named logger used throughout the bot.
    """
    logger = logging.getLogger("ForexBot")
    logger.setLevel(logging.DEBUG)

    fmt = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    # Console handler (INFO and above)
    ch = logging.StreamHandler(sys.stdout)
    ch.setLevel(logging.INFO)
    ch.setFormatter(fmt)

    # File handler (DEBUG and above — full audit trail)
    fh = logging.FileHandler(log_file, encoding="utf-8")
    fh.setLevel(logging.DEBUG)
    fh.setFormatter(fmt)

    logger.addHandler(ch)
    logger.addHandler(fh)
    return logger


# ============================================================
# 2. INITIALIZATION MODULE
# ============================================================

class MT5Initializer:
    """
    Handles all MetaTrader 5 connection and pre-flight checks.

    Responsibilities
    ----------------
    - Initialize terminal connection.
    - Authenticate with broker credentials.
    - Verify algorithmic trading is enabled.
    - Confirm the target symbol is available and subscribed.
    """

    def __init__(self, config: BotConfig, logger: logging.Logger) -> None:
        self.config = config
        self.log = logger

    # ------------------------------------------------------------------
    def initialize(self) -> bool:
        """
        Full initialization sequence.
        Returns True if every check passes, False otherwise.
        """
        return (
            self._connect()
            and self._authenticate()
            and self._check_algo_trading()
            and self._validate_symbol()
        )

    # ------------------------------------------------------------------
    def _connect(self) -> bool:
        """Launch / connect to the MT5 terminal process."""
        self.log.info("Connecting to MetaTrader 5 terminal …")
        if not mt5.initialize(timeout=self.config.mt5_timeout_ms):
            err = mt5.last_error()
            self.log.error("mt5.initialize() failed. Error: %s", err)
            self.log.error(
                "HINT: Ensure MT5 terminal is running and logged in, "
                "and that python-telegram-bot bitness matches MT5 (32/64-bit)."
            )
            return False
        info = mt5.terminal_info()
        self.log.info(
            "Terminal connected | Build: %s | Company: %s",
            info.build,
            info.company,
        )
        return True

    # ------------------------------------------------------------------
    def _authenticate(self) -> bool:
        """Log in with account credentials."""
        cfg = self.config
        self.log.info("Authenticating account #%d on server '%s' …", cfg.login, cfg.server)
        if not mt5.login(login=cfg.login, password=cfg.password, server=cfg.server):
            err = mt5.last_error()
            self.log.error("Login failed. Error: %s", err)
            return False
        acc = mt5.account_info()
        self.log.info(
            "Authenticated | Name: %s | Equity: %.2f %s | Leverage: 1:%d",
            acc.name, acc.equity, acc.currency, acc.leverage,
        )
        return True

    # ------------------------------------------------------------------
    def _check_algo_trading(self) -> bool:
        """Ensure the terminal has algorithmic trading enabled."""
        terminal = mt5.terminal_info()
        if not terminal.trade_allowed:
            self.log.error(
                "Algorithmic trading is DISABLED in the MT5 terminal. "
                "Enable it via Tools → Options → Expert Advisors → Allow automated trading."
            )
            return False
        self.log.info("Algorithmic trading: ENABLED ✓")
        return True

    # ------------------------------------------------------------------
    def _validate_symbol(self) -> bool:
        """Select and verify the trading symbol is available."""
        symbol = self.config.symbol

        # Wait briefly for MT5 API to be fully ready after login
        time.sleep(2)

        # First, check if symbol already exists without selecting
        info = mt5.symbol_info(symbol)
        if info is not None and info.visible:
            self.log.info("Symbol '%s' already visible in Market Watch.", symbol)
            self.log.info(
                "Symbol validated | %s | Digits: %d | Contract: %.2f | Spread: %d pts",
                symbol, info.digits, info.trade_contract_size, info.spread,
            )
            return True

        # Try to select it (with retries)
        for attempt in range(1, 6):
            self.log.info("Selecting symbol '%s' in Market Watch (attempt %d/5) …", symbol, attempt)
            if mt5.symbol_select(symbol, True):
                time.sleep(1)  # brief pause after selection
                info = mt5.symbol_info(symbol)
                if info is not None and info.visible:
                    self.log.info(
                        "Symbol validated | %s | Digits: %d | Contract: %.2f | Spread: %d pts",
                        symbol, info.digits, info.trade_contract_size, info.spread,
                    )
                    return True
            time.sleep(1)

        # All attempts failed — log help
        self._log_symbol_help(symbol)
        return False

    # ------------------------------------------------------------------
    def _log_symbol_help(self, symbol: str) -> None:
        """Log available symbols to help debug symbol name mismatches."""
        self.log.error(
            "Could not select '%s'. Possible fixes:\n"
            "  1. Open MT5 → Market Watch → right-click → Show All\n"
            "  2. Check the exact symbol name in Market Watch (e.g. EURUSD, EURUSD.pro)\n"
            "  3. Update BotConfig.symbol to match the broker's symbol name exactly.",
            symbol,
        )
        try:
            all_syms = mt5.symbols_get()
            if all_syms:
                matches = [s.name for s in all_syms if symbol.lower() in s.name.lower()]
                if matches:
                    self.log.info("Similar symbols found in Market Watch: %s", ", ".join(matches[:10]))
                else:
                    self.log.info("No symbols similar to '%s' found in Market Watch.", symbol)
        except Exception as exc:
            self.log.debug("Could not query symbols for debugging: %s", exc)


# ============================================================
# 3. DATA MODULE
# ============================================================

class DataModule:
    """
    Fetches price data from the MT5 terminal.

    Provides
    --------
    - `get_ohlc()`  — pandas DataFrame of OHLC bars.
    - `get_tick()`  — latest bid / ask prices.
    """

    def __init__(self, config: BotConfig, logger: logging.Logger) -> None:
        self.config = config
        self.log = logger

    # ------------------------------------------------------------------
    def get_ohlc(self) -> Optional[pd.DataFrame]:
        """
        Fetch the most recent N OHLC bars for the configured symbol / timeframe.
        Returns a DataFrame with columns [time, open, high, low, close, tick_volume]
        or None on failure.
        """
        try:
            rates = mt5.copy_rates_from_pos(
                self.config.symbol,
                self.config.timeframe,
                0,
                self.config.bars_needed,
            )
            if rates is None or len(rates) == 0:
                err = mt5.last_error()
                self.log.error("copy_rates_from_pos returned empty data. Error: %s", err)
                return None

            df = pd.DataFrame(rates)
            df["time"] = pd.to_datetime(df["time"], unit="s")
            df.set_index("time", inplace=True)

            self.log.debug(
                "Fetched %d bars | Last close: %.5f | Last time: %s",
                len(df), df["close"].iloc[-1], df.index[-1],
            )
            return df

        except Exception as exc:
            self.log.exception("Unexpected error in get_ohlc: %s", exc)
            return None

    # ------------------------------------------------------------------
    def get_tick(self) -> Optional[mt5.Tick]:
        """
        Return the latest tick (bid/ask) for the configured symbol.
        Returns None on failure.
        """
        try:
            tick = mt5.symbol_info_tick(self.config.symbol)
            if tick is None:
                self.log.error("symbol_info_tick returned None for %s.", self.config.symbol)
                return None
            self.log.debug(
                "Tick | Bid: %.5f | Ask: %.5f | Time: %s",
                tick.bid, tick.ask,
                datetime.fromtimestamp(tick.time, timezone.utc).strftime("%H:%M:%S"),
            )
            return tick
        except Exception as exc:
            self.log.exception("Unexpected error in get_tick: %s", exc)
            return None


# ============================================================
# 4. STRATEGY MODULE
# ============================================================

@dataclass
class Signal:
    """Encapsulates the output of the strategy evaluation."""
    direction: str        # "BUY", "SELL", or "NONE"
    atr: float            # Current ATR value (used by RiskModule)
    ema_fast: float       # Latest EMA fast value (logging)
    ema_slow: float       # Latest EMA slow value (logging)


class StrategyModule:
    """
    Trend-Following Strategy: EMA 9 / EMA 21 Crossover + ATR Volatility Filter.

    Entry rules
    -----------
    BUY  → EMA9 crosses ABOVE EMA21 AND current close > EMA21
    SELL → EMA9 crosses BELOW EMA21 AND current close < EMA21

    The ATR(14) is calculated on every bar and passed to the Risk Module
    to size Stop Loss and Take Profit dynamically.
    """

    def __init__(self, config: BotConfig, logger: logging.Logger) -> None:
        self.config = config
        self.log = logger

    # ------------------------------------------------------------------
    @staticmethod
    def _ema(series: pd.Series, period: int) -> pd.Series:
        """Exponential Moving Average (standard Wilder / pandas ewm)."""
        return series.ewm(span=period, adjust=False).mean()

    # ------------------------------------------------------------------
    @staticmethod
    def _atr(df: pd.DataFrame, period: int) -> pd.Series:
        """
        Average True Range using the standard three-range definition:
          TR = max(High-Low, |High-PrevClose|, |Low-PrevClose|)
          ATR = EMA(TR, period)  [Wilder smoothing via ewm]
        """
        high  = df["high"]
        low   = df["low"]
        close = df["close"]
        prev_close = close.shift(1)

        tr = pd.concat(
            [high - low,
             (high - prev_close).abs(),
             (low  - prev_close).abs()],
            axis=1,
        ).max(axis=1)

        return tr.ewm(span=period, adjust=False).mean()

    # ------------------------------------------------------------------
    def evaluate(self, df: pd.DataFrame) -> Signal:
        """
        Run the strategy on the supplied OHLC DataFrame.
        Returns a Signal dataclass with direction and indicator values.
        """
        cfg = self.config

        # ---- Indicator calculation ----
        ema_fast_series = self._ema(df["close"], cfg.ema_fast)
        ema_slow_series = self._ema(df["close"], cfg.ema_slow)
        atr_series      = self._atr(df, cfg.atr_period)

        # Current and previous bar values
        ema_fast_curr = ema_fast_series.iloc[-1]
        ema_fast_prev = ema_fast_series.iloc[-2]
        ema_slow_curr = ema_slow_series.iloc[-1]
        ema_slow_prev = ema_slow_series.iloc[-2]
        close_curr    = df["close"].iloc[-1]
        atr_curr      = atr_series.iloc[-1]

        self.log.info(
            "Indicators | EMA%d: %.5f | EMA%d: %.5f | ATR%d: %.5f | Close: %.5f",
            cfg.ema_fast, ema_fast_curr,
            cfg.ema_slow, ema_slow_curr,
            cfg.atr_period, atr_curr,
            close_curr,
        )

        # ---- Signal logic ----
        bullish_cross = (ema_fast_prev <= ema_slow_prev) and (ema_fast_curr > ema_slow_curr)
        bearish_cross = (ema_fast_prev >= ema_slow_prev) and (ema_fast_curr < ema_slow_curr)

        if bullish_cross and close_curr > ema_slow_curr:
            direction = "BUY"
        elif bearish_cross and close_curr < ema_slow_curr:
            direction = "SELL"
        else:
            direction = "NONE"

        self.log.info("Signal generated: %s", direction)
        return Signal(
            direction=direction,
            atr=atr_curr,
            ema_fast=ema_fast_curr,
            ema_slow=ema_slow_curr,
        )


# ============================================================
# 5. RISK MANAGEMENT MODULE
# ============================================================

@dataclass
class TradeParams:
    """Fully calculated parameters ready for order submission."""
    lot_size:   float
    sl_price:   float
    tp_price:   float
    entry_price: float
    direction:  str      # "BUY" or "SELL"


class RiskModule:
    """
    Position sizing and SL/TP calculation.

    Formula
    -------
    risk_amount  = account_equity × risk_pct
    pip_value    = (contract_size × point) per lot  [approximation for direct pairs]
    sl_distance  = atr × atr_sl_mult                [in price units]
    lot_size     = risk_amount / (sl_distance / point × pip_value_per_lot)

    The resulting lot_size is clamped to broker min/max and rounded
    to the broker's lot_step precision.
    """

    def __init__(self, config: BotConfig, logger: logging.Logger) -> None:
        self.config = config
        self.log = logger

    # ------------------------------------------------------------------
    def calculate(self, signal: Signal, tick: mt5.Tick) -> Optional[TradeParams]:
        """
        Build a TradeParams object for the given signal.
        Returns None if the calculation fails or resulting lot_size is zero.
        """
        cfg = self.config

        # ---- Account info ----
        acc = mt5.account_info()
        if acc is None:
            self.log.error("Cannot retrieve account_info for risk calculation.")
            return None
        equity = acc.equity

        # ---- Symbol info ----
        sym_info = mt5.symbol_info(cfg.symbol)
        if sym_info is None:
            self.log.error("Cannot retrieve symbol_info for risk calculation.")
            return None

        point          = sym_info.point
        contract_size  = sym_info.trade_contract_size
        lot_min        = sym_info.volume_min
        lot_max        = sym_info.volume_max
        lot_step       = sym_info.volume_step

        # ---- Entry price ----
        entry_price = tick.ask if signal.direction == "BUY" else tick.bid

        # ---- SL / TP distances in price ----
        sl_distance = signal.atr * cfg.atr_sl_mult
        tp_distance = signal.atr * cfg.atr_tp_mult

        # ---- SL / TP absolute prices ----
        if signal.direction == "BUY":
            sl_price = entry_price - sl_distance
            tp_price = entry_price + tp_distance
        else:  # SELL
            sl_price = entry_price + sl_distance
            tp_price = entry_price - tp_distance

        # ---- Pip value per lot (direct / indirect pairs) ----
        # For most USD-quoted pairs: pip_value_per_lot = contract_size × point
        # This is an approximation; production bots should use order_calc_margin or
        # convert via currency rates when the account currency differs from quote.
        pip_value_per_lot = contract_size * point

        # ---- Lot size ----
        risk_amount   = equity * cfg.risk_pct
        sl_pips       = sl_distance / point          # distance in points
        risk_per_lot  = sl_pips * pip_value_per_lot  # monetary risk for 1 lot

        if risk_per_lot <= 0:
            self.log.error("risk_per_lot is zero or negative — cannot size position.")
            return None

        raw_lot  = risk_amount / risk_per_lot
        # Round DOWN to nearest lot_step to avoid over-risking
        lot_size = max(lot_min, min(lot_max, self._round_step(raw_lot, lot_step)))

        self.log.info(
            "Risk calc | Equity: %.2f | Risk: %.2f | SL_dist: %.5f | "
            "TP_dist: %.5f | Lots: %.2f | SL: %.5f | TP: %.5f",
            equity, risk_amount, sl_distance, tp_distance,
            lot_size, sl_price, tp_price,
        )

        return TradeParams(
            lot_size=lot_size,
            sl_price=round(sl_price, sym_info.digits),
            tp_price=round(tp_price, sym_info.digits),
            entry_price=round(entry_price, sym_info.digits),
            direction=signal.direction,
        )

    # ------------------------------------------------------------------
    @staticmethod
    def _round_step(value: float, step: float) -> float:
        """Round `value` DOWN to the nearest multiple of `step`."""
        if step == 0:
            return value
        return round(int(value / step) * step, 10)


# ============================================================
# 6. EXECUTION MODULE
# ============================================================

class ExecutionModule:
    """
    Constructs and transmits MT5 order requests.

    Key responsibilities
    --------------------
    - Detect broker-supported filling mode (FOK vs IOC) automatically.
    - Build the full request dict for mt5.order_send().
    - Parse and log the OrderSendResult.
    - Return True on success, False otherwise.
    """

    def __init__(self, config: BotConfig, logger: logging.Logger) -> None:
        self.config = config
        self.log = logger

    # ------------------------------------------------------------------
    def _get_filling_mode(self) -> int:
        """
        Query the broker's allowed order filling modes for the symbol and
        return the appropriate MT5 constant.

        ORDER_FILLING_FOK  – Fill or Kill  (preferred)
        ORDER_FILLING_IOC  – Immediate or Cancel
        ORDER_FILLING_RETURN – partial fills (rare / ECN)
        """
        sym_info = mt5.symbol_info(self.config.symbol)
        if sym_info is None:
            self.log.warning("Cannot detect filling mode; defaulting to IOC.")
            return mt5.ORDER_FILLING_IOC

        # filling_mode is a bitmask: bit 0 = FOK, bit 1 = IOC, bit 2 = RETURN
        filling_mode = sym_info.filling_mode

        if filling_mode & 1:   # FOK supported
            self.log.debug("Filling mode selected: ORDER_FILLING_FOK")
            return mt5.ORDER_FILLING_FOK
        elif filling_mode & 2: # IOC supported
            self.log.debug("Filling mode selected: ORDER_FILLING_IOC")
            return mt5.ORDER_FILLING_IOC
        else:
            self.log.debug("Filling mode selected: ORDER_FILLING_RETURN (fallback)")
            return mt5.ORDER_FILLING_RETURN

    # ------------------------------------------------------------------
    def send_order(self, params: TradeParams) -> Tuple[bool, Optional[int]]:
        """
        Build and send a market order to the broker via mt5.order_send().
        Returns (True, ticket) if the order was accepted, (False, None) otherwise.
        """
        cfg        = self.config
        order_type = mt5.ORDER_TYPE_BUY if params.direction == "BUY" else mt5.ORDER_TYPE_SELL
        deviation  = 20  # max slippage in points

        request = {
            "action":       mt5.TRADE_ACTION_DEAL,
            "symbol":       cfg.symbol,
            "volume":       float(params.lot_size),
            "type":         order_type,
            "price":        params.entry_price,
            "sl":           params.sl_price,
            "tp":           params.tp_price,
            "deviation":    deviation,
            "magic":        cfg.magic,
            "comment":      f"ForexBot EMA{cfg.ema_fast}/{cfg.ema_slow}",
            "type_time":    mt5.ORDER_TIME_GTC,
            "type_filling": self._get_filling_mode(),
        }

        self.log.info(
            "Sending %s order | Lots: %.2f | Entry: %.5f | SL: %.5f | TP: %.5f",
            params.direction, params.lot_size,
            params.entry_price, params.sl_price, params.tp_price,
        )
        self.log.debug("Full request dict: %s", request)

        try:
            result = mt5.order_send(request)
        except Exception as exc:
            self.log.exception("Exception during mt5.order_send: %s", exc)
            return False, None

        if result is None:
            err = mt5.last_error()
            self.log.error("order_send returned None. Last error: %s", err)
            return False, None

        if result.retcode == mt5.TRADE_RETCODE_DONE:
            self.log.info(
                "Order ACCEPTED ✓ | Ticket: %d | Deal: %d | Price: %.5f | Retcode: %d",
                result.order, result.deal, result.price, result.retcode,
            )
            return True, result.order
        else:
            self.log.error(
                "Order REJECTED ✗ | Retcode: %d | Comment: %s | Request: %s",
                result.retcode, result.comment, result.request,
            )
            return False, None


# ============================================================
# 7. POSITION GUARD  (prevent duplicate entries)
# ============================================================

def has_open_position(symbol: str, magic: int, logger: logging.Logger) -> bool:
    """
    Check whether the bot already holds an open position for this symbol.
    Prevents stacking multiple entries on the same signal.
    """
    try:
        positions = mt5.positions_get(symbol=symbol)
        if positions is None:
            return False
        for pos in positions:
            if pos.magic == magic:
                logger.info(
                    "Open position found | Ticket: %d | Type: %s | Profit: %.2f",
                    pos.ticket,
                    "BUY" if pos.type == 0 else "SELL",
                    pos.profit,
                )
                return True
        return False
    except Exception as exc:
        logger.exception("Error checking open positions: %s", exc)
        return False


# ============================================================
# 8. MAIN BOT ORCHESTRATOR
# ============================================================

class ForexBot:
    """
    Master controller that wires all modules together and runs the main loop.

    Flow per iteration
    ------------------
    1. Verify MT5 is still connected; re-initialize if not.
    2. Fetch OHLC bars and current tick.
    3. Evaluate strategy → Signal.
    4. If signal != NONE and no open position → calculate risk params.
    5. Send order.
    6. Sleep until next bar.
    """

    def __init__(self, config: BotConfig) -> None:
        self.config   = config
        self.log      = setup_logging(config.log_file)
        self.init_mod = MT5Initializer(config, self.log)
        self.data_mod = DataModule(config, self.log)
        self.strat    = StrategyModule(config, self.log)
        self.risk_mod = RiskModule(config, self.log)
        self.exec_mod = ExecutionModule(config, self.log)
        self._running = False
        self._iteration_count = 0

        db.init_db(config.db_path)
        self.log.info("Trade database ready at '%s'.", config.db_path)

        # Wire Telegram controller
        global _telegram_controller, _telegram_notifier
        if _telegram_controller is not None:
            _telegram_controller.set_forex_bot(self)
            self._telegram = _telegram_notifier
            self.log.info("Telegram notifications enabled.")
        else:
            self._telegram = None
            self.log.info("Telegram notifications disabled (not configured).")

        # Register graceful shutdown
        atexit.register(self._shutdown)

    # ------------------------------------------------------------------
    def _reconcile_closed_trades(self) -> None:
        """
        For every OPEN trade in our DB, check whether MT5 still shows it as
        an open position. If not, look up the closing deal(s) via
        history_deals_get() and mark it CLOSED with the realized P/L.
        """
        for trade in db.get_open_trades(self.config.db_path):
            ticket = trade["ticket"]
            still_open = mt5.positions_get(ticket=ticket)
            if still_open:
                continue  # position is still live, nothing to do

            deals = mt5.history_deals_get(position=ticket)
            if not deals:
                continue  # not closed yet as far as history knows, check again next iteration

            total_pnl = sum(d.profit for d in deals)
            exit_price = deals[-1].price
            self.log.info(
                "Trade closed | Ticket: %d | Exit: %.5f | P/L: %.2f",
                ticket, exit_price, total_pnl,
            )
            db.mark_trade_closed(
                ticket=ticket, exit_price=exit_price, pnl=total_pnl, db_path=self.config.db_path,
            )
            if self._telegram:
                self._telegram.notify_trade_closed(ticket, total_pnl, exit_price)

    # ------------------------------------------------------------------
    def _apply_live_control(self) -> dict:
        """
        Pull the latest settings written by the dashboard (pause/resume,
        risk %, SL/TP multipliers) and apply them to this iteration's config.
        """
        control = db.get_control(self.config.db_path)
        self.config.risk_pct = control["risk_pct"]
        self.config.atr_sl_mult = control["atr_sl_mult"]
        self.config.atr_tp_mult = control["atr_tp_mult"]
        return control

    # ------------------------------------------------------------------
    def _shutdown(self) -> None:
        """Called automatically on exit — closes the MT5 terminal channel."""
        self.log.info("Shutting down — calling mt5.shutdown() …")
        mt5.shutdown()
        self.log.info("MT5 connection closed. Bot stopped.")

    # ------------------------------------------------------------------
    def _safe_initialize(self) -> bool:
        """Attempt initialization up to max_retries times."""
        for attempt in range(1, self.config.max_retries + 1):
            self.log.info("Initialization attempt %d / %d …", attempt, self.config.max_retries)
            mt5.shutdown()          # ensure clean slate
            time.sleep(2)
            if self.init_mod.initialize():
                return True
            self.log.warning("Attempt %d failed. Retrying in 10 s …", attempt)
            time.sleep(10)
        self.log.critical(
            "All initialization attempts exhausted. "
            "Check: 1) MT5 terminal running and logged in, "
            "2) Python bitness matches MT5 (both 64-bit or both 32-bit), "
            "3) Firewall/antivirus not blocking MT5 IPC, "
            "4) No other MT5 process holds the lock."
        )
        return False

    # ------------------------------------------------------------------
    def _is_connected(self) -> bool:
        """Quick liveness check — terminal_info() returns None if disconnected."""
        try:
            info = mt5.terminal_info()
            return info is not None and info.connected
        except Exception:
            return False

    # ------------------------------------------------------------------
    def run(self) -> None:
        """
        Main execution loop.
        Runs indefinitely until KeyboardInterrupt or fatal error.
        """
        self.log.info("=" * 60)
        self.log.info("  ForexBot starting | Symbol: %s | TF: M%d",
                      self.config.symbol,
                      self.config.loop_sleep_sec)
        self.log.info("  Strategy: EMA%d / EMA%d + ATR%d",
                      self.config.ema_fast, self.config.ema_slow, self.config.atr_period)
        self.log.info("  Risk: %.0f%% equity | SL/TP multiplier: %.1f×",
                      self.config.risk_pct * 100, self.config.atr_sl_mult)
        self.log.info("  DB: %s | Live control + risk settings pollable from dashboard.py",
                      self.config.db_path)
        self.log.info("=" * 60)

        if not self._safe_initialize():
            if self._telegram:
                self._telegram.notify_error("Bot failed to initialize after max retries.")
            return

        self._running = True

        if self._telegram:
            self._telegram.notify_status(
                f"Bot started | Symbol: {self.config.symbol} | TF: M1"
            )

        while self._running:
            iteration_start = time.time()
            self.log.info("─" * 50)
            self.log.info("Iteration start | %s UTC", datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"))

            try:
                self._iteration_count += 1

                # ── Step 0: Pull live control + reconcile closed trades ──
                control = self._apply_live_control()
                if self._iteration_count % self.config.reconcile_every_n_iterations == 0:
                    self._reconcile_closed_trades()

                # ── Step 1: Connectivity check ─────────────────────────
                if not self._is_connected():
                    self.log.warning("Terminal disconnected. Attempting re-initialization …")
                    if not self._safe_initialize():
                        self.log.critical("Re-initialization failed. Stopping bot.")
                        break
                    continue  # restart iteration after reconnect

                # ── Step 2: Fetch market data ──────────────────────────
                df = self.data_mod.get_ohlc()
                if df is None or len(df) < self.config.bars_needed // 2:
                    self.log.warning("Insufficient OHLC data. Skipping iteration.")
                    self._sleep(iteration_start)
                    continue

                tick = self.data_mod.get_tick()
                if tick is None:
                    self.log.warning("No tick data. Skipping iteration.")
                    self._sleep(iteration_start)
                    continue

                # ── Step 3: Strategy evaluation ────────────────────────
                signal = self.strat.evaluate(df)

                if signal.direction == "NONE":
                    self.log.info("No signal. Waiting for next bar.")
                    self._sleep(iteration_start)
                    continue

                if not control["running"]:
                    self.log.info("Bot is PAUSED via dashboard — signal detected but not acting on it.")
                    self._sleep(iteration_start)
                    continue

                # ── Step 4: Position guard ─────────────────────────────
                if has_open_position(self.config.symbol, self.config.magic, self.log):
                    self.log.info("Position already open. Skipping new entry.")
                    self._sleep(iteration_start)
                    continue

                # ── Step 4b: Similar-trade advisory (informational only) ─
                close_now = df["close"].iloc[-1]
                ema_diff_pct = (signal.ema_fast - signal.ema_slow) / close_now if close_now else 0.0
                atr_pct = signal.atr / close_now if close_now else 0.0
                hour_now = datetime.now(timezone.utc).hour
                similar = db.find_similar_trades(
                    direction=signal.direction, ema_diff_pct=ema_diff_pct, atr_pct=atr_pct,
                    hour_of_day=hour_now, k=5, db_path=self.config.db_path,
                )
                if similar:
                    win_rate = sum(1 for m in similar if (m["pnl"] or 0) > 0) / len(similar) * 100
                    self.log.info(
                        "Similar-trade lookup | %d comparable past %s trades | Win rate: %.0f%%",
                        len(similar), signal.direction, win_rate,
                    )

                # ── Step 5: Risk calculation ───────────────────────────
                trade_params = self.risk_mod.calculate(signal, tick)
                if trade_params is None:
                    self.log.warning("Risk calculation failed. Skipping order.")
                    self._sleep(iteration_start)
                    continue

                # ── Step 6: Order execution ────────────────────────────
                success, ticket = self.exec_mod.send_order(trade_params)
                if not success:
                    self.log.error("Order execution failed. Will retry next bar.")
                else:
                    db.insert_open_trade(
                        ticket=ticket, magic=self.config.magic, symbol=self.config.symbol,
                        direction=trade_params.direction, lot_size=trade_params.lot_size,
                        entry_price=trade_params.entry_price, sl_price=trade_params.sl_price,
                        tp_price=trade_params.tp_price, ema_fast=signal.ema_fast,
                        ema_slow=signal.ema_slow, atr=signal.atr, db_path=self.config.db_path,
                    )
                    self.log.info("Trade logged to database | Ticket: %d", ticket)
                    if self._telegram:
                        self._telegram.notify_trade_opened(
                            ticket=ticket,
                            direction=trade_params.direction,
                            symbol=self.config.symbol,
                            lots=trade_params.lot_size,
                            entry=trade_params.entry_price,
                            sl=trade_params.sl_price,
                            tp=trade_params.tp_price,
                        )

            except KeyboardInterrupt:
                self.log.info("KeyboardInterrupt received. Stopping bot …")
                self._running = False
                break

            except Exception as exc:
                # Catch-all: log the full traceback, keep the loop alive
                self.log.exception("Unhandled exception in main loop: %s", exc)
                if self._telegram:
                    self._telegram.notify_error(f"Unhandled exception: {exc}")

            finally:
                self._sleep(iteration_start)

        self.log.info("Bot loop exited cleanly.")

    # ------------------------------------------------------------------
    def _sleep(self, iteration_start: float) -> None:
        """
        Sleep for the remainder of the configured interval so the loop
        fires approximately every `loop_sleep_sec` seconds regardless of
        how long the iteration processing took.
        """
        elapsed  = time.time() - iteration_start
        sleep_for = max(0.0, self.config.loop_sleep_sec - elapsed)
        self.log.debug("Sleeping %.1f s until next iteration …", sleep_for)
        time.sleep(sleep_for)


# ============================================================
# 9. ENTRY POINT
# ============================================================

if __name__ == "__main__":
    config = BotConfig(
        # Reads MT5_LOGIN / MT5_PASSWORD / MT5_SERVER from the environment by
        # default (see BotConfig above) — set those, or override here directly:
        # login = 5052821730,
        # password = "CkAlU!K5",
        # server  = "MetaQuotes-Demo",
        # symbol   = "EURUSD",
        # timeframe= mt5.TIMEFRAME_M1,

                login = 476639940,
                password = "80908090@Lucky",
                server  = "Exness-MT5Trial9",
                symbol   = "EURUSDm",
                timeframe= mt5.TIMEFRAME_M1,
    )

    bot = ForexBot(config)

    try:
        bot.run()
    except KeyboardInterrupt:
        pass  # atexit handler fires mt5.shutdown() automatically
