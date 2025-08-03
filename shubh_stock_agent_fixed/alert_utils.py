import smtplib
import requests
import json
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime
import streamlit as st
from typing import Dict, List, Optional

class AlertManager:
    def __init__(self):
        self.email_config = {
            'smtp_server': 'smtp.gmail.com',
            'smtp_port': 587,
            'sender_email': None,
            'sender_password': None
        }
        self.sms_config = {
            'gupshup_api_key': None,
            'gupshup_phone_number': None,
            'gupshup_sender_id': None
        }
        self.whatsapp_config = {
            'gupshup_api_key': None,
            'gupshup_whatsapp_number': None,
            'gupshup_sender_id': None
        }
    
    def setup_email_alert(self, email: str, password: str, app_password: str = None):
        """Setup email alert configuration"""
        self.email_config['sender_email'] = email
        self.email_config['sender_password'] = app_password or password
        
    def setup_sms_alert(self, api_key: str, phone_number: str, sender_id: str):
        """Setup SMS alert configuration using Gupshup"""
        self.sms_config['gupshup_api_key'] = api_key
        self.sms_config['gupshup_phone_number'] = phone_number
        self.sms_config['gupshup_sender_id'] = sender_id
        
    def setup_whatsapp_alert(self, api_key: str, whatsapp_number: str, sender_id: str):
        """Setup WhatsApp alert configuration using Gupshup"""
        self.whatsapp_config['gupshup_api_key'] = api_key
        self.whatsapp_config['gupshup_whatsapp_number'] = whatsapp_number
        self.whatsapp_config['gupshup_sender_id'] = sender_id
    
    def send_email_alert(self, recipient_email: str, subject: str, message: str) -> bool:
        """Send email alert"""
        try:
            if not self.email_config['sender_email'] or not self.email_config['sender_password']:
                st.error("Email configuration not set up. Please configure email settings first.")
                return False
                
            msg = MIMEMultipart()
            msg['From'] = self.email_config['sender_email']
            msg['To'] = recipient_email
            msg['Subject'] = subject
            
            # Create HTML message
            html_content = f"""
            <html>
            <body>
                <h2 style="color: #2c3e50;">🚨 Stock Alert: {subject}</h2>
                <div style="background-color: #f8f9fa; padding: 20px; border-radius: 10px; margin: 20px 0;">
                    {message.replace(chr(10), '<br>')}
                </div>
                <p style="color: #7f8c8d; font-size: 12px;">
                    Sent by Shubh's Stock Agent at {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
                </p>
            </body>
            </html>
            """
            
            msg.attach(MIMEText(html_content, 'html'))
            
            server = smtplib.SMTP(self.email_config['smtp_server'], self.email_config['smtp_port'])
            server.starttls()
            server.login(self.email_config['sender_email'], self.email_config['sender_password'])
            server.send_message(msg)
            server.quit()
            
            st.success(f"✅ Email alert sent to {recipient_email}")
            return True
            
        except Exception as e:
            st.error(f"❌ Failed to send email: {str(e)}")
            return False
    
    def send_sms_alert(self, recipient_phone: str, message: str) -> bool:
        """Send SMS alert using Gupshup"""
        try:
            if not all([self.sms_config['gupshup_api_key'], 
                       self.sms_config['gupshup_phone_number'], 
                       self.sms_config['gupshup_sender_id']]):
                st.error("SMS configuration not set up. Please configure Gupshup settings first.")
                return False
            
            # Gupshup SMS API endpoint
            url = "https://enterprise.smsgupshup.com/GatewayAPI/rest"
            
            # Prepare message for SMS (shorter format)
            sms_message = f"Stock Alert: {message[:140]}"  # SMS limit
            
            payload = {
                'method': 'SendMessage',
                'send_to': recipient_phone,
                'msg': sms_message,
                'msg_type': 'TEXT',
                'userid': self.sms_config['gupshup_sender_id'],
                'auth_scheme': 'plain',
                'password': self.sms_config['gupshup_api_key'],
                'v': '1.1',
                'format': 'text'
            }
            
            response = requests.get(url, params=payload)
            
            if response.status_code == 200 and 'success' in response.text.lower():
                st.success(f"✅ SMS alert sent to {recipient_phone}")
                return True
            else:
                st.error(f"❌ Failed to send SMS: {response.text}")
                return False
                
        except Exception as e:
            st.error(f"❌ Failed to send SMS: {str(e)}")
            return False
    
    def send_whatsapp_alert(self, recipient_whatsapp: str, message: str) -> bool:
        """Send WhatsApp alert using Gupshup"""
        try:
            if not all([self.whatsapp_config['gupshup_api_key'], 
                       self.whatsapp_config['gupshup_whatsapp_number'], 
                       self.whatsapp_config['gupshup_sender_id']]):
                st.error("WhatsApp configuration not set up. Please configure Gupshup settings first.")
                return False
            
            # Gupshup WhatsApp API endpoint
            url = "https://api.gupshup.io/wa/api/v1/msg"
            
            # Prepare WhatsApp message
            whatsapp_message = f"🚨 Stock Alert:\n\n{message}"
            
            headers = {
                'Content-Type': 'application/json',
                'apikey': self.whatsapp_config['gupshup_api_key']
            }
            
            payload = {
                'channel': 'whatsapp',
                'source': self.whatsapp_config['gupshup_sender_id'],
                'destination': recipient_whatsapp,
                'message': {
                    'type': 'text',
                    'text': whatsapp_message
                }
            }
            
            response = requests.post(url, headers=headers, json=payload)
            
            if response.status_code == 202:
                st.success(f"✅ WhatsApp alert sent to {recipient_whatsapp}")
                return True
            else:
                st.error(f"❌ Failed to send WhatsApp: {response.text}")
                return False
                
        except Exception as e:
            st.error(f"❌ Failed to send WhatsApp: {str(e)}")
            return False
    
    def send_multi_channel_alert(self, alert_data: Dict, channels: List[str]) -> Dict:
        """Send alerts through multiple channels"""
        results = {}
        
        # Prepare alert message
        subject = f"Stock Alert: {alert_data.get('stock_symbol', 'Unknown')}"
        message = self._format_alert_message(alert_data)
        
        for channel in channels:
            if channel == 'email' and alert_data.get('email'):
                results['email'] = self.send_email_alert(
                    alert_data['email'], subject, message
                )
            
            elif channel == 'sms' and alert_data.get('phone'):
                results['sms'] = self.send_sms_alert(
                    alert_data['phone'], message
                )
            
            elif channel == 'whatsapp' and alert_data.get('whatsapp'):
                results['whatsapp'] = self.send_whatsapp_alert(
                    alert_data['whatsapp'], message
                )
        
        return results
    
    def _format_alert_message(self, alert_data: Dict) -> str:
        """Format alert message for different channels"""
        stock_symbol = alert_data.get('stock_symbol', 'Unknown')
        current_price = alert_data.get('current_price', 0)
        alert_type = alert_data.get('alert_type', 'General')
        profit_score = alert_data.get('profit_score', 0)
        target_price = alert_data.get('target_price', 0)
        
        message = f"""
📈 Stock: {stock_symbol}
💰 Current Price: ₹{current_price:.2f}
🎯 Alert Type: {alert_type}
📊 Profit Score: {profit_score}%
🎯 Target Price: ₹{target_price:.2f}

⏰ Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

🔔 This is an automated alert from Shubh's Stock Agent.
        """.strip()
        
        return message

# Global alert manager instance
alert_manager = AlertManager() 