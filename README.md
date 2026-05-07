**# 📖 RAG 智能问答系统 - 员工手册助手

基于 RAG（Retrieval-Augmented Generation）技术的智能问答系统，专为员工手册、公司制度等文档设计的 AI 助手。

[![Python](https://img.shields.io/badge/Python-3.10%2B-blue.svg)](https://www.python.org/)
[![Streamlit](https://img.shields.io/badge/Streamlit-1.28%2B-red.svg)](https://streamlit.io/)
[![Docker](https://img.shields.io/badge/Docker-24.0%2B-blue.svg)](https://www.docker.com/)
[![License](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

## 🏗️ 系统架构图

![系统架构图](项目架构图.png)

## ✨ 功能特性

| 功能              | 说明                          |
| ----------------- | ----------------------------- |
| 📄 **PDF 解析**    | 自动提取章节、表格、文字      |
| 🔪 **智能切分**    | 父子块切分，保留上下文        |
| 🔍 **向量检索**    | Milvus 向量数据库，相似度搜索 |
| 💬 **对话历史**    | Redis 缓存，支持多轮对话      |
| 📝 **查询改写**    | LLM 结合历史改写问题          |
| 🎯 **意图识别**    | FAQ 快速匹配，减少 LLM 调用   |
| 🚀 **Web 界面**    | Streamlit 交互式问答          |
| 🐳 **Docker 部署** | 一键启动所有服务              |

## 🚀 快速开始

### 环境要求

- Docker Desktop 24.0+
- 或 Python 3.10+（本地运行）

### Docker 部署（推荐）

```bash
# 1. 克隆项目
git clone https://github.com/maureenlin0830/rag-hr-assistant.git
cd rag-hr-assistant

# 2. 配置环境变量
cp .env.example .env
# 编辑 .env，填入真实配置

# 3. 一键启动
docker-compose up -d

# 4. 访问应用
# 打开浏览器: http://localhost:8501**