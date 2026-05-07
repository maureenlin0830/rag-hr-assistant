# streamlit_rag.py
import streamlit as st
from streamlit import session_state as state
from main_rag import RAGIngestion



# ========== 页面配置 ==========
st.set_page_config(
    page_title="奥德集团员工手册助手",
    page_icon="📖",
    layout="wide"
)
# ========== 初始化 RAG 系统 ==========
@st.cache_resource
def init_rag():
    """初始化 RAG 系统（只加载一次）"""
    with st.spinner("正在加载 RAG 系统，请稍候..."):
        ingester = RAGIngestion(source="hrhandbook", recreate=False)
        return ingester


# ========== 初始化 session_state ==========
if "messages" not in state:
    state.messages = []  # 聊天历史
if "rag_ready" not in state:
    state.rag_ready = False
if "ingester" not in state:
    state.ingester = None

# ========== 侧边栏 ==========
with st.sidebar:
    st.title("⚙️ 设置")

    # 初始化按钮
    if st.button("🚀 启动 RAG 系统", type="primary", use_container_width=True):
        state.ingester = init_rag()
        state.rag_ready = True
        st.success("✅ RAG 系统已就绪！")

    st.divider()

    # 显示状态
    if state.rag_ready:
        st.success("状态: 已连接")

        # 显示入库统计（可选）
        if st.button("📊 显示统计信息"):
            try:
                count = state.ingester.milvus.count("child_chunks")
                st.info(f"📚 向量库中已有 {count} 个子块")
            except Exception as e:
                st.error(f"获取统计失败: {e}")

    st.divider()

    # 清空历史按钮
    if st.button("🗑️ 清空对话历史", use_container_width=True):
        state.messages = []
        st.rerun()

    st.divider()
    st.caption("📖 基于奥德集团员工手册")
    st.caption("💡 提示：可以问考勤、薪酬、福利等问题")

# ========== 主页面 ==========
st.title("📖 奥德集团员工手册智能助手")
st.markdown("基于员工手册的 RAG 问答系统，可以查询公司制度、政策等信息。")

# 显示聊天历史
for message in state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

# ========== 聊天输入 ==========
if prompt := st.chat_input("请输入你的问题，例如：考勤制度是怎样的？"):

    # 检查 RAG 是否已初始化
    if not state.rag_ready:
        st.warning("请先在左侧点击「启动 RAG 系统」按钮")
        st.stop()

    # 1. 记录用户消息
    state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    # 2. 获取 AI 回答
    with st.chat_message("assistant"):
        with st.spinner("🔍 正在检索资料..."):
            try:
                # 调用 RAG 查询
                # answer = state.ingester.query(prompt, top_k=5)
                # st.markdown(answer)
                #2.流式输出
                response = st.write_stream(
                    state.ingester.chat_stream(state.ingester.source, prompt)
                )

                # 可选：显示检索到的来源（折叠区域）
                with st.expander("📚 查看检索来源"):
                    results = state.ingester.search_only(prompt, top_k=3)
                    for i, r in enumerate(results, 1):
                        st.markdown(f"**来源 {i}** (相关度: {r['score']:.2f})")
                        st.markdown(f"- 页码: {r.get('page', '未知')}")
                        st.markdown(f"- 类型: {r.get('chunk_type', '未知')}")
                        st.markdown(f"- 内容预览: {r.get('content', '')[:200]}...")
                        st.divider()

            except Exception as e:
                error_msg = f"❌ 查询失败: {str(e)}"
                st.error(error_msg)
                answer = error_msg

    # 3. 记录 AI 回答
    # state.messages.append({"role": "assistant", "content": answer})
    #流式
    state.messages.append({"role": "assistant", "content": response})

# ========== 欢迎消息 ==========
if not state.messages and state.rag_ready:
    with st.chat_message("assistant"):
        welcome = """你好！我是奥德集团员工手册智能助手。

我可以帮你查询以下信息：
- 📅 **考勤制度**：工作时间、请假、旷工规定
- 💰 **薪酬福利**：工资构成、社保、公积金
- 📚 **培训发展**：培训体系、职业规划
- 🏢 **公司制度**：员工录用、行为规范、奖罚条例
- ⚖️ **政策规定**：休假、加班、离职等

请直接输入你的问题！"""
        st.markdown(welcome)
        state.messages.append({"role": "assistant", "content": welcome})

# ========== 页脚 ==========
st.divider()
st.caption("⚠️ 回答基于员工手册内容，仅供参考。如有疑问请咨询人力资源部门。")


# 运行
# terminal
# python -m streamlit run RAG2/app.py