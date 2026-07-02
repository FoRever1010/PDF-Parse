# 企业级 PDF 解析全流程方案

## 1. 目标

建设一套可扩展、可评估、可追溯的 PDF 解析流水线，将不同类型 PDF 转成统一结构化产物，支撑后续检索、RAG、审核、归档和数据抽取。

核心产物：

```text
输入：
  PDF

输出：
  document.json      统一结构化文档
  document.md        面向阅读和 RAG 的 Markdown
  chunks.json        面向检索的切片结果
  assets/
    images/          页面截图、内嵌图片、OCR 图片块
    tables/          表格 CSV/HTML/JSON
  parse_report.json  解析质量、耗时、告警和错误
```

第一阶段优先跑通原生文本 PDF，不处理扫描件。后续再接入复杂版面、OCR、表格增强和质量评估。

## 2. 总体架构

这套系统本质上不是“调用几个 PDF 工具”，而是把不可控的 PDF 文件转成稳定、可追溯、可用于业务消费的标准文档数据。整体架构按业务责任分层，每一层只解决一类问题，避免解析逻辑、质量判断、格式导出和业务消费混在一起。

```text
PDF
-> 文档接入与基础检测
-> 解析策略决策
-> 专项解析执行
-> 第三方结果适配
-> 统一结构化数据层
-> 质量校验与降级
-> 业务产物导出
```

### 2.1 文档接入与基础检测

业务意义：

- 先判断“这个文件能不能处理、应该怎么处理、处理成本大概是多少”。
- 避免把损坏、加密、超大、扫描件、图片型 PDF 直接丢给主解析器，导致慢、贵、失败率高。

负责事项：

- 校验文件是否合法 PDF。
- 识别加密、损坏、页数、文件大小、页面尺寸。
- 判断是否有文本层。
- 判断是否疑似扫描件或图片型 PDF。
- 识别页面旋转、语言倾向、图片密度、文本密度。
- 初步发现表格候选页。
- 输出文档画像，供后续路由使用。

边界：

- 不负责生成最终正文。
- 不负责判断标题层级、段落结构和表格结构。
- 不调用重型模型，只做低成本检测。

示例输出：

```json
{
  "page_count": 12,
  "encrypted": false,
  "has_text_layer": true,
  "scan_likelihood": 0.05,
  "image_area_ratio": 0.18,
  "table_candidate_pages": [3, 4, 9]
}
```

### 2.2 解析策略决策

业务意义：

- 不同 PDF 的最佳处理方式不同。合同、财报、论文、扫描件、图片混排文档不能走同一条解析路径。
- 路由层决定“用什么 pipeline、是否需要 OCR、是否需要表格增强、失败后怎么降级”。

负责事项：

- 根据文档画像选择解析路径。
- 支持 document 级路由和 page 级路由。
- 判断是否需要 OCR。
- 判断是否需要表格增强。
- 设置解析超时、资源限制和 fallback 策略。

典型策略：

```text
文本层充足、版面简单
-> native_text_pipeline

文本层充足、但版面复杂
-> layout_pipeline

文本层缺失或扫描件
-> ocr_pipeline

表格密集文档
-> layout_pipeline + table_enhance_pipeline

主解析失败或质量分低
-> fallback_pipeline
```

边界：

- 不直接解析 PDF 内容。
- 不关心某个三方工具的内部输出格式。
- 不直接生成 Markdown、chunk 或最终 JSON。

### 2.3 专项解析执行

业务意义：

- 把 PDF 中的文字、版面、表格、图片、OCR 结果抽取出来。
- 这是系统真正“干活”的层，但它仍然不应该直接决定最终业务 schema。

负责事项：

- `native_text_pipeline`：处理原生文本 PDF，提取文本、行、词、bbox、字体等基础信息。
- `layout_pipeline`：处理复杂版面，恢复阅读顺序、标题层级、图片和表格位置。
- `ocr_pipeline`：处理扫描件或图片型页面，输出 OCR 文本、坐标和置信度。
- `table_enhance_pipeline`：对表格候选区域做专项抽取，补强行列结构。
- `fallback_pipeline`：主解析器失败时，用更保守的方法保证至少能输出可用文本。

