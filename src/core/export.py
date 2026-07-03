import json
from pathlib import Path

from src.core.schema import Document

def export_document(document: Document, output_dir: str | Path) -> None:
    """导出
    
    输出两个文件
    - document.json: 完整结构化数据
    - document.md: 按页拼出来的 markdown 文本
    """

    out = Path(output_dir)
    out.mkdir(parents=True,exist_ok=True)

    export_json(document, out / "document.json")
    export_markdown(document,out / "document.md")

def export_json(document: Document, output_path: Path) -> None:

    output_path.write_text(
        json.dumps(document.to_dict(), ensure_ascii=False, indent=2),

        # 第一个参数：待序列化的字典
        # ensure_ascii=False：关键，解决中文乱码
        # 默认 True 时，中文会变成 \uXXXX 转义字符；设为 False，直接输出原始中文。
        # indent=2：格式化缩进，每层级空 2 个空格，输出美观可读的多行 JSON；去掉则是压缩单行。

        encoding="utf-8",
    )
    """
    output_path.write_text(content, encoding="utf-8"):

    path对象自带的写入文本文件方法，等价于手动open文件

    with open(output_path, "w", encoding="utf-8") as f:
        f.write(content)
    
    
    优势：不用手动管理文件句柄，自动创建文件，路径操作简洁。
    """



def export_markdown(document: Document, output_path: Path) -> None:
    """
    只按页码和reading order

    排序后拼接文本
    """

    parts: list[str] = []
    current_page: int | None = None
    
    # 对文档内所有文本块进行排序，得到按阅读顺序排好的块列表
    sorted_blocks = sorted(
        # 待排序的数据源：文档中所有的块（段落/表格/标题等block对象）
        document.blocks,
        # 排序规则：自定义复合排序key
        key = lambda block: (block.page_number, block.reading_order),

        # sorted(可迭代对象, key=排序规则)
        # Python 内置排序函数，返回新的已排序列表，不会修改原 document.blocks。

        # 匿名函数定义多级排序优先级：

        # 第一优先级：block.page_number 页码
        # 先按页码从小到大排，第 1 页所有块排在第 2 页前面，以此类推。
        # 第二优先级：block.reading_order 阅读顺序号
        # 同一页码内，再按照页面阅读顺序从小到大排序（从上到下、从左到右）。
    )

    for block in sorted_blocks:

        if block.page_number != current_page:
            current_page = block.page_number
            parts.append(f"## Page {current_page}")

        if block.type == "txet_block":
            parts.append(block.text)
        
        elif block.type == "image":
            # 安全获取图片资源路径，默认值 None
            # dict.get() 的规则是：
            # 字典.get(key, 默认值)
            asset_path = block.metadata.get("asset_path")
            if asset_path:
                # 存在资源路径，生成标准md图片标签                
                parts.append(f"![image]({asset_path})")
            else:
                # 无资源路径，使用占位符
                parts.append("[image]")

    markdown = "\n\n".join(parts).strip() + "\n"
    # 1. 将各个文本片段用两段换行符分隔拼接成完整markdown文本
    # \n\n 是Markdown标准分段换行，实现段落之间空一行
    # strip() 移除字符串首尾多余空白（开头/结尾多余换行、空格）
    # 末尾拼接一个换行，保证文件末尾以换行结尾，符合通用文本规范

    output_path.write_text(markdown, encoding="utf-8")
