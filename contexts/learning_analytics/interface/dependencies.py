"""学情分析的依赖装配（组合根）。"""

from fastapi import Depends
from sqlalchemy.orm import Session

from contexts.learning_analytics.application.agent import LearningAnalyticsAgent
from contexts.learning_analytics.application.service import LearningAnalyticsService
from contexts.learning_analytics.infrastructure.external_study import (
    MbzExternalStudyAdapter,
)
from contexts.learning_analytics.infrastructure.repository import LearningRepository
from shared.infrastructure.config import get_settings
from shared.infrastructure.db.session import get_session
from shared.infrastructure.external.mbz_client import get_mbz_client
from shared.infrastructure.llm.factory import get_llm


def get_learning_analytics_service(
    session: Session = Depends(get_session),
) -> LearningAnalyticsService:
    """构造学情分析服务：每个请求一个新的只读仓储 session + 外部学习统计适配器 + 全局 LLM。"""
    settings = get_settings()
    return LearningAnalyticsService(
        data=LearningRepository(session),
        llm=get_llm(settings),
        external=MbzExternalStudyAdapter(get_mbz_client(settings)),
    )


def get_learning_analytics_agent(
    service: LearningAnalyticsService = Depends(get_learning_analytics_service),
) -> LearningAnalyticsAgent:
    """构造学情分析 Agent。"""
    return LearningAnalyticsAgent(
        service=service,
        llm=get_llm(get_settings()),
    )
