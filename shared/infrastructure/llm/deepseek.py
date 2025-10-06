"""OpenAI 兼容 LLM 适配器（DeepSeek / Qwen / OpenAI-compatible）。

基于 langchain-openai 的 `ChatOpenAI` 访问兼容端点，
实现 `LLMPort` 的 chat / stream，并解析与记录 token 用量与耗时。
"""

import time

from shared.infrastructure.llm.port import LLMResult
from shared.infrastructure.observability.logging import get_logger

logger = get_logger("llm")


class DeepSeekAdapter:
    """OpenAI 兼容真实 LLM 客户端（懒加载，首次调用才建连）。"""

    def __init__(
        self,
        api_key: str,
        base_url: str,
        model: str,
        timeout: int,
        max_retries: int,
    ):
        self._api_key = api_key
        self._base_url = base_url
        self._model = model
        self._timeout = timeout
        self._max_retries = max_retries
        self._client = None  # 惰性初始化，避免装配期就建客户端

    def _get_client(self):
        """返回（必要时创建）底层 ChatOpenAI 客户端。"""
        if self._client is None:
            if not (self._api_key or "").strip():
                raise RuntimeError("LLM API Key 未配置，请在 .env 中填写 DEEPSEEK_API_KEY")
            from langchain_openai import ChatOpenAI

            self._client = ChatOpenAI(
                api_key=self._api_key,
                base_url=self._base_url,
                model=self._model,
                timeout=self._timeout,
                max_retries=self._max_retries,
                # 避免部分环境旧版 Brotli 与 httpx2 冲突导致 `process() takes no keyword arguments`
                default_headers={"Accept-Encoding": "gzip, deflate"},
            )
        return self._client

    def chat(self, messages: list[dict[str, str]]) -> LLMResult:
        """一次性对话，返回完整回复 + token 用量。"""
        start = time.monotonic()
        resp = self._get_client().invoke(messages)
        elapsed_ms = round((time.monotonic() - start) * 1000, 1)
        usage = getattr(resp, "usage_metadata", None) or {}
        prompt_tokens = usage.get("input_tokens", 0) if isinstance(usage, dict) else 0
        completion_tokens = usage.get("output_tokens", 0) if isinstance(usage, dict) else 0
        logger.info(
            "llm.chat",
            model=self._model,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            elapsed_ms=elapsed_ms,
        )
        return LLMResult(
            content=resp.content,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
        )

    def stream(self, messages: list[dict[str, str]]):
        """流式对话，逐段产出非空文本块。"""
        for chunk in self._get_client().stream(messages):
            content = chunk.content
            if content:
                yield content
