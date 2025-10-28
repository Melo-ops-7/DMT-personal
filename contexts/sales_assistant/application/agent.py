"""智能营销 / 客服 Agent（SalesAgent）。

封装 `SalesChatService` 为标准 `AgentPort`，并在 `ToolRegistry("sales_assistant")`
下注册方向分类、课程查询、FAQ 检索、留资与会话记录工具。
"""

from collections.abc import Iterator
from typing import Any

from contexts.sales_assistant.application.service import SalesChatService
from shared.infrastructure.agent.base import (
    AgentRequest,
    AgentResponse,
    BaseModuleAgent,
)
from shared.infrastructure.tool_registry.registry import ToolRegistry


class SalesAgent(BaseModuleAgent):
    """智能营销 / 售前客服智能体。"""

    def __init__(
        self,
        service: SalesChatService,
        registry: ToolRegistry | None = None,
    ) -> None:
        super().__init__(
            name="sales_agent",
            display_name="智能营销 Agent",
            context="sales_assistant",
            description="负责售前咨询、多轮课程方向/岗位引导、平台课程推荐、FAQ 语义检索问答与线索留资。",
            capabilities=(
                "售前意图识别",
                "多轮课程方向与岗位引导",
                "课程目录实时推荐",
                "FAQ 知识库检索问答",
                "线索抽取留资",
                "售前会话记录管理",
            ),
            registry=registry,
        )
        self._service = service
        self._register_tools()

    def _register_tools(self) -> None:
        self.register_tool(
            "chat_consult",
            self._tool_chat_consult,
            description="处理一轮售前咨询对话（含方向引导、FAQ、留资）",
        )
        self.register_tool(
            "list_courses",
            self._tool_list_courses,
            description="查询平台课程（支持全量 / 一级方向 / 二级岗位）",
        )
        self.register_tool(
            "list_conversations",
            self._tool_list_conversations,
            description="查询售前咨询会话历史",
        )
        self.register_tool(
            "list_leads",
            self._tool_list_leads,
            description="分页查询已收集的意向客户线索（lead 表）",
        )

    def _tool_list_leads(self, limit: int = 50, offset: int = 0) -> dict:
        return self._service.list_leads(limit=limit, offset=offset)

    def _tool_chat_consult(
        self,
        conversation_id: str | None,
        message: str,
        source: str = "web",
        user_id: str | None = None,
    ) -> dict:
        return self._service.chat(
            conversation_id, message, source, user_id=user_id
        )

    def _tool_list_courses(
        self, subject_id: str = "", subject_parent_id: str = ""
    ) -> list[dict]:
        return self._service.list_courses(
            subject_id=subject_id, subject_parent_id=subject_parent_id
        )

    def _tool_list_conversations(
        self, user_id: str | None = None, limit: int = 10, offset: int = 0
    ) -> dict:
        return self._service.list_conversations(
            user_id=user_id, limit=limit, offset=offset
        )

    def handle(self, request: AgentRequest) -> AgentResponse:
        tool_calls: list[dict[str, Any]] = []
        source = str(request.metadata.get("source") or "web")
        result = self.call_tool(
            "chat_consult",
            tool_calls=tool_calls,
            conversation_id=request.conversation_id,
            message=request.message,
            source=source,
            user_id=request.user_id,
        )
        return AgentResponse(
            agent_name=self._name,
            reply=result.get("reply", ""),
            data={
                "direction": result.get("direction"),
                "position": result.get("position"),
                "courses": result.get("courses", []),
                "options": result.get("options", []),
                "catalogView": result.get("catalogView"),
                "leadSaved": result.get("leadSaved", False),
                "showContactForm": result.get("showContactForm", False),
            },
            sources=result.get("sources", []),
            conversation_id=result.get("conversationId"),
            tool_calls=tool_calls,
        )

    def stream(self, request: AgentRequest) -> Iterator[dict[str, Any]]:
        source = str(request.metadata.get("source") or "web")
        for event in self._service.chat_stream(
            request.conversation_id,
            request.message,
            source,
            user_id=request.user_id,
        ):
            if event.get("type") == "meta":
                event = {**event, "agentName": self._name}
            yield event
