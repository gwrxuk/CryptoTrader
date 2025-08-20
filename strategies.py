"""
Quantitative trading strategies for DeFi markets.
"""
import asyncio
import logging
from abc import ABC, abstractmethod
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple, Any
from dataclasses import dataclass
from decimal import Decimal
import pandas as pd
import numpy as np
from scipy import stats
# import talib  # Will implement simple RSI calculation

from portfolio import Position, PortfolioManager
from config import config


@dataclass
class Signal:
    """Trading signal from a strategy."""
    strategy_name: str
    symbol: str
    chain: str
    action: str  # BUY, SELL, HOLD
    confidence: Decimal  # 0.0 to 1.0
    target_price: Optional[Decimal] = None
    stop_loss: Optional[Decimal] = None
    take_profit: Optional[Decimal] = None
    size_percentage: Decimal = Decimal('0.05')  # 5% of portfolio
    timestamp: datetime = None
    metadata: Dict[str, Any] = None
    
    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = datetime.now()
        if self.metadata is None:
            self.metadata = {}


class BaseStrategy(ABC):
    """Abstract base class for trading strategies."""
    
    def __init__(self, name: str, portfolio_manager: PortfolioManager):
        self.name = name
        self.portfolio_manager = portfolio_manager
        self.logger = logging.getLogger(f"strategy.{name}")
        self.is_active = True
        self.performance_metrics = {}
        
    @abstractmethod
    async def generate_signals(self, market_data: Dict[str, pd.DataFrame]) -> List[Signal]:
        """Generate trading signals based on market data."""
        pass
    
    @abstractmethod
    async def update_parameters(self, performance_data: Dict) -> None:
        """Update strategy parameters based on performance."""
        pass
    
    def calculate_position_size(self, signal: Signal, portfolio_value: Decimal) -> Decimal:
        """Calculate position size based on signal and portfolio."""
        base_size = portfolio_value * signal.size_percentage
        confidence_adjusted = base_size * signal.confidence
        
        # Apply risk limits
        max_position = portfolio_value * Decimal(str(config.POSITION_SIZE_LIMIT))
        return min(confidence_adjusted, max_position)


