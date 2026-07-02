# pdf_parse/core/schema.py
from dataclasses import dataclass, field, asdict
from typing import Any

# 装饰器。它告诉 Python：这个类主要是用来装数据的，自动生成一些常用方法，比如 __init__。
# Page 是一个类。这个类被 @dataclass 装饰过。所以它也可以叫 dataclass 类。
@dataclass
class Page:
    """PDF 单页的基础信息。"""

    page_number: int
    width: float
    height: float
    rotation: int = 0

@dataclass
class Block:
    """解析出来的一个内容块。"""
    """本次只处理文本块，后续待继续拓展类型""" 
    block_id: str
    page_number: int
    type: str
    text: str
    bbox: list[float]
    reading_order: int
    source: str
    confidence: float = 1.0
    metadata: dict[str, Any] = field(default_factory=dict)  
    
    # 如果创建 Block 时没有传 metadata，就自动调用 dict() 生成一个新的空字典。
    # 普通写法 metadata = {} 会有共享字典的问题
    
@dataclass
class Document:
    """整个 PDF 解析后的统一结构化数据。"""

    doc_id: str
    file_name: str
    page_count: int
    pages: list[Page]
    blocks: list[Block]
    warnings: list[dict[str, Any]] = field(default_factory= list)
    errors: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        """把 dataclass 转成普通 dict，方便写 JSON。"""

        return asdict(self)
 

