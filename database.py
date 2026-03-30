"""
价格数据存储模块
使用 SQLite 存储价格历史
"""
import os
import sqlite3
from datetime import datetime
from typing import Optional, List, Dict, Any, Tuple
from dataclasses import dataclass
from pathlib import Path

from utils import setup_logging, ensure_dir

logger = setup_logging()


@dataclass
class PriceRecord:
    """价格记录"""
    id: int
    product_name: str
    platform: str
    price: float
    url: str
    screenshot_path: str
    ocr_text: str
    created_at: datetime


class PriceDatabase:
    """价格数据库"""
    
    def __init__(self, db_path: str = "data/prices.db"):
        self.db_path = ensure_dir(os.path.dirname(db_path)) and db_path
        self._init_db()
    
    def _get_connection(self) -> sqlite3.Connection:
        """获取数据库连接"""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn
    
    def _init_db(self):
        """初始化数据库表"""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            
            # 价格历史表
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS price_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    product_name TEXT NOT NULL,
                    platform TEXT NOT NULL,
                    price REAL NOT NULL,
                    url TEXT NOT NULL,
                    screenshot_path TEXT,
                    ocr_text TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            # 产品配置表
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS products (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT UNIQUE NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            # 平台配置表
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS platforms (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    product_id INTEGER NOT NULL,
                    name TEXT NOT NULL,
                    url TEXT NOT NULL,
                    selector TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (product_id) REFERENCES products(id),
                    UNIQUE(product_id, name)
                )
            ''')
            
            # 创建索引
            cursor.execute('''
                CREATE INDEX IF NOT EXISTS idx_price_history_product 
                ON price_history(product_name, platform)
            ''')
            cursor.execute('''
                CREATE INDEX IF NOT EXISTS idx_price_history_time 
                ON price_history(created_at)
            ''')
            
            conn.commit()
            logger.info("数据库初始化完成")
    
    def save_price(
        self,
        product_name: str,
        platform: str,
        price: float,
        url: str,
        screenshot_path: str = "",
        ocr_text: str = ""
    ) -> int:
        """
        保存价格记录
        
        Returns:
            记录ID
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO price_history 
                (product_name, platform, price, url, screenshot_path, ocr_text)
                VALUES (?, ?, ?, ?, ?, ?)
            ''', (product_name, platform, price, url, screenshot_path, ocr_text))
            conn.commit()
            record_id = cursor.lastrowid
            logger.info(f"价格已保存: {product_name} [{platform}] ¥{price}")
            return record_id
    
    def get_latest_price(self, product_name: str, platform: str) -> Optional[PriceRecord]:
        """获取最新价格记录"""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT * FROM price_history 
                WHERE product_name = ? AND platform = ?
                ORDER BY created_at DESC 
                LIMIT 1
            ''', (product_name, platform))
            
            row = cursor.fetchone()
            if row:
                return self._row_to_record(row)
            return None
    
    def get_price_history(
        self, 
        product_name: str, 
        platform: Optional[str] = None,
        limit: int = 100
    ) -> List[PriceRecord]:
        """获取价格历史"""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            
            if platform:
                cursor.execute('''
                    SELECT * FROM price_history 
                    WHERE product_name = ? AND platform = ?
                    ORDER BY created_at DESC 
                    LIMIT ?
                ''', (product_name, platform, limit))
            else:
                cursor.execute('''
                    SELECT * FROM price_history 
                    WHERE product_name = ?
                    ORDER BY created_at DESC 
                    LIMIT ?
                ''', (product_name, limit))
            
            rows = cursor.fetchall()
            return [self._row_to_record(row) for row in rows]
    
    def get_price_statistics(
        self, 
        product_name: str, 
        platform: str
    ) -> Dict[str, Any]:
        """获取价格统计信息"""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT 
                    MIN(price) as min_price,
                    MAX(price) as max_price,
                    AVG(price) as avg_price,
                    COUNT(*) as count
                FROM price_history 
                WHERE product_name = ? AND platform = ?
            ''', (product_name, platform))
            
            row = cursor.fetchone()
            return {
                'min_price': row['min_price'] or 0,
                'max_price': row['max_price'] or 0,
                'avg_price': round(row['avg_price'] or 0, 2),
                'count': row['count'] or 0,
            }
    
    def get_all_products(self) -> List[Dict[str, Any]]:
        """获取所有产品列表"""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT DISTINCT product_name FROM price_history
                ORDER BY product_name
            ''')
            
            return [{'name': row['product_name']} for row in cursor.fetchall()]
    
    def get_product_platforms(self, product_name: str) -> List[str]:
        """获取产品的所有平台"""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT DISTINCT platform FROM price_history
                WHERE product_name = ?
                ORDER BY platform
            ''', (product_name,))
            
            return [row['platform'] for row in cursor.fetchall()]
    
    def _row_to_record(self, row: sqlite3.Row) -> PriceRecord:
        """将数据库行转换为 PriceRecord"""
        return PriceRecord(
            id=row['id'],
            product_name=row['product_name'],
            platform=row['platform'],
            price=row['price'],
            url=row['url'],
            screenshot_path=row['screenshot_path'] or '',
            ocr_text=row['ocr_text'] or '',
            created_at=datetime.fromisoformat(row['created_at'])
        )
    
    def delete_old_records(self, days: int = 30):
        """删除旧的价格记录"""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                DELETE FROM price_history 
                WHERE created_at < datetime('now', '-{} days')
            '''.format(days))
            deleted = cursor.rowcount
            conn.commit()
            logger.info(f"已删除 {deleted} 条旧记录")
            return deleted


class PriceComparator:
    """价格比较器"""
    
    def __init__(self, db: PriceDatabase, threshold: float = 5.0):
        self.db = db
        self.threshold = threshold
    
    def compare(
        self, 
        product_name: str, 
        platform: str, 
        new_price: float
    ) -> Tuple[str, Optional[PriceRecord]]:
        """
        比较新价格与上次价格
        
        Args:
            product_name: 产品名称
            platform: 平台名称
            new_price: 新检测到的价格
        
        Returns:
            (比较结果描述, 上次价格记录)
        """
        last_record = self.db.get_latest_price(product_name, platform)
        
        if not last_record:
            return "首次记录", None
        
        old_price = last_record.price
        diff = abs(new_price - old_price)
        
        if diff < self.threshold:
            return f"价格稳定 (变动 ¥{diff:.2f})", last_record
        
        if new_price < old_price:
            return f"价格下降 ¥{old_price - new_price:.2f}", last_record
        else:
            return f"价格上涨 ¥{new_price - old_price:.2f}", last_record
