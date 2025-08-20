"""
On-chain data feed and market data collection system.
"""
import asyncio
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
import pandas as pd
import numpy as np
from web3 import Web3
import requests
import aiohttp
from decimal import Decimal

from config import config, PROTOCOL_CONFIG, TOKEN_ADDRESSES


class PriceDataFeed:
    """Collects real-time and historical price data."""
    
    def __init__(self):
        self.logger = logging.getLogger(__name__)
        self.session: Optional[aiohttp.ClientSession] = None
        self.price_cache: Dict[str, Dict] = {}
        
    async def __aenter__(self):
        self.session = aiohttp.ClientSession()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        if self.session:
            await self.session.close()
    
    async def get_current_prices(self, tokens: List[str], chains: List[str]) -> Dict[str, Decimal]:
        """Get current prices for tokens across chains."""
        prices = {}
        
        # Use CoinGecko API for price data
        for chain in chains:
            for token in tokens:
                try:
                    price = await self._fetch_coingecko_price(token, chain)
                    if price:
                        key = f"{token}_{chain}"
                        prices[key] = Decimal(str(price))
                except Exception as e:
                    self.logger.error(f"Error fetching price for {token} on {chain}: {e}")
        
        return prices
    
    async def get_historical_data(self, token: str, chain: str, days: int = 30) -> pd.DataFrame:
        """Get historical price data."""
        try:
            # Generate sample data for demonstration
            # In production, this would fetch from DEX APIs, The Graph, or other sources
            end_date = datetime.now()
            start_date = end_date - timedelta(days=days)
            
            # Create sample OHLCV data
            dates = pd.date_range(start=start_date, end=end_date, freq='1H')
            np.random.seed(42)  # For reproducible demo data
            
            # Simulate price movement
            base_price = 100.0
            returns = np.random.normal(0, 0.02, len(dates))  # 2% volatility
            prices = [base_price]
            
            for ret in returns[1:]:
                prices.append(prices[-1] * (1 + ret))
            
            # Create OHLCV data
            data = []
            for i, (date, price) in enumerate(zip(dates, prices)):
                high = price * (1 + abs(np.random.normal(0, 0.01)))
                low = price * (1 - abs(np.random.normal(0, 0.01)))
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
            return df
            
        except Exception as e:
            self.logger.error(f"Error getting historical data for {token}_{chain}: {e}")
            return pd.DataFrame()
    
    async def _fetch_coingecko_price(self, token: str, chain: str) -> Optional[float]:
        """Fetch price from CoinGecko API."""
        try:
            # Map tokens to CoinGecko IDs (simplified mapping)
            token_map = {
                'WETH': 'ethereum',
                'ETH': 'ethereum',
                'WBTC': 'wrapped-bitcoin',
                'BTC': 'bitcoin',
                'USDC': 'usd-coin',
                'USDT': 'tether',
                'DAI': 'dai',
                'WMATIC': 'matic-network',
                'MATIC': 'matic-network',
                'ARB': 'arbitrum'
            }
            
            coin_id = token_map.get(token.upper())
            if not coin_id:
                self.logger.warning(f"No CoinGecko mapping for token {token}")
                return None
            
            # Check cache first
            cache_key = f"{coin_id}_{chain}"
            if cache_key in self.price_cache:
                cache_data = self.price_cache[cache_key]
                if datetime.now() - cache_data['timestamp'] < timedelta(minutes=1):
                    return cache_data['price']
            
            # Fetch from API
            url = f"https://api.coingecko.com/api/v3/simple/price?ids={coin_id}&vs_currencies=usd"
            
            if self.session:
                async with self.session.get(url) as response:
                    if response.status == 200:
                        data = await response.json()
                        price = data.get(coin_id, {}).get('usd')
                        
                        if price:
                            # Cache the result
                            self.price_cache[cache_key] = {
                                'price': price,
                                'timestamp': datetime.now()
                            }
                            return price
            
            return None
            
        except Exception as e:
            self.logger.error(f"Error fetching CoinGecko price: {e}")
            return None


