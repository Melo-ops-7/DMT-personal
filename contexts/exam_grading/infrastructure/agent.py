"""智能批改 / 评价 Agent（ExamGradingAgent）。

封装 `GradingAdapter` 与确定性判分纯函数为标准 `AgentPort`，
并向 `ToolRegistry("exam_grading")` 注册选择题判分、代码填空判分、Rubric 校验与逐题批改工具。
"""

from dataclasses import asdict
from typing import Any

from contexts.exam_grading.domain.grading import (
    grade_code_fill,
    grade_multi_choice,
    rubric_hits,
)
from contexts.exam_grading.infrastructure.adapter import GradingAdapter
from contexts.self_practice.domain.ports import Question
from shared.infrastructure.agent.base import (
    AgentRequest,
    AgentResponse,
    BaseModuleAgent,
)
from shared.infrastructure.tool_registry.registry import ToolRegistry


class ExamGradingAgent(BaseModuleAgent):
    """智能批改与评价生产者 Agent。"""

    def __init__(
        self,
        adapter: GradingAdapter,
        registry: ToolRegistry | None = None,
    ) -> None:
        super().__init__(
            name="exam_grading_agent",
            display_name="智能批改评价 Agent",
            context="exam_grading",
            description="负责不定项选择与代码填空的确定性判分，以及简答/场景主观题的 Rubric 要点校验与 LLM 点评打分。",
            capabilities=(
                "不定项选择确定性判分",
                "代码填空逐空位判分",
                "主观题 Rubric 命中校验",
                "LLM 评分与学习诊断点评",
            ),
            registry=registry,
        )
        self._adapter = adapter
        self._register_tools()

    def _register_tools(self) -> None:
        self.register_tool(
            "grade_question",
            self._adapter.grade,
            description="按题型自动分派确定性判分或 LLM 主观批改",
        )
        self.register_tool(
            "grade_multi_choice",
            grade_multi_choice,
            description="不定项选择题集合精确比对判分",
        )
        self.register_tool(
            "grade_code_fill",
            grade_code_fill,
            description="代码填空逐空位精确比对判分",
        )
        self.register_tool(
            "evaluate_rubric",
            rubric_hits,
            description="统计主观题作答命中的参考要点数",
        )

    def handle(self, request: AgentRequest) -> AgentResponse:
        tool_calls: list[dict[str, Any]] = []
        meta = request.metadata or {}
        q_raw = meta.get("question")
        answer_content = meta.get("answerContent") or {"text": request.message}
        if not isinstance(q_raw, dict):
            return AgentResponse(
                agent_name=self._name,
                reply="请提供需要批改的题目信息（question）与学生作答（answerContent）。",
                conversation_id=request.conversation_id,
                tool_calls=tool_calls,
            )

        question = Question(
            question_id=str(q_raw.get("questionId") or q_raw.get("question_id") or "q_tmp"),
            video_id=str(q_raw.get("videoId") or q_raw.get("video_id") or ""),
            question_type=str(q_raw.get("questionType") or q_raw.get("question_type") or "short_answer"),
            content=q_raw.get("content") or {},
            reference_answer=q_raw.get("referenceAnswer") or q_raw.get("reference_answer") or {},
            explanation=str(q_raw.get("explanation") or ""),
        )
        grade_result = self.call_tool(
            "grade_question",
            tool_calls=tool_calls,
            question=question,
            answer_content=answer_content,
        )
        return AgentResponse(
            agent_name=self._name,
            reply=grade_result.feedback,
            data=asdict(grade_result),
            conversation_id=request.conversation_id,
            tool_calls=tool_calls,
        )
