"""销售助手的依赖装配（组合根）。

把 application 层 `SalesChatService` 所需的全部适配器（LLM、内存、仓储、VIP 上报、
知识库、课程目录）按依赖注入方式组装，供 FastAPI `Depends` 使用。
知识库与课程目录作为进程级单例懒加载，避免每次请求重建重资源。
"""

import threading

from fastapi import Depends
from sqlalchemy.orm import Session

from contexts.sales_assistant.application.agent import SalesAgent
from contexts.sales_assistant.application.service import SalesChatService
from contexts.sales_assistant.infrastructure.course_catalog import MbCourseCatalog
from contexts.sales_assistant.infrastructure.local_faq_kb import LocalMarkdownFaqKB
from contexts.sales_assistant.infrastructure.sqlite_catalog import SqliteCourseCatalog
from contexts.sales_assistant.infrastructure.repository import (
    SalesConversationRepository,
    SalesRepository,
)
from contexts.sales_assistant.infrastructure.vip_report import StubVipReport
from shared.infrastructure.config import Settings, get_settings
from shared.infrastructure.db.session import get_session
from shared.infrastructure.llm.factory import get_llm
from shared.infrastructure.memory.in_memory import InMemoryStore
from shared.infrastructure.observability.logging import get_logger

logger = get_logger(__name__)

_sales_memory = InMemoryStore()


class _EmptyKnowledgeBase:
    """知识库未建/加载失败时的降级实现：恒返回空命中，FAQ 走无命中兜底。"""

    def search(self, question: str, top_k: int = 4) -> list:
        return []


# Milvus 知识库进程常驻单例（BGE-M3 加载重，避免每次请求重建）。
# 懒加载：不在模块导入期 import torch / langchain_milvus，单元测试无需 RAG 依赖。
_kb = None
_kb_lock = threading.Lock()


def _get_kb(settings: Settings):
    """懒加载并缓存知识库单例；Milvus 未构建或不可用时自动降级为本地 Markdown FAQ 检索器。"""
    global _kb
    if _kb is None:
        with _kb_lock:
            if _kb is None:
                try:
                    from shared.infrastructure.embeddings import get_embeddings
                    from contexts.sales_assistant.infrastructure.knowledge_base import (
                        MilvusKnowledgeBase,
                        default_milvus_uri,
                    )

                    _kb = MilvusKnowledgeBase(
                        uri=settings.milvus_uri or default_milvus_uri(),
                        embedding=get_embeddings(settings),
                        retrieval_mode=settings.retrieval_mode,
                        top_k=settings.sales_faq_top_k,
                    )
                except Exception:
                    local_kb = LocalMarkdownFaqKB(top_k=settings.sales_faq_top_k)
                    if local_kb.search("报名"):
                        logger.info(
                            "sales_assistant.kb_fallback_local_markdown",
                            hint="Milvus 知识库未启用，已自动切换为本地 Markdown FAQ 检索兜底",
                        )
                        _kb = local_kb
                    else:
                        logger.warning(
                            "sales_assistant.kb_load_failed",
                            hint="知识库未构建且本地 FAQ 为空，FAQ 将走无命中兜底",
                            exc_info=True,
                        )
                        _kb = _EmptyKnowledgeBase()
    return _kb


# 课程目录客户端进程常驻单例（分类树内部缓存，避免每次请求重复拉取）
_catalog = None
_catalog_lock = threading.Lock()


def _get_catalog(settings: Settings):
    """懒加载并缓存课程目录客户端单例（其内部分类树只拉取一次）。"""
    global _catalog
    if _catalog is None:
        with _catalog_lock:
            if _catalog is None:
                _catalog = MbCourseCatalog(
                    settings.subject_api_url, settings.course_list_api_url
                )
    return _catalog


def get_sales_chat_service(session: Session = Depends(get_session)) -> SalesChatService:
    """构造销售对话服务：优先读取本地 SQLite 课程表（空表时自动从线上同步）。"""
    settings = get_settings()
    llm = get_llm(settings)
    sqlite_catalog = SqliteCourseCatalog(
        session=session,
        remote=_get_catalog(settings),
        auto_sync_if_empty=True,
    )
    return SalesChatService(
        llm=llm,
        memory=_sales_memory,
        repo=SalesRepository(session),
        vip_report=StubVipReport(),
        kb=_get_kb(settings),
        faq_top_k=settings.sales_faq_top_k,
        catalog=sqlite_catalog,
        conversation_record=SalesConversationRepository(session),
    )


def get_sqlite_catalog(session: Session = Depends(get_session)) -> SqliteCourseCatalog:
    """提供本地 SQLite 课程目录适配器（供显式同步接口使用）。"""
    settings = get_settings()
    return SqliteCourseCatalog(
        session=session,
        remote=_get_catalog(settings),
        auto_sync_if_empty=False,
    )


def get_sales_agent(
    service: SalesChatService = Depends(get_sales_chat_service),
) -> SalesAgent:
    """构造营销 Agent。"""
    return SalesAgent(service=service)
