from src.core.schema import Document

def apply_base_quality(document: Document) -> Document:
    """基础的质量检查。

    第一版不判断标题、段落、表格是否正确，只检查：
    - 是否解析出了文本块
    - 哪些页面没有文本
    """

    if not document.blocks:
        document.errors.append(
            {
                "code": "NO_TEXT_BLOCKS",
                "message": "No extractable text blocks found.",    
            }
        )

        return document
