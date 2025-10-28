"""智能助教 Agent（TeachingAgent）。

封装 `TeachingAssistantService` 为统一 `AgentPort`，并在 `ToolRegistry("teaching_assistant")`
下注册答疑检索、会话历史列表、消息查看与删除工具。
"""

from collections.abc import Iterator
from typing import Any

from contexts.teaching_assistant.application.service import TeachingAssistantService
from shared.infrastructure.agent.base import (
    AgentRequest,
    AgentResponse,
    BaseModuleAgent,
)
from shared.infrastructure.tool_registry.registry import ToolRegistry


class TeachingAgent(BaseModuleAgent):
    """智能助教 / 课后答疑智能体。"""

    def __init__(
        self,
        service: TeachingAssistantService,
        registry: ToolRegistry | None = None,
    ) -> None:
        super().__init__(
            name="teaching_agent",
            display_name="智能助教 Agent",
            context="teaching_assistant",
            description="负责基于课件 Markdown 切片检索知识点讲解、提供章节标题溯源并管理答疑会话历史。",
            capabilities=(
                "课件向量检索与溯源",
                "知识点引导式讲解",
                "低置信度诚实拒答",
                "答疑会话记录管理",
            ),
            registry=registry,
        )
        self._service = service
        self._register_tools()

    def _register_tools(self) -> None:
        self.register_tool(
            "ask_course_question",
            self._tool_ask,
            description="基于课件分块检索并解答学员问题，附带章节标题溯源",
        )
        self.register_tool(
            "list_conversations",
            self._tool_list_conversations,
            description="分页查询学员的答疑会话列表",
        )
        self.register_tool(
            "list_messages",
            self._tool_list_messages,
            description="查看指定答疑会话的问答消息记录",
        )
        self.register_tool(
            "delete_conversation",
            self._tool_delete_conversation,
            description="删除指定答疑会话记录",
        )

    def _tool_ask(
        self,
        question: str,
        student_id: str | None = None,
        conversation_id: str | None = None,
    ) -> dict:
        return self._service.ask(question, student_id, conversation_id)

    def _tool_list_conversations(
        self, user_id: str | None, limit: int = 10, offset: int = 0
    ) -> dict:
        return self._service.list_conversations(user_id, limit, offset)

    def _tool_list_messages(
        self, conversation_id: str, limit: int = 50, offset: int = 0
    ) -> dict:
        return self._service.list_messages(conversation_id, limit, offset)

    def _tool_delete_conversation(
        self, conversation_id: str, user_id: str | None
    ) -> dict:
        return self._service.delete_conversation(conversation_id, user_id)

    def handle(self, request: AgentRequest) -> AgentResponse:
        tool_calls: list[dict[str, Any]] = []
        result = self.call_tool(
            "ask_course_question",
            tool_calls=tool_calls,
            question=request.message,
            student_id=request.user_id,
            conversation_id=request.conversation_id,
        )
        return AgentResponse(
            agent_name=self._name,
            reply=result.get("reply", ""),
            data={},
            sources=result.get("sources", []),
            conversation_id=result.get("conversationId"),
            tool_calls=tool_calls,
        )

    def stream(self, request: AgentRequest) -> Iterator[dict[str, Any]]:
        for event in self._service.ask_stream(
            request.message, request.user_id, request.conversation_id
        ):
            if event.get("type") == "meta":
                event = {**event, "agentName": self._name}
            yield event
