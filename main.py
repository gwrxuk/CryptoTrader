"""
Main trading bot application.
"""
import asyncio
import logging
import signal
import sys
from datetime import datetime, timedelta
from typing import Dict, List
from decimal import Decimal

from portfolio import PortfolioManager, Position
from strategies import StrategyManager, Signal
from data_feed import MarketDataManager
from config import config


class TradingBot:
    """Main trading bot orchestrator."""
    
    def __init__(self):
        self.logger = self._setup_logging()
        self.portfolio_manager = PortfolioManager()
        self.strategy_manager = StrategyManager(self.portfolio_manager)
        self.market_data_manager = MarketDataManager()
        
        self.is_running = False
        self.update_interval = 60  # seconds
        self.performance_stats = {}
        
    def _setup_logging(self) -> logging.Logger:
        """Setup logging configuration."""
        logging.basicConfig(
            level=logging.INFO if not config.DEBUG else logging.DEBUG,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            handlers=[
                logging.FileHandler('trading_bot.log'),
                logging.StreamHandler(sys.stdout)
            ]
        )
        return logging.getLogger(__name__)
    
    async def initialize(self):
        """Initialize the trading bot."""
        self.logger.info("Initializing DeFi Trading Bot...")
        self.logger.info(f"Environment: {config.ENV}")
        self.logger.info(f"Max Position Size: ${config.MAX_POSITION_SIZE_USD:,.2f}")
        self.logger.info(f"Max Portfolio Drawdown: {config.MAX_PORTFOLIO_DRAWDOWN:.1%}")
        
        # Initialize market data
        await self.market_data_manager.initialize()
        
        # Setup signal handlers for graceful shutdown
        signal.signal(signal.SIGINT, self._signal_handler)
        signal.signal(signal.SIGTERM, self._signal_handler)
        
        self.logger.info("Trading bot initialized successfully!")
    
    def _signal_handler(self, signum, frame):
        """Handle shutdown signals."""
        self.logger.info(f"Received signal {signum}, shutting down gracefully...")
        self.is_running = False
    
    async def start(self):
        """Start the main trading loop."""
        self.is_running = True
        self.logger.info("Starting trading bot...")
        
        iteration = 0
        last_performance_update = datetime.now()
        
        try:
            while self.is_running:
                iteration += 1
                cycle_start = datetime.now()
                
                self.logger.info(f"=== Trading Cycle {iteration} ===")
                
                try:
                    # 1. Update market data
                    await self._update_market_data()
                    
                    # 2. Generate trading signals
                    signals = await self._generate_signals()
                    
                    # 3. Execute trades based on signals
                    await self._execute_trades(signals)
                    
                    # 4. Update portfolio and risk management
                    await self._update_portfolio()
                    
                    # 5. Performance reporting (every 10 cycles or 10 minutes)
                    if (iteration % 10 == 0 or 
                        datetime.now() - last_performance_update > timedelta(minutes=10)):
                        await self._report_performance()
                        last_performance_update = datetime.now()
                    
                    # 6. Risk checks and position management
                    await self._risk_management()
                    
                except Exception as e:
                    self.logger.error(f"Error in trading cycle {iteration}: {e}")
                
                # Calculate cycle time and sleep
                cycle_time = (datetime.now() - cycle_start).total_seconds()
                self.logger.debug(f"Cycle {iteration} completed in {cycle_time:.2f}s")
                
                sleep_time = max(0, self.update_interval - cycle_time)
                if sleep_time > 0:
                    await asyncio.sleep(sleep_time)
                
        except KeyboardInterrupt:
            self.logger.info("Received keyboard interrupt")
        except Exception as e:
            self.logger.error(f"Unexpected error in main loop: {e}")
        finally:
            await self._shutdown()
    
    async def _update_market_data(self):
        """Update market data and prices."""
        try:
            # Get fresh market data
            market_data = await self.market_data_manager.get_market_data()
            current_prices = await self.market_data_manager.get_current_prices()
            
            # Update portfolio with current prices
            await self.portfolio_manager.update_prices(current_prices)
            
            self.logger.debug(f"Updated prices for {len(current_prices)} tokens")
            
        except Exception as e:
            self.logger.error(f"Error updating market data: {e}")
    
    async def _generate_signals(self) -> List[Signal]:
        """Generate trading signals from all strategies."""
        try:
            market_data = await self.market_data_manager.get_market_data()
            signals = await self.strategy_manager.generate_all_signals(market_data)
            
            self.logger.info(f"Generated {len(signals)} trading signals")
            
            # Log signal details
            for signal in signals[:5]:  # Log top 5 signals
                self.logger.info(
                    f"Signal: {signal.action} {signal.symbol} on {signal.chain} "
                    f"(confidence: {signal.confidence:.2f}, strategy: {signal.strategy_name})"
                )
            
            return signals
            
        except Exception as e:
            self.logger.error(f"Error generating signals: {e}")
            return []
    
    async def _execute_trades(self, signals: List[Signal]):
        """Execute trades based on signals."""
        executed_count = 0
        
        for signal in signals:
            try:
                if signal.action == 'BUY':
                    success = await self._execute_buy_signal(signal)
                elif signal.action == 'SELL':
                    success = await self._execute_sell_signal(signal)
                else:
                    continue  # HOLD signals don't require execution
                
                if success:
                    executed_count += 1
                    
            except Exception as e:
                self.logger.error(f"Error executing signal for {signal.symbol}: {e}")
        
        if executed_count > 0:
            self.logger.info(f"Successfully executed {executed_count} trades")
    
    async def _execute_buy_signal(self, signal: Signal) -> bool:
        """Execute a buy signal."""
        try:
            # Calculate position size
            portfolio_metrics = await self.portfolio_manager.get_portfolio_metrics()
            position_size_usd = self.portfolio_manager.cash_balance_usd * signal.size_percentage
            
            # Limit position size
            max_position_usd = portfolio_metrics.total_value_usd * Decimal(str(config.POSITION_SIZE_LIMIT))
            position_size_usd = min(position_size_usd, max_position_usd)
            
            if position_size_usd < Decimal('100'):  # Minimum position size
                self.logger.debug(f"Position size too small for {signal.symbol}: ${position_size_usd}")
                return False
            
            # Get current price (in real implementation, this would be the execution price)
            current_prices = await self.market_data_manager.get_current_prices()
            price_key = f"{signal.symbol}_{signal.chain}"
            
            if price_key not in current_prices:
                self.logger.warning(f"No price available for {price_key}")
                return False
            
            entry_price = current_prices[price_key]
            position_size = position_size_usd / entry_price
            
            # Create position
            position = Position(
                symbol=signal.symbol,
                token_address="",  # Would be filled with actual address
                chain=signal.chain,
                size=position_size,
                entry_price=entry_price,
                current_price=entry_price,
                timestamp=datetime.now(),
                strategy=signal.strategy_name,
                stop_loss=signal.stop_loss,
                take_profit=signal.take_profit
            )
            
            # Add position to portfolio
            success = await self.portfolio_manager.add_position(position)
            
            if success:
                self.logger.info(
                    f"BUY executed: {signal.symbol} on {signal.chain} "
                    f"- Size: {position_size:.4f} @ ${entry_price:.4f} "
                    f"(${position_size_usd:.2f})"
                )
            
            return success
            
        except Exception as e:
            self.logger.error(f"Error executing buy signal: {e}")
            return False
    
    async def _execute_sell_signal(self, signal: Signal) -> bool:
        """Execute a sell signal."""
        try:
            # Find matching position to sell
            position_key = f"{signal.symbol}_{signal.chain}_{signal.strategy_name}"
            
            if position_key not in self.portfolio_manager.positions:
                self.logger.debug(f"No position found to sell: {position_key}")
                return False
            
            # Get current price
            current_prices = await self.market_data_manager.get_current_prices()
            price_key = f"{signal.symbol}_{signal.chain}"
            
            if price_key not in current_prices:
                self.logger.warning(f"No price available for {price_key}")
                return False
            
            exit_price = current_prices[price_key]
            
            # Close position
            success = await self.portfolio_manager.close_position(position_key, exit_price)
            
            if success:
                self.logger.info(
                    f"SELL executed: {signal.symbol} on {signal.chain} "
                    f"@ ${exit_price:.4f}"
                )
            
            return success
            
        except Exception as e:
            self.logger.error(f"Error executing sell signal: {e}")
            return False
    
    async def _update_portfolio(self):
        """Update portfolio metrics and tracking."""
        try:
            metrics = await self.portfolio_manager.get_portfolio_metrics()
            
            self.logger.debug(
                f"Portfolio: ${metrics.total_value_usd:.2f} "
                f"(PnL: ${metrics.total_pnl_usd:.2f}, "
                f"{metrics.total_pnl_percentage:.2f}%)"
            )
            
        except Exception as e:
            self.logger.error(f"Error updating portfolio: {e}")
    
    async def _report_performance(self):
        """Generate and log performance report."""
        try:
            metrics = await self.portfolio_manager.get_portfolio_metrics()
            
            self.logger.info("=== PERFORMANCE REPORT ===")
            self.logger.info(f"Total Portfolio Value: ${metrics.total_value_usd:,.2f}")
            self.logger.info(f"Total PnL: ${metrics.total_pnl_usd:,.2f} ({metrics.total_pnl_percentage:.2f}%)")
            self.logger.info(f"Active Positions: {metrics.positions_count}")
            self.logger.info(f"Cash Balance: ${self.portfolio_manager.cash_balance_usd:,.2f}")
            self.logger.info(f"Current Drawdown: {metrics.drawdown:.2%}")
            self.logger.info(f"Max Drawdown: {metrics.max_drawdown:.2%}")
            self.logger.info(f"Largest Position: {metrics.largest_position_percentage:.1f}%")
            
            # Strategy performance
            strategy_perf = self.strategy_manager.get_strategy_performance()
            self.logger.info("Strategy Status:")
            for name, perf in strategy_perf.items():
                status = "ACTIVE" if perf['is_active'] else "INACTIVE"
                self.logger.info(f"  {name}: {status}")
            
            # Position summary
            if metrics.positions_count > 0:
                position_df = self.portfolio_manager.get_position_summary()
                self.logger.info("Active Positions:")
                for _, pos in position_df.iterrows():
                    self.logger.info(
                        f"  {pos['Symbol']} ({pos['Chain']}): "
                        f"${pos['Position Value']:.2f} "
                        f"(PnL: {pos['PnL %']:.2f}%)"
                    )
            
            self.logger.info("=== END REPORT ===")
            
        except Exception as e:
            self.logger.error(f"Error generating performance report: {e}")
    
    async def _risk_management(self):
        """Perform risk management checks."""
        try:
            metrics = await self.portfolio_manager.get_portfolio_metrics()
            
            # Check maximum drawdown
            if metrics.drawdown > Decimal(str(config.MAX_PORTFOLIO_DRAWDOWN)):
                self.logger.warning(
                    f"Portfolio drawdown {metrics.drawdown:.2%} exceeds limit "
                    f"{config.MAX_PORTFOLIO_DRAWDOWN:.2%} - Consider reducing positions"
                )
            
            # Check position concentration
            if metrics.largest_position_percentage > 15:  # 15% concentration limit
                self.logger.warning(
                    f"Position concentration {metrics.largest_position_percentage:.1f}% "
                    f"is high - Consider diversifying"
                )
            
            # Update strategy parameters based on performance
            # This would include more sophisticated performance analysis
            performance_data = {
                strategy.name: {
                    'total_pnl': float(metrics.total_pnl_usd),
                    'win_rate': 0.6,  # Would be calculated from trade history
                    'avg_holding_period': 2.5,  # Would be calculated
                    'success_rate': 0.7
                }
                for strategy in self.strategy_manager.strategies
            }
            
            await self.strategy_manager.update_all_strategies(performance_data)
            
        except Exception as e:
            self.logger.error(f"Error in risk management: {e}")
    
    async def _shutdown(self):
        """Graceful shutdown procedures."""
        self.logger.info("Shutting down trading bot...")
        
        try:
            # Final performance report
            await self._report_performance()
            
            # Save state (in production, this would save to database)
            trade_history = self.portfolio_manager.get_trade_history()
            if not trade_history.empty:
                trade_history.to_csv('trade_history.csv', index=False)
                self.logger.info("Trade history saved to trade_history.csv")
            
            position_summary = self.portfolio_manager.get_position_summary()
            if not position_summary.empty:
                position_summary.to_csv('final_positions.csv', index=False)
                self.logger.info("Final positions saved to final_positions.csv")
            
        except Exception as e:
            self.logger.error(f"Error during shutdown: {e}")
        
        self.logger.info("Trading bot shutdown complete")


async def main():
    """Main entry point."""
    print("🚀 DeFi Trading Bot - Kronos Research Style")
    print("=" * 50)
    
    bot = TradingBot()
    
    try:
        await bot.initialize()
        await bot.start()
    except KeyboardInterrupt:
        print("\n👋 Trading bot stopped by user")
    except Exception as e:
        print(f"❌ Fatal error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    # Run the trading bot
    asyncio.run(main())