边界：

- pipeline 可以调用多个 parser，但不能把 parser 的原始格式暴露给业务层。
- pipeline 只产出中间结果，最终结构必须经过 adapter 转成统一结构化数据。
- OCR 和表格增强是按需触发，不是每个文档必跑。

### 2.4 第三方结果适配

业务意义：

- Docling、MinerU、PaddleOCR、Camelot 等工具的输出格式、字段命名、坐标体系和版本稳定性都不同。
- adapter 层负责屏蔽这些差异，让系统内部只面对统一结构。

负责事项：

- 将第三方输出转成统一的 `Page`、`Block`、`Table`、`Asset` 中间结构。
- 统一坐标体系，例如 PDF points、像素坐标或归一化坐标。
- 保留来源信息，例如 `source=docling|mineru|ocr|table_parser`。
- 记录 parser 名称、版本、参数和错误。
- 处理第三方输出缺字段、字段变化、失败异常等情况。

边界：

- 不做业务 chunk。
- 不做最终导出。
- 不在 adapter 内写复杂业务规则，业务规则应进入 pipeline、quality 或 chunking 层。

### 2.5 统一结构化数据层

业务意义：

- 这是解析结果的抽象层，也就是系统内部约定好的一套统一结构化数据。
- 后面的检索、RAG、人工审核、页面定位、数据抽取都只依赖这套结构，不依赖某个解析器。
- 只要这套结构稳定，底层 parser 可以替换、升级或组合。

负责事项：

- 定义 `Document`、`Page`、`Block`、`Table`、`Image`、`Chunk` 等核心对象。
- 保留页码、bbox、阅读顺序、标题路径、来源、置信度。
- 支持从 chunk 反查原文 block，再反查 PDF 页码和坐标。
- 支持多来源合并，例如文本层 + OCR + 表格 parser。

边界：

- 不关心三方工具怎么运行。
- 不直接做质量评估。
- 不绑定某个业务场景的展示格式。

### 2.6 质量校验与降级

业务意义：

- 企业级解析必须知道“这次解析质量怎么样、哪里可能错了、是否需要重跑或人工复核”。
- 质量层解决可控性问题，不只是解析成功或失败。

负责事项：

- 检查空页、乱码、重复文本、阅读顺序异常、OCR 低置信度。
- 检查表格结构是否缺失或异常。
- 判断页眉页脚是否误入正文。
- 计算 `quality_score`。
- 触发 fallback，例如低质量文本层转 OCR、主解析器失败转基础文本抽取。
- 生成 `parse_report.json`。

边界：

- 不修改原始 PDF。
- 不替代人工验收，但要为人工复核提供证据。
- 不直接决定业务是否采信某个字段，业务采信规则应由上层应用定义。

### 2.7 业务产物导出

业务意义：

- 不同下游需要不同格式：系统集成要 JSON，知识库要 Markdown，向量检索要 chunks，人工复核要 assets 和坐标。
- 导出层负责把统一结构化数据转成面向不同消费场景的稳定产物。

负责事项：

- 输出 `document.json`，作为完整结构化结果。
- 输出 `document.md`，用于阅读、调试和 RAG 预览。
- 输出 `chunks.json`，用于向量库和检索。
- 输出图片、表格 CSV/HTML、页面截图等 assets。
- 输出 `parse_report.json`，记录质量、耗时、错误和告警。

边界：

- 不重新解析 PDF。
- 不调用 OCR 或版面模型。
- 不把某个三方 parser 的原始输出直接当最终产物。

### 2.8 架构原则

- 不把某个三方工具的原始输出直接暴露给检索层或业务层。
- 所有解析器都通过 adapter 转成统一 schema。
- 先检测再路由，避免所有工具串行全跑导致成本不可控。
- 每个 block、table、image、chunk 都要能追溯到原 PDF 的页码和坐标。
- 每次解析都记录 parser 版本、参数、耗时、告警和质量分。

## 3. 核心解析链路先行落地方案

