"""总控意图路由接口层请求模型。"""

from typing import Any

from pydantic import BaseModel, Field


class OrchestratorChatRequest(BaseModel):
    """统一多智能体对话入口请求体。"""

    message: str = Field(min_length=1)
    userId: str | None = None
    conversationId: str | None = None
    targetContext: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
