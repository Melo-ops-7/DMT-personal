"""总控意图路由依赖装配：把全部 7 个模块 Agent 注册进 AgentRegistry。"""

from fastapi import Depends
from sqlalchemy.orm import Session

from contexts.course_assistant.interface.dependencies import (
    get_course_agent,
    get_course_assistant_service,
    get_supervision_service,
)
from contexts.exam_grading.infrastructure.adapter import GradingAdapter
from contexts.exam_grading.infrastructure.agent import ExamGradingAgent
from contexts.exam_paper_generation.infrastructure.adapter import (
    QuestionGenerationAdapter,
)
from contexts.exam_paper_generation.infrastructure.agent import ExamPaperGenerationAgent
from contexts.learning_analytics.interface.dependencies import (
    get_learning_analytics_agent,
    get_learning_analytics_service,
)
from contexts.sales_assistant.interface.dependencies import (
    get_sales_agent,
    get_sales_chat_service,
)
from contexts.self_practice.interface.dependencies import (
    get_practice_service,
    get_self_practice_agent,
)
from contexts.teaching_assistant.interface.dependencies import (
    get_teaching_agent,
    get_teaching_assistant_service,
)
from orchestrator.agent import OrchestratorAgent
from shared.infrastructure.agent.base import AgentRegistry
from shared.infrastructure.config import get_settings
from shared.infrastructure.db.session import get_session
from shared.infrastructure.llm.factory import get_llm
from shared.infrastructure.tool_registry.registry import get_tool_registry


def build_agent_registry(session: Session) -> AgentRegistry:
    """装配并注册平台全部 7 个领域 Agent。"""
    settings = get_settings()
    llm = get_llm(settings)
    registry = AgentRegistry()

    sales_agent = get_sales_agent(get_sales_chat_service(session))
    teaching_agent = get_teaching_agent(get_teaching_assistant_service(session))
    course_svc = get_course_assistant_service(session)
    supervision_svc = get_supervision_service(session)
    course_agent = get_course_agent(course_svc, supervision_svc)
    practice_agent = get_self_practice_agent(get_practice_service(session))
    qgen_agent = ExamPaperGenerationAgent(QuestionGenerationAdapter(session, llm))
    grading_agent = ExamGradingAgent(GradingAdapter(session, llm))
    analytics_agent = get_learning_analytics_agent(
        get_learning_analytics_service(session)
    )

    for agent in (
        sales_agent,
        teaching_agent,
        course_agent,
        practice_agent,
        qgen_agent,
        grading_agent,
        analytics_agent,
    ):
        registry.register(agent)

    return registry


def get_orchestrator_agent(
    session: Session = Depends(get_session),
) -> OrchestratorAgent:
    """构造总控路由 Agent（含全部领域 Agent 注册表与共享 ToolRegistry）。"""
    settings = get_settings()
    registry = build_agent_registry(session)
    return OrchestratorAgent(
        llm=get_llm(settings),
        agent_registry=registry,
        tool_registry=get_tool_registry(),
    )
