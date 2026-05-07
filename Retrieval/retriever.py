#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
RAG 检索器 - 多级检索模块

功能：
- Milvus 向量检索（获取子块）
- Redis 缓存（父块内容）
- MinIO 对象存储（原始父块）
- 支持去重和元数据返回

作者: Maureen
版本: 1.0.0
"""
from ClientTools.milvus_client import milvus_client
from ClientTools.minio_client import minio_client
from ClientTools.redis_client import redis_client
from config import hrbook_logger
from typing import List, Dict, Any

class RAGRetriever:
    def __init__(self, model,collection_name: str = "child_chunks"):
        self.milvus = milvus_client
        self.minio = minio_client
        self.redis = redis_client
        self.model = model
        self.collection_name = collection_name

    def search(self, query: str, top_k: int = 5):
        """检索相关子块，返回父块内容（带 Redis 缓存）"""
        # 1. 向量化查询
        query_embedding = self.model.embed_query(query) #向量检索embed_query

        # 2. 从 Milvus 检索 parent_id
        results = self.milvus.search(
            collection_name=self.collection_name,
            query_vector=query_embedding,
            top_k=top_k,
            output_fields=["parent_id", "chunk_type", "page"]
        )

        # 3. 去重 parent_id
        parent_ids = list(set([r['parent_id'] for r in results]))
        hrbook_logger.info(f"检索到 {len(parent_ids)} 个唯一父块")

        # 4. 从 Redis 缓存或 MinIO 获取父块内容
        contexts = []
        miss_ids = []  # 缓存未命中的 parent_id

        for parent_id in parent_ids:
            # 先查 Redis
            cached = self.redis.get(f"parent:{parent_id}")
            if cached:
                contexts.append(cached)
                hrbook_logger.debug(f"Redis 命中: {parent_id}")
            else:
                miss_ids.append(parent_id)

        # 批量从 MinIO 获取未命中的
        if miss_ids:
            hrbook_logger.info(f"从 MinIO 获取 {len(miss_ids)} 个父块")
            for parent_id in miss_ids:
                parent_data = self.minio.get_parent(parent_id)
                if parent_data:
                    content = parent_data['content']
                    contexts.append(content)
                    # 写入 Redis 缓存（TTL 1小时）
                    self.redis.set(f"parent:{parent_id}", content, ex=3600)
                    # self.redis.set(f"parent:{parent_id}", content, ttl=3600)

        return contexts

    def search(self, query: str, top_k: int = 5) -> List[str]:
        """
    检索相关子块，返回父块内容（带 Redis 缓存）

    Args:
        query: 用户查询字符串
        top_k: 返回的父块数量，默认 5

    Returns:
        父块内容列表，按相关性排序
    """
        query_embedding = self.model.embed_query(query)

        results = self.milvus.search(
            collection_name=self.collection_name,
            query_vector=query_embedding,
            top_k=top_k,
            output_fields=["parent_id", "chunk_type", "page", "source"]
        )

        # 去重并收集元数据
        parent_info = {}
        for r in results:
            parent_id = r['parent_id']
            if parent_id not in parent_info:
                parent_info[parent_id] = {
                    'parent_id': parent_id,
                    'chunk_type': r.get('chunk_type'),
                    'page': r.get('page'),
                    'source': r.get('source'),
                    'score': r.get('score')
                }

        # 获取内容
        for parent_id in parent_info.keys():
            # 先查 Redis
            cached = self.redis.get(f"parent:{parent_id}")
            if cached:
                parent_info[parent_id]['content'] = cached
            else:
                parent_data = self.minio.get_parent(parent_id)
                if parent_data:
                    parent_info[parent_id]['content'] = parent_data['content']
                    self.redis.set(f"parent:{parent_id}", parent_data['content'], ttl=3600)

        return list(parent_info.values())