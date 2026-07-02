from src.adapters.pymupdf_adapter import PyMuPDFAdapter
from src.core.export import export_document
from src.core.quality import apply_base_quality

def parse_native_text(pdf_path: str, output_dir: str) -> None:
    """原生文本 PDF 解析主流程。

    当前链路：
    PDF
    -> PyMuPDF 解析
    -> 统一结构化数据
    -> 基础质量检查
    -> 导出 document.json / document.md
    """

    document = PyMuPDFAdapter().parse(pdf_path)

    document = apply_base_quality(document)

    export_document(document, output_dir)
