"""课程助手应用层服务：学习路径规划（FR-006/007）与智能督学（FR-009）。"""

from datetime import datetime, timezone

from contexts.course_assistant.domain.path import LearningPlan, PathStep, PlanItem
from contexts.course_assistant.domain.ports import (
    ExternalCoursePort,
    MessageChannelPort,
    PathKnowledgePort,
    ProgressPort,
)
from contexts.course_assistant.domain.supervision import (
    ESCALATION_DAYS,
    ESCALATION_MESSAGE,
    IDLE_REMINDER_DAYS,
    IDLE_REMINDER_MESSAGE,
)
from contexts.course_assistant.infrastructure.path_knowledge import DEFAULT_COURSE_TITLES
from shared.common.exception.base import BadRequestError
from shared.infrastructure.llm.port import LLMPort
from shared.infrastructure.observability.logging import get_logger

logger = get_logger("course_assistant")

_PLAN_CONTENT_SYSTEM_PROMPT = (
    "你是课程规划助教。请用一句话（不超过 60 字）概括该门课程的学习目标与重点，语气温和清晰。"
)


class CourseAssistantService:
    """个性化学习路径生成与动态重规划服务。"""

    def __init__(
        self,
        llm: LLMPort,
        path_knowledge: PathKnowledgePort,
        progress: ProgressPort,
        external_courses: ExternalCoursePort | None = None,
    ) -> None:
        self._llm = llm
        self._path_knowledge = path_knowledge
        self._progress = progress
        self._external_courses = external_courses

    def generate_plan(self, position: str, student_id: str | None) -> LearningPlan:
        """按岗位确定性生成学习路径，结合基础跳过前置课程并用 LLM 润色学习内容文案。"""
        steps = self._path_knowledge.get_path(position)
        if not steps:
            raise BadRequestError(f"未知岗位方向: {position}")

        has_basis = False
        if student_id:
            profile = self._progress.get_profile(student_id)
            if profile is not None and profile.major:
                has_basis = True

        filtered: list[PathStep] = [
            s for s in steps if not (has_basis and s.is_foundation)
        ]

        items: list[PlanItem] = []
        for step in filtered:
            title = (
                self._progress.get_course_title(step.course_id)
                or DEFAULT_COURSE_TITLES.get(step.course_id)
                or step.course_id
            )
            content = self._generate_step_content(position, title)
            items.append(
                PlanItem(
                    course_id=step.course_id,
                    chapter_ids=list(step.chapter_ids),
                    title=title,
                    content=content,
                )
            )
        return LearningPlan(position=position, student_id=student_id, items=items)

    def replan(self, position: str, student_id: str) -> LearningPlan:
        """动态重规划：剔除已学完课程，返回剩余有序计划。"""
        plan = self.generate_plan(position, student_id)
        done = self._progress.completed_course_ids(student_id)
        plan.items = [item for item in plan.items if item.course_id not in done]
        return plan

    def list_front_courses(
        self,
        subject_id: str = "",
        subject_parent_id: str = "",
        page: int = 1,
        limit: int = 12,
    ) -> dict:
        """查询外部前台课程列表（全量 / 一级 / 二级）。"""
        if self._external_courses is None:
            return {"total": 0, "current": page, "pages": 0, "items": []}
        try:
            return self._external_courses.list_front_courses(
                subject_id=subject_id,
                subject_parent_id=subject_parent_id,
                page=page,
                limit=limit,
            )
        except Exception:
            logger.warning("course_assistant.list_front_courses_failed", exc_info=True)
            return {"total": 0, "current": page, "pages": 0, "items": []}

    def list_purchased_courses(
        self,
        student_id: str | None = None,
        token: str | None = None,
        page: int = 1,
        limit: int = 8,
    ) -> dict:
        """查询已购课程：优先走 mbz-edu.cn `getUsersCourseList`（需 token/默认配置），否则回落本地同步表。"""
        items: list[dict] = []
        source = "local"
        if self._external_courses is not None:
            try:
                ext_items = self._external_courses.list_purchased_courses(
                    token=token, page=page, limit=limit
                )
                if ext_items:
                    items = ext_items
                    source = "mbz"
            except Exception:
                logger.warning("course_assistant.list_purchased_failed", exc_info=True)

        if not items and student_id and hasattr(self._progress, "list_enrolled_courses"):
            items = self._progress.list_enrolled_courses(student_id)
            source = "local"

        return {"items": items, "total": len(items), "source": source}

    def _generate_step_content(self, position: str, title: str) -> str:
        fallback = f"学习《{title}》"
        try:
            res = self._llm.chat(
                [
                    {"role": "system", "content": _PLAN_CONTENT_SYSTEM_PROMPT},
                    {
                        "role": "user",
                        "content": f"目标岗位：{position}，课程：{title}。请给出学习建议。",
                    },
                ]
            )
            content = (res.content or "").strip()
            return content or fallback
        except Exception:
            return fallback


class SupervisionService:
    """智能督学服务：扫描在学学员的最近完课时间并触发提醒/升级通知。"""

    def __init__(
        self,
        progress: ProgressPort,
        message_channel: MessageChannelPort,
    ) -> None:
        self._progress = progress
        self._channel = message_channel

    def check_and_notify(self, now: datetime | None = None) -> list[dict]:
        """检查全部已购课学员的学习活跃度，命中阈值时发送督学提醒。"""
        current = now or datetime.now(timezone.utc).replace(tzinfo=None)
        results: list[dict] = []
        for student_id in self._progress.enrolled_student_ids():
            detected = self._detect(student_id, current)
            if detected is None:
                continue
            content, level = detected
            msg_id = self._channel.send(student_id, content)
            results.append(
                {
                    "studentId": student_id,
                    "messageId": msg_id,
                    "content": content,
                    "level": level,
                }
            )
        return results

    def _detect(self, student_id: str, now: datetime) -> tuple[str, str] | None:
        last = self._progress.last_completed_at(student_id)
        if last is None:
            return ESCALATION_MESSAGE, "escalation"
        days = (now - last).days
        if days >= ESCALATION_DAYS:
            return ESCALATION_MESSAGE, "escalation"
        if days >= IDLE_REMINDER_DAYS:
            return IDLE_REMINDER_MESSAGE, "reminder"
        return None
