#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
意图识别器 - RAG 路由模块

功能：
- 判断用户问题是否在 FAQ 库中
- 使用向量相似度匹配
- 高于阈值走 MySQL（精准回答），否则走 RAG（检索生成）

作者: Maureen
版本: 1.0.0
"""
import numpy as np
from typing import Tuple, Optional
from langchain.embeddings import init_embeddings
from ClientTools.redis_client import redis_client
from config import RAGConfig, hrbook_logger
import ast
from sklearn.metrics.pairwise import cosine_similarity

class IntentClassifier:
    """意图识别：判断问题是否在 FAQ 里（直接从 Redis 读取）"""

    def __init__(self, threshold: float = 0.8):
        self.threshold = threshold
        self.embeddings = init_embeddings(**RAGConfig.EMBEDDING_MODEL)
        self.redis_key_prefix = "faq:vector:"
        hrbook_logger.info("意图识别器初始化完成（从 Redis 读取 FAQ）")

    def _get_embedding(self, text: str) -> list:
        """获取文本的向量"""
        return self.embeddings.embed_query(text)

    def _get_all_faq_from_redis(self):
        """从 Redis 获取所有 FAQ"""
        keys = redis_client.keys(f"{self.redis_key_prefix}*")

        if not keys:
            hrbook_logger.warning("Redis 中没有 FAQ 数据，请先运行 sync_faq_to_redis.py")
            return [], [], []

        questions = []
        vectors = []
        answers = []

        for key in keys:
            data = redis_client.hgetall(key)
            if data:
                questions.append(data.get("question", ""))
                answers.append(data.get("answer", ""))
                vec_str = data.get("vector", "")
                if vec_str:
                    vectors.append(ast.literal_eval(vec_str))

        return questions, vectors, answers

    def judgement(self, query: str, threshold: float = None) -> Tuple[str, Optional[str]]:
        """返回 ('mysql', answer) 或 ('rag', None)"""
        if threshold is None:
            threshold = self.threshold

        # 1. 获取用户问题的向量
        query_vec = self._get_embedding(query)

        # 2. 从 Redis 获取所有 FAQ 向量
        questions, faq_vectors, answers = self._get_all_faq_from_redis()

        if not faq_vectors:
            return "rag", None

        # 3. 计算余弦相似度
        similarities = cosine_similarity([query_vec], faq_vectors)[0]

        best_score = float(np.max(similarities))
        best_idx = int(np.argmax(similarities))

        hrbook_logger.info(f"意图识别: '{query}' → 最高相似度 {best_score:.3f} (匹配: {questions[best_idx][:30]}...)")

        # 4. 判断
        if best_score >= threshold:
            return "mysql", answers[best_idx]
        else:
            return "rag", None


# 全局实例
intent_classifier = IntentClassifier(threshold=0.8)


# ==================== 测试 ====================
if __name__ == '__main__':
    test_queries = [
        "我们公司的工资什么时候发",
        "年假多少天",
        "年假有几天",
        "周末加班能拿多少钱",
    ]

    for q in test_queries:
        intent, answer = intent_classifier.judgement(q)
        if intent == "mysql":
            print(f"✅ '{q}' → 走 MySQL，答案: {answer[:50]}...")
        else:
            print(f"❌ '{q}' → 走 RAG")