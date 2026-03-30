"""
通知模块
支持多种通知方式：控制台 / 邮件 / Webhook
"""
import json
import requests
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from typing import Dict, Any, List, Optional
from datetime import datetime

from utils import setup_logging, format_price_change

logger = setup_logging()


class Notifier:
    """通知器基类"""
    
    def notify(self, title: str, message: str, **kwargs):
        """发送通知"""
        raise NotImplementedError


class ConsoleNotifier(Notifier):
    """控制台通知器"""
    
    def notify(self, title: str, message: str, **kwargs):
        """在控制台输出通知"""
        print("\n" + "=" * 60)
        print(f"📢 {title}")
        print("-" * 60)
        print(message)
        print("=" * 60 + "\n")
        logger.info(f"通知: {title} - {message[:100]}...")


class EmailNotifier(Notifier):
    """邮件通知器"""
    
    def __init__(
        self,
        smtp_server: str,
        smtp_port: int,
        username: str,
        password: str,
        from_addr: str,
        to_addrs: List[str]
    ):
        self.smtp_server = smtp_server
        self.smtp_port = smtp_port
        self.username = username
        self.password = password
        self.from_addr = from_addr
        self.to_addrs = to_addrs
    
    def notify(self, title: str, message: str, **kwargs):
        """发送邮件通知"""
        try:
            msg = MIMEMultipart()
            msg['From'] = self.from_addr
            msg['To'] = ', '.join(self.to_addrs)
            msg['Subject'] = title
            
            msg.attach(MIMEText(message, 'plain', 'utf-8'))
            
            with smtplib.SMTP(self.smtp_server, self.smtp_port) as server:
                server.starttls()
                server.login(self.username, self.password)
                server.send_message(msg)
            
            logger.info(f"邮件通知已发送: {title}")
        except Exception as e:
            logger.error(f"邮件发送失败: {e}")


class WebhookNotifier(Notifier):
    """Webhook 通知器"""
    
    def __init__(
        self,
        url: str,
        method: str = "POST",
        headers: Optional[Dict[str, str]] = None
    ):
        self.url = url
        self.method = method
        self.headers = headers or {'Content-Type': 'application/json'}
    
    def notify(self, title: str, message: str, **kwargs):
        """发送 Webhook 通知"""
        try:
            payload = {
                'title': title,
                'message': message,
                'timestamp': datetime.now().isoformat(),
                **kwargs
            }
            
            response = requests.request(
                method=self.method,
                url=self.url,
                headers=self.headers,
                json=payload,
                timeout=10
            )
            response.raise_for_status()
            
            logger.info(f"Webhook 通知已发送: {title}")
        except Exception as e:
            logger.error(f"Webhook 发送失败: {e}")


class DingTalkNotifier(Notifier):
    """钉钉通知器"""
    
    def __init__(self, webhook_url: str, secret: Optional[str] = None):
        self.webhook_url = webhook_url
        self.secret = secret
    
    def notify(self, title: str, message: str, **kwargs):
        """发送钉钉通知"""
        try:
            import urllib.parse
            import time
            import hmac
            import hashlib
            import base64
            
            timestamp = str(round(time.time() * 1000))
            
            # 如果配置了 secret，需要签名
            if self.secret:
                string_to_sign = f"{timestamp}\n{self.secret}"
                hmac_code = hmac.new(
                    self.secret.encode('utf-8'),
                    string_to_sign.encode('utf-8'),
                    digestmod=hashlib.sha256
                ).digest()
                sign = urllib.parse.quote_plus(base64.b64encode(hmac_code))
                url = f"{self.webhook_url}&timestamp={timestamp}&sign={sign}"
            else:
                url = self.webhook_url
            
            payload = {
                "msgtype": "markdown",
                "markdown": {
                    "title": title,
                    "text": f"### {title}\n{message}"
                }
            }
            
            response = requests.post(
                url,
                json=payload,
                headers={'Content-Type': 'application/json'},
                timeout=10
            )
            response.raise_for_status()
            
            logger.info(f"钉钉通知已发送: {title}")
        except Exception as e:
            logger.error(f"钉钉通知发送失败: {e}")


class NotificationManager:
    """通知管理器"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.notifiers: List[Notifier] = []
        self._init_notifiers()
    
    def _init_notifiers(self):
        """初始化通知器"""
        notification_config = self.config.get('notification', {})
        
        if not notification_config.get('enabled', True):
            return
        
        method = notification_config.get('method', 'console')
        
        if method == 'console' or method == 'all':
            self.notifiers.append(ConsoleNotifier())
        
        if method == 'email' or method == 'all':
            email_config = notification_config.get('email', {})
            if all([
                email_config.get('smtp_server'),
                email_config.get('username'),
                email_config.get('password'),
                email_config.get('to_addrs')
            ]):
                self.notifiers.append(EmailNotifier(
                    smtp_server=email_config['smtp_server'],
                    smtp_port=email_config.get('smtp_port', 587),
                    username=email_config['username'],
                    password=email_config['password'],
                    from_addr=email_config.get('from_addr', email_config['username']),
                    to_addrs=email_config['to_addrs']
                ))
        
        if method == 'webhook' or method == 'all':
            webhook_config = notification_config.get('webhook', {})
            if webhook_config.get('url'):
                self.notifiers.append(WebhookNotifier(
                    url=webhook_config['url'],
                    method=webhook_config.get('method', 'POST'),
                    headers=webhook_config.get('headers')
                ))
        
        # 钉钉特殊处理
        if notification_config.get('dingtalk', {}).get('webhook_url'):
            dingtalk_config = notification_config['dingtalk']
            self.notifiers.append(DingTalkNotifier(
                webhook_url=dingtalk_config['webhook_url'],
                secret=dingtalk_config.get('secret')
            ))
    
    def notify(
        self,
        product_name: str,
        platform: str,
        current_price: float,
        previous_price: Optional[float],
        url: str
    ):
        """
        发送价格变动通知
        
        Args:
            product_name: 产品名称
            platform: 平台名称
            current_price: 当前价格
            previous_price: 上次价格（首次为 None）
            url: 商品链接
        """
        # 构建消息
        if previous_price is None:
            title = f"🔍 {product_name} - 首次价格记录"
            change_info = "首次监控"
        else:
            change = current_price - previous_price
            if abs(change) < self.config.get('monitor', {}).get('price_change_threshold', 5):
                return  # 变动太小，不通知
            
            if change < 0:
                title = f"📉 {product_name} - 价格下降！"
            else:
                title = f"📈 {product_name} - 价格上涨"
            
            change_info = format_price_change(previous_price, current_price)
        
        platform_names = {
            'tmall': '天猫',
            'jd': '京东',
            'pdd': '拼多多',
            'douyin': '抖音'
        }
        platform_name = platform_names.get(platform, platform)
        
        message = f"""
产品: {product_name}
平台: {platform_name}
当前价格: ¥{current_price:.2f}
价格变动: {change_info}
商品链接: {url}
检测时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
"""
        
        for notifier in self.notifiers:
            try:
                notifier.notify(title, message)
            except Exception as e:
                logger.error(f"通知发送失败: {e}")
    
    def notify_error(self, product_name: str, platform: str, error: str):
        """发送错误通知"""
        title = f"❌ {product_name} - 价格监控异常"
        message = f"""
产品: {product_name}
平台: {platform}
错误信息: {error}
时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
"""
        for notifier in self.notifiers:
            try:
                notifier.notify(title, message)
            except Exception as e:
                logger.error(f"错误通知发送失败: {e}")