class OnChainAnalyzer:
    """Analyzes on-chain data and metrics."""
    
    def __init__(self):
        self.logger = logging.getLogger(__name__)
        self.web3_connections: Dict[str, Web3] = {}
        self._initialize_connections()
    
    def _initialize_connections(self):
        """Initialize Web3 connections for different chains."""
        try:
            if config.ETH_RPC_URL:
                self.web3_connections['ethereum'] = Web3(Web3.HTTPProvider(config.ETH_RPC_URL))
            if config.POLYGON_RPC_URL:
                self.web3_connections['polygon'] = Web3(Web3.HTTPProvider(config.POLYGON_RPC_URL))
            if config.ARBITRUM_RPC_URL:
                self.web3_connections['arbitrum'] = Web3(Web3.HTTPProvider(config.ARBITRUM_RPC_URL))
        except Exception as e:
            self.logger.error(f"Error initializing Web3 connections: {e}")
    
    async def get_liquidity_metrics(self, token_address: str, chain: str) -> Dict[str, Any]:
        """Get liquidity metrics for a token."""
        try:
            web3 = self.web3_connections.get(chain)
            if not web3 or not web3.is_connected():
                self.logger.warning(f"No connection for chain {chain}")
                return {}
            
            # This would implement actual on-chain liquidity analysis
            # For now, return mock data
            return {
                'total_liquidity_usd': 1000000.0,
                'largest_pool_liquidity': 500000.0,
                'pool_count': 5,
                'avg_pool_size': 200000.0,
                'liquidity_concentration': 0.7,
                'timestamp': datetime.now()
            }
            
        except Exception as e:
            self.logger.error(f"Error getting liquidity metrics: {e}")
            return {}
    
    async def analyze_trading_volume(self, token_address: str, chain: str, hours: int = 24) -> Dict[str, Any]:
        """Analyze trading volume patterns."""
        try:
            # Mock implementation - would query DEX subgraphs or APIs
            return {
                'volume_24h_usd': 2500000.0,
                'volume_7d_usd': 15000000.0,
                'avg_trade_size': 5000.0,
                'trade_count_24h': 500,
                'volume_trend': 'increasing',
                'whale_activity': 0.15,  # 15% of volume from large trades
                'timestamp': datetime.now()
            }
            
        except Exception as e:
            self.logger.error(f"Error analyzing trading volume: {e}")
            return {}
    
    async def get_token_metrics(self, token_address: str, chain: str) -> Dict[str, Any]:
        """Get comprehensive token metrics."""
        try:
            web3 = self.web3_connections.get(chain)
            if not web3:
                return {}
            
            # Get basic token info
            # This would use actual contract calls
            metrics = {
                'address': token_address,
                'chain': chain,
                'total_supply': 1000000.0,
                'circulating_supply': 800000.0,
                'holder_count': 15000,
                'top_10_concentration': 0.35,
                'smart_money_flow': 'neutral',
                'social_sentiment': 0.6,
                'timestamp': datetime.now()
            }
            
            # Add liquidity and volume data
            liquidity_data = await self.get_liquidity_metrics(token_address, chain)
            volume_data = await self.analyze_trading_volume(token_address, chain)
            
            metrics.update(liquidity_data)
            metrics.update(volume_data)
            
            return metrics
            
        except Exception as e:
            self.logger.error(f"Error getting token metrics: {e}")
            return {}


class DeFiProtocolAnalyzer:
    """Analyzes DeFi protocol metrics and opportunities."""
    
    def __init__(self):
        self.logger = logging.getLogger(__name__)
    
    async def analyze_yield_opportunities(self, chain: str) -> List[Dict[str, Any]]:
        """Find yield farming and lending opportunities."""
        try:
            # Mock yield opportunities - would integrate with actual protocols
            opportunities = [
                {
                    'protocol': 'Aave',
                    'chain': chain,
                    'asset': 'USDC',
                    'apy': 4.5,
                    'tvl': 500000000,
                    'risk_score': 0.2,  # Low risk
                    'strategy_type': 'lending',
                    'min_deposit': 100,
                    'liquidity': 'high'
                },
                {
                    'protocol': 'Uniswap V3',
                    'chain': chain,
                    'asset': 'ETH-USDC',
                    'apy': 12.3,
                    'tvl': 200000000,
                    'risk_score': 0.6,  # Medium risk
                    'strategy_type': 'liquidity_provision',
                    'min_deposit': 1000,
                    'liquidity': 'high',
                    'impermanent_loss_risk': 'medium'
                },
                {
                    'protocol': 'Compound',
                    'chain': chain,
                    'asset': 'DAI',
                    'apy': 3.8,
                    'tvl': 300000000,
                    'risk_score': 0.3,
                    'strategy_type': 'lending',
                    'min_deposit': 50,
                    'liquidity': 'high'
                }
            ]
            
            # Sort by risk-adjusted return
            for opp in opportunities:
                opp['risk_adjusted_return'] = opp['apy'] / (1 + opp['risk_score'])
            
            opportunities.sort(key=lambda x: x['risk_adjusted_return'], reverse=True)
            return opportunities
            
        except Exception as e:
            self.logger.error(f"Error analyzing yield opportunities: {e}")
            return []
    
    async def monitor_liquidation_risks(self, chain: str) -> Dict[str, Any]:
        """Monitor liquidation opportunities and risks."""
        try:
            # Mock liquidation data
            return {
                'total_positions_at_risk': 1250,
                'total_value_at_risk_usd': 15000000,
                'avg_health_factor': 1.35,
                'protocols': {
                    'Aave': {'positions_at_risk': 500, 'value_at_risk': 6000000},
                    'Compound': {'positions_at_risk': 400, 'value_at_risk': 5000000},
                    'MakerDAO': {'positions_at_risk': 350, 'value_at_risk': 4000000}
                },
                'liquidation_threshold_proximity': 0.15,  # 15% away from liquidation
                'timestamp': datetime.now()
            }
            
        except Exception as e:
            self.logger.error(f"Error monitoring liquidation risks: {e}")
            return {}


