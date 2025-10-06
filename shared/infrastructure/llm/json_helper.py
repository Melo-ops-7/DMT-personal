"""LLM 结构化 JSON 输出解析与重试工具。

统一处理 LLM 返回的 JSON 文本（剥离 ```json 代码围栏、容错提取、失败重试），
避免在多个业务上下文中各自复制粘贴 json.loads + fence stripping 逻辑。
"""

import json
import re
from typing import Any

from shared.infrastructure.llm.port import LLMPort

_FENCE_RE = re.compile(r"^```(?:json)?\s*\n?(.*?)\n?```$", re.DOTALL | re.IGNORECASE)


def strip_code_fence(content: str | None) -> str:
    """剥离 LLM 输出首尾的 ```json ... ``` 或 ``` ... ``` 代码围栏。"""
    text = (content or "").strip()
    m = _FENCE_RE.match(text)
    if m:
        return m.group(1).strip()
    if text.startswith("```"):
        lines = text.split("\n")
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        return "\n".join(lines).strip()
    return text


def parse_llm_json(content: str | None) -> Any | None:
    """解析 LLM 输出为 JSON 对象（dict 或 list），失败返回 None。"""
    cleaned = strip_code_fence(content)
    if not cleaned:
        return None
    try:
        return json.loads(cleaned)
    except (ValueError, TypeError):
        return None


def parse_llm_json_dict(content: str | None) -> dict | None:
    """解析 LLM 输出为 dict；非 dict 或非法 JSON 返回 None。"""
    parsed = parse_llm_json(content)
    return parsed if isinstance(parsed, dict) else None


def parse_llm_json_list(content: str | None) -> list | None:
    """解析 LLM 输出为 list；单个 dict 自动包成单元素列表，其余非法值返回 None。"""
    parsed = parse_llm_json(content)
    if isinstance(parsed, list):
        return parsed
    if isinstance(parsed, dict):
        return [parsed]
    return None


def call_llm_json_dict(
    llm: LLMPort,
    messages: list[dict[str, str]],
    default: dict,
    retries: int = 1,
) -> dict:
    """调用 LLM 并解析 dict JSON，最多重试 `retries` 次；仍失败返回 `default`。"""
    for _ in range(1 + max(0, retries)):
        content = llm.chat(messages).content
        parsed = parse_llm_json_dict(content)
        if parsed is not None:
            return parsed
    return dict(default)


def call_llm_json_list(
    llm: LLMPort,
    messages: list[dict[str, str]],
    retries: int = 1,
) -> list | None:
    """调用 LLM 并解析 list JSON，最多重试 `retries` 次；仍失败返回 None。"""
    for _ in range(1 + max(0, retries)):
        content = llm.chat(messages).content
        parsed = parse_llm_json_list(content)
        if parsed is not None:
            return parsed
    return None
