"""
工具函数模块
"""
import os
import re
import logging
from datetime import datetime
from typing import Optional, List
from pathlib import Path


def setup_logging(log_dir: str = "data/logs") -> logging.Logger:
    """设置日志"""
    Path(log_dir).mkdir(parents=True, exist_ok=True)
    
    logger = logging.getLogger("price_monitor")
    logger.setLevel(logging.INFO)
    
    if not logger.handlers:
        # 文件处理器
        log_file = os.path.join(
            log_dir, 
            f"monitor_{datetime.now().strftime('%Y%m%d')}.log"
        )
        file_handler = logging.FileHandler(log_file, encoding='utf-8')
        file_handler.setLevel(logging.INFO)
        
        # 控制台处理器
        console_handler = logging.StreamHandler()
        console_handler.setLevel(logging.INFO)
        
        # 格式
        formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )
        file_handler.setFormatter(formatter)
        console_handler.setFormatter(formatter)
        
        logger.addHandler(file_handler)
        logger.addHandler(console_handler)
    
    return logger


def extract_price(text: str, patterns: List[str]) -> Optional[float]:
    """
    从文本中提取价格
    
    Args:
        text: OCR识别出的文本
        patterns: 价格正则表达式列表
    
    Returns:
        提取到的价格，如果没有找到返回 None
    """
    # 清理文本
    text = text.replace(' ', '').replace('\n', '')
    
    for pattern in patterns:
        matches = re.findall(pattern, text)
        if matches:
            # 尝试转换为浮点数
            try:
                # 找到第一个有效数字（按页面出现顺序，通常是当前价格）
                prices = [float(m) for m in matches if float(m) > 0]
                if prices:
                    return prices[0]
            except ValueError:
                continue
    
    return None


def sanitize_filename(filename: str) -> str:
    """清理文件名中的非法字符"""
    # Windows 非法字符
    illegal_chars = '<>:"/\\|?*'
    for char in illegal_chars:
        filename = filename.replace(char, '_')
    return filename


def format_price_change(old_price: float, new_price: float) -> str:
    """格式化价格变动信息"""
    diff = new_price - old_price
    percent = (diff / old_price * 100) if old_price > 0 else 0
    
    if diff > 0:
        return f"↑ 上涨 ¥{diff:.2f} ({percent:+.1f}%)"
    elif diff < 0:
        return f"↓ 下降 ¥{abs(diff):.2f} ({percent:+.1f}%)"
    else:
        return "→ 价格无变化"


def ensure_dir(path: str) -> str:
    """确保目录存在"""
    Path(path).mkdir(parents=True, exist_ok=True)
    return path
