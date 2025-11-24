"""学情分析接口层请求模型。"""

from pydantic import BaseModel, Field


class AnalyticsAgentRequest(BaseModel):
    """学情分析 Agent 对话请求体。"""

    message: str = Field(min_length=1)
    studentId: str | None = None
    conversationId: str | None = None
