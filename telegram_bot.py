"""
===============================================================================
  Telegram Bot — Two-way communication & notifications for ForexBot
  Library : python-telegram-bot v20+
  Usage   : Set TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID env vars,
            then import & start from forex_bot_db.py
===============================================================================
"""

from __future__ import annotations

import logging
import os
import threading
from typing import Callable, Optional

logger = logging.getLogger("TelegramBot")

# ---------------------------------------------------------------------------
# Guard: telegram is optional — fail gracefully if not installed
# ---------------------------------------------------------------------------
try:
    from telegram import Update
    from telegram.constants import ParseMode
    from telegram.ext import (
        ApplicationBuilder,
        CallbackQueryHandler,
        CommandHandler,
        ContextTypes,
        MessageHandler,
        filters,
    )
    TELEGRAM_AVAILABLE = True
except ImportError:
    TELEGRAM_AVAILABLE = False


# ============================================================
# NOTIFIER  (fire-and-forget Telegram messages)
# ============================================================

class TelegramNotifier:
    """
    Thin wrapper around a python-telegram-bot Application used purely for
    sending outbound messages from the trading bot without awaiting a user
    command.
    """

    def __init__(self, token: str, chat_id: str) -> None:
        self.token = token
        self.chat_id = chat_id
        self._app = None

    # ------------------------------------------------------------------
    def initialize(self) -> bool:
        """Build the Application instance. Must be called from the bot thread."""
        if not TELEGRAM_AVAILABLE:
            logger.warning("python-telegram-bot not installed — notifications disabled.")
            return False
        try:
            self._app = (
                ApplicationBuilder()
                .token(self.token)
                .concurrent_updates(False)
                .build()
            )
            return True
        except Exception as exc:
            logger.error("Failed to build Telegram application: %s", exc)
            return False

    # ------------------------------------------------------------------
    async def _send(self, text: str, parse_mode: Optional[str] = None) -> None:
        """Internal coroutine that actually sends the message."""
        if self._app is None:
            return
        try:
            await self._app.bot.send_message(
                chat_id=self.chat_id,
                text=text,
                parse_mode=parse_mode or ParseMode.HTML,
                disable_web_page_preview=True,
            )
        except Exception as exc:
            logger.error("Telegram send failed: %s", exc)

    # ------------------------------------------------------------------
    def send(self, text: str, parse_mode: Optional[str] = None) -> None:
        """
        Synchronous facade — schedules the coroutine on the bot's event loop
        if one is running, otherwise creates a temporary one.
        """
        import asyncio

        async def _runner():
            await self._send(text, parse_mode)

        try:
            loop = self._app.running if self._app and hasattr(self._app, "running") else None
            if loop and asyncio.get_event_loop().is_running():
                asyncio.ensure_future(_runner())
            else:
                asyncio.run(_runner())
        except RuntimeError:
            try:
                asyncio.run(_runner())
            except Exception as exc:
                logger.error("Telegram send fallback failed: %s", exc)

    # ------------------------------------------------------------------
    # Convenience helpers
    # ------------------------------------------------------------------
    def notify_trade_opened(self, ticket: int, direction: str, symbol: str,
                            lots: float, entry: float, sl: float, tp: float) -> None:
        self.send(
            f"✅ <b>Trade Opened</b>\n"
            f"Ticket: #{ticket}\n"
            f"Direction: {direction}\n"
            f"Symbol: {symbol}\n"
            f"Lots: {lots:.2f}\n"
            f"Entry: {entry:.5f}\n"
            f"SL: {sl:.5f}\n"
            f"TP: {tp:.5f}"
        )

    def notify_trade_closed(self, ticket: int, pnl: float, exit_price: float) -> None:
        emoji = "🟢" if pnl >= 0 else "🔴"
        self.send(
            f"{emoji} <b>Trade Closed</b>\n"
            f"Ticket: #{ticket}\n"
            f"Exit: {exit_price:.5f}\n"
            f"P/L: {pnl:+.2f}"
        )

    def notify_signal(self, direction: str, symbol: str, close: float,
                      ema_fast: float, ema_slow: float, atr: float) -> None:
        self.send(
            f"📡 <b>Signal: {direction}</b>\n"
            f"Symbol: {symbol}\n"
            f"Close: {close:.5f}\n"
            f"EMA{self._ema_fast}: {ema_fast:.5f}\n"
            f"EMA{self._ema_slow}: {ema_slow:.5f}\n"
            f"ATR: {atr:.5f}"
        )

    def notify_error(self, message: str) -> None:
        self.send(f"⚠️ <b>Bot Error</b>\n{message}")

    def notify_status(self, status: str) -> None:
        self.send(f"ℹ️ <b>Bot Status</b>\n{status}")

    def notify_balance(self, balance: float, equity: float, currency: str) -> None:
        self.send(
            f"💰 <b>Account Balance</b>\n"
            f"Balance: {balance:.2f} {currency}\n"
            f"Equity: {equity:.2f} {currency}"
        )