class MeanReversionStrategy(BaseStrategy):
    """Mean reversion strategy using Bollinger Bands and RSI."""
    
    def __init__(self, portfolio_manager: PortfolioManager):
        super().__init__("MeanReversion", portfolio_manager)
        self.lookback_period = 20
        self.bb_std_dev = 2.0
        self.rsi_period = 14
        self.rsi_oversold = 30
        self.rsi_overbought = 70
        
    async def generate_signals(self, market_data: Dict[str, pd.DataFrame]) -> List[Signal]:
        """Generate mean reversion signals."""
        signals = []
        
        for symbol, df in market_data.items():
            if len(df) < max(self.lookback_period, self.rsi_period):
                continue
                
            try:
                # Calculate indicators
                df = self._calculate_indicators(df)
                latest = df.iloc[-1]
                
                # Extract chain from symbol (format: SYMBOL_CHAIN)
                parts = symbol.split('_')
                token_symbol = parts[0] if parts else symbol
                chain = parts[1] if len(parts) > 1 else 'ethereum'
                
                # Mean reversion signals
                if (latest['close'] < latest['bb_lower'] and 
                    latest['rsi'] < self.rsi_oversold):
                    
                    confidence = self._calculate_confidence(df, 'BUY')
                    signals.append(Signal(
                        strategy_name=self.name,
                        symbol=token_symbol,
                        chain=chain,
                        action='BUY',
                        confidence=confidence,
                        target_price=Decimal(str(latest['bb_middle'])),
                        stop_loss=Decimal(str(latest['close'])) * Decimal('0.95'),
                        take_profit=Decimal(str(latest['bb_upper'])),
                        size_percentage=Decimal('0.03'),  # 3% of portfolio
                        metadata={
                            'rsi': latest['rsi'],
                            'bb_position': (latest['close'] - latest['bb_lower']) / (latest['bb_upper'] - latest['bb_lower']),
                            'volatility': df['close'].pct_change().std()
                        }
                    ))
                
                elif (latest['close'] > latest['bb_upper'] and 
                      latest['rsi'] > self.rsi_overbought):
                    
                    confidence = self._calculate_confidence(df, 'SELL')
                    signals.append(Signal(
                        strategy_name=self.name,
                        symbol=token_symbol,
                        chain=chain,
                        action='SELL',
                        confidence=confidence,
                        target_price=Decimal(str(latest['bb_middle'])),
                        stop_loss=Decimal(str(latest['close'])) * Decimal('1.05'),
                        take_profit=Decimal(str(latest['bb_lower'])),
                        size_percentage=Decimal('0.03'),
                        metadata={
                            'rsi': latest['rsi'],
                            'bb_position': (latest['close'] - latest['bb_lower']) / (latest['bb_upper'] - latest['bb_lower']),
                            'volatility': df['close'].pct_change().std()
                        }
                    ))
                    
            except Exception as e:
                self.logger.error(f"Error generating signals for {symbol}: {e}")
                continue
        
        return signals
    
    def _calculate_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        """Calculate technical indicators."""
        df = df.copy()
        
        # Bollinger Bands
        df['bb_middle'] = df['close'].rolling(window=self.lookback_period).mean()
        bb_std = df['close'].rolling(window=self.lookback_period).std()
        df['bb_upper'] = df['bb_middle'] + (bb_std * self.bb_std_dev)
        df['bb_lower'] = df['bb_middle'] - (bb_std * self.bb_std_dev)
        
        # RSI (simple implementation)
        df['rsi'] = self._calculate_rsi(df['close'], self.rsi_period)
        
        return df
    
    def _calculate_confidence(self, df: pd.DataFrame, action: str) -> Decimal:
        """Calculate signal confidence based on multiple factors."""
        latest = df.iloc[-1]
        
        # Base confidence from indicator strength
        if action == 'BUY':
            rsi_confidence = max(0, (self.rsi_oversold - latest['rsi']) / self.rsi_oversold)
            bb_confidence = max(0, (latest['bb_lower'] - latest['close']) / latest['bb_lower'])
        else:  # SELL
            rsi_confidence = max(0, (latest['rsi'] - self.rsi_overbought) / (100 - self.rsi_overbought))
            bb_confidence = max(0, (latest['close'] - latest['bb_upper']) / latest['bb_upper'])
        
        # Volume confirmation (if available)
        volume_confidence = 0.5
        if 'volume' in df.columns:
            avg_volume = df['volume'].rolling(window=10).mean().iloc[-1]
            current_volume = df['volume'].iloc[-1]
            volume_confidence = min(1.0, current_volume / avg_volume) if avg_volume > 0 else 0.5
        
        # Combine confidences
        base_confidence = (rsi_confidence + bb_confidence) / 2
        final_confidence = (base_confidence * 0.7 + volume_confidence * 0.3)
        
        return Decimal(str(min(1.0, max(0.1, final_confidence))))
    
    def _calculate_rsi(self, prices: pd.Series, period: int = 14) -> pd.Series:
        """Calculate RSI indicator."""
        delta = prices.diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=period).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()
        rs = gain / loss
        rsi = 100 - (100 / (1 + rs))
        return rsi
    
    async def update_parameters(self, performance_data: Dict) -> None:
        """Update strategy parameters based on performance."""
        if 'win_rate' in performance_data:
            win_rate = performance_data['win_rate']
            if win_rate < 0.4:  # Less than 40% win rate
                # Make strategy more conservative
                self.rsi_oversold = max(25, self.rsi_oversold - 2)
                self.rsi_overbought = min(75, self.rsi_overbought + 2)
            elif win_rate > 0.6:  # More than 60% win rate
                # Make strategy more aggressive
                self.rsi_oversold = min(35, self.rsi_oversold + 1)
                self.rsi_overbought = max(65, self.rsi_overbought - 1)


