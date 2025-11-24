"""学情分析 HTTP 路由层。"""

from fastapi import APIRouter, Cookie, Depends, Header, Query

from contexts.learning_analytics.application.agent import LearningAnalyticsAgent
from contexts.learning_analytics.application.service import LearningAnalyticsService
from contexts.learning_analytics.interface.dependencies import (
    get_learning_analytics_agent,
    get_learning_analytics_service,
)
from contexts.learning_analytics.interface.schemas import AnalyticsAgentRequest
from shared.infrastructure.agent.base import AgentRequest
from shared.infrastructure.external.mbz_client import extract_request_token
from shared.infrastructure.observability.tracing import get_trace_id
from shared.infrastructure.web.response import ok

router = APIRouter(prefix="/api/v1/analytics", tags=["analytics"])


@router.get("/student/{studentId}")
async def student_analysis(
    studentId: str,
    token: str | None = Header(default=None),
    authorization: str | None = Header(default=None),
    gj_token: str | None = Cookie(default=None),
    service: LearningAnalyticsService = Depends(get_learning_analytics_service),
):
    """学生学情画像：返回统计概览 + 趋势 + 薄弱点 + 外部学习统计（透传 token 可选）。"""
    resolved_token = extract_request_token(token, gj_token, authorization)
    return ok(
        data=service.analyze(studentId, token=resolved_token).to_dict(),
        trace_id=get_trace_id(),
    )


@router.get("/me")
async def my_analysis(
    studentId: str | None = Query(default=None),
    token: str | None = Header(default=None),
    authorization: str | None = Header(default=None),
    gj_token: str | None = Cookie(default=None),
    service: LearningAnalyticsService = Depends(get_learning_analytics_service),
):
    """基于外部平台 token（getMemberInfo）自动解析学员并生成学情分析（免登录认证）。"""
    resolved_token = extract_request_token(token, gj_token, authorization)
    sid = service.resolve_student_id(student_id=studentId, token=resolved_token)
    return ok(
        data=service.analyze(sid, token=resolved_token).to_dict(),
        trace_id=get_trace_id(),
    )


@router.post("/agent")
async def analytics_agent_chat(
    body: AnalyticsAgentRequest,
    token: str | None = Header(default=None),
    authorization: str | None = Header(default=None),
    gj_token: str | None = Cookie(default=None),
    agent: LearningAnalyticsAgent = Depends(get_learning_analytics_agent),
):
    """学情分析 Agent 对话入口。"""
    resolved_token = extract_request_token(token, gj_token, authorization)
    resp = agent.handle(
        AgentRequest(
            message=body.message,
            user_id=body.studentId,
            conversation_id=body.conversationId,
            token=resolved_token,
        )
    )
    return ok(data=resp.to_dict(), trace_id=get_trace_id())
