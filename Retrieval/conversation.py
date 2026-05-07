#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
对话历史管理器 - RAG 会话管理模块

功能：
- Redis 存储热数据（最近 N 轮）
- 本地 JSON 日志持久化
- 支持会话历史检索和格式化

作者: Maureen
版本: 1.0.0
"""

# -*- coding: utf-8 -*-
import json
import os
import time
from datetime import datetime
from typing import List, Dict
from config import hrbook_logger
from ClientTools.redis_client import redis_client

class ConversationManager:
    """
    对话历史管理器
    - Redis：热数据（最近 N 条）
    - 本地日志：持久化（结构化 JSON 格式）
    """
    def __init__(self,
                 redis_ttl: int = 1800,  # Redis 过期时间（秒）
                 max_recent: int = 10,  # Redis 保留最近多少轮
                 log_dir: str = "conversationLogs"):  # 日志目录
        self.redis_ttl = redis_ttl
        self.max_recent = max_recent
        self.log_dir = log_dir
        #连接redis
        self.redis_client=redis_client

        # 确保日志目录存在
        os.makedirs(self.log_dir, exist_ok=True)
        hrbook_logger.info(f"对话管理器初始化完成，日志目录: {log_dir}")

    def _get_redis_key(self, session_id: str) -> str:
        """获取 Redis 键名"""
        return f"conv:recent:{session_id}"

    def _get_today_log_path(self) -> str:
        """获取今天的日志文件路径"""
        today = datetime.now().strftime("%Y-%m-%d")
        return os.path.join(self.log_dir, f"{today}.log")

    def _write_log(self, session_id: str, role: str, content: str):
        """写入结构化日志（每行一个 JSON）"""
        log_entry = {
            "ts": datetime.now().isoformat(),
            "session_id": session_id,
            "role": role,
            "content": content,
        }
        log_path = self._get_today_log_path()
        try:
            with open(log_path, "a", encoding="utf-8") as f:
                f.write(json.dumps(log_entry, ensure_ascii=False) + "\n")
        except Exception as e:
            hrbook_logger.error(f"写入日志失败: {e}")

    def add_turn(self, session_id: str, user_msg: str, assistant_msg: str):
        """
        添加一轮对话
        - pipeline写 Redis（减少io用于快速查询）
        - 写日志（用于持久化）
        """
        # ========== 1. 写 Redis ==========
        redis_key = self._get_redis_key(session_id)

        turn_data = {
            "user": user_msg,
            "assistant": assistant_msg,
            "ts": int(time.time())
        }

        pipe = self.redis_client.client.pipeline()  # 注意：需要访问原始 redis 客户端
        pipe.lpush(redis_key, json.dumps(turn_data, ensure_ascii=False))
        pipe.ltrim(redis_key, 0, self.max_recent - 1)
        pipe.expire(redis_key, self.redis_ttl)
        pipe.execute()  # 一次性发送所有命令

        # ========== 2. 写日志（每条消息单独写）==========
        self._write_log(session_id, "user", user_msg)
        self._write_log(session_id, "assistant", assistant_msg)

        hrbook_logger.info(f"会话 {session_id}: 添加一轮对话")

    def get_recent_turns(self, session_id: str, limit: int = None) -> List[Dict]:
        """获取最近 N 轮对话（从 Redis 读）"""
        if limit is None:
            limit = self.max_recent

        redis_key = self._get_redis_key(session_id)
        raw_data = self.redis_client.lrange(redis_key, 0, limit - 1)

        if not raw_data:
            return []
        return [json.loads(item) for item in raw_data][::-1]

    def get_history_text(self, session_id: str, limit: int = 5) -> str:
        """获取格式化的历史文本（用于 prompt）"""
        turns = self.get_recent_turns(session_id, limit)
        if not turns:
            return ""
        lines = []
        for turn in turns:
            lines.append(f"用户: {turn['user']}")
            lines.append(f"助手: {turn['assistant']}")
        return "\n".join(lines)

    # conversation.py 中添加清理方法
    def clear_test_data(self, session_id: str):
        """清理测试数据"""
        redis_key = self._get_redis_key(session_id)
        self.redis_client.delete(redis_key)
        hrbook_logger.info(f"清理会话数据: {session_id}")

# 全局实例
conversation_mgr = ConversationManager()

# ==================== 测试 ====================
if __name__ == '__main__':
    session_id = "test_session_001"

    # 先清理旧数据
    conversation_mgr.clear_test_data(session_id)

    # 1. 添加对话
    print("1. 添加对话")
    conversation_mgr.add_turn(session_id, "工资什么时候发", "每月15日发放上月工资")
    conversation_mgr.add_turn(session_id, "那年假呢", "工龄满1年5天")

    # 2. 获取最近对话
    print("\n2. 最近对话:")
    turns = conversation_mgr.get_recent_turns(session_id)
    for turn in turns:
        print(f"  用户: {turn['user']}")
        print(f"  助手: {turn['assistant']}")

    # 3. 获取格式化历史
    print("\n3. 格式化历史:")
    print(conversation_mgr.get_history_text(session_id))
