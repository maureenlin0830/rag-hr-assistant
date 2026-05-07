#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MinIO 客户端 - 对象存储模块

功能：
- 存储父块内容
- 根据 parent_id 获取父块
- 支持批量清理

作者: Maureen
版本: 1.0.0
"""

import json
from config import RAGConfig, hrbook_logger
import boto3
from botocore.client import Config


# 连接 MinIO
class MinIOClient:
    def __init__(self):
        self.client = boto3.client(
            's3',
            endpoint_url=RAGConfig.MINIO_ENDPOINT,
            aws_access_key_id=RAGConfig.MINIO_ACCESS_KEY,
            aws_secret_access_key=RAGConfig.MINIO_SECRET_KEY,
            config=Config(signature_version='s3v4')
        )
        self.bucket_name = "rag-parent-chunks"

        self._ensure_bucket()

    def _ensure_bucket(self):
        """确保 bucket 存在"""
        try:
            self.client.create_bucket(Bucket=self.bucket_name)
            hrbook_logger.info(f"创建 bucket: {self.bucket_name}")
        except Exception as e:
            if 'BucketAlreadyOwnedByYou' in str(e) or 'BucketAlreadyExists' in str(e):
                hrbook_logger.info(f"Bucket 已存在: {self.bucket_name}")
            else:
                hrbook_logger.error(f"创建 bucket 失败: {e}")

    def store_parent(self, parent_id: str, content: str,prefix:str="parents", metadata: dict = None):
        """存储父块内容"""
        key = f"{prefix}/{parent_id}.json"
        data = {
            "parent_id": parent_id,
            "content": content,
            "metadata": metadata or {}
        }
        self.client.put_object(
            Bucket=self.bucket_name,
            Key=key,
            Body=json.dumps(data, ensure_ascii=False)
        )
        hrbook_logger.debug(f"存储父块: {parent_id}")

    def get_parent(self, parent_id: str,prefix:str="parents"):
        """获取父块内容"""
        key = f"{prefix}/{parent_id}.json"
        try:
            response = self.client.get_object(Bucket=self.bucket_name, Key=key)
            return json.loads(response['Body'].read())
        except Exception as e:
            hrbook_logger.error(f"获取父块失败: {e}")
            return None

    def clear_parents_by_prefix(self, prefix="parents/"):
        """删除指定前缀的所有文件"""
        try:
            # 分页列出所有文件
            continuation_token = None
            deleted_count = 0

            while True:
                if continuation_token:
                    response = self.client.list_objects_v2(
                        Bucket=self.bucket_name,
                        Prefix=prefix,
                        ContinuationToken=continuation_token
                    )
                else:
                    response = self.client.list_objects_v2(
                        Bucket=self.bucket_name,
                        Prefix=prefix
                    )

                if 'Contents' in response:
                    delete_list = [{'Key': obj['Key']} for obj in response['Contents']]
                    self.client.delete_objects(
                        Bucket=self.bucket_name,
                        Delete={'Objects': delete_list}
                    )
                    deleted_count += len(delete_list)

                if response.get('IsTruncated'):
                    continuation_token = response.get('NextContinuationToken')
                else:
                    break

            hrbook_logger.info(f"已清空 {deleted_count} 个父块")
            return deleted_count
        except Exception as e:
            hrbook_logger.error(f"清空父块失败: {e}")
            return 0

# 全局单例实例
minio_client = MinIOClient()