class MomentumStrategy(BaseStrategy):
    """Momentum strategy using moving averages and MACD."""
    
    def __init__(self, portfolio_manager: PortfolioManager):
        super().__init__("Momentum", portfolio_manager)
        self.fast_ma = 12
        self.slow_ma = 26
        self.signal_ma = 9
        self.min_momentum_threshold = 0.02  # 2% minimum momentum
        
    async def generate_signals(self, market_data: Dict[str, pd.DataFrame]) -> List[Signal]:
        """Generate momentum signals."""
        signals = []
        
        for symbol, df in market_data.items():
            if len(df) < self.slow_ma + self.signal_ma:
                continue
                
            try:
                # Calculate indicators
                df = self._calculate_indicators(df)
                latest = df.iloc[-1]
                previous = df.iloc[-2]
                
                # Extract chain from symbol
                parts = symbol.split('_')
                token_symbol = parts[0] if parts else symbol
                chain = parts[1] if len(parts) > 1 else 'ethereum'
                
                # Momentum signals
                # Bullish: MACD crosses above signal line and price above fast MA
                if (latest['macd'] > latest['macd_signal'] and 
                    previous['macd'] <= previous['macd_signal'] and
                    latest['close'] > latest['fast_ma']):
                    
                    momentum = (latest['close'] - latest['slow_ma']) / latest['slow_ma']
                    if momentum > self.min_momentum_threshold:
                        confidence = self._calculate_momentum_confidence(df, 'BUY')
                        signals.append(Signal(
                            strategy_name=self.name,
                            symbol=token_symbol,
                            chain=chain,
                            action='BUY',
                            confidence=confidence,
                            stop_loss=Decimal(str(latest['close'])) * Decimal('0.92'),
                            take_profit=Decimal(str(latest['close'])) * Decimal('1.15'),
                            size_percentage=Decimal('0.04'),  # 4% of portfolio
                            metadata={
                                'macd': latest['macd'],
                                'momentum': momentum,
                                'ma_alignment': latest['fast_ma'] > latest['slow_ma']
                            }
                        ))
                
                # Bearish: MACD crosses below signal line and price below fast MA
                elif (latest['macd'] < latest['macd_signal'] and 
                      previous['macd'] >= previous['macd_signal'] and
                      latest['close'] < latest['fast_ma']):
                    
                    momentum = abs((latest['close'] - latest['slow_ma']) / latest['slow_ma'])
                    if momentum > self.min_momentum_threshold:
                        confidence = self._calculate_momentum_confidence(df, 'SELL')
                        signals.append(Signal(
                            strategy_name=self.name,
                            symbol=token_symbol,
                            chain=chain,
                            action='SELL',
                            confidence=confidence,
                            stop_loss=Decimal(str(latest['close'])) * Decimal('1.08'),
                            take_profit=Decimal(str(latest['close'])) * Decimal('0.85'),
                            size_percentage=Decimal('0.04'),
                            metadata={
                                'macd': latest['macd'],
                                'momentum': -momentum,
                                'ma_alignment': latest['fast_ma'] < latest['slow_ma']
                            }
                        ))
                        
            except Exception as e:
                self.logger.error(f"Error generating momentum signals for {symbol}: {e}")
                continue
        
        return signals
    
    def _calculate_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        """Calculate momentum indicators."""
        df = df.copy()
        
        # Moving averages
        df['fast_ma'] = df['close'].rolling(window=self.fast_ma).mean()
        df['slow_ma'] = df['close'].rolling(window=self.slow_ma).mean()
        
        # MACD
        exp1 = df['close'].ewm(span=self.fast_ma).mean()
        exp2 = df['close'].ewm(span=self.slow_ma).mean()
        df['macd'] = exp1 - exp2
        df['macd_signal'] = df['macd'].ewm(span=self.signal_ma).mean()
        df['macd_histogram'] = df['macd'] - df['macd_signal']
        
        return df
    
    def _calculate_momentum_confidence(self, df: pd.DataFrame, action: str) -> Decimal:
        """Calculate momentum signal confidence."""
        latest = df.iloc[-1]
        
        # MACD strength
        macd_strength = abs(latest['macd_histogram']) / df['close'].iloc[-1]
        
        # Moving average alignment
        ma_alignment = 1.0 if ((action == 'BUY' and latest['fast_ma'] > latest['slow_ma']) or 
                              (action == 'SELL' and latest['fast_ma'] < latest['slow_ma'])) else 0.5
        
        # Volume confirmation
        volume_conf = 0.5
        if 'volume' in df.columns and len(df) > 5:
            recent_volume = df['volume'].iloc[-3:].mean()
            avg_volume = df['volume'].mean()
            volume_conf = min(1.0, recent_volume / avg_volume) if avg_volume > 0 else 0.5
        
        # Combine factors
        confidence = (macd_strength * 0.4 + ma_alignment * 0.4 + volume_conf * 0.2)
        return Decimal(str(min(1.0, max(0.1, confidence))))
    
    async def update_parameters(self, performance_data: Dict) -> None:
        """Update momentum strategy parameters."""
        if 'avg_holding_period' in performance_data:
            holding_period = performance_data['avg_holding_period']
            if holding_period < 1:  # Less than 1 day average holding
                # Increase MA periods for longer-term signals
                self.fast_ma = min(15, self.fast_ma + 1)
                self.slow_ma = min(30, self.slow_ma + 1)


