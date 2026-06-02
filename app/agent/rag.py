"""RAG pipeline and agent initialization."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from langchain.agents import AgentExecutor, create_tool_calling_agent
from langchain.tools.retriever import create_retriever_tool
from langchain_community.callbacks import get_openai_callback
from langchain_community.chat_message_histories import RedisChatMessageHistory
from langchain_community.document_loaders import TextLoader
from langchain_core.messages import BaseMessage
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables.history import RunnableWithMessageHistory
from langchain_openai import ChatOpenAI, OpenAIEmbeddings
from langchain_postgres import PGVector
from langchain_text_splitters import CharacterTextSplitter

from app.agent.tools import (
    cancel_order,
    refund_calculator,
    search_order_status,
    transfer_to_human,
)
from app.config import settings
from app.observability.logger import get_logger
from app.prompt.loader import load_prompt

logger = get_logger()

agent_executor: RunnableWithMessageHistory | None = None
agent_executor_base: AgentExecutor | None = None

_VECTOR_COLLECTION = "faq"


class _TrimmedRedisChatMessageHistory(RedisChatMessageHistory):
    """Expose only the latest N messages to the LLM while preserving Redis history."""

    def __init__(self, session_id: str, url: str, ttl: int, max_messages: int) -> None:
        """Create a bounded Redis chat history wrapper."""
        super().__init__(session_id=session_id, url=url, ttl=ttl)
        self._max_messages = max_messages

    @property
    def messages(self) -> list[BaseMessage]:
        """Return only the latest max_messages messages."""
        all_msgs = super().messages
        if len(all_msgs) > self._max_messages:
            return all_msgs[-self._max_messages :]
        return all_msgs


def get_session_history(session_id: str) -> _TrimmedRedisChatMessageHistory:
    """Create Redis-backed chat history for a session."""
    return _TrimmedRedisChatMessageHistory(
        session_id=session_id,
        url=settings.redis_url,
        ttl=settings.session_ttl_seconds,
        max_messages=settings.history_max_messages,
    )


def _get_postgres_connection_string() -> str:
    """Return the SQLAlchemy connection string used by PGVector."""
    return settings.postgres_url


async def initialize_rag() -> None:
    """Initialize vector search, tools, prompt, and the agent executor."""
    global agent_executor, agent_executor_base

    base_dir = Path(__file__).resolve().parent.parent.parent
    file_path = str(base_dir / "data" / "faq.txt")

    # 1. Embeddings and pgvector store in async mode.
    embeddings = OpenAIEmbeddings()
    connection_string = _get_postgres_connection_string()

    db = PGVector(
        embeddings=embeddings,
        collection_name=_VECTOR_COLLECTION,
        connection=connection_string,
        use_jsonb=True,
        async_mode=True,
    )

    # Index the FAQ document if the vector collection is empty.
    existing = await db.asimilarity_search("test", k=1)
    if not existing:
        logger.info("Indexing FAQ document into pgvector for the first time...")
        if not Path(file_path).exists():
            logger.error("FAQ file not found: %s", file_path)
            return
        loader = TextLoader(file_path, encoding="utf-8")
        documents = loader.load()
        text_splitter = CharacterTextSplitter(
            chunk_size=settings.chunk_size,
            chunk_overlap=settings.chunk_overlap,
        )
        texts = text_splitter.split_documents(documents)
        await db.aadd_documents(texts)
        logger.info("FAQ indexing complete: %d chunks", len(texts))
    else:
        logger.info("Using existing pgvector collection...")

    # 2. Create retriever tool.
    retriever = db.as_retriever()
    retriever_tool = create_retriever_tool(
        retriever,
        "search_faq",
        "Use this tool to find official policies about refund, shipping, and general guidelines.",
    )

    # 3. Tool list.
    tools = [
        retriever_tool,
        search_order_status,
        refund_calculator,
        cancel_order,
        transfer_to_human,
    ]

    # 4. LLM settings with timeout and retry controls.
    llm = ChatOpenAI(
        model=settings.llm_model,
        temperature=settings.llm_temperature,
        timeout=settings.llm_timeout_seconds,
        max_retries=settings.llm_max_retries,
    )

    # 5. Load externalized YAML prompt.
    prompt_config = load_prompt("cs_agent_v1")

    prompt = ChatPromptTemplate.from_messages(
        [
            ("system", prompt_config.system_prompt),
            ("placeholder", "{chat_history}"),
            ("human", "{input}"),
            ("placeholder", "{agent_scratchpad}"),
        ]
    )

    agent = create_tool_calling_agent(llm, tools, prompt)
    agent_executor_base = AgentExecutor(agent=agent, tools=tools, verbose=True)

    agent_executor = RunnableWithMessageHistory(
        agent_executor_base,
        get_session_history,
        input_messages_key="input",
        history_messages_key="chat_history",
    )

    logger.info("Agent ready (Redis sessions + pgvector RAG)")


async def get_ai_response(user_query: str, session_id: str) -> dict[str, Any]:
    """Run a user message through the agent and return output plus token usage."""
    if agent_executor is None:
        return {
            "output": "The AI agent is not ready yet.",
            "token_usage": None,
            "error": True,
        }

    try:
        with get_openai_callback() as cb:
            response = await agent_executor.ainvoke(
                {"input": user_query},
                config={"configurable": {"session_id": session_id}},
            )
        token_usage = (
            {
                "prompt_tokens": cb.prompt_tokens,
                "completion_tokens": cb.completion_tokens,
                "total_tokens": cb.total_tokens,
            }
            if cb.total_tokens > 0
            else None
        )
        return {"output": response["output"], "token_usage": token_usage, "error": False}
    except Exception:
        logger.exception("Error while generating AI response")
        return {
            "output": "Sorry, something went wrong. Please try again shortly.",
            "token_usage": None,
            "error": True,
        }
