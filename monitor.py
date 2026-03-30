"""
价格监控主程序
"""
import os
import sys
import yaml
import asyncio
import argparse
from datetime import datetime
from typing import Dict, Any, Optional
from pathlib import Path

from browser import BrowserCapture
from ocr_engine import PriceRecognizer
from database import PriceDatabase, PriceComparator
from notifier import NotificationManager
from utils import setup_logging, ensure_dir

logger = setup_logging()


class PriceMonitor:
    """价格监控器"""
    
    def __init__(self, config_path: str = "config.yaml"):
        self.config = self._load_config(config_path)
        self.db = PriceDatabase(self.config.get('data', {}).get('db_path', 'data/prices.db'))
        self.price_recognizer = PriceRecognizer(self.config)
        self.notification_manager = NotificationManager(self.config)
        self.comparator = PriceComparator(
            self.db,
            threshold=self.config.get('monitor', {}).get('price_change_threshold', 5.0)
        )
    
    def _load_config(self, config_path: str) -> Dict[str, Any]:
        """加载配置文件"""
        if not os.path.exists(config_path):
            raise FileNotFoundError(f"配置文件不存在: {config_path}")
        
        with open(config_path, 'r', encoding='utf-8') as f:
            config = yaml.safe_load(f)
        
        # 确保数据目录存在
        db_path = config.get('data', {}).get('db_path', 'data/prices.db')
        ensure_dir(os.path.dirname(db_path) if os.path.dirname(db_path) else db_path)
        ensure_dir(config.get('data', {}).get('screenshot_dir', 'data/screenshots'))
        
        return config
    
    async def check_product(
        self,
        product_name: str,
        platform: str,
        url: str,
        browser: BrowserCapture
    ) -> Optional[float]:
        """
        检查单个产品的价格
        
        Args:
            product_name: 产品名称
            platform: 平台名称
            url: 商品URL
            browser: 浏览器实例
        
        Returns:
            识别到的价格，失败返回 None
        """
        logger.info(f"开始检查: {product_name} [{platform}]")
        
        try:
            # 1. 截图
            full_path, price_path = await browser.capture(url, platform, product_name)
            
            # 2. OCR 识别价格
            price, ocr_text = self.price_recognizer.recognize_with_preprocessing(price_path)
            
            if price is None:
                logger.warning(f"未能识别价格: {product_name} [{platform}]")
                # 尝试使用原图再识别一次
                price, ocr_text = self.price_recognizer.recognize_with_preprocessing(full_path)
                if price is None:
                    self.notification_manager.notify_error(
                        product_name, platform, "OCR 未能识别价格"
                    )
                    return None
            
            logger.info(f"识别到价格: {product_name} [{platform}] ¥{price:.2f}")
            
            # 3. 保存到数据库
            self.db.save_price(
                product_name=product_name,
                platform=platform,
                price=price,
                url=url,
                screenshot_path=full_path,
                ocr_text=ocr_text
            )
            
            # 4. 与历史价格比较
            comparison, last_record = self.comparator.compare(product_name, platform, price)
            logger.info(f"价格对比结果: {comparison}")
            
            # 5. 发送通知
            previous_price = last_record.price if last_record else None
            self.notification_manager.notify(
                product_name=product_name,
                platform=platform,
                current_price=price,
                previous_price=previous_price,
                url=url
            )
            
            return price
            
        except Exception as e:
            logger.error(f"检查失败: {product_name} [{platform}] - {e}")
            self.notification_manager.notify_error(product_name, platform, str(e))
            return None
    
    async def run_once(self):
        """运行一次监控"""
        products = self.config.get('products', [])
        
        if not products:
            logger.warning("没有配置监控产品")
            return
        
        async with BrowserCapture(self.config) as browser:
            for product in products:
                product_name = product.get('name')
                platforms = product.get('platforms', [])
                
                if not product_name or not platforms:
                    continue
                
                for platform_info in platforms:
                    platform = platform_info.get('name')
                    url = platform_info.get('url')
                    
                    if not platform or not url:
                        continue
                    
                    await self.check_product(product_name, platform, url, browser)
                    
                    # 每个平台之间稍作等待，避免请求过快
                    await asyncio.sleep(2)
    
    def run_scheduled(self):
        """按计划运行监控"""
        import schedule
        import time
        
        interval = self.config.get('monitor', {}).get('interval', 60)
        
        logger.info(f"启动定时监控，间隔: {interval} 分钟")
        
        # 设置定时任务
        schedule.every(interval).minutes.do(lambda: asyncio.run(self.run_once()))
        
        # 立即执行一次
        asyncio.run(self.run_once())
        
        # 保持运行
        while True:
            schedule.run_pending()
            time.sleep(1)
    
    def show_status(self):
        """显示监控状态"""
        print("\n" + "=" * 60)
        print("价格监控状态")
        print("=" * 60)
        
        products = self.db.get_all_products()
        
        if not products:
            print("暂无监控数据")
            return
        
        for product in products:
            product_name = product['name']
            print(f"\n📦 {product_name}")
            print("-" * 40)
            
            platforms = self.db.get_product_platforms(product_name)
            for platform in platforms:
                record = self.db.get_latest_price(product_name, platform)
                stats = self.db.get_price_statistics(product_name, platform)
                
                platform_names = {
                    'tmall': '天猫',
                    'jd': '京东', 
                    'pdd': '拼多多',
                    'douyin': '抖音'
                }
                platform_name = platform_names.get(platform, platform)
                
                if record:
                    print(f"  {platform_name:6} | 当前: ¥{record.price:.2f} | "
                          f"最低: ¥{stats['min_price']:.2f} | "
                          f"平均: ¥{stats['avg_price']:.2f} | "
                          f"记录数: {stats['count']}")
        
        print("\n" + "=" * 60)
    
    def show_history(self, product_name: str, platform: Optional[str] = None, limit: int = 10):
        """显示价格历史"""
        print(f"\n📈 {product_name} 价格历史")
        print("-" * 60)
        
        history = self.db.get_price_history(product_name, platform, limit)
        
        platform_names = {
            'tmall': '天猫',
            'jd': '京东',
            'pdd': '拼多多',
            'douyin': '抖音'
        }
        
        for record in history:
            platform_name = platform_names.get(record.platform, record.platform)
            time_str = record.created_at.strftime('%Y-%m-%d %H:%M')
            print(f"  {time_str} | {platform_name:6} | ¥{record.price:.2f}")
        
        print()


