"""
Demo version of the trading bot with simulated data for showcase purposes.
"""
import asyncio
import logging
import time
import random
from datetime import datetime, timedelta
from decimal import Decimal
import pandas as pd
import numpy as np

from portfolio import PortfolioManager, Position
from strategies import StrategyManager, Signal
from data_feed import MarketDataManager
from config import config

class DemoTradingBot:
    """Demo trading bot with simulated market data."""
    
    def __init__(self):
        self.logger = self._setup_logging()
        self.portfolio_manager = PortfolioManager()
        self.strategy_manager = StrategyManager(self.portfolio_manager)
        self.market_data_manager = MarketDataManager()
        
        # Demo state
        self.demo_prices = {
            'WETH_ethereum': 2400.0,
            'WBTC_ethereum': 45000.0,
            'USDC_ethereum': 1.0,
            'USDT_ethereum': 1.0,
            'DAI_ethereum': 1.0
        }
        
        self.is_running = False
        self.cycle_count = 0
        
    def _setup_logging(self):
        """Setup logging for demo."""
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(levelname)s - %(message)s'
        )
        return logging.getLogger(__name__)
    
    def _generate_demo_market_data(self) -> dict:
        """Generate realistic demo market data."""
        market_data = {}
        
        # Generate 30 days of hourly data for each token
        tokens = ['WETH', 'WBTC', 'USDC', 'USDT', 'DAI']
        chains = ['ethereum']
        
        for token in tokens:
            for chain in chains:
                key = f"{token}_{chain}"
                
                # Create demo price series
                dates = pd.date_range(
                    start=datetime.now() - timedelta(days=30), 
                    end=datetime.now(), 
                    freq='1h'
                )
                
                # Use current demo price as base
                base_price = self.demo_prices.get(key, 100.0)
                
                # Generate realistic price movement
                np.random.seed(42)  # For consistent demo data
                
                if token in ['USDC', 'USDT', 'DAI']:  # Stablecoins
                    volatility = 0.002  # 0.2% volatility
                    returns = np.random.normal(0, volatility, len(dates))
                else:  # Volatile assets
                    volatility = 0.02  # 2% volatility
                    returns = np.random.normal(0, volatility, len(dates))
                
                prices = [base_price]
                for ret in returns[1:]:
                    prices.append(prices[-1] * (1 + ret))
                
                # Create OHLCV data
                data = []
                for i, (date, price) in enumerate(zip(dates, prices)):
                    high = price * (1 + abs(np.random.normal(0, 0.005)))
                    low = price * (1 - abs(np.random.normal(0, 0.005)))
                    open_price = prices[i-1] if i > 0 else price
                    volume = np.random.uniform(1000, 10000)
                    
                    data.append({
                        'timestamp': date,
                        'open': open_price,
                        'high': high,
                        'low': low,
                        'close': price,
                        'volume': volume
                    })
                
                df = pd.DataFrame(data)
                df.set_index('timestamp', inplace=True)
                market_data[key] = df
                
                # Update current demo price
                self.demo_prices[key] = prices[-1]
        
        return market_data
    
    def _simulate_price_movement(self):
        """Simulate realistic price movements."""
        for key in self.demo_prices:
            current_price = self.demo_prices[key]
            
            if any(stable in key for stable in ['USDC', 'USDT', 'DAI']):
                # Stablecoin: small movements around $1
                change = random.uniform(-0.005, 0.005)  # ±0.5%
            else:
                # Volatile asset: larger movements
                change = random.uniform(-0.03, 0.03)  # ±3%
            
            new_price = current_price * (1 + change)
            self.demo_prices[key] = max(0.01, new_price)  # Prevent negative prices
    
    async def run_demo_cycle(self):
        """Run a single demo trading cycle."""
        self.cycle_count += 1
        
        try:
            self.logger.info(f"🔄 Demo Cycle {self.cycle_count}")
            
            # 1. Simulate price movements
            self._simulate_price_movement()
            
            # 2. Generate demo market data
            market_data = self._generate_demo_market_data()
            
            # 3. Update portfolio with current prices
            current_prices = {k: Decimal(str(v)) for k, v in self.demo_prices.items()}
            await self.portfolio_manager.update_prices(current_prices)
            
            # 4. Generate trading signals
            signals = await self.strategy_manager.generate_all_signals(market_data)
            
            if signals:
                self.logger.info(f"📊 Generated {len(signals)} trading signals:")
                for signal in signals[:3]:  # Show top 3
                    self.logger.info(
                        f"   {signal.action} {signal.symbol} on {signal.chain} "
                        f"(confidence: {signal.confidence:.2f})"
                    )
            
            # 5. Execute some demo trades (randomly)
            for signal in signals[:2]:  # Execute up to 2 signals
                if random.random() < 0.3:  # 30% chance to execute
                    await self._execute_demo_trade(signal)
            
            # 6. Display portfolio status
            await self._display_portfolio_status()
            
        except Exception as e:
            self.logger.error(f"Error in demo cycle: {e}")
    
    async def _execute_demo_trade(self, signal: Signal):
        """Execute a demo trade."""
        try:
            if signal.action == 'BUY':
                # Calculate position size (2% of portfolio)
                portfolio_metrics = await self.portfolio_manager.get_portfolio_metrics()
                position_size_usd = portfolio_metrics.total_value_usd * Decimal('0.02')
                
                entry_price = Decimal(str(self.demo_prices[f"{signal.symbol}_{signal.chain}"]))
                position_size = position_size_usd / entry_price
                
                # Create and add position
                position = Position(
                    symbol=signal.symbol,
                    token_address="demo_address",
                    chain=signal.chain,
                    size=position_size,
                    entry_price=entry_price,
                    current_price=entry_price,
                    timestamp=datetime.now(),
                    strategy=signal.strategy_name,
                    stop_loss=signal.stop_loss,
                    take_profit=signal.take_profit
                )
                
                success = await self.portfolio_manager.add_position(position)
                if success:
                    self.logger.info(
                        f"✅ BUY executed: {signal.symbol} - "
                        f"Size: {position_size:.4f} @ ${entry_price:.2f}"
                    )
            
            elif signal.action == 'SELL':
                # Find position to sell
                position_key = f"{signal.symbol}_{signal.chain}_{signal.strategy_name}"
                if position_key in self.portfolio_manager.positions:
                    exit_price = Decimal(str(self.demo_prices[f"{signal.symbol}_{signal.chain}"]))
                    success = await self.portfolio_manager.close_position(position_key, exit_price)
                    if success:
                        self.logger.info(f"✅ SELL executed: {signal.symbol} @ ${exit_price:.2f}")
                        
        except Exception as e:
            self.logger.error(f"Error executing demo trade: {e}")
    
    async def _display_portfolio_status(self):
        """Display current portfolio status."""
        try:
            metrics = await self.portfolio_manager.get_portfolio_metrics()
            
            self.logger.info(f"💼 Portfolio Status:")
            self.logger.info(f"   Total Value: ${metrics.total_value_usd:,.2f}")
            self.logger.info(f"   P&L: ${metrics.total_pnl_usd:,.2f} ({metrics.total_pnl_percentage:.2f}%)")
            self.logger.info(f"   Positions: {metrics.positions_count}")
            self.logger.info(f"   Cash: ${self.portfolio_manager.cash_balance_usd:,.2f}")
            
            if metrics.positions_count > 0:
                positions_df = self.portfolio_manager.get_position_summary()
                self.logger.info("   Active Positions:")
                for _, pos in positions_df.iterrows():
                    pnl_color = "🟢" if pos['PnL %'] >= 0 else "🔴"
                    self.logger.info(
                        f"     {pnl_color} {pos['Symbol']}: ${pos['Position Value']:,.2f} "
                        f"({pos['PnL %']:+.2f}%)"
                    )
            
        except Exception as e:
            self.logger.error(f"Error displaying portfolio status: {e}")
    
    async def run_demo(self, cycles: int = 10):
        """Run the demo for a specified number of cycles."""
        self.logger.info("🚀 Starting DeFi Trading Bot Demo")
        self.logger.info(f"Running {cycles} demo cycles...")
        self.logger.info("=" * 60)
        
        self.is_running = True
        
        try:
            for i in range(cycles):
                if not self.is_running:
                    break
                    
                await self.run_demo_cycle()
                
                # Add some realistic delays
                if i < cycles - 1:
                    await asyncio.sleep(2)  # 2 seconds between cycles
                    
            # Final summary
            await self._final_summary()
            
        except KeyboardInterrupt:
            self.logger.info("Demo interrupted by user")
        except Exception as e:
            self.logger.error(f"Demo error: {e}")
        finally:
            self.is_running = False
    
    async def _final_summary(self):
        """Display final demo summary."""
        self.logger.info("=" * 60)
        self.logger.info("📊 DEMO SUMMARY")
        self.logger.info("=" * 60)
        
        # Portfolio metrics
        metrics = await self.portfolio_manager.get_portfolio_metrics()
        self.logger.info(f"Final Portfolio Value: ${metrics.total_value_usd:,.2f}")
        self.logger.info(f"Total P&L: ${metrics.total_pnl_usd:,.2f} ({metrics.total_pnl_percentage:.2f}%)")
        self.logger.info(f"Max Drawdown: {metrics.max_drawdown:.2%}")
        
        # Trade history
        trades_df = self.portfolio_manager.get_trade_history()
        if not trades_df.empty:
            total_trades = len(trades_df)
            profitable_trades = len(trades_df[trades_df.get('pnl', 0) > 0])
            win_rate = (profitable_trades / total_trades) * 100 if total_trades > 0 else 0
            
            self.logger.info(f"Total Trades: {total_trades}")
            self.logger.info(f"Win Rate: {win_rate:.1f}%")
        
        # Strategy performance
        strategy_perf = self.strategy_manager.get_strategy_performance()
        self.logger.info("Strategy Status:")
        for name, perf in strategy_perf.items():
            status = "✅ Active" if perf['is_active'] else "❌ Inactive"
            self.logger.info(f"  {name}: {status}")
        
        self.logger.info("=" * 60)
        self.logger.info("Demo completed! Check the web UI at http://localhost:8080")

async def main():
    """Main demo function."""
    print("🎯 DeFi Trading Bot - Interactive Demo")
    print("This demo showcases the trading bot with simulated market data")
    print("=" * 60)
    
    demo_bot = DemoTradingBot()
    
    try:
        # Run demo with 15 cycles (about 30 seconds)
        await demo_bot.run_demo(cycles=15)
    except KeyboardInterrupt:
        print("\n👋 Demo stopped by user")

if __name__ == "__main__":
    asyncio.run(main())
