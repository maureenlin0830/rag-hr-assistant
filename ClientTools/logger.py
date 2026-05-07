#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
日志配置模块 - 统一日志管理

功能：
- 创建日志记录器
- 支持控制台和文件输出
- 自动创建日志目录

作者: Maureen
版本: 1.0.0
"""
import logging
from pathlib import Path

# 项目根目录
PROJECT_ROOT = Path(__file__).parent.parent
LOG_DIR = PROJECT_ROOT / "logs"
LOG_DIR.mkdir(parents=True, exist_ok=True)


def get_logger(name: str, msglevel: int = logging.INFO, filename: str = None):
    """创建日志记录器"""
    logger = logging.getLogger(name)
    logger.setLevel(msglevel)

    # 避免重复添加 handler
    if logger.handlers:
        return logger

    # 日志格式
    formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')

    # 控制台输出
    ch = logging.StreamHandler()
    ch.setLevel(msglevel)
    ch.setFormatter(formatter)
    logger.addHandler(ch)

    # 文件输出
    if filename:
        log_path = LOG_DIR / filename
        fh = logging.FileHandler(log_path, encoding='UTF-8')
        fh.setLevel(msglevel)
        fh.setFormatter(formatter)
        logger.addHandler(fh)

    return logger