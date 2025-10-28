"""销售助手 HTTP 路由层。

只做「协议翻译」：把 HTTP 请求转成 application 层调用，再把结果包成统一响应或 SSE 流。
不包含任何业务判断。
"""

import json

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse

from contexts.sales_assistant.application.agent import SalesAgent
from contexts.sales_assistant.application.service import SalesChatService
from contexts.sales_assistant.infrastructure.sqlite_catalog import SqliteCourseCatalog
from contexts.sales_assistant.interface.dependencies import (
    get_sales_agent,
    get_sales_chat_service,
    get_sqlite_catalog,
)
from contexts.sales_assistant.interface.schemas import (
    SalesAgentRequest,
    SalesChatRequest,
)
from shared.infrastructure.agent.base import AgentRequest
from shared.infrastructure.observability.tracing import get_trace_id
from shared.infrastructure.web.response import ok

router = APIRouter(prefix="/api/v1/sales", tags=["sales"])


@router.post("/chat")
async def chat(
    body: SalesChatRequest,
    service: SalesChatService = Depends(get_sales_chat_service),
):
    """非流式对话：一次性返回完整回复，包装为统一 `{code, message, data, traceId}`。"""
    return ok(
        data=service.chat(body.conversationId, body.message, body.source, user_id=body.userId),
        trace_id=get_trace_id(),
    )


@router.post("/chat/stream")
async def chat_stream(
    body: SalesChatRequest,
    service: SalesChatService = Depends(get_sales_chat_service),
):
    """流式对话：以 SSE（text/event-stream）逐条推送事件，供前端逐字渲染。"""

    def event_stream():
        for event in service.chat_stream(
            body.conversationId, body.message, body.source, user_id=body.userId
        ):
            yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"

    return StreamingResponse(event_stream(), media_type="text/event-stream")


@router.post("/agent")
async def sales_agent_chat(
    body: SalesAgentRequest,
    agent: SalesAgent = Depends(get_sales_agent),
):
    """营销 Agent 对话入口。"""
    resp = agent.handle(
        AgentRequest(
            message=body.message,
            user_id=body.userId,
            conversation_id=body.conversationId,
            metadata={"source": body.source},
        )
    )
    return ok(data=resp.to_dict(), trace_id=get_trace_id())


@router.get("/courses")
async def list_courses(
    subjectId: str = Query(""),
    subjectParentId: str = Query(""),
    service: SalesChatService = Depends(get_sales_chat_service),
):
    """查询平台课程目录（全量 / 一级方向 / 二级分类，直读本地 SQLite 课程表）。"""
    return ok(
        data={"courses": service.list_courses(subjectId, subjectParentId)},
        trace_id=get_trace_id(),
    )


@router.post("/courses/sync")
async def sync_courses(
    catalog: SqliteCourseCatalog = Depends(get_sqlite_catalog),
):
    """手动触发将大码头线上全部课程清单与分类树同步至本地 SQLite。"""
    return ok(data=catalog.sync(), trace_id=get_trace_id())


@router.get("/leads")
async def list_leads(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    service: SalesChatService = Depends(get_sales_chat_service),
):
    """分页查询已收集的意向客户线索列表（SQLite `lead` 表）。"""
    return ok(
        data=service.list_leads(limit=limit, offset=offset),
        trace_id=get_trace_id(),
    )


@router.get("/conversations")
async def list_conversations(
    userId: str | None = Query(None),
    limit: int = Query(10, ge=1, le=100),
    offset: int = Query(0, ge=0),
    service: SalesChatService = Depends(get_sales_chat_service),
):
    """销售会话历史列表（FR-006）。"""
    return ok(
        data=service.list_conversations(userId, limit, offset),
        trace_id=get_trace_id(),
    )


@router.get("/conversations/{conversationId}")
async def list_messages(
    conversationId: str,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    service: SalesChatService = Depends(get_sales_chat_service),
):
    """销售单次会话的消息列表。"""
    return ok(
        data=service.list_messages(conversationId, limit, offset),
        trace_id=get_trace_id(),
    )


@router.delete("/conversations/{conversationId}")
async def delete_conversation(
    conversationId: str,
    userId: str | None = Query(None),
    service: SalesChatService = Depends(get_sales_chat_service),
):
    """删除某次销售会话。"""
    return ok(
        data=service.delete_conversation(conversationId, userId),
        trace_id=get_trace_id(),
    )
