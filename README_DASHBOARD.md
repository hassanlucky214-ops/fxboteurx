# 🤖 Professional AI Trading Dashboard

A modular, institutional-grade trading workstation built with Streamlit, designed to look and feel like a Bloomberg Terminal, TradingView, or MetaTrader 5.

## 🚀 Quick Start

```bash
# Install dependencies (if not already installed)
pip install streamlit plotly pandas numpy scikit-learn psutil

# Run the dashboard
streamlit run dashboard.py
```

The dashboard opens at `http://localhost:8501`.

## 📁 Architecture

```
AI BOT V2/
├── dashboard.py              # Main entry point + navigation
├── trade_db.py               # Shared SQLite database layer
├── forex_bot_db.py           # Forex trading bot (unchanged)
├── trading_data.db           # Shared SQLite database
├── dashboard_styles.py       # CSS theming (dark/light mode)
├── dashboard_components.py   # Reusable UI components
├── dashboard_mt5.py          # MT5 utilities (read-only, safe imports)
├── dashboard_analytics.py    # Performance analytics & Plotly charts
└── dashboard_pages/          # Page modules (one file per page)
    ├── __init__.py
    ├── page_config.py        # Shared config, data loaders, formatters
    ├── home.py               # 🏠 Dashboard (overview)
    ├── live_trading.py       # 📈 Live Trading (real-time monitoring)
    ├── portfolio.py          # 💼 Portfolio (positions + history)
    ├── performance.py        # 📊 Performance Analytics
    ├── ai_analysis.py        # 🤖 AI Analysis
    ├── pattern_matching.py   # 🔍 Pattern Matching
    ├── risk_management.py    # ⚠️ Risk Management
    ├── economic_calendar.py  # 📰 Economic Calendar
    ├── market_scanner.py     # 📡 Market Scanner
    ├── trading_journal.py    # 📝 Trading Journal
    ├── trade_replay.py       # 🎬 Trade Replay
    ├── bot_health.py         # 🏥 Bot Health Monitor
    ├── notifications.py      # 🔔 Notifications
    └── settings.py           # ⚙️ Settings
```

## 📄 Pages

### 🏠 Dashboard
- 25+ professional metric cards with icons and color coding
- Account metrics (balance, equity, margin, P/L)
- Time-based P/L (today, weekly, monthly)
- Performance metrics (win rate, profit factor, expectancy)
- Drawdown & streak metrics
- System status (bot, MT5, DB, internet, heartbeat)
- Quick bot control (pause/resume, risk %, SL/TP multipliers)

### 📈 Live Trading
- Real-time bid/ask/spread
- Trend, signal, signal confidence
- All technical indicators (ATR, EMA 9/21, RSI, MACD, Bollinger Bands, ADX)
- Volume, market volatility
- Trading session detection, market open/closed
- Countdown to next candle
- Auto-refresh (1 second)
- Live candlestick chart with EMA overlays

### 💼 Portfolio
- Professional position cards for each open trade
- Ticket, direction, entry/current/SL/TP prices
- Floating P/L, lot size, R/R ratio, trade duration
- Action buttons (Close, Modify SL/TP, Break Even, Trailing Stop)
- Price chart with trade entry/exit markers
- Trade history table

### 📊 Performance Analytics
- Balance & equity curves
- Drawdown curve
- Daily/weekly/monthly profit charts
- Profit distribution histogram
- Win rate trend (rolling)
- Profit by hour, day, symbol, direction
- Profit calendar heatmap
- Monthly returns table
- Expectancy curve

### 🤖 AI Analysis
- Current trend, market structure, momentum
- Trend strength, volatility, risk level
- Support/resistance levels
- Recommended direction with confidence
- Expected TP/SL, trade probability
- AI reasoning (heuristic-based, ready for LLM integration)
- Historical similar trade win rate
- Future AI model integration placeholder

### 🔍 Pattern Matching
- Number of similar trades, historical win/loss rate
- Average profit/loss, average trade duration
- Best/worst similar trade
- Confidence score, recommended action
- Similarity percentage display
- Feature vector documentation

