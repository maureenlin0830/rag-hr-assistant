#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
查询改写器 - RAG 查询优化模块

功能：
- 结合历史对话改写用户问题
- 子查询分解（多跳检索）
- 提高检索准确率

作者: Maureen
版本: 1.0.0
"""
from typing import List, Dict, Optional
from config import hrbook_logger,RAGConfig
from Retrieval.conversation import conversation_mgr
from langchain.chat_models import init_chat_model
from langchain_core.output_parsers import JsonOutputParser,StrOutputParser
from prompt import Prompts

class QueryRewriter:
    """查询改写器（使用 LLM）"""
    def __init__(self):
        #1.使用大模型
        llm_config = {**RAGConfig.LLM_MODEL, "temperature": 0.1}
        self.llm = init_chat_model(**llm_config)
        self.parser = JsonOutputParser()  #json输出
        self.str_parser = StrOutputParser()  # 添加
        hrbook_logger.info(f"QueryRewriter 初始化完成")

    def rewrite_with_history(self, session_id: str, user_query: str) -> str:
        """
        结合历史对话，改写用户问题
        """
        history = conversation_mgr.get_history_text(session_id,limit=conversation_mgr.max_recent)
        if not history:
            return user_query   #无历史，直接返回
        # 2. 构造 prompt
        prompt = Prompts.REWRITE_PROMPT.format(history=history, query=user_query)

        try:
            chain = self.llm | self.parser
            result = chain.invoke(prompt)
            # result 已经是 dict 了
            rewritten = result.get("rewritten", user_query)
            hrbook_logger.info(f"查询改写: '{user_query}' → '{rewritten}'")
            print(f"查询改写: '{user_query}' → '{rewritten}'")
            return rewritten
        except Exception as e:
            hrbook_logger.error(f"查询改写失败: {e}")
            return user_query

    def batch_rewrite(self, session_id: str, queries: List[str]) -> List[str]:
        """批量改写（用于测试）"""
        return [self.rewrite_with_history(session_id, q) for q in queries]

    def decompose_query(self, query: str) -> List[str]:
        """
        子查询分解（把复杂问题拆成多个子问题）
        用于多跳检索
        """
        prompt = Prompts.DECOMPOSE_PROMPT.format(query=query)
        try:
            chain = self.llm | self.str_parser  # 用链
            response = chain.invoke(prompt)  # 直接返回字符串
            sub_queries = [q.strip() for q in response.strip().split('\n') if q.strip()]
            hrbook_logger.info(f"子查询分解: {query} → {len(sub_queries)} 个子问题")
            return sub_queries
        except Exception as e:
            hrbook_logger.error(f"子查询分解失败: {e}")
            return [query]


# ==================== 测试 ====================
query_rewriter = QueryRewriter()
if __name__ == '__main__':
    session_id = "test_rewriter"

    # 1. 先添加一些对话历史
    print("=" * 50)
    print("1. 添加测试对话历史")
    print("=" * 50)
    conversation_mgr.add_turn(session_id, "工资什么时候发", "每月15日发放上月工资，通过银行转账。")
    conversation_mgr.add_turn(session_id, "怎么请假", "通过OA系统提交请假申请，需提前3天。")

    # 2. 测试查询改写
    print("\n" + "=" * 50)
    print("2. 测试查询改写（结合历史）")
    print("=" * 50)

    test_queries = [
        "它要提前多久",
        "那个流程是什么",
        "离职手续怎么办",
    ]

    for q in test_queries:
        rewritten = query_rewriter.rewrite_with_history(session_id, q)
        print(f"\n原问题: {q}")
        print(f"改写后: {rewritten}")



    # 4. 测试子查询分解
    print("\n" + "=" * 50)
    print("4. 测试子查询分解")
    print("=" * 50)

    sub_queries = query_rewriter.decompose_query("离职需要提前多久,怎么办理手续")
    for i, sq in enumerate(sub_queries, 1):
        print(f"  {i}. {sq}")