完整规划里包含 OCR、复杂版面、表格增强、RAG chunk、服务化和质量评估，但第一轮不应该一次性做全。第一轮目标是先把“PDF 输入到统一结构化输出”的核心链路跑通，形成稳定工程骨架，后续所有高级能力都挂到这条链路上。

### 3.1 第一轮目标

先落地一个最小但完整的解析闭环：

```text
PDF
-> preflight 基础检测
-> native_text_pipeline 原生文本解析
-> PyMuPDFAdapter / PdfplumberAdapter
-> 统一结构化数据层
-> basic_quality_check
-> document.json
-> document.md
-> parse_report.json
```

中文表达：

```text
PDF
-> 基础检测
-> 原生文本解析
-> PyMuPDF / pdfplumber 解析适配
-> 统一结构化数据层
-> 基础质量校验
-> 结构化 JSON：document.json
-> Markdown 文档：document.md
-> 解析报告：parse_report.json
```

这一轮只解决一个问题：对有文本层的 PDF，稳定抽取文本、页码、坐标、基础块信息，并输出统一格式。

不在第一轮做：

- 扫描件 OCR。
- Docling/MinerU 主解析器对比。
- 表格结构化增强。
- 复杂标题层级识别。
- RAG chunk 精细切分。
- HTTP 服务和异步任务队列。

这些能力后续接入，但第一轮要预留接口，不把代码写死在 PyMuPDF 或 pdfplumber 上。

### 3.2 核心链路拆分

#### 3.2.1 preflight

业务作用：

- 判断 PDF 是否能进入核心解析链路。
- 识别是否属于第一轮支持范围。
- 为后续 parser 选择和质量报告提供基础信息。

第一轮负责：

- 计算 `doc_id`。
- 读取文件名、大小、页数。
- 判断是否加密、损坏。
- 读取每页宽高、旋转角度。
- 统计每页文本字符数。
- 统计每页图片数量和图片面积占比。
- 给出 `has_text_layer` 和 `scan_likelihood`。

第一轮边界：

- 只做低成本检测。
- 不做 OCR。
- 不做复杂版面识别。
- 对加密、损坏、无文本层 PDF 直接返回不可解析或需要后续 pipeline。

输出示例：

```json
{
  "doc_id": "sha256:...",
  "file_name": "example.pdf",
  "file_size": 123456,
  "page_count": 5,
  "encrypted": false,
  "damaged": false,
  "has_text_layer": true,
  "scan_likelihood": 0.02,
  "pages": [
    {
      "page_number": 1,
      "width": 595.28,
      "height": 841.89,
      "rotation": 0,
      "text_chars": 1200,
      "image_area_ratio": 0.08
    }
  ],
  "recommended_pipeline": "native_text_pipeline"
}
```

#### 3.2.2 native_text_pipeline

业务作用：

- 处理第一批最常见、成本最低、成功率最高的 PDF：原生文本 PDF。
- 产出可追溯的文本块，为后续 Markdown、检索、人工复核打基础。

第一轮负责：

- 调用 PyMuPDF 抽取文本块、行、词和 bbox。
- 调用 pdfplumber 做文本和页面信息交叉验证。
- 按页生成 `Page`。
- 按块生成 `Block`。
- 给 block 设置 `reading_order`。
- 过滤明显空块。
- 保留 parser 原始关键信息到 `metadata`。

第一轮边界：

- 不保证复杂多栏阅读顺序完全正确。
- 不强行识别 `title|paragraph|footer|header`。
- 不做扫描件文字识别。
- 不做复杂表格结构还原，只标记 `table_candidate`。

第一轮 block 类型建议：

```text
text_block
image
table_candidate
unknown
```

#### 3.2.3 parser adapters

业务作用：

- 把不同工具的结果转成统一中间结构。
- 让 pipeline 不直接依赖第三方工具的字段细节。

第一轮只实现：

- `PyMuPDFAdapter`
- `PdfplumberAdapter`

`PyMuPDFAdapter` 负责：

- 提取 page/block/line/word。
- 读取 bbox、字体、字号、颜色等信息。
- 提供主要文本块来源。

`PdfplumberAdapter` 负责：

