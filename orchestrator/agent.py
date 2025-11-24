"""意图路由总控 Agent（OrchestratorAgent）。

负责接收统一入口的自然语言请求，通过「显式指定 → 确定性关键词规则 → LLM 意图分类」
三层路由策略，将请求分发到对应的业务模块 Agent，并支持同步与 SSE 流式响应。
"""

from collections.abc import Iterator
from typing import Any

from shared.infrastructure.agent.base import (
    AgentPort,
    AgentRegistry,
    AgentRequest,
    AgentResponse,
    BaseModuleAgent,
)
from shared.infrastructure.llm.json_helper import call_llm_json_dict
from shared.infrastructure.llm.port import LLMPort
from shared.infrastructure.observability.logging import get_logger
from shared.infrastructure.tool_registry.registry import ToolRegistry

logger = get_logger("orchestrator")

# 确定性高置信路由规则（顺序即优先级）
_KEYWORD_ROUTES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("exam_grading", ("批改", "判分", "评分量规", "rubric")),
    ("exam_paper_generation", ("生成试卷", "出几道题", "帮我出题", "出题")),
    ("self_practice", ("自主练习", "章节考试", "练习历史", "恢复练习", "断点续做", "错题回顾")),
    ("course_assistant", ("学习计划", "学习路径", "重规划", "督学", "已购课程", "买过的课")),
    ("learning_analytics", ("学情", "正确率", "薄弱点", "学习画像", "掌握度")),
    (
        "sales_assistant",
        ("报名", "学费", "价格", "就业", "留资", "微信", "电话", "选方向", "课程推荐", "有哪些课程", "想学编程"),
    ),
    ("teaching_assistant", ("课件", "讲解", "原理", "什么意思", "答疑")),
)


class OrchestratorAgent(BaseModuleAgent):
    """多智能体总控路由智能体。"""

    def __init__(
        self,
        llm: LLMPort,
        agent_registry: AgentRegistry,
        tool_registry: ToolRegistry | None = None,
        default_context: str = "sales_assistant",
    ) -> None:
        super().__init__(
            name="orchestrator_agent",
            display_name="总控意图路由 Agent",
            context="orchestrator",
            description="识别用户意图并将请求路由到最合适的业务领域 Agent（营销/助教/课程/练习/出题/批改/学情）。",
            capabilities=(
                "多智能体意图路由",
                "上下文能力发现",
                "统一同步/流式对话分发",
            ),
            registry=tool_registry,
        )
        self._llm = llm
        self._agent_registry = agent_registry
        self._default_context = default_context
        self._register_tools()

    def _register_tools(self) -> None:
        self.register_tool(
            "list_agents",
            self._agent_registry.list_meta,
            description="列出平台已注册的全部模块 Agent 元数据",
        )
        self.register_tool(
            "list_tools",
            self._registry.describe,
            description="列出平台按上下文隔离注册的全部工具",
        )

    def resolve_target(self, request: AgentRequest) -> str:
        """确定目标业务上下文：显式指定 > 确定性关键词 > LLM 意图路由 > 默认上下文。"""
        explicit = request.metadata.get("targetContext")
        if explicit and self._agent_registry.get(str(explicit)) is not None:
            return str(explicit)

        msg = (request.message or "").strip()
        if "pr_" in msg or request.metadata.get("practiceId"):
            if self._agent_registry.get("self_practice") is not None:
                return "self_practice"
        if request.metadata.get("question"):
            if self._agent_registry.get("exam_grading") is not None:
                return "exam_grading"
        if request.metadata.get("courseDocument"):
            if self._agent_registry.get("exam_paper_generation") is not None:
                return "exam_paper_generation"

        lowered = msg.lower()
        for ctx, keywords in _KEYWORD_ROUTES:
            if self._agent_registry.get(ctx) is None:
                continue
            if any(k in lowered for k in keywords):
                return ctx

        return self._llm_route(msg)

    def _llm_route(self, message: str) -> str:
        metas = self._agent_registry.list_meta()
        if not metas:
            return self._default_context
        valid = {m["context"] for m in metas}
        candidates = "\n".join(
            f"- {m['context']}: {m['description']}" for m in metas
        )
        system_prompt = (
            "你是教育智能体平台的总控意图路由器。请根据用户消息选择最合适的一个业务上下文，"
            "仅输出 JSON，不要输出其他内容。\n"
            f"可选上下文：\n{candidates}\n"
            'JSON 格式：{"context": "<context_name>"}'
        )
        data = call_llm_json_dict(
            self._llm,
            [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": message},
            ],
            default={"context": self._default_context},
            retries=0,
        )
        chosen = str(data.get("context") or "")
        if chosen in valid:
            return chosen
        if self._default_context in valid:
            return self._default_context
        return next(iter(valid))

    def _get_agent(self, context: str) -> AgentPort:
        agent = self._agent_registry.get(context)
        if agent is None:
            raise KeyError(f"未注册上下文 Agent: {context}")
        return agent

    def handle(self, request: AgentRequest) -> AgentResponse:
        target = self.resolve_target(request)
        agent = self._get_agent(target)
        resp = agent.handle(request)
        tool_calls: list[dict[str, Any]] = [
            {
                "tool": "orchestrator.route",
                "targetContext": target,
                "targetAgent": agent.meta.name,
                "ok": True,
            },
            *resp.tool_calls,
        ]
        data = dict(resp.data)
        data["routedTo"] = {
            "context": target,
            "agentName": agent.meta.name,
            "displayName": agent.meta.display_name,
        }
        return AgentResponse(
            agent_name=resp.agent_name,
            reply=resp.reply,
            data=data,
            sources=resp.sources,
            conversation_id=resp.conversation_id,
            tool_calls=tool_calls,
        )

    def stream(self, request: AgentRequest) -> Iterator[dict[str, Any]]:
        try:
            target = self.resolve_target(request)
            agent = self._get_agent(target)
            for event in agent.stream(request):
                if event.get("type") == "meta":
                    event = {
                        **event,
                        "routedTo": {
                            "context": target,
                            "agentName": agent.meta.name,
                            "displayName": agent.meta.display_name,
                        },
                    }
                yield event
        except Exception:
            logger.exception("orchestrator.stream_failed")
            yield {"type": "error", "message": "路由调度失败，请稍后重试"}