def main():
    """主函数"""
    parser = argparse.ArgumentParser(description='价格监控工具')
    parser.add_argument(
        '-c', '--config',
        default='config.yaml',
        help='配置文件路径 (默认: config.yaml)'
    )
    parser.add_argument(
        '--once',
        action='store_true',
        help='只运行一次监控'
    )
    parser.add_argument(
        '--status',
        action='store_true',
        help='显示监控状态'
    )
    parser.add_argument(
        '--history',
        metavar='PRODUCT',
        help='显示指定产品的价格历史'
    )
    parser.add_argument(
        '--platform',
        help='指定平台（配合 --history 使用）'
    )
    parser.add_argument(
        '--limit',
        type=int,
        default=10,
        help='显示历史记录数量（默认: 10）'
    )
    
    args = parser.parse_args()
    
    # 初始化监控器
    try:
        monitor = PriceMonitor(args.config)
    except FileNotFoundError as e:
        print(f"错误: {e}")
        print("请复制 config.yaml.example 为 config.yaml 并配置监控产品")
        sys.exit(1)
    
    # 执行命令
    if args.status:
        monitor.show_status()
    elif args.history:
        monitor.show_history(args.history, args.platform, args.limit)
    elif args.once:
        asyncio.run(monitor.run_once())
    else:
        # 默认启动定时监控
        monitor.run_scheduled()


if __name__ == "__main__":
    main()