- 交叉验证页面文本。
- 辅助识别表格候选区域。
- 在 PyMuPDF 结果异常时提供 fallback 文本。

adapter 边界：

- 不生成最终 `document.json`。
- 不决定 chunk 策略。
- 不写业务规则，只做格式转换和必要的字段标准化。

#### 3.2.4 统一结构化数据层

业务作用：

- 作为核心解析链路的内部标准格式。
- 后续无论接 Docling、MinerU、OCR 还是表格 parser，都必须转成这套统一结构化数据。

第一轮最小模型：

```text
Document
Page
Block
ParserRun
ParseReport
```

第一轮 `Block` 必需字段：

```json
{
  "block_id": "blk_000001",
  "page_number": 1,
  "type": "text_block",
  "text": "...",
  "bbox": [72.0, 120.0, 520.0, 180.0],
  "reading_order": 1,
  "source": "pymupdf",
  "confidence": 1.0,
  "metadata": {}
}
```

模型边界：

- 模型只表达结构，不绑定具体 parser。
- 第一轮不要求模型字段一次性覆盖所有未来场景。
- 但必须保留 `source`、`bbox`、`page_number`、`reading_order`，否则后续无法追溯。

#### 3.2.5 basic_quality_check

业务作用：

- 给第一轮解析结果一个最低限度的可用性判断。
- 让系统知道“解析完成”和“解析质量可接受”不是一回事。

第一轮负责：

- 检查是否有正文文本。
- 检查空页比例。
- 检查乱码比例。
- 检查 block 数量是否异常。
- 检查每页是否有 page 记录。
- 生成 warnings 和 errors。

第一轮不做：

- 标题层级准确率评估。
- 表格结构准确率评估。
- OCR 字符错误率评估。
- 多 parser 结果对比。

质量报告示例：

```json
{
  "quality_score": 0.86,
  "warnings": [
    {
      "code": "LOW_TEXT_DENSITY",
      "page_number": 3,
      "message": "This page has very little extractable text."
    }
  ],
  "errors": []
}
```

#### 3.2.6 exporters

业务作用：

- 把统一结构化数据导出成第一轮可交付产物。
- 让解析结果能被人看、被程序消费、被后续链路复用。

第一轮输出：

- `document.json`：完整结构化结果。
- `document.md`：按页和阅读顺序拼出的基础 Markdown。
- `parse_report.json`：解析统计、质量分、warnings、errors。

第一轮不输出：

- `chunks.json`。
- 表格 CSV/HTML。
- 页面截图和图片 assets。

导出边界：

- exporter 不重新解析 PDF。
- exporter 不调用 parser。
- exporter 只消费统一结构化数据。

### 3.3 第一轮模块结构

建议先按下面目录搭骨架：

```text
pdf_parse/
  __init__.py
  cli.py
  core/
    schema.py
    preflight.py
    quality.py
    export.py
  adapters/
    pymupdf_adapter.py
    pdfplumber_adapter.py
  pipelines/
    native_text.py
  tests/
    fixtures/
```

模块职责：

- `schema.py`：定义 Document、Page、Block、ParseReport。
- `preflight.py`：读取 PDF 基础画像。
- `pymupdf_adapter.py`：封装 PyMuPDF 读取逻辑。
- `pdfplumber_adapter.py`：封装 pdfplumber 读取逻辑。
- `native_text.py`：编排 preflight、adapter、quality、export。
- `quality.py`：基础质量检查。
- `export.py`：导出 JSON、Markdown、parse_report。
- `cli.py`：提供命令行入口。

### 3.4 第一轮 CLI 形态

先做 CLI，不急着做服务化。

```bash
python -m pdf_parse.cli parse input.pdf --output ./outputs/example
```

输出目录：

```text
outputs/example/
  document.json
  document.md
  parse_report.json
```

命令行为：

- 输入必须是单个 PDF。
- 输出目录不存在则创建。
- 解析失败时仍输出 `parse_report.json`。
- 默认只跑 `native_text_pipeline`。
- 如果 preflight 判断无文本层，返回明确错误：`UNSUPPORTED_SCANNED_PDF_IN_STAGE_1`。

