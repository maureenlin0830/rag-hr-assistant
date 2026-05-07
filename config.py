#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
RAG 系统配置文件

从 .env 文件读取敏感信息，.env 不上传
"""

import os
from dotenv import load_dotenv
from ClientTools.logger import get_logger

# 加载 .env 文件
load_dotenv()

# ========== 日志配置 ==========
LOG_LEVEL = "WARNING"

hrbook_logger = get_logger(
    name="hrbook_logger",
    msglevel=LOG_LEVEL,
    filename="hrbook_logger.log"
)


class RAGConfig:
    """RAG系统配置类"""

    # ========== 从 .env 读取的配置 ==========

    # MySQL 配置
    MYSQL_CONFIG = {
        "host": os.getenv("MYSQL_HOST", "localhost"),
        "port": int(os.getenv("MYSQL_PORT", 3306)),
        "user": os.getenv("MYSQL_USER", "root"),
        "password": os.getenv("MYSQL_PASSWORD", ""),
        "database": os.getenv("MYSQL_DATABASE", "tmp1"),
    }

    # Redis 配置
    REDIS_CONFIG = {
        "host": os.getenv("REDIS_HOST", "localhost"),
        "port": int(os.getenv("REDIS_PORT", 6379)),
        "password": os.getenv("REDIS_PASSWORD", None),
        "db": 0
    }

    # OpenAI 配置
    OPENAI_MODEL = {
        "model": "gpt-4.1-mini",
        "model_provider": "openai",
        "api_key": os.getenv("OPENAI_API_KEY", ""),
        "base_url": os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1"),
        "temperature": 0.4
    }

    # MinIO 配置
    MINIO_ENDPOINT = os.getenv("MINIO_ENDPOINT", "http://localhost:9000")
    MINIO_ACCESS_KEY = os.getenv("MINIO_ACCESS_KEY", "")
    MINIO_SECRET_KEY = os.getenv("MINIO_SECRET_KEY", "")

    # Milvus 配置
    VECTOR_DB = {
        "MILVUS_URI": os.getenv("MILVUS_URI", "http://localhost:8002"),
        "MILVUS_DATABASE": os.getenv("MILVUS_DATABASE", "rag_db"),
        "COLLECTION_NAME": "edu_chunk"
    }

    # Ollama 配置
    EMBEDDING_MODEL = {
        "model": "ollama:quentinz/bge-large-zh-v1.5",
        "base_url": os.getenv("OLLAMA_BASE_URL", "http://localhost:11434/"),
    }

    LLM_MODEL = {
        "model": "qwen2.5:7b-instruct",
        "model_provider": "ollama",
        "base_url": os.getenv("OLLAMA_BASE_URL", "http://localhost:11434/"),
    }

    # ========== 固定配置（不需要改）==========

    model_config = {
        "VECTOR_DIM": "1024"
    }

    TEXT_SPLITTER = {
        "chunk_size": 200,
        "chunk_overlap": 50,
        "separators": [
            "\n\n", "\n", "。|！|？",
            "\.\s|\!\s|\?\s", "；|;\s",
            "，|,\s", " ", ""
        ],
        "keep_separator": True,
        "is_separator_regex": True,
        "add_start_index": True
    }

    RETRIEVAL = {
        "k": 3,
        "search_type": "similarity"
    }