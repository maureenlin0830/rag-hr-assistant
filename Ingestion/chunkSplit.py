#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
父子块切分器 - RAG 文档处理模块

功能：
- 将长文档切分为父块（大块）和子块（小块）
- 保留父子块之间的关联关系
- 支持表格和标题作为独立块

作者: Maureen
版本: 1.0.0
"""
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_core.documents import Document as LangchainDocument
from typing import List
import uuid

class ChunkSplitter:
    """父子块切分器

    将文档切分为：
    - 父块：较大的文本块（默认500字），保留上下文
    - 子块：较小的文本块（默认150字），用于检索

    Attributes:
        parent_splitter: 父块切分器
        child_splitter: 子块切分器
    """
    def __init__(self, parent_chunk_size: int = 500, child_chunk_size: int = 150,
                 chunk_overlap: int = 50, child_overlap: int = 20):
        """      初始化切分器
                Args:
                    parent_chunk_size: 父块大小（字）
                    child_chunk_size: 子块大小（字）
                    chunk_overlap: 父块重叠
                    child_overlap: 子块重叠
        """
        separators = ["\n\n", "\n", "。", "！", "？", "；", "，", " ", ""]
        # 1.创建父分割器
        self.parent_splitter = RecursiveCharacterTextSplitter(
            chunk_size=parent_chunk_size, chunk_overlap=chunk_overlap,
            separators=separators
        )
        # 2.创建子分割器
        self.child_splitter = RecursiveCharacterTextSplitter(
            chunk_size=child_chunk_size, chunk_overlap=child_overlap,
            separators=separators
        )

    def split(self, parsed_docs: List) -> List[LangchainDocument]:
        """
        对解析后的文档进行父子块切分
        Args:
            parsed_docs: PDFParser 解析出来的 ParsedDocument 列表
        Returns:
            子块列表（LangChain Document）
        """
        child_chunks = []
        for doc_idx, doc in enumerate(parsed_docs):
            langchain_doc = LangchainDocument(
                page_content=doc.content,
                metadata=doc.metadata)
            # 只对 text 类型进行切分
            if doc.metadata.get("type") == "text":
                parent_docs = self.parent_splitter.split_documents([langchain_doc])

                for parent_idx, parent_doc in enumerate(parent_docs):
                    parent_id = f"doc_{doc_idx}_{uuid.uuid4().hex[:8]}_parent_{parent_idx}"
                    sub_chunks = self.child_splitter.split_documents([parent_doc])

                    for child_idx, sub_chunk in enumerate(sub_chunks):
                        sub_chunk.metadata["parent_id"] = parent_id
                        sub_chunk.metadata["parent_content"] = parent_doc.page_content
                        sub_chunk.metadata["child_id"] = f"{parent_id}_child_{child_idx}"
                        child_chunks.append(sub_chunk)
            else:
                # 表格和章节标题直接作为子块
                unique_id = f"doc_{doc_idx}_direct_{uuid.uuid4().hex[:8]}"
                langchain_doc.metadata["parent_id"] = unique_id #在元数据里添加父块信息
                langchain_doc.metadata["parent_content"] = doc.content
                langchain_doc.metadata["child_id"] = unique_id
                child_chunks.append(langchain_doc)

        return child_chunks