### 3.5 第一轮验收标准

功能验收：

- 能解析 3-5 个原生文本 PDF。
- 能输出 `document.json`、`document.md`、`parse_report.json`。
- 每个 block 有 `page_number`、`bbox`、`text`、`source`。
- 每页有 `width`、`height`、`rotation`。
- 扫描件或无文本层 PDF 能被识别并给出明确错误。

工程验收：

- adapter 和 pipeline 分层清楚。
- 三方库调用只出现在 adapter 或 preflight。
- schema 不依赖 PyMuPDF/pdfplumber 的原始对象。
- 关键逻辑有单元测试。
- CLI 解析失败时不会静默退出。

质量验收：

- `parse_report.json` 记录耗时、页数、block 数、warnings、errors。
- 空文本、低文本密度、损坏 PDF 有明确错误或告警。
- 输出 Markdown 基本按页码和 reading_order 排列。

### 3.6 后续扩展点

第一轮代码需要预留以下扩展点，但不实现完整能力：

- `Pipeline` 接口：后续新增 `layout_pipeline`、`ocr_pipeline`。
- `Adapter` 接口：后续新增 `DoclingAdapter`、`MinerUAdapter`、`PaddleOCRAdapter`。
- `Block.type` 枚举：后续扩展 `title|paragraph|table|image|footer|header`。
- `Asset` 模型：后续接图片、表格 CSV、页面截图。
- `Chunk` 模型：后续接 RAG chunk。
- `quality_score`：后续扩展为多维指标，而不是单一基础分。

## 4. 技术选型

### 4.1 基础检测和原生文本抽取

工具：

- PyMuPDF
- pdfplumber

用途：

- 读取 PDF 元信息、页数、页面尺寸。
- 检测文本层是否存在。
- 提取文本块、行、词、bbox、字体、字号、颜色。
- 做原生文本 PDF 的最小可跑基线。

边界：

- 这类工具可以稳定给出底层文本和坐标，但不应该过早承诺标题、段落、脚注等语义类型。
- 阅读顺序需要额外重建，尤其是多栏、页眉页脚、浮动图表和跨页段落。

第一阶段建议输出 `text_block`，不要直接输出 `paragraph`。

### 4.2 主解析器

候选：

- Docling
- MinerU

用途：

- 复杂版面解析。
- 阅读顺序恢复。
- 标题层级识别。
- 表格结构识别。
- Markdown 和 JSON 导出。
- 图片、公式、代码块等复杂元素处理。

建议：

- 英文、通用办公文档、企业报告优先试 Docling。
- 中文、复杂版面、扫描件占比较高的文档重点试 MinerU。
- 不要先假设哪个最好，应使用真实样本集跑对比。

评估维度：

- 标题层级是否正确。
- 段落顺序是否正确。
- 多栏阅读顺序是否正确。
- 表格是否保留结构。
- Markdown 是否适合 RAG。
- JSON 是否容易转成统一 schema。
- 对中文、英文、混排、公式、图片的稳定性。
- 解析耗时、内存、CPU/GPU 需求。

### 4.3 OCR

工具：

- PaddleOCR
- OCRmyPDF

用途边界：

- PaddleOCR：直接识别图片或页面截图中的文字，输出文本、坐标、置信度。适合进入统一 JSON。
- OCRmyPDF：给扫描 PDF 添加可搜索文本层，适合作为预处理或归档增强。

建议：

- 中文、多语言、需要 OCR 坐标和置信度时优先 PaddleOCR。
- 需要生成可搜索 PDF 时使用 OCRmyPDF。
- OCRmyPDF 不应作为结构化解析的唯一来源。

OCR 路由条件：

- 页面文本层为空或极少。
- 页面大面积为图片。
- 文本抽取结果乱码比例高。
- 用户明确指定强制 OCR。

### 4.4 表格增强

工具：

- Camelot
- pdfplumber
- PyMuPDF `find_tables`

用途：

- 当主解析器表格效果不好时，对表格区域做专项抽取。
- 适合财报表、统计表、检测报告、清单类文档。

