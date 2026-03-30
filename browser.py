"""
浏览器截图模块
使用 Playwright 进行网页截图
"""
import os
import time
import asyncio
from typing import Optional, Dict, Any, Tuple
from datetime import datetime
from pathlib import Path

from playwright.async_api import async_playwright, Page, Browser, BrowserContext

from utils import setup_logging, sanitize_filename, ensure_dir

logger = setup_logging()


class BrowserCapture:
    """浏览器截图类"""
    
    # 平台特定的处理配置
    PLATFORM_CONFIG = {
        "tmall": {
            "wait_for": ".tm-price, .tm-promo-price, .notranslate",
            "scroll": True,
            "extra_wait": 2,
        },
        "jd": {
            "wait_for": ".price, .p-price, .J-p-price",
            "scroll": True,
            "extra_wait": 2,
        },
        "pdd": {
            "wait_for": ".goods-price, ._price, [class*='price']",
            "scroll": False,
            "extra_wait": 3,
            # 拼多多需要特殊处理，可能需要模拟移动端
            "mobile": True,
        },
        "douyin": {
            "wait_for": ".price, [class*='price'], .coupon-price",
            "scroll": True,
            "extra_wait": 3,
        },
    }
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.browser_type = config.get('browser', {}).get('type', 'chromium')
        self.headless = config.get('browser', {}).get('headless', True)
        self.viewport = config.get('browser', {}).get('viewport', {'width': 1280, 'height': 800})
        self.user_agent = config.get('browser', {}).get('user_agent', '')
        self.timeout = config.get('browser', {}).get('page_load_timeout', 30) * 1000
        self.screenshot_dir = ensure_dir(config.get('data', {}).get('screenshot_dir', 'data/screenshots'))
        
        self._playwright = None
        self._browser: Optional[Browser] = None
        self._context: Optional[BrowserContext] = None
    
    async def __aenter__(self):
        """异步上下文管理器入口"""
        await self.start()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """异步上下文管理器出口"""
        await self.close()
    
    async def start(self):
        """启动浏览器"""
        logger.info(f"正在启动 {self.browser_type} 浏览器...")
        self._playwright = await async_playwright().start()
        
        browser_class = getattr(self._playwright, self.browser_type)
        
        launch_options = {
            'headless': self.headless,
            'args': ['--disable-gpu', '--no-sandbox', '--disable-dev-shm-usage']
        }
        
        # macOS 上尝试使用系统 Chrome
        import sys
        if sys.platform == 'darwin':
            try:
                self._browser = await browser_class.launch(
                    **launch_options,
                    channel='chrome'
                )
                logger.info("使用系统 Chrome 浏览器")
            except Exception as e:
                logger.warning(f"系统 Chrome 不可用，使用 Playwright Chromium: {e}")
                self._browser = await browser_class.launch(**launch_options)
        else:
            self._browser = await browser_class.launch(**launch_options)
        
        context_options = {
            'viewport': self.viewport,
        }
        if self.user_agent:
            context_options['user_agent'] = self.user_agent
        
        self._context = await self._browser.new_context(**context_options)
        
        # 设置默认超时
        self._context.set_default_timeout(self.timeout)
        self._context.set_default_navigation_timeout(self.timeout)
        
        logger.info("浏览器启动成功")
    
    async def close(self):
        """关闭浏览器"""
        if self._context:
            await self._context.close()
        if self._browser:
            await self._browser.close()
        if self._playwright:
            await self._playwright.stop()
        logger.info("浏览器已关闭")
    
    async def _load_cookies(self, page: Page, platform: str):
        """加载平台 Cookie"""
        cookies_config = self.config.get('cookies', {})
        
        # 1. 尝试从文件加载 Cookie
        cookie_file_key = f"{platform}_cookie_file"
        cookie_file = cookies_config.get(cookie_file_key, '')
        
        if cookie_file and os.path.exists(cookie_file):
            try:
                import json
                with open(cookie_file, 'r', encoding='utf-8') as f:
                    cookies = json.load(f)
                
                # 适配 EditThisCookie 格式
                if isinstance(cookies, list):
                    formatted_cookies = []
                    for c in cookies:
                        cookie = {
                            'name': c.get('name', ''),
                            'value': c.get('value', ''),
                            'domain': c.get('domain', ''),
                            'path': c.get('path', '/'),
                        }
                        if c.get('expirationDate'):
                            cookie['expires'] = int(c.get('expirationDate'))
                        if c.get('httpOnly'):
                            cookie['httpOnly'] = True
                        if c.get('secure'):
                            cookie['secure'] = True
                        if c.get('sameSite'):
                            cookie['sameSite'] = c.get('sameSite')
                        formatted_cookies.append(cookie)
                    
                    await self._context.add_cookies(formatted_cookies)
                    logger.info(f"已从文件加载 {len(formatted_cookies)} 个 Cookie: {cookie_file}")
            except Exception as e:
                logger.warning(f"加载 Cookie 文件失败: {e}")
        
        # 2. 尝试从配置字符串加载 Cookie
        cookie_str = cookies_config.get(platform, '')
        if cookie_str:
            try:
                cookies = []
                for item in cookie_str.split(';'):
                    item = item.strip()
                    if '=' in item:
                        name, value = item.split('=', 1)
                        cookies.append({
                            'name': name.strip(),
                            'value': value.strip(),
                            'domain': self._get_cookie_domain(platform),
                            'path': '/',
                        })
                if cookies:
                    await self._context.add_cookies(cookies)
                    logger.info(f"已从配置加载 {len(cookies)} 个 Cookie")
            except Exception as e:
                logger.warning(f"加载配置 Cookie 失败: {e}")
    
    def _get_cookie_domain(self, platform: str) -> str:
        """获取平台默认 Cookie 域名"""
        domains = {
            'jd': '.jd.com',
            'tmall': '.tmall.com',
            'pdd': '.yangkeduo.com',
            'douyin': '.douyin.com',
        }
        return domains.get(platform, '')
    
    async def capture(
        self, 
        url: str, 
        platform: str,
        product_name: str
    ) -> Tuple[str, str]:
        """
        截图指定页面
        
        Args:
            url: 商品页面URL
            platform: 平台名称 (tmall/jd/pdd/douyin)
            product_name: 产品名称（用于文件名）
        
        Returns:
            (截图路径, 裁剪后的价格区域截图路径)
        """
        if not self._context:
            raise RuntimeError("浏览器未启动，请先调用 start()")
        
        platform_config = self.PLATFORM_CONFIG.get(platform, {})
        
        # 创建新页面
        page = await self._context.new_page()
        
        try:
            # 加载 Cookie
            await self._load_cookies(page, platform)
            
            # 模拟真实用户行为
            await self._simulate_user_behavior(page)
            
            # 访问页面
            logger.info(f"正在访问 {platform}: {url}")
            
            # 如果是拼多多，可能需要模拟移动端
            if platform_config.get('mobile'):
                await page.set_viewport_size({'width': 375, 'height': 812})
            
            await page.goto(url, wait_until='networkidle')
            
            # 等待页面特定元素
            wait_selector = platform_config.get('wait_for')
            if wait_selector:
                try:
                    await page.wait_for_selector(wait_selector, timeout=10000)
                except Exception as e:
                    logger.warning(f"等待元素超时: {wait_selector}, {e}")
            
            # 额外等待，确保动态内容加载
            extra_wait = platform_config.get('extra_wait', 2)
            await asyncio.sleep(extra_wait)
            
            # 滚动页面（模拟用户浏览）
            if platform_config.get('scroll', True):
                await self._scroll_page(page)
            
            # 生成文件名
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            safe_name = sanitize_filename(product_name)[:30]
            filename = f"{platform}_{safe_name}_{timestamp}.png"
            full_path = os.path.join(self.screenshot_dir, filename)
            
            # 截图
            await page.screenshot(path=full_path, full_page=False)
            logger.info(f"截图已保存: {full_path}")
            
            # 裁剪价格区域
            cropped_path = self._crop_price_region(full_path, platform, filename)
            
            return full_path, cropped_path
            
        except Exception as e:
            logger.error(f"截图失败 {platform}: {e}")
            # 保存错误截图
            error_path = os.path.join(
                self.screenshot_dir, 
                f"error_{platform}_{int(time.time())}.png"
            )
            try:
                await page.screenshot(path=error_path)
                logger.info(f"错误截图已保存: {error_path}")
            except:
                pass
            raise
        finally:
            await page.close()
    
    async def _simulate_user_behavior(self, page: Page):
        """模拟真实用户行为"""
        # 设置额外的 HTTP 头
        await page.set_extra_http_headers({
            'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
        })
    
    async def _scroll_page(self, page: Page):
        """滚动页面，模拟用户浏览"""
        try:
            # 逐步滚动
            for i in range(3):
                await page.evaluate(f'window.scrollBy(0, {300 + i * 100})')
                await asyncio.sleep(0.5)
            # 滚动回顶部
            await page.evaluate('window.scrollTo(0, 0)')
            await asyncio.sleep(0.5)
        except Exception as e:
            logger.warning(f"页面滚动失败: {e}")
    
    def _crop_price_region(
        self, 
        image_path: str, 
        platform: str,
        original_filename: str
    ) -> str:
        """
        裁剪价格区域
        
        Args:
            image_path: 原始截图路径
            platform: 平台名称
            original_filename: 原始文件名
        
        Returns:
            裁剪后的图片路径
        """
        from PIL import Image
        
        # 获取裁剪区域配置
        crop_regions = self.config.get('ocr', {}).get('crop_regions', {})
        region = crop_regions.get(platform)
        
        if not region:
            # 使用默认区域
            region = [0.2, 0.1, 0.8, 0.4]
        
        try:
            with Image.open(image_path) as img:
                width, height = img.size
                
                # 计算裁剪坐标
                left = int(width * region[0])
                top = int(height * region[1])
                right = int(width * region[2])
                bottom = int(height * region[3])
                
                # 裁剪
                cropped = img.crop((left, top, right, bottom))
                
                # 保存
                cropped_filename = f"price_{original_filename}"
                cropped_path = os.path.join(self.screenshot_dir, cropped_filename)
                cropped.save(cropped_path)
                
                logger.info(f"价格区域截图已保存: {cropped_path}")
                return cropped_path
                
        except Exception as e:
            logger.error(f"裁剪失败: {e}")
            return image_path  # 返回原图路径


# 同步包装函数（方便直接调用）
def capture_product(
    url: str, 
    platform: str, 
    product_name: str,
    config: Dict[str, Any]
) -> Tuple[str, str]:
    """
    同步方式截图商品页面
    
    Args:
        url: 商品URL
        platform: 平台名称
        product_name: 产品名称
        config: 配置字典
    
    Returns:
        (截图路径, 价格区域截图路径)
    """
    async def _capture():
        async with BrowserCapture(config) as capture:
            return await capture.capture(url, platform, product_name)
    
    return asyncio.run(_capture())