class ArbitrageStrategy(BaseStrategy):
    """Cross-chain and cross-DEX arbitrage strategy."""
    
    def __init__(self, portfolio_manager: PortfolioManager):
        super().__init__("Arbitrage", portfolio_manager)
        self.min_profit_threshold = Decimal('0.005')  # 0.5% minimum profit
        self.max_gas_cost_ratio = Decimal('0.3')  # Max 30% of profit can be gas
        
    async def generate_signals(self, market_data: Dict[str, pd.DataFrame]) -> List[Signal]:
        """Generate arbitrage signals."""
        signals = []
        
        # Group data by token symbol
        token_data = {}
        for symbol_chain, df in market_data.items():
            if '_' in symbol_chain:
                token, chain = symbol_chain.split('_', 1)
                if token not in token_data:
                    token_data[token] = {}
                token_data[token][chain] = df
        
        # Find arbitrage opportunities
        for token, chain_data in token_data.items():
            if len(chain_data) < 2:  # Need at least 2 chains/DEXs
                continue
                
            try:
                opportunities = self._find_arbitrage_opportunities(token, chain_data)
                for opp in opportunities:
                    signals.append(opp)
                    
            except Exception as e:
                self.logger.error(f"Error finding arbitrage for {token}: {e}")
                continue
        
        return signals
    
    def _find_arbitrage_opportunities(self, token: str, chain_data: Dict[str, pd.DataFrame]) -> List[Signal]:
        """Find arbitrage opportunities across chains/DEXs."""
        opportunities = []
        
        # Get latest prices for each chain
        prices = {}
        for chain, df in chain_data.items():
            if len(df) > 0:
                prices[chain] = df['close'].iloc[-1]
        
        if len(prices) < 2:
            return opportunities
        
        # Find price differences
        chains = list(prices.keys())
        for i, chain1 in enumerate(chains):
            for chain2 in chains[i+1:]:
                price1 = prices[chain1]
                price2 = prices[chain2]
                
                # Calculate potential profit
                if price1 > price2:
                    profit_ratio = (price1 - price2) / price2
                    buy_chain, sell_chain = chain2, chain1
                    buy_price, sell_price = Decimal(str(price2)), Decimal(str(price1))
                else:
                    profit_ratio = (price2 - price1) / price1
                    buy_chain, sell_chain = chain1, chain2
                    buy_price, sell_price = Decimal(str(price1)), Decimal(str(price2))
                
                # Check if profitable after estimated costs
                if profit_ratio > self.min_profit_threshold:
                    # Estimate gas costs (simplified)
                    estimated_gas_cost = self._estimate_arbitrage_costs(buy_chain, sell_chain)
                    net_profit_ratio = profit_ratio - estimated_gas_cost
                    
                    if net_profit_ratio > self.min_profit_threshold:
                        confidence = min(Decimal('0.9'), profit_ratio * 10)  # Higher profit = higher confidence
                        
                        # Create buy signal
                        opportunities.append(Signal(
                            strategy_name=self.name,
                            symbol=token,
                            chain=buy_chain,
                            action='BUY',
                            confidence=confidence,
                            target_price=buy_price,
                            size_percentage=Decimal('0.02'),  # 2% of portfolio
                            metadata={
                                'arbitrage_type': 'cross_chain',
                                'buy_chain': buy_chain,
                                'sell_chain': sell_chain,
                                'buy_price': buy_price,
                                'sell_price': sell_price,
                                'gross_profit_ratio': profit_ratio,
                                'estimated_costs': estimated_gas_cost,
                                'net_profit_ratio': net_profit_ratio
                            }
                        ))
        
        return opportunities
    
    def _estimate_arbitrage_costs(self, buy_chain: str, sell_chain: str) -> Decimal:
        """Estimate costs for arbitrage execution."""
        # Simplified cost estimation
        base_costs = {
            'ethereum': Decimal('0.01'),    # 1% for ETH mainnet
            'polygon': Decimal('0.001'),    # 0.1% for Polygon
            'arbitrum': Decimal('0.002'),   # 0.2% for Arbitrum
            'optimism': Decimal('0.002'),   # 0.2% for Optimism
        }
        
        buy_cost = base_costs.get(buy_chain, Decimal('0.005'))
        sell_cost = base_costs.get(sell_chain, Decimal('0.005'))
        
        # Add bridge cost if cross-chain
        bridge_cost = Decimal('0.003') if buy_chain != sell_chain else Decimal('0')
        
        return buy_cost + sell_cost + bridge_cost
    
    async def update_parameters(self, performance_data: Dict) -> None:
        """Update arbitrage parameters."""
        if 'success_rate' in performance_data:
            success_rate = performance_data['success_rate']
            if success_rate < 0.7:  # Less than 70% success
                # Increase minimum profit threshold
                self.min_profit_threshold = min(Decimal('0.01'), self.min_profit_threshold * Decimal('1.1'))


