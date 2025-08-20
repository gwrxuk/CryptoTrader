"""
Web UI for the DeFi Trading Bot Dashboard
"""
import asyncio
import threading
import json
import time
from datetime import datetime, timedelta
from typing import Dict, List, Any
from flask import Flask, render_template, jsonify, request
from flask_socketio import SocketIO, emit
import pandas as pd
from decimal import Decimal

from portfolio import PortfolioManager, Position
from strategies import StrategyManager
from data_feed import MarketDataManager
from config import config

app = Flask(__name__)
app.config['SECRET_KEY'] = 'defi_trading_bot_secret'
socketio = SocketIO(app, cors_allowed_origins="*")

# Global instances
portfolio_manager = None
strategy_manager = None
market_data_manager = None
trading_bot_status = {
    'running': False,
    'last_update': None,
    'total_cycles': 0,
    'active_positions': 0,
    'portfolio_value': 0.0,
    'total_pnl': 0.0,
    'signals_generated': 0
}

# Data storage for charts and history
price_history = {}
portfolio_history = []
signal_history = []
trade_history = []

class DecimalEncoder(json.JSONEncoder):
    """JSON encoder for Decimal objects"""
    def default(self, obj):
        if isinstance(obj, Decimal):
            return float(obj)
        return super(DecimalEncoder, obj).default(obj)

@app.route('/')
def dashboard():
    """Main dashboard page"""
    return render_template('dashboard.html')

@app.route('/api/status')
def get_status():
    """Get current bot status"""
    return jsonify(trading_bot_status)

@app.route('/api/portfolio')
def get_portfolio():
    """Get portfolio information"""
    if not portfolio_manager:
        return jsonify({'error': 'Portfolio manager not initialized'})
    
    try:
        # Get portfolio metrics
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        metrics = loop.run_until_complete(portfolio_manager.get_portfolio_metrics())
        
        # Get position summary
        positions_df = portfolio_manager.get_position_summary()
        positions = positions_df.to_dict('records') if not positions_df.empty else []
        
        # Get trade history
        trades_df = portfolio_manager.get_trade_history()
        recent_trades = trades_df.tail(10).to_dict('records') if not trades_df.empty else []
        
        portfolio_data = {
            'total_value': float(metrics.total_value_usd),
            'total_pnl': float(metrics.total_pnl_usd),
            'total_pnl_percentage': float(metrics.total_pnl_percentage),
            'cash_balance': float(portfolio_manager.cash_balance_usd),
            'positions_count': metrics.positions_count,
            'drawdown': float(metrics.drawdown),
            'max_drawdown': float(metrics.max_drawdown),
            'largest_position_percentage': float(metrics.largest_position_percentage),
            'positions': positions,
            'recent_trades': recent_trades
        }
        
        return json.dumps(portfolio_data, cls=DecimalEncoder)
        
    except Exception as e:
        return jsonify({'error': str(e)})

@app.route('/api/strategies')
def get_strategies():
    """Get strategy information"""
    if not strategy_manager:
        return jsonify({'error': 'Strategy manager not initialized'})
    
    try:
        strategy_perf = strategy_manager.get_strategy_performance()
        return jsonify(strategy_perf)
    except Exception as e:
        return jsonify({'error': str(e)})

@app.route('/api/market_data')
def get_market_data():
    """Get current market data"""
    if not market_data_manager:
        return jsonify({'error': 'Market data manager not initialized'})
    
    try:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        current_prices = loop.run_until_complete(market_data_manager.get_current_prices())
        
        market_data = {
            'prices': {k: float(v) for k, v in current_prices.items()},
            'last_update': datetime.now().isoformat()
        }
        
        return jsonify(market_data)
        
    except Exception as e:
        return jsonify({'error': str(e)})

@app.route('/api/signals')
def get_signals():
    """Get recent trading signals"""
    try:
        # Return recent signals from history
        recent_signals = signal_history[-20:] if signal_history else []
        return jsonify(recent_signals)
    except Exception as e:
        return jsonify({'error': str(e)})

@app.route('/api/price_history/<token>')
def get_price_history(token):
    """Get price history for a specific token"""
    try:
        if token in price_history:
            return jsonify(price_history[token])
        else:
            return jsonify([])
    except Exception as e:
        return jsonify({'error': str(e)})

