"""总控意图路由 HTTP 路由层。"""

import json

from fastapi import APIRouter, Cookie, Depends, Header
from fastapi.responses import StreamingResponse

from orchestrator.agent import OrchestratorAgent
from orchestrator.interface.dependencies import get_orchestrator_agent
from orchestrator.interface.schemas import OrchestratorChatRequest
from shared.infrastructure.agent.base import AgentRequest
from shared.infrastructure.external.mbz_client import extract_request_token
from shared.infrastructure.observability.tracing import get_trace_id
from shared.infrastructure.tool_registry.registry import get_tool_registry
from shared.infrastructure.web.response import ok

router = APIRouter(prefix="/api/v1/agent", tags=["orchestrator"])


@router.get("/list")
async def list_agents(
    orchestrator: OrchestratorAgent = Depends(get_orchestrator_agent),
):
    """列出平台已注册的全部模块 Agent（含所属上下文与工具清单）。"""
    agents = orchestrator.call_tool("list_agents")
    return ok(
        data={
            "orchestrator": orchestrator.meta.to_dict(),
            "agents": agents,
        },
        trace_id=get_trace_id(),
    )


@router.get("/tools")
async def list_tools(
    context: str | None = None,
    orchestrator: OrchestratorAgent = Depends(get_orchestrator_agent),
):
    """列出平台按上下文隔离注册的工具清单。"""
    tools = get_tool_registry().describe(context=context)
    return ok(data={"tools": tools}, trace_id=get_trace_id())


@router.post("/chat")
async def agent_chat(
    body: OrchestratorChatRequest,
    token: str | None = Header(default=None),
    authorization: str | None = Header(default=None),
    gj_token: str | None = Cookie(default=None),
    orchestrator: OrchestratorAgent = Depends(get_orchestrator_agent),
):
    """统一多智能体对话入口：自动识别意图并路由到对应模块 Agent。"""
    resolved_token = extract_request_token(token, gj_token, authorization)
    metadata = dict(body.metadata)
    if body.targetContext:
        metadata["targetContext"] = body.targetContext
    resp = orchestrator.handle(
        AgentRequest(
            message=body.message,
            user_id=body.userId,
            conversation_id=body.conversationId,
            token=resolved_token,
            metadata=metadata,
        )
    )
    return ok(data=resp.to_dict(), trace_id=get_trace_id())


@router.post("/chat/stream")
async def agent_chat_stream(
    body: OrchestratorChatRequest,
    token: str | None = Header(default=None),
    authorization: str | None = Header(default=None),
    gj_token: str | None = Cookie(default=None),
    orchestrator: OrchestratorAgent = Depends(get_orchestrator_agent),
):
    """统一多智能体 SSE 流式对话入口。"""
    resolved_token = extract_request_token(token, gj_token, authorization)
    metadata = dict(body.metadata)
    if body.targetContext:
        metadata["targetContext"] = body.targetContext
    req = AgentRequest(
        message=body.message,
        user_id=body.userId,
        conversation_id=body.conversationId,
        token=resolved_token,
        metadata=metadata,
    )

    def event_stream():
        for event in orchestrator.stream(req):
            yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"

    return StreamingResponse(event_stream(), media_type="text/event-stream")