### ⚠️ Risk Management
- Kill switch / emergency stop
- Live risk gauges (daily loss, drawdown, risk per trade)
- Max daily/weekly/monthly loss limits
- Max drawdown, max open trades, max lot size
- Max trades per day, max consecutive losses
- Pause after losses, resume automatically
- Trading sessions, weekend/news/spread/volatility filters

### 📰 Economic Calendar
- Upcoming events with countdown
- Country, currency, impact level
- Forecast, previous, actual values
- Add custom events
- Architecture for future API integration

### 📡 Market Scanner
- Scans 10 symbols (EURUSD, GBPUSD, USDJPY, etc.)
- Trend, signal, confidence per symbol
- Spread, ATR, RSI
- Color-coded Buy/Sell/Neutral signals
- Auto-refresh support

### 📝 Trading Journal
- Journal entries per closed trade
- Entry/exit reasons, emotions, mistakes
- Lessons learned, confidence, market conditions
- Tags, screenshot placeholder
- Editable and saveable

### 🎬 Trade Replay
- Select any historical trade
- Candle-by-candle replay with slider
- Entry/exit/SL/TP markers on chart
- Indicator values at entry
- Price movement tracking

### 🏥 Bot Health Monitor
- Bot online status, MT5/DB/internet connected
- CPU, memory, disk usage gauges
- Bot uptime, loop execution time
- DB write speed, API latency
- Last trade/signal time, heartbeat
- Red warning if bot stops responding
- Health history table

### 🔔 Notifications
- Trade opened/closed, TP/SL hit
- Max drawdown, daily target/loss
- Connection lost, database error
- High impact news, risk warning
- Filter by severity, mark as read
- Create test notifications

### ⚙️ Settings
- Theme (dark/light), refresh interval
- Default symbol/timeframe
- Language, notification settings
- Broker information
- Backup database, export trades to CSV
- Clear notifications, reset settings
- Database statistics

## 🎨 Design Features

- **Institutional color palette** (Bloomberg/TradingView inspired)
- **Dark mode** optimized (light mode also available)
- **Modern metric cards** with icons and color coding
- **Status badges** with pulse animations
- **Circular gauges** (Plotly)
- **Progress bars** with threshold coloring
- **Professional position cards** with direction indicators
- **Smooth animations** and transitions
- **Responsive layout**
- **Interactive Plotly charts**
- **Custom CSS theming** via `dashboard_styles.py`

## 🔌 Compatibility

- **Backward compatible** with `forex_bot_db.py` and `trade_db.py`
- **No existing functionality removed** — all original features preserved
- **Graceful degradation** — works without MT5 installed
- **Safe imports** — all MT5 functions return None/empty when MT5 is unavailable
- **Shared SQLite database** — bot and dashboard read/write the same `trading_data.db`

## 🗄️ Database Schema

The `trade_db.py` module was extended with new tables (all additive):

| Table | Purpose |
|-------|---------|
| `trades` | Trade records (original, unchanged) |
| `bot_control` | Bot control settings (original, unchanged) |
| `journal` | Trade journal entries |
| `risk_settings` | Extended risk management settings |
| `notifications` | Notification center log |
| `bot_health` | Bot health monitoring records |
| `economic_events` | Economic calendar events |
| `scanner_cache` | Market scanner cache |
| `app_settings` | Dashboard app settings |

## 🔧 Future Integration Points

- **LLM AI Model**: Replace heuristic analysis in `ai_analysis.py` with an API call
- **Economic Calendar API**: Connect ForexFactory/Investing.com in `economic_calendar.py`
- **Broker API**: Add broker-specific APIs in `settings.py`
- **Additional Symbols**: Extend `DEFAULT_SCANNER_SYMBOLS` in `dashboard_mt5.py`
- **Custom Indicators**: Add new indicator functions in `dashboard_mt5.py`

## 📦 Dependencies

```
streamlit >= 1.60
plotly >= 6.0
pandas >= 2.0
numpy >= 2.0
scikit-learn >= 1.0
psutil >= 5.0
MetaTrader5 (optional — for live data)
streamlit-autorefresh (optional — for auto-refresh)