"""学情分析 Agent（LearningAnalyticsAgent）。

封装 `LearningAnalyticsService` 为统一 `AgentPort`，向 `ToolRegistry("learning_analytics")`
注册学情分析与外部学习统计工具，并生成自然语言学情诊断总结。
"""

import json
from typing import Any

from contexts.learning_analytics.application.service import LearningAnalyticsService
from shared.infrastructure.agent.base import (
    AgentRequest,
    AgentResponse,
    BaseModuleAgent,
)
from shared.infrastructure.llm.port import LLMPort
from shared.infrastructure.tool_registry.registry import ToolRegistry

_SUMMARY_SYSTEM_PROMPT = (
    "你是大码头学院的学习分析 Agent。请严格依据提供的结构化学习画像、分章节掌握度趋势、"
    "薄弱点归因与外部学习统计，响应学员的学情分析诉求，用 2~4 句简洁温和、有数据依据的中文"
    "给出精准学情诊断与下一步可落地的学习建议。不要编造未出现的课程或分数。"
)


class LearningAnalyticsAgent(BaseModuleAgent):
    """学情分析智能体。"""

    def __init__(
        self,
        service: LearningAnalyticsService,
        llm: LLMPort,
        registry: ToolRegistry | None = None,
    ) -> None:
        super().__init__(
            name="learning_analytics_agent",
            display_name="学情分析 Agent",
            context="learning_analytics",
            description="负责聚合学员学习画像、掌握度趋势、薄弱点归因，并结合外部平台学习时长提供学情诊断建议。",
            capabilities=(
                "学习画像统计",
                "章节掌握度趋势分析",
                "薄弱点识别与归因",
                "外部平台学习时长/排名融合",
            ),
            registry=registry,
        )
        self._service = service
        self._llm = llm
        self._register_tools()

    def _register_tools(self) -> None:
        self.register_tool(
            "analyze_student",
            self._tool_analyze,
            description="聚合指定学生的学习画像、趋势与薄弱点分析",
        )
        self.register_tool(
            "resolve_student_id",
            self._service.resolve_student_id,
            description="结合外部平台 getMemberInfo 解析学员 ID",
        )

    def _tool_analyze(
        self, student_id: str, token: str | None = None
    ) -> dict:
        return self._service.analyze(student_id, token=token).to_dict()

    def handle(self, request: AgentRequest) -> AgentResponse:
        tool_calls: list[dict[str, Any]] = []
        student_id = self.call_tool(
            "resolve_student_id",
            tool_calls=tool_calls,
            student_id=request.user_id or request.metadata.get("studentId"),
            token=request.token,
        )
        analysis = self.call_tool(
            "analyze_student",
            tool_calls=tool_calls,
            student_id=student_id,
            token=request.token,
        )
        reply = self._summarize(
            student_id, analysis, user_message=(request.message or "").strip()
        )
        return AgentResponse(
            agent_name=self._name,
            reply=reply,
            data=analysis,
            conversation_id=request.conversation_id,
            tool_calls=tool_calls,
        )

    def _summarize(
        self, student_id: str, analysis: dict, user_message: str = ""
    ) -> str:
        profile = analysis.get("profile", {})
        weak_points = analysis.get("weakPoints", [])
        acc = profile.get("overallAccuracy")
        acc_text = f"{acc:.0%}" if isinstance(acc, (int, float)) else "暂无作答数据"
        fallback = (
            f"学员 {student_id} 已购 {profile.get('enrolledCourses', 0)} 门课程，"
            f"已完成 {profile.get('completedVideos', 0)}/{profile.get('totalVideos', 0)} 个视频，"
            f"整体正确率：{acc_text}。"
        )
        if weak_points:
            weak_names = "、".join(
                w.get("courseTitle") or w.get("courseId", "") for w in weak_points
            )
            fallback += f" 建议重点巩固薄弱章节/课程：{weak_names}。"

        user_payload = json.dumps(
            {
                "question": user_message or "请给出整体学情诊断与下一步学习建议",
                "analytics": analysis,
            },
            ensure_ascii=False,
        )
        try:
            res = self._llm.chat(
                [
                    {"role": "system", "content": _SUMMARY_SYSTEM_PROMPT},
                    {"role": "user", "content": user_payload},
                ]
            )
            content = (res.content or "").strip()
            return content or fallback
        except Exception:
            return fallback
