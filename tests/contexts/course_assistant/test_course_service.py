from datetime import datetime, timedelta

import pytest

from contexts.course_assistant.application.service import (
    CourseAssistantService,
    SupervisionService,
)
from contexts.course_assistant.domain.path import PathStep
from contexts.course_assistant.domain.ports import StudentProfile
from contexts.course_assistant.domain.supervision import (
    ESCALATION_MESSAGE,
    IDLE_REMINDER_MESSAGE,
)
from contexts.course_assistant.infrastructure.message_channel import StubMessageChannel
from contexts.course_assistant.infrastructure.path_knowledge import InMemoryPathKnowledge
from shared.common.exception.base import BadRequestError
from shared.infrastructure.llm.fake import FakeLLMAdapter


class _StubProgress:
    def __init__(
        self,
        profile=None,
        titles=None,
        completed=None,
        enrolled=None,
        last_completed=None,
        enrolled_courses=None,
    ):
        self.profile = profile
        self.titles = titles or {}
        self.completed = completed or set()
        self.enrolled = enrolled or []
        self.last_completed = last_completed or {}
        self.enrolled_courses = enrolled_courses or []

    def get_profile(self, student_id):
        return self.profile

    def get_course_title(self, course_id):
        return self.titles.get(course_id)

    def completed_course_ids(self, student_id):
        return self.completed

    def enrolled_student_ids(self):
        return self.enrolled

    def last_completed_at(self, student_id):
        return self.last_completed.get(student_id)

    def list_enrolled_courses(self, student_id):
        return list(self.enrolled_courses)


class _StubExternalCourses:
    def __init__(self, front=None, purchased=None):
        self._front = front or {"total": 1, "current": 1, "pages": 1, "items": [{"courseId": "ext_1", "title": "大模型课程"}]}
        self._purchased = purchased or []

    def list_front_courses(self, subject_id="", subject_parent_id="", page=1, limit=12):
        return self._front

    def list_purchased_courses(self, token=None, page=1, limit=8):
        return list(self._purchased) if token else []

    def get_member_info(self, token=None):
        return None


def _svc(llm_responses=None, progress=None, external=None):
    kb = InMemoryPathKnowledge(
        {
            "大模型应用开发岗": [
                PathStep("found", ["ch0"], is_foundation=True),
                PathStep("adv1", ["ch1"], is_foundation=False),
            ],
        }
    )
    llm = FakeLLMAdapter(responses=llm_responses if llm_responses is not None else ["学习内容"])
    return CourseAssistantService(llm, kb, progress or _StubProgress(), external_courses=external)


def test_generate_plan_keeps_foundation_for_zero_basis():
    svc = _svc(progress=_StubProgress(profile=StudentProfile(education="本科", major=None)))
    plan = svc.generate_plan("大模型应用开发岗", "s1")
    assert [i.course_id for i in plan.items] == ["found", "adv1"]


def test_generate_plan_skips_foundation_for_experienced():
    svc = _svc(progress=_StubProgress(profile=StudentProfile(education="本科", major="计算机")))
    plan = svc.generate_plan("大模型应用开发岗", "s1")
    assert [i.course_id for i in plan.items] == ["adv1"]


def test_generate_plan_uses_title_and_llm_content():
    titles = {"found": "Python 基础", "adv1": "大模型应用"}
    svc = _svc(
        llm_responses=["学习 Python 基础语法"],
        progress=_StubProgress(titles=titles),
    )
    plan = svc.generate_plan("大模型应用开发岗", "s1")
    assert plan.items[0].title == "Python 基础"
    assert plan.items[0].content == "学习 Python 基础语法"


def test_generate_plan_fallback_content_when_llm_empty():
    titles = {"found": "Python 基础", "adv1": "大模型应用"}
    svc = _svc(llm_responses=[""], progress=_StubProgress(titles=titles))
    plan = svc.generate_plan("大模型应用开发岗", "s1")
    assert plan.items[0].content == "学习《Python 基础》"


def test_generate_plan_unknown_position_raises():
    svc = _svc()
    with pytest.raises(BadRequestError):
        svc.generate_plan("不存在的岗位", "s1")


def test_replan_removes_completed_courses():
    svc = _svc(
        progress=_StubProgress(
            completed={"adv1"}, titles={"found": "基础", "adv1": "进阶"}
        )
    )
    plan = svc.replan("大模型应用开发岗", "s1")
    assert [i.course_id for i in plan.items] == ["found"]


def test_replan_all_completed_returns_empty():
    svc = _svc(
        progress=_StubProgress(
            completed={"found", "adv1"}, titles={"found": "基础", "adv1": "进阶"}
        )
    )
    plan = svc.replan("大模型应用开发岗", "s1")
    assert plan.items == []


def test_list_purchased_courses_prefers_external_then_local_fallback():
    ext = _StubExternalCourses(purchased=[{"courseId": "mbz_1", "title": "外部已购"}])
    progress = _StubProgress(enrolled_courses=[{"courseId": "local_1", "title": "本地已购"}])
    svc = _svc(progress=progress, external=ext)

    ext_res = svc.list_purchased_courses(student_id="s1", token="tok_ok")
    assert ext_res["source"] == "mbz"
    assert ext_res["items"][0]["courseId"] == "mbz_1"

    local_res = svc.list_purchased_courses(student_id="s1", token=None)
    assert local_res["source"] == "local"
    assert local_res["items"][0]["courseId"] == "local_1"


def test_supervision_service_thresholds():
    now = datetime(2026, 11, 18, 12, 0, 0)
    channel = StubMessageChannel()
    progress = _StubProgress(
        enrolled=["s_never", "s_3d", "s_7d", "s_recent"],
        last_completed={
            "s_3d": now - timedelta(days=3),
            "s_7d": now - timedelta(days=7),
            "s_recent": now - timedelta(days=1),
        },
    )
    sent = SupervisionService(progress, channel).check_and_notify(now=now)
    by_id = {item["studentId"]: item for item in sent}
    assert set(by_id) == {"s_never", "s_3d", "s_7d"}
    assert by_id["s_never"]["level"] == "escalation"
    assert by_id["s_never"]["content"] == ESCALATION_MESSAGE
    assert by_id["s_3d"]["level"] == "reminder"
    assert by_id["s_3d"]["content"] == IDLE_REMINDER_MESSAGE
    assert by_id["s_7d"]["level"] == "escalation"
    assert len(channel.sent) == 3
