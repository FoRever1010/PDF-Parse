from pathlib import Path

from src.adapters.pymupdf_adapter import PyMuPDFAdapter
from src.core.export import export_document
from src.core.quality import apply_base_quality

def parse_native_text(pdf_path: str, output_dir: str) -> None:
    """原生文本 PDF 解析主流程。

    当前链路：
    PDF
    -> PyMuPDF 解析文本块和图片块
    -> 图片保存到 assets/images
    -> 统一结构化数据
    -> 基础质量检查
    -> 导出 document.json / document.md
    """

    output_path = Path(output_dir)
    image_output_dir = output_path / "assets" / "images"

    document = PyMuPDFAdapter().parse(pdf_path, image_output_dir)

    document = apply_base_quality(document)

    export_document(document, output_dir)