边界：

- Camelot 更适合原生文本 PDF 和规则明显的表格。
- 扫描件表格需要 OCR + 表格结构识别，不应只依赖 Camelot。
- 表格增强应作为可插拔步骤，不应阻塞全文解析。

## 5. 解析路由策略

preflight 输出一个文档画像：

```json
{
  "doc_id": "sha256:...",
  "file_name": "example.pdf",
  "page_count": 12,
  "encrypted": false,
  "damaged": false,
  "has_text_layer": true,
  "text_chars": 48231,
  "image_area_ratio": 0.18,
  "scan_likelihood": 0.05,
  "language_hint": ["zh", "en"],
  "table_candidate_pages": [3, 4, 9],
  "recommended_pipeline": "layout_pipeline"
}
```

推荐路由：

```text
原生文本充足，版面简单
-> native_text_pipeline

原生文本充足，但多栏、图表、标题层级复杂
-> layout_pipeline

文本层缺失、图片占比高、扫描件
-> ocr_pipeline

表格页占比高或业务指定表格优先
-> layout_pipeline + table_enhance_pipeline

解析失败或质量分低
-> fallback_pipeline
```

## 6. 统一数据模型

### 6.1 Document

```json
{
  "schema_version": "0.1.0",
  "doc_id": "sha256:...",
  "file_name": "example.pdf",
  "file_size": 123456,
  "page_count": 10,
  "created_at": "2026-07-01T00:00:00Z",
  "parser": {
    "pipeline": "layout_pipeline",
    "name": "docling",
    "version": "x.y.z",
    "config_hash": "..."
  },
  "pages": [],
  "blocks": [],
  "assets": [],
  "warnings": [],
  "errors": []
}
```

### 6.2 Page

```json
{
  "page_id": "page_0001",
  "page_number": 1,
  "width": 595.28,
  "height": 841.89,
  "rotation": 0,
  "bbox_mode": "pdf_points",
  "text_layer_chars": 4321,
  "image_area_ratio": 0.12
}
```

### 6.3 Block

```json
{
  "block_id": "blk_000001",
  "doc_id": "sha256:...",
  "page_id": "page_0001",
  "page_number": 1,
  "type": "title|paragraph|table|image|footnote|header|footer|list|formula|unknown",
  "text": "...",
  "markdown": "...",
  "bbox": [72.0, 120.0, 520.0, 180.0],
  "reading_order": 12,
  "parent_id": null,
  "section_path": ["1. 总则", "1.1 适用范围"],
  "source": "text_layer|ocr|docling|mineru|table_parser",
  "confidence": 0.95,
  "metadata": {
    "font_size": 12.0,
    "font_name": "Helvetica",
    "is_bold": false
  }
}
```

### 6.4 Table

表格需要同时保留结构化数据和可读 Markdown。

```json
{
  "block_id": "tbl_000001",
  "type": "table",
  "page_number": 3,
  "bbox": [50.0, 220.0, 540.0, 500.0],
  "markdown": "| A | B |\n|---|---|\n| 1 | 2 |",
  "html": "<table>...</table>",
  "cells": [
    {
      "row": 0,
      "col": 0,
      "rowspan": 1,
      "colspan": 1,
      "text": "A",
      "bbox": [50.0, 220.0, 120.0, 240.0]
    }
  ],
  "asset_ref": "assets/tables/tbl_000001.csv",
  "source": "camelot",
  "confidence": 0.9
}
```

### 6.5 Chunk

chunk 从统一结构化数据生成，不直接从原始 PDF 或第三方 Markdown 粗暴切分。

```json
{
  "chunk_id": "chk_000001",
  "doc_id": "sha256:...",
  "text": "...",
  "markdown": "...",
  "block_ids": ["blk_000010", "blk_000011"],
  "page_range": [1, 2],
  "bbox_refs": [
    {
      "page_number": 1,
      "bbox": [72.0, 120.0, 520.0, 700.0]
    }
  ],
  "section_path": ["2. 产品说明", "2.1 规格"],
  "token_count": 512,
  "metadata": {
    "contains_table": false,
    "contains_ocr": false
  }
}
```