# ============================================================
# COMMAND HANDLERS
# ============================================================

def _get_bot_ref(context: ContextTypes.DEFAULT_TYPE) -> Optional[object]:
    """Retrieve the shared ForexBot reference stored in bot_data."""
    return context.application.bot_data.get("forex_bot")


def _check_auth(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    """Verify the sender is the authorized user. Returns True if allowed."""
    authorized_id = context.application.bot_data.get("authorized_user_id")
    if not authorized_id:
        return True  # no restriction configured
    user = update.effective_user
    if user is None or str(user.id) != str(authorized_id):
        if update.effective_message:
            update.effective_message.reply_text("⛔ Unauthorized.")
        return False
    return True


async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /start — welcome + help."""
    if update.effective_message is None:
        return
    if not _check_auth(update, context):
        return
    await update.effective_message.reply_text(
        "🤖 <b>ForexBot Telegram Interface</b>\n\n"
        "Available commands:\n"
        "/start  — Show this help message\n"
        "/status — Bot & MT5 connection status\n"
        "/pause  — Pause trading (dashboard)\n"
        "/resume — Resume trading (dashboard)\n"
        "/positions — List open MT5 positions\n"
        "/trades — Recent trades from DB\n"
        "/balance — Account balance & equity\n"
        "/signal — Latest strategy signal\n",
        parse_mode=ParseMode.HTML,
    )


async def cmd_status(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /status — show bot & MT5 connection info."""
    if update.effective_message is None:
        return
    if not _check_auth(update, context):
        return
    bot = _get_bot_ref(context)
    if bot is None:
        await update.effective_message.reply_text("❌ Bot reference not available.")
        return

    try:
        import MetaTrader5 as mt5
        terminal = mt5.terminal_info()
        account = mt5.account_info()
        connected = terminal is not None and terminal.connected
        lines = ["📊 <b>Bot Status</b>\n"]
        lines.append(f"MT5 Connected: {'✅ Yes' if connected else '❌ No'}")
        if connected and terminal:
            lines.append(f"Build: {terminal.build} | Company: {terminal.company}")
        if account:
            lines.append(f"Account: #{account.login} | {account.name}")
            lines.append(f"Balance: {account.balance:.2f} {account.currency}")
            lines.append(f"Equity: {account.equity:.2f} {account.currency}")
            lines.append(f"Leverage: 1:{account.leverage}")
        await update.effective_message.reply_text("\n".join(lines), parse_mode=ParseMode.HTML)
    except Exception as exc:
        await update.effective_message.reply_text(f"⚠️ Error: {exc}")


async def cmd_pause(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /pause — pause trading via dashboard control table."""
    if update.effective_message is None:
        return
    if not _check_auth(update, context):
        return
    bot = _get_bot_ref(context)
    if bot is None:
        await update.effective_message.reply_text("❌ Bot reference not available.")
        return
    try:
        import trade_db as db
        db.set_control(bot.config.db_path, running=False)
        await update.effective_message.reply_text("⏸️ Trading <b>paused</b>.", parse_mode=ParseMode.HTML)
    except Exception as exc:
        await update.effective_message.reply_text(f"⚠️ Error: {exc}")


async def cmd_resume(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /resume — resume trading via dashboard control table."""
    if update.effective_message is None:
        return
    if not _check_auth(update, context):
        return
    bot = _get_bot_ref(context)
    if bot is None:
        await update.effective_message.reply_text("❌ Bot reference not available.")
        return
    try:
        import trade_db as db
        db.set_control(bot.config.db_path, running=True)
        await update.effective_message.reply_text("▶️ Trading <b>resumed</b>.", parse_mode=ParseMode.HTML)
    except Exception as exc:
        await update.effective_message.reply_text(f"⚠️ Error: {exc}")


async def cmd_positions(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /positions — list open MT5 positions for this bot's magic."""
    if update.effective_message is None:
        return
    if not _check_auth(update, context):
        return
    try:
        import MetaTrader5 as mt5
        bot = _get_bot_ref(context)
        magic = bot.config.magic if bot else None
        positions = mt5.positions_get() if magic is None else mt5.positions_get(magic=magic)
        if not positions:
            await update.effective_message.reply_text("📭 No open positions.")
            return
        lines = ["📋 <b>Open Positions</b>\n"]
        for pos in positions:
            ptype = "BUY" if pos.type == mt5.ORDER_TYPE_BUY else "SELL"
            lines.append(
                f"#{pos.ticket} | {pos.symbol} | {ptype} | "
                f"{pos.volume:.2f} lots | P/L: {pos.profit:+.2f}"
            )
        await update.effective_message.reply_text("\n".join(lines), parse_mode=ParseMode.HTML)
    except Exception as exc:
        await update.effective_message.reply_text(f"⚠️ Error: {exc}")


async def cmd_trades(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /trades — last N trades from DB."""
    if update.effective_message is None:
        return
    if not _check_auth(update, context):
        return
    bot = _get_bot_ref(context)
    db_path = bot.config.db_path if bot else "trading_data.db"
    try:
        import trade_db as db
        trades = db.get_recent_trades(db_path, limit=10)
        if not trades:
            await update.effective_message.reply_text("📭 No trades recorded yet.")
            return
        lines = ["📜 <b>Recent Trades</b>\n"]
        for t in trades:
            status = t.get("status", "OPEN")
            pnl_str = f"P/L: {t['pnl']:+.2f}" if t.get("pnl") is not None else "P/L: —"
            lines.append(
                f"#{t['ticket']} | {t['symbol']} | {t['direction']} | "
                f"{t['lot_size']:.2f} lots | {status} | {pnn_str}"
            )
        await update.effective_message.reply_text("\n".join(lines), parse_mode=ParseMode.HTML)
    except Exception as exc:
        await update.effective_message.reply_text(f"⚠️ Error: {exc}")


async def cmd_balance(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /balance — account balance and equity."""
    if update.effective_message is None:
        return
    if not _check_auth(update, context):
        return
    try:
        import MetaTrader5 as mt5
        acc = mt5.account_info()
        if acc is None:
            await update.effective_message.reply_text("⚠️ Could not retrieve account info.")
            return
        await update.effective_message.reply_text(
            f"💰 <b>Account Balance</b>\n"
            f"Balance: {acc.balance:.2f} {acc.currency}\n"
            f"Equity: {acc.equity:.2f} {acc.currency}\n"
            f"Margin: {acc.margin:.2f} {acc.currency}\n"
            f"Free Margin: {acc.margin_free:.2f} {acc.currency}",
            parse_mode=ParseMode.HTML,
        )
    except Exception as exc:
        await update.effective_message.reply_text(f"⚠️ Error: {exc}")


async def cmd_signal(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /signal — run strategy evaluation and report result."""
    if update.effective_message is None:
        return
    if not _check_auth(update, context):
        return
    bot = _get_bot_ref(context)
    if bot is None:
        await update.effective_message.reply_text("❌ Bot reference not available.")
        return
    try:
        df = bot.data_mod.get_ohlc()
        if df is None or len(df) < 2:
            await update.effective_message.reply_text("⚠️ Insufficient market data.")
            return
        signal = bot.strat.evaluate(df)
        direction_emoji = {"BUY": "🟢", "SELL": "🔴", "NONE": "⚪"}.get(signal.direction, "❓")
        await update.effective_message.reply_text(
            f"📡 <b>Latest Signal</b>\n"
            f"Direction: {direction_emoji} {signal.direction}\n"
            f"Symbol: {bot.config.symbol}\n"
            f"EMA{bot.config.ema_fast}: {signal.ema_fast:.5f}\n"
            f"EMA{bot.config.ema_slow}: {signal.ema_slow:.5f}\n"
            f"ATR: {signal.atr:.5f}",
            parse_mode=ParseMode.HTML,
        )
    except Exception as exc:
        await update.effective_message.reply_text(f"⚠️ Error: {exc}")


async def _unknown_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Reply to unrecognised commands with the help text."""
    if update.effective_message is None:
        return
    if not _check_auth(update, context):
        return
    await cmd_start(update, context)


# ============================================================
# TELEGRAM BOT CONTROLLER
# ============================================================

class TelegramBotController:
    """
    Manages the Telegram bot lifecycle in a dedicated daemon thread so it
    does not block the MT5 trading loop.

    Parameters
    ----------
    token   : Bot token from @BotFather
    chat_id : Your Telegram user / group chat ID
    notifier: TelegramNotifier instance for outbound messages
    forex_bot: Reference to the running ForexBot instance (stored in bot_data)
    authorized_user_id: Telegram user ID allowed to send commands (optional)
    """

    def __init__(
        self,
        token: str,
        chat_id: str,
        notifier: TelegramNotifier,
        forex_bot: Optional[object] = None,
        authorized_user_id: Optional[str] = None,
    ) -> None:
        if not TELEGRAM_AVAILABLE:
            raise RuntimeError(
                "python-telegram-bot is not installed. "
                "Run: pip install python-telegram-bot==20.7"
            )
        self.token = token
        self.chat_id = chat_id
        self.notifier = notifier
        self.authorized_user_id = authorized_user_id
        self._forex_bot = forex_bot
        self._thread: Optional[threading.Thread] = None
        self._app = None

    # ------------------------------------------------------------------
    def set_forex_bot(self, forex_bot: object) -> None:
        """Attach the ForexBot instance once it's instantiated."""
        self._forex_bot = forex_bot

    # ------------------------------------------------------------------
    def _build_app(self) -> "Application":
        app = (
            ApplicationBuilder()
            .token(self.token)
            .concurrent_updates(False)
            .build()
        )
        app.bot_data["forex_bot"] = self._forex_bot
        app.bot_data["authorized_user_id"] = self.authorized_user_id

        app.add_handler(CommandHandler("start",    cmd_start))
        app.add_handler(CommandHandler("status",   cmd_status))
        app.add_handler(CommandHandler("pause",    cmd_pause))
        app.add_handler(CommandHandler("resume",   cmd_resume))
        app.add_handler(CommandHandler("positions", cmd_positions))
        app.add_handler(CommandHandler("trades",   cmd_trades))
        app.add_handler(CommandHandler("balance",  cmd_balance))
        app.add_handler(CommandHandler("signal",   cmd_signal))
        app.add_handler(MessageHandler(filters.COMMAND, _unknown_command))

        return app

    # ------------------------------------------------------------------
    def _run(self) -> None:
        """Target for the daemon thread — runs the Telegram polling loop."""
        try:
            self._app = self._build_app()
            self.notifier._app = self._app  # share the same application
            logger.info("Telegram bot polling started.")
            self._app.run_polling(allowed_updates=Update.ALL_TYPES)
        except Exception as exc:
            logger.error("Telegram bot thread crashed: %s", exc)

    # ------------------------------------------------------------------
    def start(self) -> None:
        """Start the Telegram bot in a background daemon thread."""
        if self._thread and self._thread.is_alive():
            logger.warning("Telegram bot thread already running.")
            return
        self._thread = threading.Thread(target=self._run, daemon=True, name="TelegramBot")
        self._thread.start()
        logger.info("Telegram bot thread started.")

    # ------------------------------------------------------------------
    def stop(self) -> None:
        """Stop the Telegram bot gracefully."""
        if self._app is not None:
            try:
                import asyncio
                loop = asyncio.get_event_loop()
                if loop.is_running():
                    loop.call_soon_threadsafe(self._app.stop)
            except Exception as exc:
                logger.debug("Telegram stop error (non-fatal): %s", exc)
        logger.info("Telegram bot stop requested.")


# ============================================================
# FACTORY
# ============================================================

def create_telegram_components(forex_bot: Optional[object] = None):
    """
    Read env vars, create and wire the notifier + controller.
    Returns (controller, notifier) or (None, None) if not configured.

    Required environment variables:
      TELEGRAM_BOT_TOKEN  — from @BotFather
      TELEGRAM_CHAT_ID    — your numeric chat ID

    Optional:
      TELEGRAM_AUTHORIZED_USER_ID — restrict commands to this user ID
    """
    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.getenv("TELEGRAM_CHAT_ID", "").strip()
    authorized_user_id = os.getenv("TELEGRAM_AUTHORIZED_USER_ID", "").strip() or None

    # Fallback: use authorized user ID as chat ID if chat ID not explicitly set
    if not chat_id and authorized_user_id:
        chat_id = authorized_user_id

    if not token or not chat_id:
        logger.warning(
            "TELEGRAM_BOT_TOKEN or TELEGRAM_CHAT_ID not set — "
            "Telegram notifications disabled."
        )
        return None, None

    if not TELEGRAM_AVAILABLE:
        logger.warning(
            "python-telegram-bot not installed — "
            "run: pip install python-telegram-bot==20.7"
        )
        return None, None

    notifier = TelegramNotifier(token=token, chat_id=chat_id)
    controller = TelegramBotController(
        token=token,
        chat_id=chat_id,
        notifier=notifier,
        forex_bot=forex_bot,
        authorized_user_id=authorized_user_id,
    )
    return controller, notifier
