from config import hrbook_logger,RAGConfig
from langchain.embeddings import init_embeddings
from langchain.chat_models import init_chat_model
from langchain_core.output_parsers import StrOutputParser

from ClientTools.milvus_client import milvus_client
from ClientTools.minio_client import minio_client
from ClientTools.redis_client import redis_client

from Ingestion.chunkSplit import ChunkSplitter
from Ingestion.pdfParser import PDFParser

from Retrieval.retriever import RAGRetriever
from Retrieval.conversation import conversation_mgr
from Retrieval.query_rewriter import query_rewriter
from Retrieval.intent_classifier import intent_classifier

from prompt import Prompts


class RAGIngestion:
    """RAG 数据入库器 + 问答器（合并版）"""

    def __init__(self, source: str = None,recreate: bool = False):
        # 文档来源标识
        self.source = source or "default"
        hrbook_logger.info(f"文档来源: {self.source}")

        # 1. 加载向量模型
        hrbook_logger.info(f"正在加载中文向量模型")
        self.model = init_embeddings(**RAGConfig.EMBEDDING_MODEL)
        self.model_dim = 1024
        # 2. Milvus
        self.milvus = milvus_client
        self.milvus.create_database(RAGConfig.VECTOR_DB["MILVUS_DATABASE"])
        self.collection_name = f"child_chunks_{self.source}"
        if recreate:
            # 入库时删除重建
            self.milvus.drop_collection(self.collection_name)
            self.milvus.create_collection(self.collection_name)
        else:
            # 查询时只创建不存在的
            if not self.milvus.client.has_collection(self.collection_name):
                self.milvus.create_collection(self.collection_name)
        self.milvus.load_collection(self.collection_name)
        # 3. MinIO->对象存储
        self.minio = minio_client
        # 4. Redis->（缓存）
        self.redis = redis_client
        # 5.文本切分器对象->创建父子切分器
        self.splitter = ChunkSplitter()
        hrbook_logger.info(f"RAG 入库器初始化完成")

        # 6. 检索器 从向量库找相关内容）
        self.retriever = RAGRetriever(model=self.model,collection_name=self.collection_name)

        # 7. LLM（用于生成答案） 生成最终答案）
        self.llm = init_chat_model(**RAGConfig.LLM_MODEL)
        self.parser = StrOutputParser()
        hrbook_logger.info("RAG 问答器初始化完成")

    # ========== 入库部分 ==========
    def process_pdf(self, pdf_path: str, page_offset: int = 3) -> dict:
        """处理单个 PDF：解析 → 切分 → 入库"""
        hrbook_logger.info(f"开始处理文档: {pdf_path}")

        # 步骤1：解析 PDF 返回格式
        #返回格式ParsedDocument("content":"XXX", metadata={"type": ContentType.CHAPTER.value,"title": ch["title"], "start_page": ch["start_page"],"end_page": ch["end_page"],"source": self.pdf_path } 代表一个内容块
        parser = PDFParser(pdf_path, page_offset=page_offset)
        parsed_docs = parser.parse()
        parser.close()
        hrbook_logger.info(f"  解析完成，共 {len(parsed_docs)} 个文档块")

        # 步骤2：父子块切分
        child_chunks = self.splitter.split(parsed_docs) #得到子块，metadata 记录父块
        hrbook_logger.info(f"  切分完成，共 {len(child_chunks)} 个子块")

        # 步骤3：收集父块- >保存对象存储
        unique_parents = {}
        for chunk in child_chunks:
            parent_id = chunk.metadata.get("parent_id")
            parent_content = chunk.metadata.get("parent_content")
            if parent_id and parent_id not in unique_parents:
                unique_parents[parent_id] = {
                    "content": parent_content,
                    "metadata": {
                        "source": pdf_path,
                        "chapter": chunk.metadata.get("chapter"),
                        "type": chunk.metadata.get("type")
                    }
                }

        # 步骤4：父块存 MinIO
        for parent_id, data in unique_parents.items():
            self.minio.store_parent(
                parent_id=parent_id,
                content=data["content"],
                metadata=data["metadata"],

            )
        hrbook_logger.info(f" 父块存 MinIO: {len(unique_parents)} 个")

        # 步骤5：子块存 Milvus
        milvus_data = []
        for chunk in child_chunks:
            embedding = self.model.embed_query(chunk.page_content)
            milvus_data.append({
                "embedding": embedding,
                "parent_id": chunk.metadata.get("parent_id", ""),
                "chunk_type": chunk.metadata.get("type", "text"),
                "page": chunk.metadata.get("page", 0),
                "source": self.source,
                "text": chunk.page_content
            })

        self.milvus.insert(self.collection_name, milvus_data)
        hrbook_logger.info(f" 子块存 Milvus: {len(milvus_data)} 个")

        return {
            "source": pdf_path,
            "parsed_count": len(parsed_docs),
            "child_chunks_count": len(child_chunks),
            "parent_chunks_count": len(unique_parents)
        }

    # ========== 检索部分 ==========
    def _search_milvus(self, query: str, top_k: int = 3) -> list:
        """从 Milvus 检索"""
        try:
            query_embedding = self.model.embed_query(query)
            results = self.milvus.search(
                collection_name=self.collection_name,
                query_vector=query_embedding,
                top_k=top_k,
                output_fields=["parent_id", "chunk_type", "page", "source", "text"]
            )
            return results
        except Exception as e:
            hrbook_logger.error(f"Milvus 检索失败: {e}")
            return []

    # ========== 问答部分 ==========
    def chat(self, session_id: str, user_query: str) -> str:
        """完整问答流程（非流式）"""
        # 1. 意图识别
        intent, answer = intent_classifier.judgement(user_query)

        if intent == "mysql":
            hrbook_logger.info(f"意图识别命中: 直接返回 FAQ 答案")
            print(f"意图识别命中: 直接返回 FAQ 答案")
            conversation_mgr.add_turn(session_id, user_query, answer)
            return answer

        # hrbook_logger.info(f"直接走 RAG 流程")# 直接走 RAG 流程
        # 2. 查询改写
        hrbook_logger.info(f"意图识别未命中，走 RAG 流程")
        print(f"意图识别未命中，走 RAG 流程")
        rewritten = query_rewriter.rewrite_with_history(session_id, user_query)

        # 3. 向量检索
        docs = self._search_milvus(rewritten, top_k=3)

        if not docs:
            fallback = "抱歉，未找到相关信息。请稍后再试或联系 HR。"
            conversation_mgr.add_turn(session_id, user_query, fallback)
            return fallback

        # 4. 构建上下文
        context = "\n\n---\n\n".join([doc.get("text", "") for doc in docs])

        # 5. LLM 生成
        prompt = Prompts.CHAT_PROMPT.format(context=context, question=rewritten)

        try:
            chain = self.llm | self.parser
            answer = chain.invoke(prompt)
        except Exception as e:
            hrbook_logger.error(f"LLM 调用失败: {e}")
            answer = "抱歉，处理您的问题时出现错误，请稍后再试。"

        # 6. 保存历史
        conversation_mgr.add_turn(session_id, user_query, answer)

        return answer

    def query(self, question: str, top_k: int = 5) -> str:
        """简单查询 测试用"""
        intent, answer = intent_classifier.judgement(question)
        if intent == "mysql":
            return answer

        docs = self._search_milvus(question, top_k)
        if not docs:
            return "未找到相关信息。"

        context = "\n\n---\n\n".join([doc.get("text", "") for doc in docs])
        prompt = Prompts.QA_PROMPT.format(context=context, question=question)

        chain = self.llm | self.parser
        return chain.invoke(prompt)

    def search_only(self, question: str, top_k: int = 5):
        """仅检索，不调用大模型  测试用"""
        return self.retriever.search_with_metadata(question, top_k)

    #流式输出
    def chat_stream(self, session_id: str, user_query: str):
        """流式问答，yield 逐字输出"""

        # 1. 意图识别
        intent, answer = intent_classifier.judgement(user_query)
        if intent == "mysql":
            # FAQ 命中，直接返回完整答案
            yield answer
            conversation_mgr.add_turn(session_id, user_query, answer)
            return

        # 2. 查询改写
        rewritten = query_rewriter.rewrite_with_history(session_id, user_query)

        # 3. 向量检索
        docs = self._search_milvus(rewritten, top_k=3)

        if not docs:
            fallback = "抱歉，未找到相关信息。"
            yield fallback
            conversation_mgr.add_turn(session_id, user_query, fallback)
            return

        # 4. 构建上下文
        context = "\n\n---\n\n".join([doc.get("text", "") for doc in docs])
        prompt = Prompts.CHAT_PROMPT.format(context=context, question=rewritten)

        # 5. 流式调用 LLM
        full_answer = ""
        chain = self.llm | self.parser
        for chunk in self.llm.stream(prompt):
            chunk_text = chunk.content if hasattr(chunk, 'content') else str(chunk)
            full_answer += chunk_text
            yield chunk_text

        # 6. 保存历史
        conversation_mgr.add_turn(session_id, user_query, full_answer)