## 7. 分阶段落地计划

### 阶段 1：原生文本 PDF 最小可跑版本

目标：

- 只处理有文本层的 PDF。
- 不处理扫描件。
- 不接模型。

实现：

```text
输入 PDF
-> preflight
-> PyMuPDF 提取 blocks/lines/words
-> pdfplumber 交叉验证文本和表格候选
-> 输出 document.json
-> 输出简单 document.md
```

验收标准：

- 可以解析 3-5 个原生文本 PDF。
- 每个 block 有页码、bbox、text、source。
- 输出稳定 JSON。
- 能记录解析耗时和错误。

注意：

- `type` 先使用 `text_block|table_candidate|image|unknown`。
- `paragraph/title/footer` 可以作为后续分类结果，不在第一阶段强行保证。

### 阶段 2：接入主解析器对比

目标：

- 使用 10-20 个真实 PDF 对比 Docling 和 MinerU。
- 建立 adapter，把两者输出转成统一 schema。

实现：

```text
PDF
-> Docling
-> DoclingAdapter
-> 统一结构化数据

PDF
-> MinerU
-> MinerUAdapter
-> 统一结构化数据
```

验收标准：

- 同一 PDF 可以分别用 Docling 和 MinerU 解析。
- 两个结果都能转成统一 `document.json`。
- 输出对比报告，包括标题、阅读顺序、表格、耗时、错误。

### 阶段 3：OCR 流程

目标：

- 支持扫描 PDF 和图片型页面。
- 能将 OCR 结果转成统一 block。

实现：

```text
PDF
-> 页面渲染为图片
-> PaddleOCR
-> OCR blocks
-> 统一结构化数据
```

可选预处理：

```text
PDF
-> OCRmyPDF
-> searchable PDF
-> native_text_pipeline 或 layout_pipeline
```

验收标准：

- 至少支持 2 个扫描 PDF。
- OCR block 包含文本、bbox、confidence。
- OCR 页面能输出 Markdown。
- 能区分 OCR 来源和文本层来源。

### 阶段 4：表格增强

目标：

- 对表格密集 PDF 做专项增强。
- 输出结构化 table block。

实现：

```text
PDF
-> table candidate detection
-> Camelot/pdfplumber/PyMuPDF find_tables
-> table normalizer
-> canonical table block
```

验收标准：

- 至少支持 2 个表格密集 PDF。
- 表格可导出 Markdown、CSV、HTML 或 cells JSON。
- 表格 block 能回溯页码和 bbox。

### 阶段 5：RAG chunk 生成

目标：

- 从统一结构化数据生成高质量 chunks。
- 保留来源追溯。

实现策略：

- 按标题层级聚合。
- 避免把表格切碎。
- 过滤页眉页脚和页码。
- 支持跨页段落合并。
- 每个 chunk 保留 block_ids、page_range、section_path、bbox_refs。

验收标准：

- chunks 可直接进入向量库。
- 任一 chunk 可以回溯到原 PDF 页码和坐标。
- Markdown 表格在 chunk 中保持完整。

### 阶段 6：服务化和企业级能力

目标：

- 支持批量解析、异步任务、稳定部署和可观测。

能力：

- CLI 和 HTTP API。
- 任务队列。
- 幂等 `job_id` 和 `doc_id`。
- 原文件和解析产物存储。
- 超时、重试、失败降级。
- parser 版本锁定。
- 解析日志、指标和质量报告。
- 文件大小、页数、并发、CPU/GPU 资源限制。
- 恶意 PDF 隔离和损坏文件处理。

## 8. 质量评估体系

企业级解析不能只看“能不能跑”，需要建立 golden set 和稳定指标。

### 8.1 样本集

建议准备 50-200 份真实 PDF：

- 中文合同
- 英文报告
- 双栏论文
- 财报
- 表格密集文档
- 扫描件
- 图片混排文档
- 中英混排文档
- 带页眉页脚和水印的文档
- 加密、损坏、超大页数等边界样本

### 8.2 指标

文本：

