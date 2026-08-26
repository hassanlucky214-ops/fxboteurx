# Trade database + dashboard — setup

## New files
- `trade_db.py` — SQLite layer shared by the bot and the dashboard (trades,
  bot control, similar-trade lookup, performance stats).
- `forex_bot_db.py` — your original `forex_bot.py`, extended to log every
  trade to the database, reconcile closes, poll live control settings from
  the dashboard each iteration, and log a similar-trade win-rate advisory
  before each entry (informational only — it does not block or change
  trades on its own; say the word if you want it to filter trades below a
  win-rate threshold instead).
- `dashboard.py` — Streamlit app: open positions, trade history, a
  profit/loss shaded-region price chart, and the similar-trade explorer.

## How the pieces talk to each other
Both processes point at the same `trading_data.db` SQLite file. The bot
writes trades; the dashboard reads them and writes to a single `bot_control`
row that the bot polls at the top of every loop iteration. There's no
network call between them — just the same file on disk, so **run both on
the same machine**, in the same folder.

## Setup
```
pip install MetaTrader5 numpy pandas streamlit plotly scikit-learn
```

1. Set `MT5_LOGIN`, `MT5_PASSWORD`, `MT5_SERVER` env vars (the hardcoded
   credentials from your uploaded file were removed the same way as before —
   see the note below).
2. Run the bot: `python forex_bot_db.py`
3. In a separate terminal, run the dashboard: `streamlit run dashboard.py`
   — opens at `http://localhost:8501`.

## What "identify similar trade patterns" does right now
Every closed trade is stored with its entry-time EMA separation, ATR%, and
hour of day. When a new signal fires, the bot (and the dashboard's explorer)
runs a nearest-neighbor search (scikit-learn) over past closed trades in the
same direction and reports the win rate among the 5 closest matches. With
only a few trades logged this won't mean much yet — it gets more useful as
`trading_data.db` fills up. You picked "start fresh" rather than backfilling
from `forex_bot.log`, so it begins empty; the log doesn't contain entry-time
indicator values anyway, only price/EMA/ATR at signal time without the trade
outcome, so a real backfill would need re-deriving outcomes from MT5's
trade history rather than the log file.

## Profit/loss chart
On Windows with the MT5 terminal open, the chart pulls real recent price
history behind the shaded regions. Off Windows (e.g. just previewing the
dashboard), it falls back to plotting each trade's own entry→exit points
without the background price line — the shaded green/red regions still work
either way, since those come from your logged trades, not from MT5.

## Same credential note as last time
Your uploaded `forex_bot.py` still had a live login/password hardcoded in
the entry point. `forex_bot_db.py` reads them from `MT5_LOGIN` /
`MT5_PASSWORD` / `MT5_SERVER` env vars instead, same as `forex_bot_v2.py`
from before.

## Tested before delivery
`trade_db.py`'s writes, reconciliation, similar-trade lookup, and control
table were all exercised against synthetic trade data. `forex_bot_db.py`'s
new `_reconcile_closed_trades()` and `_apply_live_control()` methods were
tested against a stubbed MT5 module. `dashboard.py` was run headlessly
against a seeded database and confirmed to render without errors. The parts
that require a live MT5 terminal (order placement, real price fetch) can
only be verified on your Windows machine, same as always.
