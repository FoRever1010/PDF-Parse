
**目标架构**

```text
PDF
-> 基础检测/抽取：PyMuPDF / pdfplumber
-> 主解析：Docling 或 MinerU
-> OCR：PaddleOCR，必要时 OCRmyPDF
-> 表格补强：Camelot / pdfplumber
-> 统一输出：JSON + Markdown + chunks metadata
```

**第一阶段：先做最小可跑版本**

只处理原生文本 PDF，不处理扫描件。

用：

- [PyMuPDF](https://pymupdf.readthedocs.io/en/latest/recipes-text.html)
- [pdfplumber](https://github.com/jsvine/pdfplumber)

要实现：

```text
输入 PDF
-> 提取每页文本
-> 提取页码、bbox、块类型
-> 输出 JSON
```

输出先长这样即可：

```json
{
  "doc_id": "xxx.pdf",
  "page": 1,
  "type": "paragraph",
  "text": "...",
  "bbox": [x0, y0, x1, y1],
  "source": "text_layer",
  "confidence": 1.0
}
```

这一阶段不需要模型。

**第二阶段：接主解析器**

对比两个主方案：

- [Docling](https://github.com/docling-project/docling)
- [MinerU](https://github.com/opendatalab/MinerU)

目标不是马上决定谁最好，而是拿 10-20 个真实 PDF 跑一遍，看输出质量。

重点看：

- 标题层级是否对
- 段落顺序是否对
- 多栏阅读顺序是否对
- 表格是否能保留
- Markdown 是否适合后续 RAG
- JSON 是否容易转成你自己的 schema

建议：

```text
英文/通用文档：优先试 Docling
中文/复杂版面/扫描件较多：重点试 MinerU
```

这一阶段通常会涉及模型：版面识别、表格结构、OCR、公式识别等。

**第三阶段：接 OCR**

用：

- [PaddleOCR](https://github.com/PaddlePaddle/PaddleOCR)
- [OCRmyPDF](https://github.com/ocrmypdf/OCRmyPDF)

边界：

```text
PaddleOCR：识别图片里的文字，输出文本、坐标、置信度
OCRmyPDF：把扫描 PDF 加一层可搜索文本层
```

建议：

- 如果你要把 OCR 结果直接进 JSON：用 PaddleOCR。
- 如果你想先把扫描 PDF 变成“可搜索 PDF”：用 OCRmyPDF。
- 中文场景优先 PaddleOCR。

这一阶段需要 OCR 模型。

**第四阶段：表格补强**

用：

- [Camelot](https://github.com/camelot-dev/camelot)
- pdfplumber

边界：

```text
主解析器表格效果不好时，再走专项表格抽取
```

适合处理：

- 财报表
- 检验单
- 统计表
- 有明显行列结构的表格

多数情况下不需要大模型，主要靠线条、坐标、文本对齐规则。

**第五阶段：统一输出格式**

不要直接把 Docling / MinerU / PaddleOCR 的原始输出暴露给检索层。

你要定义自己的统一格式：

```json
{
  "doc_id": "xxx",
  "file_name": "xxx.pdf",
  "page": 3,
  "type": "title|paragraph|table|image|footnote",
  "text": "...",
  "markdown": "...",
  "bbox": [0, 0, 100, 100],
  "source": "text_layer|ocr|docling|mineru|table_parser",
  "confidence": 0.95,
  "metadata": {}
}
```

最终产物：

```text
document.json
document.md
chunks.json
assets/
  images/
  tables/
```

**你自己做一遍的推荐顺序**

1. 先用 PyMuPDF 跑 3 个 PDF，输出 page/text/bbox。
2. 再用 Docling 跑同样 PDF，比较 Markdown/JSON。
3. 再用 MinerU 跑同样 PDF，比较复杂版面、中文、表格。
4. 找 2 个扫描 PDF，接 PaddleOCR。
5. 找 2 个表格 PDF，接 Camelot/pdfplumber。
6. 最后写一个 adapter，把所有结果转成统一 schema。

**资料链接**

- PyMuPDF 文本抽取：[docs](https://pymupdf.readthedocs.io/en/latest/recipes-text.html)
- pdfplumber：[GitHub](https://github.com/jsvine/pdfplumber)
- Docling：[GitHub](https://github.com/docling-project/docling)
- MinerU：[GitHub](https://github.com/opendatalab/MinerU)
- PaddleOCR：[GitHub](https://github.com/PaddlePaddle/PaddleOCR)
- OCRmyPDF：[GitHub](https://github.com/ocrmypdf/OCRmyPDF)
- Camelot：[GitHub](https://github.com/camelot-dev/camelot)
- GROBID，论文场景用：[GitHub](https://github.com/grobidOrg/grobid)

最小落地建议：**先做 PyMuPDF + Docling/MinerU 对比，不要一开始就把 OCR 和表格补强全接上。**