class StrategyManager:
    """Manages multiple trading strategies."""
    
    def __init__(self, portfolio_manager: PortfolioManager):
        self.portfolio_manager = portfolio_manager
        self.strategies: List[BaseStrategy] = []
        self.logger = logging.getLogger(__name__)
        
        # Initialize strategies
        self.strategies = [
            MeanReversionStrategy(portfolio_manager),
            MomentumStrategy(portfolio_manager),
            ArbitrageStrategy(portfolio_manager)
        ]
    
    async def generate_all_signals(self, market_data: Dict[str, pd.DataFrame]) -> List[Signal]:
        """Generate signals from all active strategies."""
        all_signals = []
        
        for strategy in self.strategies:
            if strategy.is_active:
                try:
                    signals = await strategy.generate_signals(market_data)
                    all_signals.extend(signals)
                    self.logger.info(f"Strategy {strategy.name} generated {len(signals)} signals")
                except Exception as e:
                    self.logger.error(f"Error in strategy {strategy.name}: {e}")
        
        # Remove duplicate signals and rank by confidence
        filtered_signals = self._filter_and_rank_signals(all_signals)
        return filtered_signals
    
    def _filter_and_rank_signals(self, signals: List[Signal]) -> List[Signal]:
        """Filter conflicting signals and rank by confidence."""
        if not signals:
            return signals
        
        # Group signals by symbol and chain
        signal_groups = {}
        for signal in signals:
            key = f"{signal.symbol}_{signal.chain}"
            if key not in signal_groups:
                signal_groups[key] = []
            signal_groups[key].append(signal)
        
        # For each group, keep the highest confidence signal
        filtered_signals = []
        for group_signals in signal_groups.values():
            if len(group_signals) == 1:
                filtered_signals.extend(group_signals)
            else:
                # Sort by confidence and take the best
                group_signals.sort(key=lambda x: x.confidence, reverse=True)
                best_signal = group_signals[0]
                
                # Check for conflicting signals
                conflicting = any(
                    s.action != best_signal.action for s in group_signals[1:]
                    if s.confidence > best_signal.confidence * Decimal('0.8')
                )
                
                if not conflicting:
                    filtered_signals.append(best_signal)
                else:
                    # Skip conflicting signals
                    self.logger.warning(f"Conflicting signals for {best_signal.symbol}_{best_signal.chain}")
        
        # Sort by confidence
        filtered_signals.sort(key=lambda x: x.confidence, reverse=True)
        return filtered_signals
    
    async def update_all_strategies(self, performance_data: Dict[str, Dict]) -> None:
        """Update parameters for all strategies."""
        for strategy in self.strategies:
            strategy_perf = performance_data.get(strategy.name, {})
            await strategy.update_parameters(strategy_perf)
    
    def get_strategy_performance(self) -> Dict[str, Dict]:
        """Get performance metrics for all strategies."""
        performance = {}
        for strategy in self.strategies:
            performance[strategy.name] = {
                'is_active': strategy.is_active,
                'metrics': strategy.performance_metrics
            }
        return performance
