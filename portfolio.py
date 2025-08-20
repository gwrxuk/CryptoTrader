"""
Portfolio management system with risk controls and position tracking.
"""
import asyncio
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass, field
from decimal import Decimal
import pandas as pd
import numpy as np
from web3 import Web3

from config import config, TOKEN_ADDRESSES


@dataclass
class Position:
    """Represents a trading position."""
    symbol: str
    token_address: str
    chain: str
    size: Decimal
    entry_price: Decimal
    current_price: Decimal
    timestamp: datetime
    strategy: str
    stop_loss: Optional[Decimal] = None
    take_profit: Optional[Decimal] = None
    
    @property
    def pnl_usd(self) -> Decimal:
        """Calculate unrealized PnL in USD."""
        return (self.current_price - self.entry_price) * self.size
    
    @property
    def pnl_percentage(self) -> Decimal:
        """Calculate unrealized PnL as percentage."""
        if self.entry_price == 0:
            return Decimal('0')
        return ((self.current_price - self.entry_price) / self.entry_price) * 100
    
    @property
    def position_value_usd(self) -> Decimal:
        """Current position value in USD."""
        return self.current_price * self.size


@dataclass
class PortfolioMetrics:
    """Portfolio performance metrics."""
    total_value_usd: Decimal
    total_pnl_usd: Decimal
    total_pnl_percentage: Decimal
    positions_count: int
    largest_position_percentage: Decimal
    drawdown: Decimal
    sharpe_ratio: Optional[Decimal] = None
    max_drawdown: Decimal = field(default=Decimal('0'))
    win_rate: Optional[Decimal] = None


