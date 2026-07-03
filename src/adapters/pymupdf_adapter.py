from pathlib import Path
import hashlib

import fitz  # PyMuPDF

from src.core.schema import Block, Document, Page

class PyMuPDFAdapter:
    """把 PyMuPDF 的解析结果转换成统一结构化数据。"""

    def parse(self, pdf_path: str | Path, image_output_dir: str | Path | None = None) -> Document:
        path = Path(pdf_path)
        doc_id = self._sha256(path)

        pages: list[Page] = []
        blocks: list[Block] =[]
        reading_order = 1
        image_dir = None

        if image_output_dir is not None:
            image_dir = Path(image_output_dir)
            image_dir.mkdir(parents=True,exist_ok=True)

        # 使用fitz打开PDF文件，with语句自动关闭文件释放资源
        with fitz.open(path) as pdf:
            # 遍历PDF每一页，页码从1开始计数
            for page_index, page in enumerate(pdf, start=1):
                # 组装单页基础尺寸、旋转信息，存入页面列表

                pages.append(
                    Page(
                        page_number=page_index,
                        width=float(page.rect.width),
                        height=float(page.rect.height),
                        rotation=int(page.rotation),
                    )
                )

                # get_text("dict") 会返回带 bbox、lines、spans 的结构化文本
                raw_page = page.get_text("dict")

                image_index = 1

                for raw_block in raw_page.get("blocks",[]):

                    block_type = raw_block.get("type")

                    if block_type == 0:
                        text = self._extract_block_text(raw_block)

                        if not text.strip():
                            continue                    

                        blocks.append(
                            Block(
                                block_id=f"blk_{len(blocks) + 1:06d}",
                                page_number=page_index,
                                type="text_block",
                                text=text,
                                bbox=[float(v) for v in raw_block["bbox"]],
                                reading_order=reading_order,
                                source="pymupdf",
                                confidence=1.0,
                                metadata={
                                    "raw_block_no": raw_block.get("number"),
                                    "line_count": len(raw_block.get("lines", [])),
                                    "char_count": len(text),
                                },
                            )
                        )

                        reading_order += 1

                    elif block_type == 1:
                        bbox = [float(v) for v in raw_block["bbox"]]
                        # float(v)  把每个遍历到的 v 强制转换成浮点数

                        asset_path = None

                        if image_dir is not None:
                            file_name = f"page_{page_index:03d}_img_{image_index:03d}.png"
                            file_path = image_dir / file_name

                            self._save_image_crop(page, bbox, file_path)

                            # 这里写相对输出目录的路径，方便 document.md 引用。
                            asset_path = f"assets/images/{file_name}"

                        blocks.append(
                            Block(

                                block_id = f"blk_{len(blocks) + 1:06d}",
                                page_number = page_index,
                                type = "image",
                                text = "",
                                bbox = bbox,
                                reading_order= reading_order,
                                source="pymupdf",
                                confidence=1.0,
                                metadata={
                                    "raw_block_no": raw_block.get("number"),
                                    "asset_path": asset_path,
                                },
                            )
                        )

                        image_index += 1
                        reading_order += 1

        
        return Document(
            doc_id=doc_id,
            file_name=path.name,
            page_count=len(pages),
            pages=pages,
            blocks=blocks,
        )

    def _extract_block_text(self, raw_block: dict) -> str:
        """从 PyMuPDF 的 block 结构中拼出文本。

        PyMuPDF 的文本层级大概是：
        block -> lines -> spans -> text

        一个 span 通常是一段字体样式相同的文本。
        这里先把同一行的 spans 拼起来，再用换行拼接多行。
        """

        lines: list[str] = []

        for line in raw_block.get("lines", []):
            spans = line.get("spans", [])
            line_text = "".join(span.get("text", "") for span in spans).strip()

            if line_text:
                lines.append(line_text)

        return "\n".join(lines)       
    
    def _sha256(self, path: Path) -> str:
        """计算文件 SHA256，作为 doc_id。

        优势：基于文件真实内容生成，不受文件路径、文件名修改影响；
        只要文件内容发生任意改动，最终生成的doc_id会同步变化，可用于校验文件是否变更。
        """

        # 初始化sha256哈希摘要对象
        digest = hashlib.sha256()

        # 二进制只读模式打开目标文件，自动管理文件句柄关闭
        with path.open("rb") as f:

        # 分块循环读取文件，流式计算哈希，适配超大文件，控制内存占用
            while True:
                # 单次读取1MB数据块
                chunk = f.read(1024 * 1024)
                # 读取到空字节流，说明文件全部读取完成，终止循环
                if not chunk:
                    break

                # 将分段文件内容更新进哈希对象，持续累加计算摘要
                digest.update(chunk)
    
        # hexdigest() 将二进制摘要转为十六进制字符串，拼接算法标识后返回doc_id
        return f"sha256:{digest.hexdigest()}"

    def _save_image_crop(self, page, bbox: list[float], output_path: Path) -> None:
        """按 bbox 从页面截图中裁剪图片区域。

        这不是提取 PDF 原始内嵌图片，而是把页面对应区域渲染成 PNG。
        第一版用这个方式更直观，后面再补原始图片提取。
        """

        rect = fitz.Rect(bbox)

        # 2 倍缩放，导出的图片会比默认更清晰一些。
        matrix = fitz.Matrix(2, 2)

        pix = page.get_pixmap(
            matrix=matrix,
            clip=rect,
            alpha=False,
        )

        # alpha=False：生成RGB 三通道图片，无透明通道，普通白底，常规截图、OCR 识别都用这个；
        # alpha=True：生成 RGBA 四通道，带透明背景，适合叠加合成图片；
        # PDF 页面默认白色底色，不需要透明，所以一般设 False 节省内存。
        
        pix.save(str(output_path))
