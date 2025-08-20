# DeFi Trading Bot - Kronos Research Style

A sophisticated quantitative trading bot designed for DeFi markets, implementing advanced portfolio management, risk controls, and multi-strategy trading.

## 🚀 Features

### Core Trading Capabilities
- **Multi-Strategy Framework**: Mean reversion, momentum, and arbitrage strategies
- **Cross-Chain Support**: Ethereum, Polygon, Arbitrum
- **Risk Management**: Position sizing, stop-loss, drawdown controls
- **Portfolio Management**: Real-time P&L tracking, position management
- **On-Chain Analysis**: Liquidity monitoring, volume analysis, token metrics

### Advanced Features
- **Quantitative Strategies**: Technical indicators, statistical analysis
- **DeFi Protocol Integration**: Uniswap, Aave, Compound support
- **Arbitrage Detection**: Cross-chain and cross-DEX opportunities
- **Real-Time Data**: Live price feeds, market data
- **Performance Analytics**: Comprehensive reporting and metrics

## 📋 Requirements

```bash
pip install -r requirements.txt
```

### Key Dependencies
- `web3` - Blockchain interaction
- `pandas` - Data analysis
- `numpy` - Numerical computations
- `aiohttp` - Async HTTP requests
- `talib` - Technical analysis
- `scipy` - Statistical analysis

## ⚙️ Configuration

Create a `.env` file with your configuration:

```bash
# Environment
ENV=development
DEBUG=true

# RPC URLs
ETH_RPC_URL=https://mainnet.infura.io/v3/YOUR_KEY
POLYGON_RPC_URL=https://polygon-mainnet.infura.io/v3/YOUR_KEY
ARBITRUM_RPC_URL=https://arbitrum-mainnet.infura.io/v3/YOUR_KEY

# Trading Parameters
MAX_POSITION_SIZE_USD=10000.0
MAX_SLIPPAGE_BPS=100
POSITION_SIZE_LIMIT=0.1
MAX_PORTFOLIO_DRAWDOWN=0.15

# API Keys (Optional)
COINGECKO_API_KEY=your_api_key
DUNE_API_KEY=your_api_key
```

## 🏃‍♂️ Running the Bot

```bash
python main.py
```

## 📊 Trading Strategies

### 1. Mean Reversion Strategy
- Uses Bollinger Bands and RSI
- Identifies oversold/overbought conditions
- Conservative risk management

### 2. Momentum Strategy
- MACD and moving average crossovers
- Trend following approach
- Dynamic position sizing

### 3. Arbitrage Strategy
- Cross-chain price differences
- DEX arbitrage opportunities
- Gas cost optimization

## 🛡️ Risk Management

### Position Limits
- Maximum 10% of portfolio per position
- 15% maximum portfolio drawdown
- 5% stop-loss on individual positions

### Portfolio Controls
- Real-time risk monitoring
- Dynamic position sizing
- Automated stop-loss execution

## 📈 Performance Tracking

The bot provides comprehensive performance analytics:
- Real-time P&L tracking
- Strategy-specific performance
- Risk metrics and drawdown analysis
- Trade history and execution logs

## 🔧 Architecture

```
├── config.py          # Configuration management
├── portfolio.py       # Portfolio and position management
├── strategies.py      # Trading strategies
├── data_feed.py       # Market data and on-chain analysis
├── main.py           # Main bot orchestrator
└── requirements.txt   # Dependencies
```

## 🚨 Important Notes

### Security
- Never commit real private keys
- Use environment variables for sensitive data
- Test with small amounts first

### Demo Mode
- The bot includes demo data for testing
- Uses public RPC endpoints
- No real trading in demo mode

### Production Deployment
- Use secure key management
- Implement proper monitoring
- Set appropriate position limits

## 📊 Sample Output

```
🚀 DeFi Trading Bot - Kronos Research Style
==================================================
2024-01-15 10:30:00 - INFO - Initializing DeFi Trading Bot...
2024-01-15 10:30:00 - INFO - Environment: development
2024-01-15 10:30:00 - INFO - Max Position Size: $10,000.00
2024-01-15 10:30:01 - INFO - Updated market data for 15 token-chain pairs
2024-01-15 10:30:02 - INFO - Generated 3 trading signals
2024-01-15 10:30:02 - INFO - Signal: BUY WETH on ethereum (confidence: 0.75)
2024-01-15 10:30:03 - INFO - BUY executed: WETH - Size: 2.5 @ $2,400.00 ($6,000.00)
```

## 🤝 Contributing

This bot is designed following Kronos Research principles:
- Quantitative approach to trading
- Risk-first mentality
- Technology-driven solutions
- Continuous optimization

## ⚠️ Disclaimer

This is educational software. Trading cryptocurrencies involves substantial risk. Never trade with funds you cannot afford to lose. Past performance does not guarantee future results.

## 📄 License

MIT License - See LICENSE file for details.
