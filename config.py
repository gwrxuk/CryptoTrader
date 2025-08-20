"""
Configuration management for the DeFi trading bot.
"""
import os
from typing import Dict, List, Optional
from pydantic import Field
from pydantic_settings import BaseSettings
from dotenv import load_dotenv

load_dotenv()


class TradingConfig(BaseSettings):
    """Main trading configuration."""
    
    # Environment
    ENV: str = Field(default="development", env="ENV")
    DEBUG: bool = Field(default=True, env="DEBUG")
    
    # Blockchain settings
    ETH_RPC_URL: str = Field(..., env="ETH_RPC_URL")
    POLYGON_RPC_URL: str = Field(..., env="POLYGON_RPC_URL")
    ARBITRUM_RPC_URL: str = Field(..., env="ARBITRUM_RPC_URL")
    
    # Private keys (use with caution)
    PRIVATE_KEY: str = Field(..., env="PRIVATE_KEY")
    
    # API Keys
    COINGECKO_API_KEY: Optional[str] = Field(None, env="COINGECKO_API_KEY")
    DUNE_API_KEY: Optional[str] = Field(None, env="DUNE_API_KEY")
    MORALIS_API_KEY: Optional[str] = Field(None, env="MORALIS_API_KEY")
    
    # Trading parameters
    MAX_POSITION_SIZE_USD: float = Field(default=10000.0, env="MAX_POSITION_SIZE_USD")
    MAX_SLIPPAGE_BPS: int = Field(default=100, env="MAX_SLIPPAGE_BPS")  # 1%
    MIN_LIQUIDITY_USD: float = Field(default=100000.0, env="MIN_LIQUIDITY_USD")
    
    # Risk management
    MAX_PORTFOLIO_DRAWDOWN: float = Field(default=0.15, env="MAX_PORTFOLIO_DRAWDOWN")  # 15%
    POSITION_SIZE_LIMIT: float = Field(default=0.1, env="POSITION_SIZE_LIMIT")  # 10% per position
    STOP_LOSS_PERCENTAGE: float = Field(default=0.05, env="STOP_LOSS_PERCENTAGE")  # 5%
    
    # Database
    DATABASE_URL: str = Field(default="sqlite:///trading_bot.db", env="DATABASE_URL")
    REDIS_URL: str = Field(default="redis://localhost:6379", env="REDIS_URL")
    
    class Config:
        env_file = ".env"


# Protocol addresses and configurations
PROTOCOL_CONFIG = {
    "ethereum": {
        "uniswap_v3": {
            "factory": "0x1F98431c8aD98523631AE4a59f267346ea31F984",
            "router": "0xE592427A0AEce92De3Edee1F18E0157C05861564",
            "quoter": "0xb27308f9F90D607463bb33eA1BeBb41C27CE5AB6"
        },
        "aave": {
            "lending_pool": "0x7d2768dE32b0b80b7a3454c06BdAc94A69DDc7A9",
            "data_provider": "0x057835Ad21a177dbdd3090bB1CAE03EaCF78Fc6d"
        },
        "compound": {
            "comptroller": "0x3d9819210A31b4961b30EF54bE2aeD79B9c9Cd3B"
        }
    },
    "polygon": {
        "quickswap": {
            "factory": "0x5757371414417b8C6CAad45bAeF941aBc7d3Ab32",
            "router": "0xa5E0829CaCEd8fFDD4De3c43696c57F7D7A678ff"
        },
        "aave": {
            "lending_pool": "0x8dFf5E27EA6b7AC08EbFdf9eB090F32ee9a30fcf"
        }
    },
    "arbitrum": {
        "uniswap_v3": {
            "factory": "0x1F98431c8aD98523631AE4a59f267346ea31F984",
            "router": "0xE592427A0AEce92De3Edee1F18E0157C05861564"
        },
        "gmx": {
            "vault": "0x489ee077994B6658eAfA855C308275EAd8097C4A",
            "router": "0xaBBc5F99639c9B6bCb58544ddf04EFA6802F4064"
        }
    }
}

# Common token addresses
TOKEN_ADDRESSES = {
    "ethereum": {
        "WETH": "0xC02aaA39b223FE8D0A0e5C4F27eAD9083C756Cc2",
        "USDC": "0xA0b86a33E6441c8C5C5c8d59a3E8f5b5f5e4b5e5",
        "USDT": "0xdAC17F958D2ee523a2206206994597C13D831ec7",
        "DAI": "0x6B175474E89094C44Da98b954EedeAC495271d0F",
        "WBTC": "0x2260FAC5E5542a773Aa44fBCfeDf7C193bc2C599"
    },
    "polygon": {
        "WMATIC": "0x0d500B1d8E8eF31E21C99d1Db9A6444d3ADf1270",
        "USDC": "0x2791Bca1f2de4661ED88A30C99A7a9449Aa84174",
        "USDT": "0xc2132D05D31c914a87C6611C10748AEb04B58e8F",
        "DAI": "0x8f3Cf7ad23Cd3CaDbD9735AFf958023239c6A063"
    },
    "arbitrum": {
        "WETH": "0x82aF49447D8a07e3bd95BD0d56f35241523fBab1",
        "USDC": "0xFF970A61A04b1cA14834A43f5dE4533eBDDB5CC8",
        "USDT": "0xFd086bC7CD5C481DCC9C85ebE478A1C0b69FCbb9",
        "ARB": "0x912CE59144191C1204E64559FE8253a0e49E6548"
    }
}

# Initialize global config
config = TradingConfig()