class PortfolioManager:
    """Advanced portfolio management with risk controls."""
    
    def __init__(self):
        self.positions: Dict[str, Position] = {}
        self.cash_balance_usd = Decimal(str(config.MAX_POSITION_SIZE_USD * 10))
        self.trade_history: List[Dict] = []
        self.daily_returns: List[Decimal] = []
        self.portfolio_values: List[Tuple[datetime, Decimal]] = []
        self.logger = logging.getLogger(__name__)
        
        # Risk management parameters
        self.max_position_size = Decimal(str(config.POSITION_SIZE_LIMIT))
        self.max_drawdown_limit = Decimal(str(config.MAX_PORTFOLIO_DRAWDOWN))
        self.stop_loss_percentage = Decimal(str(config.STOP_LOSS_PERCENTAGE))
        
    async def add_position(self, position: Position) -> bool:
        """Add a new position with risk checks."""
        try:
            # Risk checks
            if not await self._risk_check_new_position(position):
                self.logger.warning(f"Risk check failed for position {position.symbol}")
                return False
            
            position_key = f"{position.symbol}_{position.chain}_{position.strategy}"
            
            # If position exists, update it (averaging)
            if position_key in self.positions:
                existing = self.positions[position_key]
                new_size = existing.size + position.size
                new_entry_price = (
                    (existing.entry_price * existing.size + position.entry_price * position.size) 
                    / new_size
                )
                existing.size = new_size
                existing.entry_price = new_entry_price
                existing.timestamp = position.timestamp
            else:
                self.positions[position_key] = position
            
            # Update cash balance
            position_cost = position.size * position.entry_price
            self.cash_balance_usd -= position_cost
            
            # Record trade
            self.trade_history.append({
                'timestamp': position.timestamp,
                'action': 'BUY',
                'symbol': position.symbol,
                'size': position.size,
                'price': position.entry_price,
                'strategy': position.strategy
            })
            
            self.logger.info(f"Added position: {position.symbol} - Size: {position.size} - Price: {position.entry_price}")
            return True
            
        except Exception as e:
            self.logger.error(f"Error adding position: {e}")
            return False
    
    async def close_position(self, position_key: str, close_price: Decimal, partial_size: Optional[Decimal] = None) -> bool:
        """Close a position (fully or partially)."""
        try:
            if position_key not in self.positions:
                self.logger.warning(f"Position {position_key} not found")
                return False
            
            position = self.positions[position_key]
            close_size = partial_size or position.size
            
            if close_size > position.size:
                self.logger.warning(f"Close size {close_size} exceeds position size {position.size}")
                return False
            
            # Calculate PnL
            pnl = (close_price - position.entry_price) * close_size
            
            # Update cash balance
            proceeds = close_size * close_price
            self.cash_balance_usd += proceeds
            
            # Record trade
            self.trade_history.append({
                'timestamp': datetime.now(),
                'action': 'SELL',
                'symbol': position.symbol,
                'size': close_size,
                'price': close_price,
                'pnl': pnl,
                'strategy': position.strategy
            })
            
            # Update or remove position
            if close_size == position.size:
                del self.positions[position_key]
                self.logger.info(f"Closed position: {position.symbol} - PnL: {pnl}")
            else:
                position.size -= close_size
                self.logger.info(f"Partially closed position: {position.symbol} - Remaining: {position.size}")
            
            return True
            
        except Exception as e:
            self.logger.error(f"Error closing position: {e}")
            return False
    
    async def update_prices(self, price_data: Dict[str, Decimal]):
        """Update current prices for all positions."""
        for position_key, position in self.positions.items():
            price_key = f"{position.symbol}_{position.chain}"
            if price_key in price_data:
                position.current_price = price_data[price_key]
        
        # Check stop losses and take profits
        await self._check_exit_conditions()
        
        # Update portfolio metrics
        await self._update_portfolio_metrics()
    
    async def get_portfolio_metrics(self) -> PortfolioMetrics:
        """Calculate current portfolio metrics."""
        total_value = self.cash_balance_usd
        total_pnl = Decimal('0')
        position_values = []
        
        for position in self.positions.values():
            position_value = position.position_value_usd
            total_value += position_value
            total_pnl += position.pnl_usd
            position_values.append(position_value)
        
        largest_position_pct = Decimal('0')
        if position_values and total_value > 0:
            largest_position_pct = max(position_values) / total_value * 100
        
        total_pnl_pct = Decimal('0')
        if total_value > 0:
            total_pnl_pct = (total_pnl / total_value) * 100
        
        # Calculate drawdown
        current_drawdown = await self._calculate_current_drawdown()
        
        return PortfolioMetrics(
            total_value_usd=total_value,
            total_pnl_usd=total_pnl,
            total_pnl_percentage=total_pnl_pct,
            positions_count=len(self.positions),
            largest_position_percentage=largest_position_pct,
            drawdown=current_drawdown,
            max_drawdown=await self._calculate_max_drawdown()
        )
    
    async def _risk_check_new_position(self, position: Position) -> bool:
        """Comprehensive risk checks for new positions."""
        # Check position size limit
        total_portfolio_value = await self._get_total_portfolio_value()
        position_value = position.size * position.entry_price
        position_percentage = position_value / total_portfolio_value
        
        if position_percentage > self.max_position_size:
            self.logger.warning(f"Position size {position_percentage:.2%} exceeds limit {self.max_position_size:.2%}")
            return False
        
        # Check available cash
        if position_value > self.cash_balance_usd:
            self.logger.warning(f"Insufficient cash: {self.cash_balance_usd} < {position_value}")
            return False
        
        # Check maximum drawdown
        current_drawdown = await self._calculate_current_drawdown()
        if current_drawdown > self.max_drawdown_limit:
            self.logger.warning(f"Portfolio drawdown {current_drawdown:.2%} exceeds limit")
            return False
        
        return True
    
    async def _check_exit_conditions(self):
        """Check stop loss and take profit conditions."""
        positions_to_close = []
        
        for position_key, position in self.positions.items():
            # Stop loss check
            if position.stop_loss and position.current_price <= position.stop_loss:
                positions_to_close.append((position_key, position.current_price, "STOP_LOSS"))
            
            # Take profit check
            elif position.take_profit and position.current_price >= position.take_profit:
                positions_to_close.append((position_key, position.current_price, "TAKE_PROFIT"))
        
        # Execute closes
        for position_key, price, reason in positions_to_close:
            self.logger.info(f"Closing position {position_key} due to {reason} at {price}")
            await self.close_position(position_key, price)
    
    async def _get_total_portfolio_value(self) -> Decimal:
        """Get total portfolio value including cash and positions."""
        total_value = self.cash_balance_usd
        for position in self.positions.values():
            total_value += position.position_value_usd
        return total_value
    
    async def _calculate_current_drawdown(self) -> Decimal:
        """Calculate current drawdown from peak."""
        if not self.portfolio_values:
            return Decimal('0')
        
        current_value = await self._get_total_portfolio_value()
        peak_value = max(value for _, value in self.portfolio_values)
        
        if peak_value == 0:
            return Decimal('0')
        
        drawdown = (peak_value - current_value) / peak_value
        return max(Decimal('0'), drawdown)
    
    async def _calculate_max_drawdown(self) -> Decimal:
        """Calculate maximum historical drawdown."""
        if len(self.portfolio_values) < 2:
            return Decimal('0')
        
        values = [value for _, value in self.portfolio_values]
        peak = values[0]
        max_dd = Decimal('0')
        
        for value in values[1:]:
            if value > peak:
                peak = value
            else:
                drawdown = (peak - value) / peak
                max_dd = max(max_dd, drawdown)
        
        return max_dd
    
    async def _update_portfolio_metrics(self):
        """Update portfolio tracking metrics."""
        current_value = await self._get_total_portfolio_value()
        current_time = datetime.now()
        
        # Add to portfolio values history
        self.portfolio_values.append((current_time, current_value))
        
        # Keep only last 30 days of data
        cutoff_date = current_time - timedelta(days=30)
        self.portfolio_values = [
            (time, value) for time, value in self.portfolio_values 
            if time > cutoff_date
        ]
        
        # Calculate daily returns if we have previous day data
        if len(self.portfolio_values) > 1:
            prev_value = self.portfolio_values[-2][1]
            if prev_value > 0:
                daily_return = (current_value - prev_value) / prev_value
                self.daily_returns.append(daily_return)
                
                # Keep only last 30 days
                if len(self.daily_returns) > 30:
                    self.daily_returns = self.daily_returns[-30:]
    
    def get_position_summary(self) -> pd.DataFrame:
        """Get summary of all positions as DataFrame."""
        if not self.positions:
            return pd.DataFrame()
        
        data = []
        for position in self.positions.values():
            data.append({
                'Symbol': position.symbol,
                'Chain': position.chain,
                'Strategy': position.strategy,
                'Size': float(position.size),
                'Entry Price': float(position.entry_price),
                'Current Price': float(position.current_price),
                'PnL USD': float(position.pnl_usd),
                'PnL %': float(position.pnl_percentage),
                'Position Value': float(position.position_value_usd),
                'Timestamp': position.timestamp
            })
        
        return pd.DataFrame(data)
    
    def get_trade_history(self) -> pd.DataFrame:
        """Get trade history as DataFrame."""
        if not self.trade_history:
            return pd.DataFrame()
        
        return pd.DataFrame(self.trade_history)
    
    async def rebalance_portfolio(self, target_allocations: Dict[str, Decimal]):
        """Rebalance portfolio to target allocations."""
        # This would implement portfolio rebalancing logic
        # For now, it's a placeholder for future implementation
        self.logger.info("Portfolio rebalancing requested - feature to be implemented")
        pass
