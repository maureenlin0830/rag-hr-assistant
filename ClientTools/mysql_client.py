
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MySQL 客户端 - 数据库连接模块

功能：
- 获取数据库连接
- 执行 SQL（增删改查）
- 自动管理连接

作者: Maureen
版本: 1.0.0
"""
import pymysql
from config import RAGConfig as config


class MySQLClient:
    """MySQL 客户端 - 极简版"""

    def __init__(self):
        cfg = config.MYSQL_CONFIG
        self.host = cfg["host"]
        self.port = cfg["port"]
        self.user = cfg["user"]
        self.password = cfg["password"]
        self.database = cfg["database"]

    def get_connection(self):
        """获取数据库连接"""
        return pymysql.connect(
            host=self.host,
            port=self.port,
            user=self.user,
            password=self.password,
            database=self.database,
            charset='utf8mb4',
            cursorclass=pymysql.cursors.DictCursor
        )

    def execute(self, sql: str, params=None):
        """执行 SQL（增删改）"""
        conn = self.get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute(sql, params)
            conn.commit()
            return cursor.rowcount
        finally:
            conn.close()

    def query_one(self, sql: str, params=None):
        """查询单条"""
        conn = self.get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute(sql, params)
            return cursor.fetchone()
        finally:
            conn.close()

    def query_all(self, sql: str, params=None):
        """查询多条"""
        conn = self.get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute(sql, params)
            return cursor.fetchall()
        finally:
            conn.close()

#全局单例实例
mysql_client = MySQLClient()