# ========== 使用 ==========
if __name__ == '__main__':
    # 查询
    ingester = RAGIngestion(source="hrhandbook")
    # 入库（milvus表重建）
    # ingester = RAGIngestion(source="hrhandbook", recreate=True)
    #pdf解析
    # result = ingester.process_pdf("../../data/employee_handbook/奥德-员工手册.pdf", page_offset=3)
    # print("入库完成！")
    # print(f"来源: {result['source']}")
    # print(f"解析块数: {result['parsed_count']}")
    # print(f"子块数: {result['child_chunks_count']}")
    # print(f"父块数: {result['parent_chunks_count']}")

    # 测试问答
    session_id = "test_session"
    #1.走MySQL 2：走RAG 3:问题拆分
    questions = [
        "工资什么时候发",
        "员工手册里关于考勤的规定",
        "我们公司的公司文化有哪些？年假有多少天"
    ]

    # for q in questions:
    #     print(f"\n用户: {q}")
    #     answer = ingester.chat(session_id, q)
    #     print(f"助手: {answer[:200]}...")
    #流式
    for q in questions:
        print(f"\n用户: {q}")
        print(f"助手: ", end="", flush=True)
        for chunk in ingester.chat_stream(session_id, q):
            print(chunk, end="", flush=True)

    # 清理
    conversation_mgr.clear_test_data(session_id)
