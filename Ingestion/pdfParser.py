#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PDF 解析器 - 文档处理模块

功能：
- 提取 PDF 章节结构
- 提取表格（保留行列结构，转 Markdown）
- 提取文字（排除表格区域、页眉页脚）
- 输出结构化文档用于 RAG 检索

作者: Maureen
版本: 1.0.0
"""
import fitz
import re
import pandas as pd
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional,Tuple
from enum import Enum
# 第一部分：数据结构定义
#1.1数据类型枚举 为了后面去对每章节做结构化输出
class ContentType(Enum):
    TEXT = "text"      # 普通文字
    TABLE = "table"    # 表格
    CHAPTER = "chapter" # 章节标题

#1.2 ParsedDocument（通用文档格式）
@dataclass
class ParsedDocument:
    content: str  # 文字内容
    metadata: Dict[str, Any] = field(default_factory=dict)  # 元数据（页码、章节等） default_factory=dict可以做到每个documents独享一个metadata


# 第二部分：工具函数
def is_word_in_table(word_bbox: Tuple[float, float, float, float],
                     table_bbox: Tuple[float, float, float, float]) -> bool:
    """
        判断一个单词是否在表格区域内

        参数:
            word_bbox: 单词的边界框 (x0, y0, x1, y1)
            table_bbox: 表格的边界框 (x0, y0, x1, y1)

        返回:
            True: 单词在表格内
            False: 单词不在表格内
        """
    wx0, wy0, wx1, wy1 = word_bbox
    tx0, ty0, tx1, ty1 = table_bbox
    # 检查单词的四个边界是否都在表格边界内
    # wx0 >= tx0: 单词左边界 >= 表格左边界
    # wx1 <= tx1: 单词右边界 <= 表格右边界
    # wy0 >= ty0: 单词上边界 >= 表格上边界
    # wy1 <= ty1: 单词下边界 <= 表格下边界
    return (wx0 >= tx0 and wx1 <= tx1 and wy0 >= ty0 and wy1 <= ty1)

def bbox_to_str(bbox: Tuple[float, float, float, float]) -> str:
    """将边界框转换为可读的字符串（用于调试）"""
    return f"({bbox[0]:.0f}, {bbox[1]:.0f}, {bbox[2]:.0f}, {bbox[3]:.0f})"
# 第三部分：章节提取器
class ChapterExtractor:
    """章节提取器: 从目录页提取章节标题和页码"""
    def __init__(self, doc: fitz.Document,page_offset: int = 0):
        self.doc = doc
        self.page_offset = page_offset
    def extract(self) -> List[Dict]:
        """   从目录提取章节信息
        返回格式:
        [{ "title": "第一章 总则",
                "start_page": 4,
                "end_page": 4,
                "level": 1},
            ...
        ]   """
        # 目录通常在 PDF 的第 3 页（索引从0开始，所以是 doc[2]）
        toc_page = self.doc[2]
        text = toc_page.get_text()
        print("【章节提取】正在从目录页提取章节...")
        # ========== 第一步：合并被换行分割的行 ==========
        lines = text.split('\n')
        merged_lines = []
        i = 0
        while i < len(lines):
            line = lines[i].strip()
            if not line:#没有内容
                i += 1
                continue

            # 如果当前行以"第"开头且以"章"结尾（如"第二章"），
            # 并且下一行有点线（...），则合并
            if line.startswith('第') and line.endswith('章') and i + 1 < len(lines):
                next_line = lines[i + 1].strip()
                if '...' in next_line or '．' in next_line or '.' in next_line:
                    # 合并：第二章 + 关于奥德集团......... 3
                    merged_line = line + " " + next_line
                    merged_lines.append(merged_line)
                    i += 2
                    continue

            merged_lines.append(line)
            i += 1
        # ========== 第二步：用正则匹配合并后的行 ==========
        # 正则表达式匹配：章节标题 + 页码
        # 支持格式：
        #   - "第一章 总则 4"
        #   - "第二章 关于鑫利德集团 5"
        #   - "一、总则 4"
        pattern = r'(第[^章]+章)\s*([^。\d]+?)\s*\.{2,}\s*(\d+)'

        # 逐行解析目录页
        chapters = []
        for line in merged_lines:
            line = line.strip()
            if not line or line in ["目录", "目 录"]:
                continue
            if len(line) < 5:
                continue
            # 尝试匹配章节
            match = re.match(pattern, line)
            if match:
                chapter_num = match.group(1).strip()  # "第一章"
                temp_title = match.group(2).strip()  # "总 则" 或 "总则"
                catalog_page = int(match.group(3))
                page = catalog_page + self.page_offset  # 实际页码

                title = f"{chapter_num} {temp_title}"
                chapters.append({
                    "title": title,
                    "start_page": page,
                    "level": 1  # 这里默认都是1级章节
                })
                # print(f"  找到: {title} → 第{page}页") #  测试找到: 第一章 总则 → 第1页
        # 计算每个章节的结束页
        # 规则：当前章节的结束页 = 下一个章节的起始页 - 1
        for i, ch in enumerate(chapters):
            if i + 1 < len(chapters):
                # 不是最后一章：结束页 = 下一章起始页 - 1
                ch["end_page"] = chapters[i + 1]["start_page"] - 1
            else:
                # 最后一章：结束页 = 文档总页数
                ch["end_page"] = self.doc.page_count

            # 特殊情况：如果结束页小于起始页，说明这一章只有一页（标题页）
            if ch["end_page"] < ch["start_page"]:
                ch["end_page"] = ch["start_page"]

        print(f"\n共找到 {len(chapters)} 个章节\n")
        return chapters

 # 第四部分：表格提取器

class TableExtractor:
    """
    表格提取器
    提取PDF中的表格，保留完整的行列结构
    """
    def __init__(self, doc):
        self.doc = doc

    def extract_in_range(self, start_page: int, end_page: int, chapter_title: str) -> List[Dict]:
        """
               提取指定页码范围内的所有表格
               参数:
                   start_page: 起始页码（从1开始）
                   end_page: 结束页码（从1开始）
                   chapter_title: 所属章节名称
               返回:
                   表格列表，每个表格包含：边界坐标、表头、数据行、Markdown格式
               """
        tables = []
        for page_num in range(start_page - 1, end_page):
            page = self.doc[page_num]
            # 查找当前页的所有表格
            found_tables = page.find_tables()
            for tab in found_tables:
                try:
                    # 将表格转换为 Pandas DataFrame
                    df = tab.to_pandas()
                    df = df.fillna('')
                    df = df.map(lambda x: str(x).strip() if pd.notna(x) else '')
                    # 记录表格信息
                    tables.append({
                        "type": "table",
                        "page": page_num + 1,
                        "chapter": chapter_title,
                        "bbox": tab.bbox,  # 边界坐标，用于排除表格内文字
                        "headers": list(df.columns),
                        "rows": df.values.tolist(),
                        "row_count": len(df),
                        "col_count": len(df.columns),
                        "markdown": self._to_markdown(df)  # 转成Markdown便于阅读
                    })
                except Exception as e:
                    print(f"    警告: 第{page_num + 1}页表格解析失败: {e}")
        return tables

    def _to_markdown(self, df):
        """
        将 DataFrame 转换为 Markdown 表格格式
        示例输出:
        | 理念 | 核心内容 | 行为要求 |
        | --- | --- | --- |
        | 企业精神 | 诚、和、进、新 | 内化于心、外化于行 |
        """
        if df.empty:
            return ""
            # 第一行：表头
        header_line = "| " + " | ".join(str(col) for col in df.columns) + " |"
        # 第二行：分隔线（表示对齐方式）
        separator = "|" + "|".join([" --- " for _ in df.columns]) + "|"
        # 后续行：数据
        rows = []
        for _, row in df.iterrows():
            row_line = "| " + " | ".join(str(cell) for cell in row.values) + " |"
            rows.append(row_line)
        return "\n".join([header_line, separator] + rows)

# 第五部分：文字提取器
class TextExtractor:
    """
        文字提取器
        提取PDF中的文字，但排除表格区域内的文字
        核心原理：使用坐标判断每个单词是否在表格边界内
        """
    def __init__(self,doc: fitz.Document,exclude_header: bool = True, header_footer_height: int = 80): #exclude_header: bool = True, header_footer_height: int = 80 去掉页眉页角
        """
                参数:
                    doc: PDF文档
                    exclude_header: 是否排除页眉页脚
                    header_footer_height: 页眉/页脚区域高度（从顶部/底部算起，单位：像素）
                """
        self.doc = doc
        self.exclude_header = exclude_header
        self.header_footer_height = header_footer_height
    def extract_in_range(self, start_page: int, end_page: int, chapter_title: str,
                         tables: List[Dict] = None) -> List[Dict]:
        """
        提取指定页码范围内的文字（排除表格区域）
        参数:
            start_page: 起始页码（从1开始）
            end_page: 结束页码（从1开始）
            chapter_title: 所属章节名称
            tables: 该范围内已提取的表格列表（用于获取表格边界）
        返回:
            文字块列表，每个文字块是一整页的内容（不分块）
        """
        text_blocks = []
        # 遍历指定范围内的每一页
        for page_num in range(start_page - 1, end_page):
            page = self.doc[page_num]
            # 获取当前页的表格边界坐标
            # 方式1：如果有传入的tables，从中筛选当前页的表格
            # 方式2：直接调用 page.find_tables()
            table_bboxes = []
            if tables:
                # 从已提取的表格中获取当前页的边界
                for tab in tables:
                    if tab["page"] == page_num + 1:
                        table_bboxes.append(tab["bbox"]) #tables保存了所有的表，如果这个表的页码和当前要循环的页码一样，那么就把bbox的向量坐标添加
            else:
                # 直接查找当前页的表格
                for tab in page.find_tables():
                    table_bboxes.append(tab.bbox)
            #获取页面高度（用于判断页脚区域）
            page_height = page.rect.height
            # 获取当前页所有单词（带位置信息）
            # page.get_text("words") 返回格式：(x0, y0, x1, y1, word, block_no, line_no, word_no)
            words = page.get_text("words")
            if not words:
                continue
            # ================================================
            # 核心逻辑：过滤掉表格内的单词
            # ================================================
            non_table_words = []
            for word in words:
                # 提取单词的边界坐标和文字内容
                x0, y0, x1, y1, text = word[:5]
                word_bbox = (x0, y0, x1, y1)
                # 检查这个单词是否在任何表格内
                in_table = False
                for tb_bbox in table_bboxes:
                    if is_word_in_table(word_bbox, tb_bbox):
                        in_table = True
                        break  # 已经在表格内，不用检查其他表格了
                if in_table:
                    continue  # 表格内的文字，跳过
                # 2. 检查是否在页眉区域（顶部）
                if self.exclude_header and y1 < self.header_footer_height:
                    continue  # 页眉文字，跳过
                # # 3. 检查是否在页脚区域（底部） -暂时不需要，没有页脚问题
                # if self.exclude_header and y0 > page_height - self.header_footer_height:
                #     continue  # 页脚文字，跳过
                    # 去掉页脚
                if text.strip().isdigit():
                    continue
                # 通过所有检查，添加
                non_table_words.append(text)
            # 将保留的单词组合成文本
            page_text = " ".join(non_table_words)
            # 只要这一页有任何文字就添加（不过滤短文本）
            if page_text.strip():
                text_blocks.append({
                    "type": "text",
                    "content": page_text,
                    "page": page_num + 1,
                    "chapter": chapter_title,
                    "length": len(page_text)
                })
                # print(f"    第{page_num + 1}页: 提取 {len(page_text)} 字符文字（已排除表格）")  #打印内容：第1页: 提取 15 字符文字（已排除表格）
        return text_blocks

# 第六部分：主解析器（整合以上所有功能）
class PDFParser:
    """
    PDF 解析器
    工作流程：
    1. 提取章节信息
    2. 逐章处理：
       a. 提取该章节内的表格（保留结构）
       b. 提取该章节内的文字（排除表格区域）
    3. 输出统一的 ParsedDocument 列表
    注意：本解析器只做提取，不做分块！   分块工作由后续的 RecursiveCharacterTextSplitter 完成。
    """
    def __init__(self, pdf_path: str,page_offset: int = 0,exclude_header: bool = True, header_footer_height: int = 80):
        """
        初始化解析器
        参数:
            pdf_path: PDF文件路径
            page_offset: 页码偏移量
            exclude_header: 是否排除页眉页脚
            header_footer_height: 页眉/页脚区域高度（像素）
        """
        self.pdf_path = pdf_path
        self.doc = fitz.open(pdf_path)

        # 初始化各组件
        self.chapter_extractor = ChapterExtractor(self.doc, page_offset)
        self.table_extractor = TableExtractor(self.doc)
        # 传入页眉页脚参数
        self.text_extractor = TextExtractor(self.doc, exclude_header, header_footer_height)

    def parse(self) -> List[ParsedDocument]:
        """
        解析 PDF，返回结构化的文档列表
        返回格式：
        [
            ParsedDocument(content="第一章 总则", metadata={"type": "chapter", ...}),
            ParsedDocument(content="这是正文内容...", metadata={"type": "text", ...}),
            ParsedDocument(content="| 表头 | 数据 |", metadata={"type": "table", ...}),
            ...
        ]
        """
        all_documents = []
        print(f"开始解析 PDF: {self.pdf_path}")
        # 步骤1：提取章节信息
        chapters = self.chapter_extractor.extract()
        # 步骤2：逐章处理
        for ch in chapters:
            # print(f"\n处理章节: {ch['title']} (第{ch['start_page']}-{ch['end_page']}页)") #打印内容：第1页: 提取 15 字符文字（已排除表格）
            # 2.1 添加章节标题 Document
            all_documents.append(ParsedDocument(
                content=ch["title"],
                metadata={
                    "type": ContentType.CHAPTER.value,
                    "title": ch["title"],
                    "start_page": ch["start_page"],
                    "end_page": ch["end_page"],
                    "source": self.pdf_path
                }
            ))
            # print(f" 添加章节标题: {ch['title']}")
            # 2.2 提取该章节内的表格
            tables = self.table_extractor.extract_in_range(
                ch["start_page"],
                ch["end_page"],
                ch["title"]
            )

            for table in tables:
                all_documents.append(ParsedDocument(
                    content=table["markdown"],
                    metadata={
                        "type": ContentType.TABLE.value,
                        "chapter": ch["title"],
                        "page": table["page"],
                        "headers": table["headers"],
                        "rows": table["row_count"],
                        "cols": table["col_count"],
                        "source": self.pdf_path
                    }
                ))
                # print(f" 添加表格: 第{table['page']}页, {table['row_count']}行 x {table['col_count']}列")
            # 2.3 提取该章节内的文字（排除表格区域）
            texts = self.text_extractor.extract_in_range(
                ch["start_page"],
                ch["end_page"],
                ch["title"],
                tables  # 传入已提取的表格，用于获取边界坐标
            )

            for text in texts:
                all_documents.append(ParsedDocument(
                    content=text["content"],
                    metadata={
                        "type": ContentType.TEXT.value,
                        "chapter": ch["title"],
                        "page": text["page"],
                        "length": text["length"],
                        "source": self.pdf_path
                    }
                ))
                # print(f"添加文字: 第{text['page']}页, {text['length']}字符")
        print("解析完成！")
        return all_documents

    def close(self):
        """关闭PDF文档，释放资源"""
        self.doc.close()


if __name__ == '__main__':
    from pathlib import Path

    # 动态获取 PDF 路径
    PROJECT_ROOT = Path(__file__).parent.parent
    PDF_PATH = PROJECT_ROOT / "data" / "奥德-员工手册.pdf"

    print(f"项目根目录: {PROJECT_ROOT}")
    print(f"PDF路径: {PDF_PATH}")
    print(f"文件存在: {PDF_PATH.exists()}")

    if not PDF_PATH.exists():
        print(f"错误: 找不到文件 {PDF_PATH}")
        print("请确保 PDF 文件放在 RAG/data/ 目录下")
        exit(1)

    # 创建解析器
    parser = PDFParser(
        str(PDF_PATH),
        page_offset=3,
        exclude_header=True,
        header_footer_height=80
    )

    # 执行解析
    documents = parser.parse()

    # 搜索考勤相关内容
    print("\n" + "=" * 50)
    print("搜索包含'考勤'的内容")
    print("=" * 50)

    found = False
    for i, doc in enumerate(documents):
        if "考勤" in doc.content:
            found = True
            print(f"\n[{i}] 类型: {doc.metadata.get('type')}")
            print(f"页码: {doc.metadata.get('page')}")
            print(f"章节: {doc.metadata.get('chapter')}")
            print(f"内容预览: {doc.content[:300]}...")
            print("-" * 50)

    if not found:
        print("❌ 没有找到任何包含'考勤'的内容！")

    # 关闭解析器
    parser.close()