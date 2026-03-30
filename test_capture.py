"""
测试脚本 - 用于测试截图和 OCR 功能
"""
import os
import sys
import yaml
import asyncio
from pathlib import Path

# 确保目录存在
Path("data/screenshots").mkdir(parents=True, exist_ok=True)
Path("data/logs").mkdir(parents=True, exist_ok=True)

from browser import BrowserCapture
from ocr_engine import PriceRecognizer
from utils import setup_logging

logger = setup_logging()


async def test_screenshot():
    """测试截图功能"""
    print("\n" + "=" * 60)
    print("测试浏览器截图功能")
    print("=" * 60)
    
    # 加载配置
    if not os.path.exists('config.yaml'):
        print("错误: 配置文件不存在")
        return
    
    with open('config.yaml', 'r', encoding='utf-8') as f:
        config = yaml.safe_load(f)
    
    # 获取第一个配置的产品进行测试
    products = config.get('products', [])
    if not products:
        print("错误: 请在 config.yaml 中配置产品")
        return
    
    product = products[0]
    product_name = product.get('name')
    platforms = product.get('platforms', [])
    
    if not platforms:
        print("错误: 产品没有配置平台")
        return
    
    platform_info = platforms[0]
    platform = platform_info.get('name')
    url = platform_info.get('url')
    
    print(f"\n测试产品: {product_name}")
    print(f"测试平台: {platform}")
    print(f"商品链接: {url}")
    print(f"浏览器: {config.get('browser', {}).get('type', 'chromium')}")
    print(f"无头模式: {config.get('browser', {}).get('headless', True)}")
    
    print("\n正在启动浏览器...")
    
    try:
        async with BrowserCapture(config) as capture:
            print(f"正在访问 {platform} 页面...")
            full_path, price_path = await capture.capture(url, platform, product_name)
            
            print(f"\n✅ 截图成功!")
            print(f"完整截图: {full_path}")
            print(f"价格区域: {price_path}")
            
            return full_path, price_path
            
    except Exception as e:
        print(f"\n❌ 截图失败: {e}")
        logger.exception("截图测试失败")
        return None, None


def test_ocr(image_path: str):
    """测试 OCR 功能"""
    print("\n" + "=" * 60)
    print("测试 OCR 价格识别")
    print("=" * 60)
    
    if not os.path.exists(image_path):
        print(f"错误: 图片不存在: {image_path}")
        return
    
    # 加载配置
    with open('config.yaml', 'r', encoding='utf-8') as f:
        config = yaml.safe_load(f)
    
    engine_name = config.get('ocr', {}).get('engine', 'paddleocr')
    print(f"OCR 引擎: {engine_name}")
    
    try:
        recognizer = PriceRecognizer(config)
        
        print(f"正在识别图片: {image_path}")
        price, text = recognizer.recognize_with_preprocessing(image_path)
        
        print(f"\n识别的原始文本:\n{text}")
        print(f"\n提取的价格: ¥{price:.2f}" if price else "\n未能提取价格")
        
    except Exception as e:
        print(f"\n❌ OCR 失败: {e}")
        logger.exception("OCR 测试失败")


def test_all():
    """运行完整测试"""
    print("\n" + "=" * 60)
    print("价格监控测试工具")
    print("=" * 60)
    print("\n本工具将测试: ")
    print("1. 浏览器启动和截图功能")
    print("2. OCR 价格识别功能")
    print("\n请确保已配置 config.yaml")
    
    input("\n按 Enter 开始测试...")
    
    # 运行异步测试
    full_path, price_path = asyncio.run(test_screenshot())
    
    if price_path:
        test_ocr(price_path)
        
        # 询问是否也测试完整截图
        choice = input("\n是否也测试完整截图的 OCR? [y/N]: ")
        if choice.lower() == 'y':
            test_ocr(full_path)
    
    print("\n" + "=" * 60)
    print("测试完成")
    print("=" * 60)


def test_ocr_only(image_path: str = None):
    """仅测试 OCR"""
    if not image_path:
        # 查找最新的截图
        screenshot_dir = "data/screenshots"
        if os.path.exists(screenshot_dir):
            files = [
                f for f in os.listdir(screenshot_dir) 
                if f.endswith('.png') and not f.startswith('price_')
            ]
            if files:
                files.sort(key=lambda x: os.path.getmtime(
                    os.path.join(screenshot_dir, x)
                ), reverse=True)
                image_path = os.path.join(screenshot_dir, files[0])
                print(f"使用最新截图: {image_path}")
    
    if image_path and os.path.exists(image_path):
        test_ocr(image_path)
    else:
        print("错误: 请提供有效的图片路径")
        print(f"用法: python {sys.argv[0]} --ocr <图片路径>")


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description='价格监控测试工具')
    parser.add_argument('--ocr', metavar='IMAGE', help='仅测试 OCR 识别')
    parser.add_argument('--screenshot', action='store_true', help='仅测试截图')
    
    args = parser.parse_args()
    
    if args.ocr:
        test_ocr_only(args.ocr)
    elif args.screenshot:
        asyncio.run(test_screenshot())
    else:
        test_all()
