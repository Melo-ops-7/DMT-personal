"""自主练习 Agent（SelfPracticeAgent）。

封装 `PracticeService`（编排者）为标准 `AgentPort`，并在 `ToolRegistry("self_practice")`
下注册已学视频查询、练习出题、章节考试、判分、历史回顾与断点续做工具。
"""

import re
from typing import Any

from contexts.self_practice.application.service import PracticeService
from shared.infrastructure.agent.base import (
    AgentRequest,
    AgentResponse,
    BaseModuleAgent,
)
from shared.infrastructure.tool_registry.registry import ToolRegistry

_PRACTICE_ID_RE = re.compile(r"\bpr_[a-zA-Z0-9]+\b")


class SelfPracticeAgent(BaseModuleAgent):
    """自主练习编排智能体。"""

    def __init__(
        self,
        service: PracticeService,
        registry: ToolRegistry | None = None,
    ) -> None:
        super().__init__(
            name="self_practice_agent",
            display_name="自主练习 Agent",
            context="self_practice",
            description="负责练习准入校验、按视频/文档触发出题、章节考试组卷、提交判分、练习历史与断点续做。",
            capabilities=(
                "已学视频列表查询",
                "练习时长准入与每日限额控制",
                "练习出题与章节考试编排",
                "提交自动判分与结果回顾",
                "未完成练习断点续做",
            ),
            registry=registry,
        )
        self._service = service
        self._register_tools()

    def _register_tools(self) -> None:
        self.register_tool(
            "available_videos",
            self._service.available_videos,
            description="查询学生在指定章节下已学完的视频列表",
        )
        self.register_tool(
            "start_practice",
            self._service.start_practice,
            description="按已学视频发起练习（准入校验 + 每日限额 + 出题）",
        )
        self.register_tool(
            "generate_practice",
            self._service.generate_practice,
            description="按课程文档直读出题并创建练习会话",
        )
        self.register_tool(
            "start_chapter_exam",
            self._service.start_chapter_exam,
            description="融合视频摘要发起固定 20/5/1/1 章节考试",
        )
        self.register_tool(
            "submit_practice",
            self._service.submit_practice,
            description="提交练习作答并自动判分",
        )
        self.register_tool(
            "grade_practice",
            self._service.grade_practice,
            description="按前端自然作答格式批改练习",
        )
        self.register_tool(
            "get_history",
            self._service.get_history,
            description="查询学生的练习与章节考试历史记录",
        )
        self.register_tool(
            "get_practice",
            self._service.get_practice,
            description="查看单次已提交练习的逐题解析与结果",
        )
        self.register_tool(
            "resume_practice",
            self._service.resume_practice,
            description="恢复未提交练习的题卷（断点续做）",
        )

    def handle(self, request: AgentRequest) -> AgentResponse:
        tool_calls: list[dict[str, Any]] = []
        meta = request.metadata or {}
        action = str(meta.get("action") or "")
        msg = (request.message or "").strip()
        student_id = request.user_id or str(meta.get("studentId") or "")

        if not action:
            action = self._infer_action(msg, meta)

        if action == "resume_practice":
            pid = str(meta.get("practiceId") or self._extract_practice_id(msg) or "")
            res = (
                self.call_tool("resume_practice", tool_calls=tool_calls, practice_id=pid)
                if pid
                else None
            )
            reply = (
                f"已为你恢复练习 {pid}，共 {len(res['questions'])} 道题。"
                if res
                else "未找到可恢复的未提交练习，请提供有效的 practiceId。"
            )
            return AgentResponse(
                agent_name=self._name,
                reply=reply,
                data=res or {},
                conversation_id=request.conversation_id,
                tool_calls=tool_calls,
            )

        if action == "get_practice":
            pid = str(meta.get("practiceId") or self._extract_practice_id(msg) or "")
            res = (
                self.call_tool("get_practice", tool_calls=tool_calls, practice_id=pid)
                if pid
                else None
            )
            reply = (
                f"练习 {pid} 共 {res['summary']['total']} 题，答对 {res['summary']['correct']} 题，总分 {res['summary']['score']}。"
                if res
                else "未找到对应的练习记录，请确认 practiceId。"
            )
            return AgentResponse(
                agent_name=self._name,
                reply=reply,
                data=res or {},
                conversation_id=request.conversation_id,
                tool_calls=tool_calls,
            )

        if action == "available_videos":
            chapter_id = str(meta.get("chapterId") or "")
            videos = self.call_tool(
                "available_videos",
                tool_calls=tool_calls,
                student_id=student_id,
                chapter_id=chapter_id,
            )
            return AgentResponse(
                agent_name=self._name,
                reply=f"该章节下共有 {len(videos)} 个已完成视频可用于出题。",
                data={"videos": videos},
                conversation_id=request.conversation_id,
                tool_calls=tool_calls,
            )

        session_type = meta.get("sessionType")
        if session_type is None and "章节考试" in msg:
            session_type = "chapter_exam"
        history = self.call_tool(
            "get_history",
            tool_calls=tool_calls,
            student_id=student_id,
            session_type=session_type,
        )
        sessions = history.get("sessions", [])
        reply = (
            f"共查询到 {len(sessions)} 条{'章节考试' if session_type == 'chapter_exam' else '练习'}记录。"
            if sessions
            else "暂无练习或考试记录，可选择已学视频或课程内容发起练习。"
        )
        return AgentResponse(
            agent_name=self._name,
            reply=reply,
            data=history,
            conversation_id=request.conversation_id,
            tool_calls=tool_calls,
        )

    def _infer_action(self, msg: str, meta: dict[str, Any]) -> str:
        if meta.get("practiceId") or self._extract_practice_id(msg):
            if any(k in msg for k in ("恢复", "继续", "续做")):
                return "resume_practice"
            return "get_practice"
        if meta.get("chapterId") and any(k in msg for k in ("视频", "可练")):
            return "available_videos"
        return "get_history"

    @staticmethod
    def _extract_practice_id(msg: str) -> str | None:
        m = _PRACTICE_ID_RE.search(msg)
        return m.group(0) if m else None
