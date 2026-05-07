#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Milvus 客户端 - 向量数据库模块

功能：
- 创建数据库和集合
- 向量索引管理
- 插入和检索向量数据

作者: Maureen
版本: 1.0.0
"""

from pymilvus import MilvusClient, DataType
from typing import List, Dict
from config import  hrbook_logger,RAGConfig



class Milvus_connection:
    # 1. 登录客户端
    def __init__(self, uri: str = None):
        if uri is None:
            uri = RAGConfig.VECTOR_DB["MILVUS_URI"]
        self.client = MilvusClient(uri=uri)
        self._current_db = "default"

    # 2. 创建数据库
    def create_database(self, database_name: str):
        """创建数据库"""
        try:
            databases = self.client.list_databases()
            if database_name not in databases:
                self.client.create_database(database_name)
                hrbook_logger.info(f"创建数据库: {database_name}")
            else:
                hrbook_logger.info(f"数据库已存在: {database_name}")
            self.client.using_database(database_name)
            self._current_db = database_name
        except Exception as e:
            raise Exception(f"创建数据库失败: {e}")

    # 3. 创建 schema（使用预定义字段）
    def create_schema(self, auto_id=True, enable_dynamic_field=True, custom_fields=None):
        """
        创建 schema，可使用预定义字段或自定义字段
        Args:
            auto_id: 是否自动生成ID
            enable_dynamic_field: 是否启用动态字段
            custom_fields: 自定义字段列表（可选），不传则使用默认字段
        """
        default_fields = [
            {'field_name': 'id', 'datatype': DataType.INT64, 'is_primary': True, 'auto_id': True},
            {'field_name': 'embedding', 'datatype': DataType.FLOAT_VECTOR, 'dim': 1024},
            {'field_name': 'parent_id', 'datatype': DataType.VARCHAR, 'max_length': 200},
            {'field_name': 'chunk_type', 'datatype': DataType.VARCHAR, 'max_length': 50},
            {'field_name': 'page', 'datatype': DataType.INT64},
            {'field_name': 'source', 'datatype': DataType.VARCHAR, 'max_length': 500},  # 来源文件
        ]
        # 合并自定义字段
        all_fields = default_fields.copy()
        if custom_fields:
            all_fields.extend(custom_fields)  # 追加自定义字段
        schema = self.client.create_schema(
            auto_id=auto_id,
            enable_dynamic_field=enable_dynamic_field,
        )
        #添加字段进schema
        for field in all_fields:
            schema.add_field(**field)
        return schema

    # 4. 获取索引配置（使用预定义配置）
    def get_index_config(self, custom_config: Dict = None):
        DEFAULT_INDEX_CONFIG = {
            'vector_indexes': [
                {'field_name': 'embedding', 'index_type': 'IVF_FLAT', 'metric_type': 'COSINE', 'params': {'nlist': 128}}], #向量索引
            'scalar_indexes': [
                {'field_name': 'chunk_type', 'index_type': 'TRIE'},#标量索引
                {'field_name': 'parent_id', 'index_type': 'TRIE'},]}
        """获取索引配置，可使用自定义配置或默认配置"""
        return custom_config if custom_config else DEFAULT_INDEX_CONFIG

    # 5. 创建 collection（使用内置字段和索引）
    def create_collection(self, collection_name: str,
                          custom_fields: List[Dict] = None,
                          custom_index_config: Dict = None):
        """
        创建 collection，自动使用内置字段和索引
        Args:
            collection_name: 集合名称
            custom_fields: 自定义字段（可选）
            custom_index_config: 自定义索引配置（可选）
        """
        # 检查是否已存在
        if self.client.has_collection(collection_name):
            hrbook_logger.info(f"Collection 已存在: {collection_name}")
            return

        # 创建 schema
        schema = self.create_schema(custom_fields=custom_fields)

        # 创建 collection
        self.client.create_collection(collection_name, schema=schema)
        hrbook_logger.info(f"创建 Collection: {collection_name}")

        # 创建索引
        index_config = self.get_index_config(custom_index_config)
        self._create_indexes(collection_name, index_config)

    # 6. 创建索引
    def _create_indexes(self, collection_name: str, config: Dict): #这里config=index_config
        """创建索引"""
        index_param = self.client.prepare_index_params() #创建索引模板对象

        for vec_config in config.get('vector_indexes', []):
            index_param.add_index(**vec_config)

        for scalar_config in config.get('scalar_indexes', []):
            index_param.add_index(**scalar_config)

        self.client.create_index(collection_name, index_params=index_param)
        hrbook_logger.info(f"创建索引: {collection_name}")

    # 7. 加载 collection
    def load_collection(self, collection_name: str):
        """加载 collection 到内存"""
        state = self.client.get_load_state(collection_name)
        if state['state'] != 'Loaded':
            self.client.load_collection(collection_name)
            hrbook_logger.info(f"加载 Collection: {collection_name}")

    # 8. 插入数据
    def insert(self, collection_name: str, data: List[Dict]) -> int:
        """插入数据"""
        if not data:
            return 0
        try:
            self.client.insert(collection_name, data)
            hrbook_logger.info(f"插入 {len(data)} 条数据到 {collection_name}")
            return len(data)
        except Exception as e:
            hrbook_logger.error(f"插入数据失败: {e}")
            return 0

    # 9. 检索
    def search(self, collection_name: str, query_vector: List[float],
               top_k: int = 10, output_fields: List[str] = None) -> List[Dict]:
        try:
            results = self.client.search(
                collection_name=collection_name,
                data=[query_vector],
                limit=top_k,
                output_fields=output_fields or ["parent_id", "chunk_type", "page", "source"]
            )
            hits = []
            for hit in results[0]:
                item = {
                    "id": hit['id'],
                    "score": hit['distance'],
                    **hit['entity']  # ← 直接展开所有字段
                }
                hits.append(item)
            return hits
        except Exception as e:
            hrbook_logger.error(f"检索失败: {e}")
            return []

    # 10. 统计数量
    def count(self, collection_name: str) -> int:
        """获取数据总数"""
        try:
            stats = self.client.get_collection_stats(collection_name)
            return stats.get('row_count', 0)
        except Exception as e:
            hrbook_logger.error(f"获取统计失败: {e}")
            return 0

    # 11. 删除 collection
    def drop_collection(self, collection_name: str):
        """删除 collection"""
        if self.client.has_collection(collection_name):
            self.client.drop_collection(collection_name)
            hrbook_logger.warning(f"已删除 Collection: {collection_name}")

## 全局单例实例
milvus_client = Milvus_connection()  # 自动从 config 读取

# ==================== 使用示例 ====================

if __name__ == '__main__':
    # 1. 创建连接
    print("✅ 连接成功")
    # 2. 创建数据库
    # milvus.create_database("rag_db")
    # # 3. 创建 collection（自动使用内置字段和索引）
    collection_name = "edu_chunk"
    milvus_client.create_collection(collection_name)
    print(f"✅ Collection 创建成功")
    # # 4. 加载 collection
    # milvus.load_collection(collection_name)
    # print(f"✅ Collection 加载成功")
    # # 5. 查看统计
    count = milvus_client.count(collection_name)
    print(f"📊 当前数据量: {count}")
    ## 6. 删除collection
    # milvus.drop_collection(collection_name)


