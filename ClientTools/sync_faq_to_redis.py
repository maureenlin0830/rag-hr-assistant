#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
FAQ 同步脚本：从 MySQL 加载 FAQ 向量化后存入 Redis
执行方式：python scripts/sync_faq_to_redis.py
建议频率：每月执行一次（或 FAQ 有变更时手动执行）
"""
import sys
import os
import time
import importlib
from redis_client import redis_client
# 添加项目根目录到路径
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config import RAGConfig

from mysql_client import mysql_client
from config import hrbook_logger
from langchain.embeddings import init_embeddings



def sync_faq_to_redis():
    """同步 FAQ 到 Redis"""
    hrbook_logger.info("开始同步 FAQ 到 Redis...")
    # 1. 从 MySQL 加载 FAQ
    sql = "SELECT id, question, answer FROM qa_pairs"
    rows = mysql_client.query_all(sql)

    if not rows:
        hrbook_logger.warning("FAQ 表为空，跳过同步")
        return

    hrbook_logger.info(f"从 MySQL 加载 {len(rows)} 条 FAQ")

    # 2. 初始化 embedding 模型
    embeddings = init_embeddings(**RAGConfig.EMBEDDING_MODEL)

    # 3. 清空旧的 FAQ 数据
    old_keys = redis_client.keys("faq:vector:*")
    for key in old_keys:
        redis_client.delete(key)
    redis_client.delete("faq:version")

    hrbook_logger.info(f"清空旧数据，共删除 {len(old_keys)} 条")

    # 4. 向量化并存入 Redis
    for row in rows:
        qid = row["id"]
        question = row["question"]
        answer = row["answer"]

        # 向量化
        vector = embeddings.embed_query(question)

        # 存入 Redis（永久，不设置过期）
        redis_key = f"faq:vector:{qid}"
        redis_client.hset(redis_key, mapping={
            "question": question,
            "answer": answer,
            "vector": str(vector)
        })

    # 5. 记录版本号

    version = f"{len(rows)}_{int(time.time())}"
    redis_client.set("faq:version", version)

    hrbook_logger.info(f"同步完成！共 {len(rows)} 条 FAQ 已存入 Redis")
    hrbook_logger.info(f"版本号: {version}")


if __name__ == "__main__":
    sync_faq_to_redis()