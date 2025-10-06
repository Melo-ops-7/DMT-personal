"""工具注册表（按上下文命名空间隔离，供各模块 Agent 统一注册与调用工具）。"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class ToolSpec:
    """工具元信息与可调用对象。"""

    context: str
    name: str
    description: str
    fn: Callable[..., Any]


class ToolRegistry:
    """按业务上下文（context）隔离的工具注册表。"""

    def __init__(self) -> None:
        self._tools: dict[str, dict[str, Callable]] = {}
        self._specs: dict[str, dict[str, ToolSpec]] = {}

    def register(
        self,
        context: str,
        name: str,
        fn: Callable,
        description: str = "",
    ) -> None:
        """在指定 context 下注册一个名为 name 的工具。"""
        self._tools.setdefault(context, {})[name] = fn
        self._specs.setdefault(context, {})[name] = ToolSpec(
            context=context,
            name=name,
            description=description,
            fn=fn,
        )

    def get(self, context: str, name: str) -> Callable:
        """按 context + name 取工具（不存在则抛 KeyError）。"""
        return self._tools[context][name]

    def invoke(self, context: str, name: str, **kwargs: Any) -> Any:
        """按 context + name 调用工具并返回执行结果。"""
        fn = self.get(context, name)
        return fn(**kwargs)

    def list(self, context: str | None = None) -> dict:
        """列出工具；不指定 context 时返回全部，指定则只返回该 context 下的。"""
        if context is not None:
            return dict(self._tools.get(context, {}))
        return {c: dict(tools) for c, tools in self._tools.items()}

    def describe(self, context: str | None = None) -> list[dict[str, str]]:
        """返回工具描述列表，便于 Orchestrator 或 /agent/tools 展示能力清单。"""
        contexts = [context] if context is not None else sorted(self._specs.keys())
        items: list[dict[str, str]] = []
        for ctx in contexts:
            for spec in self._specs.get(ctx, {}).values():
                items.append(
                    {
                        "context": spec.context,
                        "name": spec.name,
                        "description": spec.description,
                    }
                )
        return items


_default_registry = ToolRegistry()


def get_tool_registry() -> ToolRegistry:
    """返回全局共享 ToolRegistry 单例。"""
    return _default_registry
