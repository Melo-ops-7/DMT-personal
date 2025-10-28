"""课程助手 HTTP 路由层。"""

from fastapi import APIRouter, Cookie, Depends, Header, Query

from contexts.course_assistant.application.agent import CourseAgent
from contexts.course_assistant.application.service import (
    CourseAssistantService,
    SupervisionService,
)
from contexts.course_assistant.interface.dependencies import (
    get_course_agent,
    get_course_assistant_service,
    get_supervision_service,
)
from contexts.course_assistant.interface.schemas import CourseAgentRequest, PlanRequest
from shared.infrastructure.agent.base import AgentRequest
from shared.infrastructure.external.mbz_client import extract_request_token
from shared.infrastructure.observability.tracing import get_trace_id
from shared.infrastructure.web.response import ok

router = APIRouter(prefix="/api/v1/course", tags=["course"])


@router.post("/plan")
async def generate_plan(
    body: PlanRequest,
    service: CourseAssistantService = Depends(get_course_assistant_service),
):
    """按岗位方向生成个性化学习计划。"""
    plan = service.generate_plan(body.position, body.studentId)
    return ok(data=plan.to_dict(), trace_id=get_trace_id())


@router.post("/plan/refresh")
async def refresh_plan(
    body: PlanRequest,
    service: CourseAssistantService = Depends(get_course_assistant_service),
):
    """结合最新完课进度动态重规划学习路径。"""
    plan = service.replan(body.position, body.studentId or "")
    return ok(data=plan.to_dict(), trace_id=get_trace_id())


@router.post("/supervision/check")
async def supervision_check(
    service: SupervisionService = Depends(get_supervision_service),
):
    """幂等触发智能督学检查。"""
    return ok(data=service.check_and_notify(), trace_id=get_trace_id())


@router.get("/catalog")
async def front_course_catalog(
    subjectId: str = Query(""),
    subjectParentId: str = Query(""),
    page: int = Query(1, ge=1),
    limit: int = Query(12, ge=1, le=50),
    service: CourseAssistantService = Depends(get_course_assistant_service),
):
    """直连外部平台查询前台课程目录（全量 / 一级 / 二级分类）。"""
    return ok(
        data=service.list_front_courses(
            subject_id=subjectId,
            subject_parent_id=subjectParentId,
            page=page,
            limit=limit,
        ),
        trace_id=get_trace_id(),
    )


@router.get("/purchased")
async def purchased_courses(
    studentId: str | None = Query(None),
    page: int = Query(1, ge=1),
    limit: int = Query(8, ge=1, le=50),
    token: str | None = Header(default=None),
    authorization: str | None = Header(default=None),
    gj_token: str | None = Cookie(default=None),
    service: CourseAssistantService = Depends(get_course_assistant_service),
):
    """直连外部平台查询已购课程列表（优先外部接口，缺 token 回落本地缓存）。"""
    resolved_token = extract_request_token(token, gj_token, authorization)
    return ok(
        data=service.list_purchased_courses(
            student_id=studentId,
            token=resolved_token,
            page=page,
            limit=limit,
        ),
        trace_id=get_trace_id(),
    )


@router.post("/agent")
async def course_agent_chat(
    body: CourseAgentRequest,
    token: str | None = Header(default=None),
    authorization: str | None = Header(default=None),
    gj_token: str | None = Cookie(default=None),
    agent: CourseAgent = Depends(get_course_agent),
):
    """课程规划与督学 Agent 对话入口。"""
    resolved_token = extract_request_token(token, gj_token, authorization)
    resp = agent.handle(
        AgentRequest(
            message=body.message,
            user_id=body.studentId,
            conversation_id=body.conversationId,
            token=resolved_token,
            metadata={
                "position": body.position,
                "subjectId": body.subjectId,
                "subjectParentId": body.subjectParentId,
            },
        )
    )
    return ok(data=resp.to_dict(), trace_id=get_trace_id())
