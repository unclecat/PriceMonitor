"""
OCR 价格识别模块
支持多种 OCR 引擎：PaddleOCR / EasyOCR / Tesseract
"""
import os
import re
from typing import Optional, List, Dict, Any, Tuple
from PIL import Image
import numpy as np

from utils import setup_logging, extract_price

logger = setup_logging()


class OCREngine:
    """OCR 引擎基类"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
    
    def recognize(self, image_path: str) -> str:
        """识别图片中的文字"""
        raise NotImplementedError
    
    def extract_price(self, image_path: str) -> Optional[float]:
        """
        从图片中提取价格
        
        Args:
            image_path: 图片路径
        
        Returns:
            提取到的价格
        """
        text = self.recognize(image_path)
        logger.info(f"OCR识别结果: {text[:100]}...")
        
        patterns = self.config.get('ocr', {}).get('price_patterns', [
            r"\¥(\d+[\.]\d{2})",
            r"(\d+[\.]\d{2})",
        ])
        
        return extract_price(text, patterns)


class PaddleOCREngine(OCREngine):
    """PaddleOCR 引擎"""
    
    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        self._ocr = None
        self._init_ocr()
    
    def _init_ocr(self):
        """初始化 PaddleOCR"""
        try:
            from paddleocr import PaddleOCR
            # 使用中文模型
            self._ocr = PaddleOCR(
                use_angle_cls=True,
                lang='ch'
            )
            logger.info("PaddleOCR 初始化成功")
        except ImportError:
            logger.error("PaddleOCR 未安装，请运行: pip install paddleocr paddlepaddle")
            raise
    
    def recognize(self, image_path: str) -> str:
        """使用 PaddleOCR 识别文字"""
        if not self._ocr:
            self._init_ocr()
        
        result = self._ocr.predict(image_path)
        
        texts = []
        if result and len(result) > 0:
            item = result[0]  # 取第一个结果
            if 'rec_texts' in item:
                texts = item['rec_texts']
        
        return ' '.join(texts)


class EasyOCREngine(OCREngine):
    """EasyOCR 引擎"""
    
    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        self._reader = None
        self._init_ocr()
    
    def _init_ocr(self):
        """初始化 EasyOCR"""
        try:
            import easyocr
            self._reader = easyocr.Reader(['ch_sim', 'en'], gpu=False)
            logger.info("EasyOCR 初始化成功")
        except ImportError:
            logger.error("EasyOCR 未安装，请运行: pip install easyocr")
            raise
    
    def recognize(self, image_path: str) -> str:
        """使用 EasyOCR 识别文字"""
        if not self._reader:
            self._init_ocr()
        
        result = self._reader.readtext(image_path)
        texts = [item[1] for item in result]
        return ' '.join(texts)


class TesseractOCREngine(OCREngine):
    """Tesseract OCR 引擎"""
    
    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        self._init_ocr()
    
    def _init_ocr(self):
        """初始化 Tesseract"""
        try:
            import pytesseract
            self._pytesseract = pytesseract
            logger.info("Tesseract OCR 初始化成功")
        except ImportError:
            logger.error("pytesseract 未安装，请运行: pip install pytesseract")
            raise
    
    def recognize(self, image_path: str) -> str:
        """使用 Tesseract 识别文字"""
        image = Image.open(image_path)
        # 使用中文+英文识别
        text = self._pytesseract.image_to_string(image, lang='chi_sim+eng')
        return text


def create_ocr_engine(config: Dict[str, Any]) -> OCREngine:
    """
    创建 OCR 引擎实例
    
    Args:
        config: 配置字典
    
    Returns:
        OCR 引擎实例
    """
    engine_type = config.get('ocr', {}).get('engine', 'paddleocr').lower()
    
    if engine_type == 'paddleocr':
        return PaddleOCREngine(config)
    elif engine_type == 'easyocr':
        return EasyOCREngine(config)
    elif engine_type == 'tesseract':
        return TesseractOCREngine(config)
    else:
        logger.warning(f"未知的 OCR 引擎: {engine_type}，使用默认 PaddleOCR")
        return PaddleOCREngine(config)


class PriceRecognizer:
    """价格识别器"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.ocr_engine = create_ocr_engine(config)
        self.price_patterns = config.get('ocr', {}).get('price_patterns', [
            r"\¥(\d+[\.]\d{2})",
            r"\$(\d+[\.]\d{2})",
            r"(\d+[\.]\d{2})",
            r"(\d+)",
        ])
    
    def recognize_price(self, image_path: str) -> Tuple[Optional[float], str]:
        """
        识别图片中的价格
        
        Args:
            image_path: 价格区域截图路径
        
        Returns:
            (价格, 识别的原始文本)
        """
        try:
            text = self.ocr_engine.recognize(image_path)
            price = extract_price(text, self.price_patterns)
            return price, text
        except Exception as e:
            logger.error(f"OCR识别失败: {e}")
            return None, ""
    
    def recognize_with_preprocessing(self, image_path: str) -> Tuple[Optional[float], str]:
        """
        使用图像预处理后识别价格
        
        Args:
            image_path: 图片路径
        
        Returns:
            (价格, 识别的原始文本)
        """
        # 尝试多种预处理方式
        preprocess_methods = [
            self._preprocess_none,
            self._preprocess_enhance,
            self._preprocess_threshold,
            self._preprocess_resize,
        ]
        
        all_texts = []
        
        for preprocess in preprocess_methods:
            try:
                processed_path = preprocess(image_path)
                price, text = self.recognize_price(processed_path)
                all_texts.append(f"[{preprocess.__name__}] {text}")
                
                if price and price > 0:
                    # 清理临时文件
                    if processed_path != image_path and os.path.exists(processed_path):
                        os.remove(processed_path)
                    return price, '\n'.join(all_texts)
                
                # 清理临时文件
                if processed_path != image_path and os.path.exists(processed_path):
                    os.remove(processed_path)
                    
            except Exception as e:
                logger.warning(f"预处理方式 {preprocess.__name__} 失败: {e}")
                continue
        
        return None, '\n'.join(all_texts)
    
    def _preprocess_none(self, image_path: str) -> str:
        """不处理，直接返回原图"""
        return image_path
    
    def _preprocess_enhance(self, image_path: str) -> str:
        """增强对比度"""
        from PIL import ImageEnhance
        
        img = Image.open(image_path)
        # 增强对比度
        enhancer = ImageEnhance.Contrast(img)
        img = enhancer.enhance(2.0)
        # 增强锐度
        enhancer = ImageEnhance.Sharpness(img)
        img = enhancer.enhance(2.0)
        
        temp_path = image_path.replace('.png', '_enhanced.png')
        img.save(temp_path)
        return temp_path
    
    def _preprocess_threshold(self, image_path: str) -> str:
        """二值化处理"""
        from PIL import ImageOps
        
        img = Image.open(image_path).convert('L')
        img = ImageOps.autocontrast(img)
        
        temp_path = image_path.replace('.png', '_threshold.png')
        img.save(temp_path)
        return temp_path
    
    def _preprocess_resize(self, image_path: str) -> str:
        """放大图片以提高识别率"""
        img = Image.open(image_path)
        width, height = img.size
        # 放大2倍
        img = img.resize((width * 2, height * 2), Image.Resampling.LANCZOS)
        
        temp_path = image_path.replace('.png', '_resized.png')
        img.save(temp_path)
        return temp_path
