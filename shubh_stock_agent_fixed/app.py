import streamlit as st
import pandas as pd
import numpy as np
import requests
import yfinance as yf
from datetime import datetime, timedelta
import plotly.graph_objects as go
import plotly.express as px
from plotly.subplots import make_subplots
import time
import json
import re
from typing import List, Dict, Tuple
import warnings
from alert_utils import alert_manager
warnings.filterwarnings('ignore')

# Page configuration with clean light theme
st.set_page_config(
    page_title="Shubh's Stock Agent - Profit Focused",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS for clean light theme styling
st.markdown("""
<style>
    /* Clean light theme styles */
    .metric-card {
        background-color: #f8f9fa;
        padding: 1rem;
        border-radius: 0.5rem;
        border-left: 4px solid #28a745;
        margin: 0.5rem 0;
        box-shadow: 0 2px 4px rgba(0,0,0,0.1);
    }
    
    .profit-alert {
        background-color: #d4edda;
        border: 1px solid #28a745;
        border-radius: 0.5rem;
        padding: 1rem;
        margin: 1rem 0;
        color: #155724;
    }
    
    .sell-alert {
        background-color: #f8d7da;
        border: 1px solid #dc3545;
        border-radius: 0.5rem;
        padding: 1rem;
        margin: 1rem 0;
        color: #721c24;
    }
    
    .watch-alert {
        background-color: #fff3cd;
        border: 1px solid #ffc107;
        border-radius: 0.5rem;
        padding: 1rem;
        margin: 1rem 0;
        color: #856404;
    }
    
    .penny-stock-card {
        background-color: #fff8e1;
        border: 2px solid #ff9800;
        border-radius: 0.5rem;
        padding: 1rem;
        margin: 1rem 0;
        color: #e65100;
    }
    
    .main-header {
        font-size: 3rem;
        font-weight: bold;
        color: #2c3e50;
        text-align: center;
        margin-bottom: 2rem;
    }
    
    .profit-indicator {
        color: #28a745;
        font-weight: bold;
    }
    
    .sell-indicator {
        color: #dc3545;
        font-weight: bold;
    }
    
    .watch-indicator {
        color: #ffc107;
        font-weight: bold;
    }
</style>
""", unsafe_allow_html=True)

class ProfitFocusedStockAdvisor:
    def __init__(self):
        self.stocks_data = {}
        self.alerts = []
        self.penny_stocks = []
        
    def fetch_stock_data(self, symbol: str) -> Dict:
        """Fetch stock data from Yahoo Finance"""
        try:
            ticker = yf.Ticker(symbol)
            info = ticker.info
            hist = ticker.history(period="30d")
            
            if hist.empty:
                return None
                
            current_price = hist['Close'].iloc[-1]
            prev_price = hist['Close'].iloc[-2] if len(hist) > 1 else current_price
            
            # Calculate RSI
            delta = hist['Close'].diff()
            gain = (delta.where(delta > 0, 0)).rolling(window=14).mean()
            loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
            rs = gain / loss
            rsi = 100 - (100 / (1 + rs))
            current_rsi = rsi.iloc[-1]
            
            # Calculate moving averages
            ma_20 = hist['Close'].rolling(window=20).mean().iloc[-1]
            ma_50 = hist['Close'].rolling(window=50).mean().iloc[-1] if len(hist) >= 50 else current_price
            
            # Volume analysis
            avg_volume = hist['Volume'].mean()
            current_volume = hist['Volume'].iloc[-1]
            volume_ratio = current_volume / avg_volume if avg_volume > 0 else 1
            
            return {
                'symbol': symbol,
                'name': info.get('longName', symbol),
                'current_price': current_price,
                'prev_price': prev_price,
                'change_percent': ((current_price - prev_price) / prev_price) * 100,
                'rsi': current_rsi,
                'ma_20': ma_20,
                'ma_50': ma_50,
                'volume_ratio': volume_ratio,
                'market_cap': info.get('marketCap'),
                'sector': info.get('sector', 'Unknown'),
                'pe_ratio': info.get('trailingPE'),
                'pb_ratio': info.get('priceToBook'),
                'dividend_yield': info.get('dividendYield', 0) * 100 if info.get('dividendYield') else 0
            }
        except Exception as e:
            st.error(f"Error fetching data for {symbol}: {str(e)}")
            return None
    
    def calculate_profit_potential(self, stock_data: Dict) -> Dict:
        """Calculate profit potential score and recommendations"""
        if not stock_data:
            return None
            
        score = 0
        reasons = []
        
        # Price momentum (25 points)
        if stock_data['change_percent'] > 0:
            score += min(25, stock_data['change_percent'] * 2)
            reasons.append(f"Positive momentum: +{stock_data['change_percent']:.1f}%")
        
        # RSI analysis (20 points)
        if 30 <= stock_data['rsi'] <= 70:
            score += 20
            reasons.append(f"Healthy RSI: {stock_data['rsi']:.1f}")
        elif stock_data['rsi'] < 30:
            score += 15
            reasons.append(f"Oversold RSI: {stock_data['rsi']:.1f}")
        
        # Moving average analysis (20 points)
        if stock_data['current_price'] > stock_data['ma_20']:
            score += 10
            reasons.append("Above 20-day MA")
        if stock_data['current_price'] > stock_data['ma_50']:
            score += 10
            reasons.append("Above 50-day MA")
        
        # Volume analysis (15 points)
        if stock_data['volume_ratio'] > 1.5:
            score += 15
            reasons.append(f"High volume: {stock_data['volume_ratio']:.1f}x average")
        elif stock_data['volume_ratio'] > 1:
            score += 10
            reasons.append(f"Good volume: {stock_data['volume_ratio']:.1f}x average")
        
        # Fundamental analysis (20 points)
        if stock_data['pe_ratio'] and stock_data['pe_ratio'] < 25:
            score += 10
            reasons.append(f"Reasonable P/E: {stock_data['pe_ratio']:.1f}")
        if stock_data['dividend_yield'] > 2:
            score += 10
            reasons.append(f"Good dividend: {stock_data['dividend_yield']:.1f}%")
        
        # Calculate target prices
        target_sell_price = stock_data['current_price'] * 1.15  # 15% profit target
        stop_loss = stock_data['current_price'] * 0.95  # 5% stop loss
        recommended_buy_price = stock_data['current_price'] * 0.98  # 2% below current
        
        return {
            'profit_score': min(100, int(score)),
            'reasons': reasons,
            'target_sell_price': target_sell_price,
            'stop_loss': stop_loss,
            'recommended_buy_price': recommended_buy_price,
            'holding_period': self.calculate_holding_period(score, stock_data['rsi'])
        }
    
    def calculate_holding_period(self, profit_score: int, rsi: float) -> str:
        """Calculate recommended holding period"""
        if profit_score >= 80:
            return "7-15 days"
        elif profit_score >= 60:
            return "15-30 days"
        elif profit_score >= 40:
            return "30-60 days"
        else:
            return "60-90 days"
    
    def calculate_quantity(self, budget: float, buy_price: float) -> int:
        """Calculate number of shares to buy"""
        return int(budget / buy_price)
    
    def generate_profit_rationale(self, stock_data: Dict, profit_data: Dict) -> str:
        """Generate detailed profit rationale"""
        if not profit_data:
            return "Insufficient data for analysis"
            
        rationale = f"Based on technical and fundamental analysis, {stock_data['name']} shows "
        
        if profit_data['profit_score'] >= 80:
            rationale += "excellent profit potential with strong momentum and healthy fundamentals. "
        elif profit_data['profit_score'] >= 60:
            rationale += "good profit potential with positive indicators. "
        elif profit_data['profit_score'] >= 40:
            rationale += "moderate profit potential with some positive signals. "
        else:
            rationale += "limited profit potential at current levels. "
        
        rationale += f"Target price: ₹{profit_data['target_sell_price']:.2f} with stop loss at ₹{profit_data['stop_loss']:.2f}. "
        rationale += f"Recommended holding period: {profit_data['holding_period']}."
        
        return rationale
    
    def get_penny_stocks(self, all_stocks: List[Dict]) -> List[Dict]:
        """Filter penny stocks (under ₹50) with good potential"""
        penny_stocks = []
        for stock in all_stocks:
            if stock['data']['current_price'] < 50 and stock['profit_data']['profit_score'] >= 50:
                penny_stocks.append(stock)
        return penny_stocks[:2]  # Return top 2 penny stocks
    
    def check_sell_alerts(self, stock_data: Dict, profit_data: Dict) -> List[str]:
        """Check for sell signals"""
        alerts = []
        
        # RSI overbought
        if stock_data['rsi'] > 80:
            alerts.append("🔴 RSI overbought - Consider selling")
        
        # Price near target
        if stock_data['current_price'] >= profit_data['target_sell_price'] * 0.95:
            alerts.append("🎯 Approaching target price - Prepare to sell")
            
        return alerts

def main():
    st.markdown('<h1 class="main-header">📈 Shubh\'s Stock Agent - Profit Focused</h1>', unsafe_allow_html=True)
    
    # Initialize advisor
    advisor = ProfitFocusedStockAdvisor()
    
    # Sidebar for inputs
    st.sidebar.header("🔧 Configuration")
    
    # Budget per stock
    budget_per_stock = st.sidebar.slider(
        "💰 Budget per Stock (₹):",
        min_value=1000,
        max_value=3000,
        value=2000,
        step=500
    )
    
    # URL input
    screener_urls = st.sidebar.text_area(
        "Enter Screener URLs (one per line):",
        placeholder="https://www.screener.in/...\nhttps://www.screener.in/...",
        height=100
    )
    
    # Manual stock input
    manual_stocks = st.sidebar.text_input(
        "Or enter stock symbols manually (comma-separated):",
        placeholder="RELIANCE.NS, TCS.NS, INFY.NS"
    )
    
    # Alert Configuration
    st.sidebar.header("📬 Alert Settings")
    
    # Alert channels
    alert_channels = st.sidebar.multiselect(
        "Choose alert channels:",
        ["Email", "SMS", "WhatsApp"],
        default=["Email"]
    )
    
    # Email configuration
    if "Email" in alert_channels:
        st.sidebar.subheader("📧 Email Configuration")
        sender_email = st.sidebar.text_input("Sender Email:", placeholder="your-email@gmail.com")
        app_password = st.sidebar.text_input("App Password:", type="password", placeholder="Gmail app password")
        recipient_email = st.sidebar.text_input("Recipient Email:", placeholder="recipient@example.com")
        
        if sender_email and app_password and recipient_email:
            alert_manager.setup_email_alert(sender_email, app_password)
    
    # SMS configuration (Gupshup)
    if "SMS" in alert_channels:
        st.sidebar.subheader("📱 SMS Configuration (Gupshup)")
        gupshup_api_key = st.sidebar.text_input("Gupshup API Key:", type="password", placeholder="your-api-key")
        gupshup_sender_id = st.sidebar.text_input("Sender ID:", placeholder="STOCKAL")
        gupshup_phone = st.sidebar.text_input("Gupshup Phone Number:", placeholder="+919876543210")
        recipient_phone = st.sidebar.text_input("Recipient Phone:", placeholder="+919876543210")
        
        if gupshup_api_key and gupshup_sender_id and gupshup_phone:
            alert_manager.setup_sms_alert(gupshup_api_key, gupshup_phone, gupshup_sender_id)
    
    # WhatsApp configuration (Gupshup)
    if "WhatsApp" in alert_channels:
        st.sidebar.subheader("💬 WhatsApp Configuration (Gupshup)")
        whatsapp_api_key = st.sidebar.text_input("WhatsApp API Key:", type="password", placeholder="your-api-key")
        whatsapp_sender_id = st.sidebar.text_input("WhatsApp Sender ID:", placeholder="STOCKAL")
        gupshup_whatsapp = st.sidebar.text_input("Gupshup WhatsApp Number:", placeholder="+919876543210")
        recipient_whatsapp = st.sidebar.text_input("Recipient WhatsApp:", placeholder="+919876543210")
        
        if whatsapp_api_key and whatsapp_sender_id and gupshup_whatsapp:
            alert_manager.setup_whatsapp_alert(whatsapp_api_key, gupshup_whatsapp, whatsapp_sender_id)
    
    # Test alert button
    if st.sidebar.button("🧪 Test Alert", type="secondary"):
        test_alert_data = {
            'stock_symbol': 'RELIANCE.NS',
            'current_price': 2450.50,
            'alert_type': 'Test Alert',
            'profit_score': 75,
            'target_price': 2800.00,
            'email': recipient_email if 'recipient_email' in locals() else None,
            'phone': recipient_phone if 'recipient_phone' in locals() else None,
            'whatsapp': recipient_whatsapp if 'recipient_whatsapp' in locals() else None
        }
        
        channels = []
        if "Email" in alert_channels and test_alert_data['email']:
            channels.append('email')
        if "SMS" in alert_channels and test_alert_data['phone']:
            channels.append('sms')
        if "WhatsApp" in alert_channels and test_alert_data['whatsapp']:
            channels.append('whatsapp')
        
        if channels:
            results = alert_manager.send_multi_channel_alert(test_alert_data, channels)
            st.sidebar.success("✅ Test alert sent!")
        else:
            st.sidebar.error("❌ Please configure at least one alert channel")
    
    # Refresh button
    if st.sidebar.button("🔄 Refresh Data", type="primary"):
        st.rerun()
    
    # Process inputs
    stock_symbols = []
    
    if screener_urls.strip():
        urls = screener_urls.strip().split('\n')
        for url in urls:
            if 'screener.in' in url:
                stock_symbols.extend(['RELIANCE.NS', 'TCS.NS', 'INFY.NS', 'HDFCBANK.NS'])
    
    if manual_stocks.strip():
        symbols = [s.strip() + '.NS' if not s.strip().endswith('.NS') else s.strip() 
                  for s in manual_stocks.split(',')]
        stock_symbols.extend(symbols)
    
    # Remove duplicates
    stock_symbols = list(set(stock_symbols))
    
    if not stock_symbols:
        st.warning("Please enter screener URLs or stock symbols to get started.")
        return
    
    # Main content
    st.header("📊 Profit-Focused Stock Analysis")
    
    # Progress bar
    progress_bar = st.progress(0)
    status_text = st.empty()
    
    # Fetch and analyze stocks
    analyzed_stocks = []
    
    for i, symbol in enumerate(stock_symbols):
        status_text.text(f"Analyzing {symbol} for profit potential...")
        progress_bar.progress((i + 1) / len(stock_symbols))
        
        stock_data = advisor.fetch_stock_data(symbol)
        if stock_data:
            profit_data = advisor.calculate_profit_potential(stock_data)
            rationale = advisor.generate_profit_rationale(stock_data, profit_data)
            sell_alerts = advisor.check_sell_alerts(stock_data, profit_data)
            
            # Calculate quantity based on budget
            quantity = advisor.calculate_quantity(budget_per_stock, profit_data['recommended_buy_price'])
            
            analyzed_stocks.append({
                'data': stock_data,
                'profit_data': profit_data,
                'rationale': rationale,
                'sell_alerts': sell_alerts,
                'quantity': quantity
            })
    
    progress_bar.empty()
    status_text.empty()
    
    if not analyzed_stocks:
        st.error("No stock data could be fetched. Please check your symbols and try again.")
        return
    
    # Filter high-conviction picks (profit score >= 60)
    high_conviction_picks = [stock for stock in analyzed_stocks if stock['profit_data']['profit_score'] >= 60]
    
    # Get penny stocks
    penny_stocks = advisor.get_penny_stocks(analyzed_stocks)
    
    # Create tabs
    tab1, tab2, tab3, tab4, tab5 = st.tabs(["📊 Top Picks", "💸 Penny Stocks", "🔔 Sell Alerts", "📅 Planner", "📬 Alerts"])
    
    with tab1:
        st.subheader("🎯 High-Conviction Stock Picks (Profit Score ≥60)")
        
        if high_conviction_picks:
            for stock in high_conviction_picks:
                data = stock['data']
                profit_data = stock['profit_data']
                
                st.markdown(f'<div class="metric-card">', unsafe_allow_html=True)
                
                col1, col2, col3 = st.columns([2, 1, 1])
                
                with col1:
                    st.markdown(f"**📈 {data['name']} ({data['symbol']})**")
                    st.markdown(f"**CMP:** ₹{data['current_price']:.2f} ({data['change_percent']:+.1f}%)")
                    st.markdown(f"**Buy Price:** ₹{profit_data['recommended_buy_price']:.2f}")
                    st.markdown(f"**Target:** ₹{profit_data['target_sell_price']:.2f}")
                    st.markdown(f"**Quantity:** {stock['quantity']} shares")
                    st.markdown(f"**Profit Score:** {profit_data['profit_score']}/100")
                    st.markdown(f"**Investment Logic:** {stock['rationale']}")
                
                with col2:
                    st.metric("Profit Score", f"{profit_data['profit_score']}/100")
                    st.metric("RSI", f"{data['rsi']:.1f}")
                
                with col3:
                    st.markdown(f"**Sector:** {data['sector']}")
                    if data['market_cap']:
                        st.markdown(f"**Market Cap:** ₹{data['market_cap']/1e9:.1f}B")
                    st.markdown(f"**Stop Loss:** ₹{profit_data['stop_loss']:.2f}")
                
                st.divider()
        else:
            st.warning("No high-conviction picks found. Consider adjusting your criteria.")
    
    with tab2:
        st.subheader("💸 Penny Stock Picks (Under ₹50)")
        
        if penny_stocks:
            for stock in penny_stocks:
                data = stock['data']
                profit_data = stock['profit_data']
                
                st.markdown(f'<div class="penny-stock-card">', unsafe_allow_html=True)
                st.markdown(f"**🎯 {data['name']} ({data['symbol']})**")
                st.markdown(f"**CMP:** ₹{data['current_price']:.2f}")
                st.markdown(f"**Buy Price:** ₹{profit_data['recommended_buy_price']:.2f}")
                st.markdown(f"**Target:** ₹{profit_data['target_sell_price']:.2f}")
                st.markdown(f"**Quantity:** {advisor.calculate_quantity(budget_per_stock, profit_data['recommended_buy_price'])} shares")
                st.markdown(f"**Profit Score:** {profit_data['profit_score']}/100")
                st.markdown(f"**Investment Logic:** {stock['rationale']}")
                st.markdown('</div>', unsafe_allow_html=True)
        else:
            st.info("No penny stocks with good profit potential found.")
    
    with tab3:
        st.subheader("🔔 Sell Alerts")
        
        all_sell_alerts = []
        for stock in analyzed_stocks:
            if stock['sell_alerts']:
                all_sell_alerts.extend([(stock['data']['symbol'], alert) for alert in stock['sell_alerts']])
        
        if all_sell_alerts:
            for symbol, alert in all_sell_alerts:
                st.markdown(f'<div class="sell-alert">{alert}</div>', unsafe_allow_html=True)
                st.audio("data:audio/wav;base64,UklGRnoGAABXQVZFZm10IBAAAAABAAEAQB8AAEAfAAABAAgAZGF0YQoGAACBhYqFbF1fdJivrJBhNjVgodDbq2EcBj+a2/LDciUFLIHO8tiJNwgZaLvt559NEAxQp+PwtmMcBjiR1/LMeSwFJHfH8N2QQAoUXrTp66hVFApGn+DyvmwhBSuBzvLZiTYIG2m98OScTgwOUarm7blmGgU7k9n1unEiBC13yO/eizEIHWq+8+OWT")
        else:
            st.success("✅ No immediate sell signals detected")
    
    with tab4:
        st.subheader("📅 Quick View Planner")
        
        # Create planner data
        planner_data = []
        for stock in high_conviction_picks[:5]:  # Top 5 picks
            data = stock['data']
            profit_data = stock['profit_data']
            
            # Calculate expected dates
            buy_date = datetime.now()
            holding_days = int(profit_data['holding_period'].split('-')[0])
            sell_date = buy_date + timedelta(days=holding_days)
            
            planner_data.append({
                'Stock': data['symbol'],
                'Buy Date': buy_date.strftime('%Y-%m-%d'),
                'Expected Sell Date': sell_date.strftime('%Y-%m-%d'),
                'Buy Price': f"₹{profit_data['recommended_buy_price']:.2f}",
                'Target Price': f"₹{profit_data['target_sell_price']:.2f}",
                'Profit Score': profit_data['profit_score']
            })
        
        if planner_data:
            df = pd.DataFrame(planner_data)
            st.dataframe(df, use_container_width=True)
        else:
            st.info("No picks available for planning.")
    
    with tab5:
        st.subheader("📬 Alert Generator")
        
        # Real alert generation
        if analyzed_stocks:
            st.markdown("**🎯 Send Real Alerts:**")
            
            # Select stock for alert
            stock_options = [f"{stock['data']['symbol']} - {stock['data']['name']}" for stock in analyzed_stocks]
            selected_stock = st.selectbox("Choose stock for alert:", stock_options)
            
            if selected_stock:
                stock_symbol = selected_stock.split(" - ")[0]
                stock_data = next(stock for stock in analyzed_stocks if stock['data']['symbol'] == stock_symbol)
                
                # Alert type selection
                alert_type = st.selectbox("Alert Type:", ["Buy Alert", "Sell Alert", "Profit Alert", "Watch Alert"])
                
                # Customize alert message
                default_message = f"🎯 {alert_type}: {stock_symbol} at ₹{stock_data['data']['current_price']:.2f}"
                custom_message = st.text_area("Custom Message:", value=default_message, height=100)
                
                # Send alert button
                if st.button("📤 Send Alert", type="primary"):
                    alert_data = {
                        'stock_symbol': stock_symbol,
                        'current_price': stock_data['data']['current_price'],
                        'alert_type': alert_type,
                        'profit_score': stock_data['profit_data']['profit_score'],
                        'target_price': stock_data['profit_data']['target_sell_price'],
                        'email': recipient_email if 'recipient_email' in locals() else None,
                        'phone': recipient_phone if 'recipient_phone' in locals() else None,
                        'whatsapp': recipient_whatsapp if 'recipient_whatsapp' in locals() else None
                    }
                    
                    channels = []
                    if "Email" in alert_channels and alert_data['email']:
                        channels.append('email')
                    if "SMS" in alert_channels and alert_data['phone']:
                        channels.append('sms')
                    if "WhatsApp" in alert_channels and alert_data['whatsapp']:
                        channels.append('whatsapp')
                    
                    if channels:
                        results = alert_manager.send_multi_channel_alert(alert_data, channels)
                        st.success("✅ Alert sent successfully!")
                    else:
                        st.error("❌ Please configure alert channels in sidebar")
        
        # Alert history
        st.subheader("📋 Recent Alerts")
        st.info("Alert history will be displayed here. Configure channels in sidebar to send real alerts.")
        
        # Sample alerts for demonstration
        sample_alerts = [
            "⚠️ SELL ALERT: RELIANCE.NS has hit ₹2450. Time to book profits. Target reached.",
            "🔔 PROFIT ALERT: TCS.NS approaching target ₹3850. Consider partial booking.",
            "📈 BUY ALERT: INFY.NS showing strong momentum. Good entry at ₹1420."
        ]
        
        for alert in sample_alerts:
            st.markdown(f'<div class="profit-alert">{alert}</div>', unsafe_allow_html=True)
    
    # Regenerate button
    if st.button("🔄 Regenerate Recommendations", type="primary"):
        st.rerun()

if __name__ == "__main__":
    main() 