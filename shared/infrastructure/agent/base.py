"""多智能体统一抽象层（AgentPort / BaseModuleAgent / AgentRegistry）。

为每个业务模块提供统一的 Agent 契约（元数据、工具注册、同步/流式执行、动作选择），
使 `orchestrator` 与各业务上下文只通过端口契约交互，不破坏 DDD 限界上下文隔离。
"""

from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from typing import Any, Protocol

from shared.infrastructure.llm.json_helper import call_llm_json_dict
from shared.infrastructure.llm.port import LLMPort
from shared.infrastructure.observability.logging import get_logger
from shared.infrastructure.tool_registry.registry import ToolRegistry, get_tool_registry

logger = get_logger("agent")


@dataclass(frozen=True)
class AgentMeta:
    """智能体元数据，描述所属上下文、名称、定位与可用工具列表。"""

    name: str
    display_name: str
    context: str
    description: str
    capabilities: tuple[str, ...] = ()
    tools: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "displayName": self.display_name,
            "context": self.context,
            "description": self.description,
            "capabilities": list(self.capabilities),
            "tools": list(self.tools),
        }


@dataclass
class AgentRequest:
    """统一 Agent 请求信封。"""

    message: str
    user_id: str | None = None
    conversation_id: str | None = None
    token: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class AgentResponse:
    """统一 Agent 响应信封。"""

    agent_name: str
    reply: str
    data: dict[str, Any] = field(default_factory=dict)
    sources: list[dict[str, Any]] = field(default_factory=list)
    conversation_id: str | None = None
    tool_calls: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "agentName": self.agent_name,
            "reply": self.reply,
            "data": self.data,
            "sources": self.sources,
            "conversationId": self.conversation_id,
            "toolCalls": self.tool_calls,
        }


class AgentPort(Protocol):
    """领域 Agent 协议：所有业务模块 Agent 均实现此协议。"""

    @property
    def meta(self) -> AgentMeta: ...

    def handle(self, request: AgentRequest) -> AgentResponse: ...

    def stream(self, request: AgentRequest) -> Iterator[dict[str, Any]]: ...


class BaseModuleAgent:
    """模块 Agent 基类：统一管理 ToolRegistry 注册、工具调用记录、LLM 动作路由与默认 SSE 流。"""

    def __init__(
        self,
        name: str,
        display_name: str,
        context: str,
        description: str,
        capabilities: tuple[str, ...] = (),
        registry: ToolRegistry | None = None,
    ) -> None:
        self._name = name
        self._display_name = display_name
        self._context = context
        self._description = description
        self._capabilities = capabilities
        self._registry = registry or get_tool_registry()
        self._tool_names: list[str] = []

    def register_tool(
        self, name: str, fn: Callable[..., Any], description: str = ""
    ) -> None:
        """向本上下文命名空间注册工具，同时记录到 Agent 元数据中。"""
        self._registry.register(self._context, name, fn, description=description)
        if name not in self._tool_names:
            self._tool_names.append(name)

    def call_tool(
        self,
        name: str,
        tool_calls: list[dict[str, Any]] | None = None,
        **kwargs: Any,
    ) -> Any:
        """执行已注册工具并可选追加调用轨迹到 `tool_calls`。"""
        result = self._registry.invoke(self._context, name, **kwargs)
        if tool_calls is not None:
            tool_calls.append(
                {
                    "tool": f"{self._context}.{name}",
                    "args": {k: v for k, v in kwargs.items() if k != "token"},
                    "ok": True,
                }
            )
        return result

    def list_tools(self) -> list[dict[str, str]]:
        """返回本 Agent 已注册的工具清单。"""
        return self._registry.describe(self._context)

    @property
    def meta(self) -> AgentMeta:
        return AgentMeta(
            name=self._name,
            display_name=self._display_name,
            context=self._context,
            description=self._description,
            capabilities=self._capabilities,
            tools=tuple(self._tool_names),
        )

    def choose_action(
        self,
        llm: LLMPort,
        message: str,
        actions: dict[str, str],
        default_action: str,
        extra_context: str = "",
    ) -> dict[str, Any]:
        """用 LLM 从候选动作集合中选择动作与提取参数（失败兜底到 default_action）。"""
        lines = "\n".join(f"- {k}: {v}" for k, v in actions.items())
        system_prompt = (
            f"你是「{self._display_name}」的调度器。请从以下动作中选择最合适的一项，"
            f"并提取所需参数，只输出 JSON，不要输出其它文字。\n"
            f"可选动作：\n{lines}\n"
            f'JSON 格式：{{"action": "<动作名>", "params": {{}}}}'
        )
        if extra_context:
            system_prompt += f"\n补充上下文：{extra_context}"
        raw = call_llm_json_dict(
            llm,
            [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": message},
            ],
            default={"action": default_action, "params": {}},
        )
        action = raw.get("action")
        if action not in actions:
            action = default_action
        params = raw.get("params")
        if not isinstance(params, dict):
            params = {}
        return {"action": action, "params": params}

    def handle(self, request: AgentRequest) -> AgentResponse:
        raise NotImplementedError

    def stream(self, request: AgentRequest) -> Iterator[dict[str, Any]]:
        """默认流式实现：执行 handle 并按 meta / delta / done 事件输出。"""
        try:
            resp = self.handle(request)
            yield {
                "type": "meta",
                "agentName": resp.agent_name,
                "conversationId": resp.conversation_id,
                "sources": resp.sources,
                "data": resp.data,
                "toolCalls": resp.tool_calls,
            }
            if resp.reply:
                yield {"type": "delta", "content": resp.reply}
            yield {"type": "done"}
        except Exception:
            logger.exception("agent.stream_failed", agent=self._name)
            yield {"type": "error", "message": "智能体执行失败，请稍后重试"}


class AgentRegistry:
    """进程级 Agent 注册中心，供 Orchestrator 与健康/诊断端点查询与分派。"""

    def __init__(self) -> None:
        self._agents: dict[str, AgentPort] = {}

    def register(self, agent: AgentPort) -> None:
        self._agents[agent.meta.context] = agent

    def get(self, context: str) -> AgentPort | None:
        return self._agents.get(context)

    def list_meta(self) -> list[dict[str, Any]]:
        return [agent.meta.to_dict() for agent in self._agents.values()]

    def contexts(self) -> list[str]:
        return list(self._agents.keys())
