"""课程助手接口层请求模型。"""

from pydantic import BaseModel, Field


class PlanRequest(BaseModel):
    """生成/刷新学习计划请求体。"""

    position: str
    studentId: str | None = None


class CourseAgentRequest(BaseModel):
    """课程 Agent 自然语言对话请求体。"""

    message: str = Field(min_length=1)
    studentId: str | None = None
    conversationId: str | None = None
    position: str | None = None
    subjectId: str = ""
    subjectParentId: str = ""