@app.route('/api/portfolio_history')
def get_portfolio_history():
    """Get portfolio value history"""
    try:
        return jsonify(portfolio_history)
    except Exception as e:
        return jsonify({'error': str(e)})

@socketio.on('connect')
def handle_connect():
    """Handle client connection"""
    print('Client connected')
    emit('status', {'connected': True})

@socketio.on('disconnect')
def handle_disconnect():
    """Handle client disconnection"""
    print('Client disconnected')

def update_price_history(prices: Dict[str, float]):
    """Update price history for charts"""
    timestamp = datetime.now().isoformat()
    
    for token, price in prices.items():
        if token not in price_history:
            price_history[token] = []
        
        price_history[token].append({
            'timestamp': timestamp,
            'price': price
        })
        
        # Keep only last 100 data points
        if len(price_history[token]) > 100:
            price_history[token] = price_history[token][-100:]

def update_portfolio_history(portfolio_value: float, pnl: float):
    """Update portfolio history for charts"""
    portfolio_history.append({
        'timestamp': datetime.now().isoformat(),
        'value': portfolio_value,
        'pnl': pnl
    })
    
    # Keep only last 100 data points
    if len(portfolio_history) > 100:
        portfolio_history.pop(0)

def add_signal_to_history(signal_data: Dict):
    """Add signal to history"""
    signal_history.append({
        'timestamp': datetime.now().isoformat(),
        **signal_data
    })
    
    # Keep only last 50 signals
    if len(signal_history) > 50:
        signal_history.pop(0)

def broadcast_update():
    """Broadcast real-time updates to connected clients"""
    try:
        if portfolio_manager:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            
            # Get current data
            metrics = loop.run_until_complete(portfolio_manager.get_portfolio_metrics())
            current_prices = loop.run_until_complete(market_data_manager.get_current_prices()) if market_data_manager else {}
            
            # Update histories
            prices_float = {k: float(v) for k, v in current_prices.items()}
            update_price_history(prices_float)
            update_portfolio_history(float(metrics.total_value_usd), float(metrics.total_pnl_usd))
            
            # Update trading bot status
            trading_bot_status.update({
                'last_update': datetime.now().isoformat(),
                'active_positions': metrics.positions_count,
                'portfolio_value': float(metrics.total_value_usd),
                'total_pnl': float(metrics.total_pnl_usd)
            })
            
            # Broadcast to all connected clients
            socketio.emit('portfolio_update', {
                'total_value': float(metrics.total_value_usd),
                'total_pnl': float(metrics.total_pnl_usd),
                'total_pnl_percentage': float(metrics.total_pnl_percentage),
                'positions_count': metrics.positions_count,
                'cash_balance': float(portfolio_manager.cash_balance_usd),
                'drawdown': float(metrics.drawdown)
            })
            
            socketio.emit('price_update', prices_float)
            
    except Exception as e:
        print(f"Error broadcasting update: {e}")

def start_background_updates():
    """Start background thread for real-time updates"""
    def update_loop():
        while True:
            try:
                broadcast_update()
                time.sleep(5)  # Update every 5 seconds
            except Exception as e:
                print(f"Error in update loop: {e}")
                time.sleep(10)
    
    update_thread = threading.Thread(target=update_loop, daemon=True)
    update_thread.start()

def initialize_managers():
    """Initialize the trading bot managers"""
    global portfolio_manager, strategy_manager, market_data_manager
    
    try:
        portfolio_manager = PortfolioManager()
        strategy_manager = StrategyManager(portfolio_manager)
        market_data_manager = MarketDataManager()
        
        # Initialize market data
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        loop.run_until_complete(market_data_manager.initialize())
        
        print("Trading bot managers initialized successfully")
        
    except Exception as e:
        print(f"Error initializing managers: {e}")

# Template directory
import os
template_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'templates')
static_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'static')

app.template_folder = template_dir
app.static_folder = static_dir

if __name__ == '__main__':
    # Create directories for templates and static files
    os.makedirs(template_dir, exist_ok=True)
    os.makedirs(static_dir, exist_ok=True)
    
    # Initialize managers
    initialize_managers()
    
    # Start background updates
    start_background_updates()
    
    print("🌐 DeFi Trading Bot Web UI")
    print("Dashboard available at: http://localhost:8080")
    print("=" * 50)
    
    # Run the Flask app
    socketio.run(app, debug=True, host='0.0.0.0', port=8080, allow_unsafe_werkzeug=True)
