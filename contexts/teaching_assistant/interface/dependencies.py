"""智能助教的依赖装配（组合根）。

把 `TeachingAssistantService` 与 `TeachingAgent` 组装起来；
检索器采用进程级线程安全懒加载，并在缺少 Milvus 依赖/索引文件时平滑降级为本地切片检索。
"""

import threading

from fastapi import Depends
from sqlalchemy.orm import Session

from contexts.teaching_assistant.application.agent import TeachingAgent
from contexts.teaching_assistant.application.service import TeachingAssistantService
from contexts.teaching_assistant.infrastructure.conversation_repository import (
    ConversationRepository,
)
from contexts.teaching_assistant.infrastructure.local_retrieval import (
    LocalChunksRetrieval,
)
from shared.infrastructure.config import get_settings
from shared.infrastructure.db.session import get_session
from shared.infrastructure.llm.factory import get_llm
from shared.infrastructure.observability.logging import get_logger

logger = get_logger("teaching_assistant")

# 保持模块属性可被单测 patch（不在导入期强引 langchain_milvus / torch）
MilvusKnowledgeBase = None
get_embeddings = None

_retrieval = None
_retrieval_lock = threading.Lock()


def _get_retrieval():
    """线程安全懒加载检索单例；Milvus 不可用时降级到 LocalChunksRetrieval。"""
    global _retrieval
    if _retrieval is None:
        with _retrieval_lock:
            if _retrieval is None:
                settings = get_settings()
                try:
                    kb_cls = MilvusKnowledgeBase
                    emb_fn = get_embeddings
                    if kb_cls is None:
                        from contexts.teaching_assistant.infrastructure.knowledge_base import (
                            MilvusKnowledgeBase as _MilvusKB,
                        )

                        kb_cls = _MilvusKB
                    if emb_fn is None:
                        from shared.infrastructure.embeddings import (
                            get_embeddings as _get_emb,
                        )

                        emb_fn = _get_emb
                    from contexts.teaching_assistant.infrastructure.knowledge_base import (
                        default_milvus_uri,
                    )

                    _retrieval = kb_cls(
                        uri=settings.milvus_uri or default_milvus_uri(),
                        embedding=emb_fn(settings),
                        retrieval_mode=settings.retrieval_mode,
                        top_k=5,
                    )
                except Exception:
                    logger.warning(
                        "teaching_assistant.kb_load_failed",
                        hint="Milvus 知识库不可用，已降级到本地切片检索",
                        exc_info=True,
                    )
                    _retrieval = LocalChunksRetrieval()
    return _retrieval


def get_teaching_assistant_service(
    session: Session = Depends(get_session),
) -> TeachingAssistantService:
    """构造助教服务：每请求一个新的会话记录仓储 session，LLM/检索复用单例。"""
    llm = get_llm(get_settings())
    return TeachingAssistantService(
        llm=llm,
        retrieval=_get_retrieval(),
        conversation_record=ConversationRepository(session),
    )


def get_teaching_agent(
    service: TeachingAssistantService = Depends(get_teaching_assistant_service),
) -> TeachingAgent:
    """构造智能助教 Agent。"""
    return TeachingAgent(service=service)