class MarketDataManager:
    """Central manager for all market data feeds."""
    
    def __init__(self):
        self.logger = logging.getLogger(__name__)
        self.price_feed = PriceDataFeed()
        self.onchain_analyzer = OnChainAnalyzer()
        self.defi_analyzer = DeFiProtocolAnalyzer()
        
        # Supported tokens and chains
        self.tokens = ['WETH', 'WBTC', 'USDC', 'USDT', 'DAI']
        self.chains = ['ethereum', 'polygon', 'arbitrum']
        
        # Data cache
        self.market_data_cache: Dict[str, pd.DataFrame] = {}
        self.last_update: Optional[datetime] = None
    
    async def initialize(self):
        """Initialize the data manager."""
        self.logger.info("Initializing market data manager...")
        await self.update_all_data()
    
    async def update_all_data(self) -> Dict[str, pd.DataFrame]:
        """Update all market data."""
        try:
            self.logger.info("Updating market data...")
            
            # Get current prices
            async with self.price_feed:
                current_prices = await self.price_feed.get_current_prices(self.tokens, self.chains)
            
            # Get historical data for each token-chain combination
            market_data = {}
            for chain in self.chains:
                for token in self.tokens:
                    try:
                        async with self.price_feed:
                            df = await self.price_feed.get_historical_data(token, chain, days=30)
                        
                        if not df.empty:
                            key = f"{token}_{chain}"
                            market_data[key] = df
                            
                            # Update current price in the dataframe
                            current_price_key = f"{token}_{chain}"
                            if current_price_key in current_prices:
                                # Add current price as the latest data point
                                current_time = datetime.now()
                                if current_time not in df.index:
                                    current_price = float(current_prices[current_price_key])
                                    df.loc[current_time] = {
                                        'open': current_price,
                                        'high': current_price,
                                        'low': current_price,
                                        'close': current_price,
                                        'volume': 0
                                    }
                                    df.sort_index(inplace=True)
                        
                    except Exception as e:
                        self.logger.error(f"Error updating data for {token}_{chain}: {e}")
            
            self.market_data_cache = market_data
            self.last_update = datetime.now()
            
            self.logger.info(f"Updated market data for {len(market_data)} token-chain pairs")
            return market_data
            
        except Exception as e:
            self.logger.error(f"Error updating market data: {e}")
            return {}
    
    async def get_market_data(self, force_update: bool = False) -> Dict[str, pd.DataFrame]:
        """Get current market data, updating if necessary."""
        # Update if cache is empty, forced, or data is stale
        if (not self.market_data_cache or 
            force_update or 
            not self.last_update or 
            datetime.now() - self.last_update > timedelta(minutes=5)):
            
            await self.update_all_data()
        
        return self.market_data_cache.copy()
    
    async def get_current_prices(self) -> Dict[str, Decimal]:
        """Get current prices for all tracked tokens."""
        async with self.price_feed:
            return await self.price_feed.get_current_prices(self.tokens, self.chains)
    
    async def get_comprehensive_analysis(self, token: str, chain: str) -> Dict[str, Any]:
        """Get comprehensive analysis for a specific token."""
        try:
            # Get token address
            token_address = TOKEN_ADDRESSES.get(chain, {}).get(token.upper())
            if not token_address:
                self.logger.warning(f"No address found for {token} on {chain}")
                return {}
            
            # Get various analyses
            token_metrics = await self.onchain_analyzer.get_token_metrics(token_address, chain)
            yield_opps = await self.defi_analyzer.analyze_yield_opportunities(chain)
            liquidation_data = await self.defi_analyzer.monitor_liquidation_risks(chain)
            
            return {
                'token_metrics': token_metrics,
                'yield_opportunities': [opp for opp in yield_opps if token.upper() in opp['asset']],
                'liquidation_data': liquidation_data,
                'timestamp': datetime.now()
            }
            
        except Exception as e:
            self.logger.error(f"Error getting comprehensive analysis: {e}")
            return {}
