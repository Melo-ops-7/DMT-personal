from shared.infrastructure.agent.base import (
    AgentRegistry,
    AgentRequest,
    AgentResponse,
    BaseModuleAgent,
)
from shared.infrastructure.llm.fake import FakeLLMAdapter
from shared.infrastructure.tool_registry.registry import ToolRegistry


class _DemoAgent(BaseModuleAgent):
    def __init__(self, registry: ToolRegistry, fail: bool = False):
        super().__init__(
            name="demo_agent",
            display_name="演示 Agent",
            context="demo",
            description="用于测试基础 Agent 能力",
            capabilities=("示例能力",),
            registry=registry,
        )
        self._fail = fail
        self.register_tool("echo", lambda text, token=None: f"echo:{text}", description="回显")

    def handle(self, request: AgentRequest) -> AgentResponse:
        if self._fail:
            raise RuntimeError("boom")
        calls = []
        res = self.call_tool("echo", tool_calls=calls, text=request.message, token=request.token)
        return AgentResponse(
            agent_name=self._name,
            reply=res,
            data={"raw": res},
            conversation_id=request.conversation_id or "conv_demo",
            tool_calls=calls,
        )


def test_base_module_agent_registers_tools_and_redacts_token():
    reg = ToolRegistry()
    agent = _DemoAgent(reg)
    resp = agent.handle(AgentRequest(message="hello", token="secret-tok"))
    assert resp.reply == "echo:hello"
    assert resp.tool_calls == [{"tool": "demo.echo", "args": {"text": "hello"}, "ok": True}]
    assert agent.list_tools() == [{"context": "demo", "name": "echo", "description": "回显"}]
    assert agent.meta.to_dict()["tools"] == ["echo"]


def test_base_module_agent_default_stream_and_error():
    reg = ToolRegistry()
    agent = _DemoAgent(reg)
    events = list(agent.stream(AgentRequest(message="hi")))
    assert [e["type"] for e in events] == ["meta", "delta", "done"]
    assert events[1]["content"] == "echo:hi"

    err_agent = _DemoAgent(reg, fail=True)
    err_events = list(err_agent.stream(AgentRequest(message="hi")))
    assert err_events == [{"type": "error", "message": "智能体执行失败，请稍后重试"}]


def test_choose_action_valid_and_fallback():
    reg = ToolRegistry()
    agent = _DemoAgent(reg)
    llm_ok = FakeLLMAdapter(responses=['{"action": "a", "params": {"x": 1}}'])
    assert agent.choose_action(llm_ok, "go", {"a": "desc a", "b": "desc b"}, "b") == {
        "action": "a",
        "params": {"x": 1},
    }

    llm_bad = FakeLLMAdapter(responses=['{"action": "unknown"}'])
    assert agent.choose_action(llm_bad, "go", {"a": "desc a", "b": "desc b"}, "b") == {
        "action": "b",
        "params": {},
    }


def test_agent_registry_stores_and_lists_agents():
    reg = AgentRegistry()
    agent = _DemoAgent(ToolRegistry())
    reg.register(agent)
    assert reg.get("demo") is agent
    assert reg.contexts() == ["demo"]
    assert reg.list_meta()[0]["name"] == "demo_agent"