- 字符召回率。
- 段落完整率。
- 乱码比例。
- 页眉页脚误入正文比例。

版面：

- 阅读顺序准确率。
- 标题层级准确率。
- 跨页段落处理准确率。

表格：

- 表格发现率。
- 单元格文本准确率。
- 行列结构准确率。
- 合并单元格准确率。

OCR：

- 字符错误率。
- bbox 偏移。
- 置信度分布。

工程：

- 单页平均耗时。
- 文档总耗时。
- 峰值内存。
- 失败率。
- fallback 触发率。

### 8.3 parse_report

每次解析输出质量报告：

```json
{
  "doc_id": "sha256:...",
  "pipeline": "layout_pipeline",
  "duration_ms": 12400,
  "page_count": 12,
  "block_count": 320,
  "table_count": 4,
  "ocr_page_count": 0,
  "quality_score": 0.87,
  "warnings": [
    {
      "code": "LOW_TEXT_DENSITY",
      "page_number": 8,
      "message": "Text layer is sparse; OCR may be required."
    }
  ],
  "errors": []
}
```

## 9. 项目目录建议

```text
pdf_parse/
  cli.py
  api/
  core/
    preflight.py
    router.py
    schema.py
    export.py
    quality.py
  adapters/
    pymupdf_adapter.py
    pdfplumber_adapter.py
    docling_adapter.py
    mineru_adapter.py
    paddleocr_adapter.py
    ocrmypdf_adapter.py
    camelot_adapter.py
  pipelines/
    native_text.py
    layout.py
    ocr.py
    table_enhance.py
  chunking/
    section_chunker.py
    table_chunker.py
  tests/
    fixtures/
    golden/
  scripts/
    benchmark_parsers.py
```

## 10. 主要风险和应对

### 风险 1：阅读顺序不稳定

应对：

- 原生文本路径只作为 baseline。
- 复杂版面走 Docling/MinerU。
- 保留 block 坐标和 reading_order，便于人工和自动评估。

### 风险 2：扫描件和文本层混合

应对：

- page 级别路由，不只做 document 级别路由。
- 同一 PDF 允许部分页面走 OCR，部分页面走文本层。

### 风险 3：表格解析质量波动

应对：

- 主解析器结果和专项表格 parser 结果可对比。
- 表格 block 保留 parser source 和 confidence。
- 对低置信度表格保留截图 asset，方便人工复核。

### 风险 4：三方工具输出格式变化

应对：

- 所有三方工具只存在于 adapter 层。
- adapter 有单元测试和 golden fixture。
- parse_report 记录 parser 版本。

### 风险 5：成本和性能不可控

应对：

- 先 preflight，再路由。
- OCR 和主解析器按需触发。
- 设置页数、文件大小、超时和并发限制。
- 支持 CPU/GPU 队列分流。

## 11. 推荐执行顺序

1. 实现 `preflight.py`，输出 PDF 基础画像。
2. 实现 `PyMuPDFAdapter`，跑通原生文本 blocks。
3. 定义 `schema.py`，固化 Document/Page/Block/Table/Chunk。
4. 实现 `native_text_pipeline`，输出 `document.json` 和 `document.md`。
5. 准备 10-20 个真实 PDF 样本，建立最小 benchmark。
6. 接入 Docling，写 `DoclingAdapter`。
7. 接入 MinerU，写 `MinerUAdapter`。
8. 生成对比报告，决定默认主解析器和 fallback 策略。
9. 接入 PaddleOCR，支持扫描页。
10. 接入 Camelot/pdfplumber/PyMuPDF 表格增强。
11. 实现 chunking，输出 `chunks.json`。
12. 增加 parse_report、测试集、服务化和批处理能力。

## 12. 当前最小落地建议

最小闭环不要一次接全量工具。建议第一版只做：

```text
PyMuPDF
+ pdfplumber
+ canonical schema
+ document.json
+ document.md
+ parse_report.json
```

第一版完成后，再用同一批 PDF 接 Docling/MinerU 对比。这样可以先把统一 schema、产物结构、评估方式和工程骨架固定下来，后续接入 OCR 和表格增强时不会推倒重来。
