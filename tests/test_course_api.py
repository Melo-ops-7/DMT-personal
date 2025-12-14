from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from api.main import create_app
from contexts.course_assistant.application.service import (
    CourseAssistantService,
    SupervisionService,
)
from contexts.course_assistant.interface.dependencies import (
    get_course_assistant_service,
    get_supervision_service,
)
from contexts.course_assistant.infrastructure.message_channel import StubMessageChannel
from contexts.course_assistant.infrastructure.path_knowledge import InMemoryPathKnowledge
from contexts.course_assistant.infrastructure.repository import CourseRepository
from shared.infrastructure.db.base import Base
import shared.infrastructure.db.models  # noqa: F401
from shared.infrastructure.db.models.sync_cache import Course, StudentCourse
from shared.infrastructure.db.session import get_session
from shared.infrastructure.llm.fake import FakeLLMAdapter


class _FakeExternal:
    def list_front_courses(self, subject_id="", subject_parent_id="", page=1, limit=12):
        return {
            "total": 1,
            "current": page,
            "pages": 1,
            "items": [{"courseId": "mbz_c1", "title": "大模型课程"}],
        }

    def list_purchased_courses(self, token=None, page=1, limit=8):
        if token == "valid-tok":
            return [{"courseId": "mbz_owned", "title": "我购买的实战课"}]
        return []

    def get_member_info(self, token=None):
        return None


def _client():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    s = Session(engine)
    s.add(Course(course_id="local_c1", name="本地同步课程"))
    s.add(StudentCourse(student_id="s1", course_id="local_c1"))
    s.commit()

    def override_session():
        yield s

    def override_course_service():
        return CourseAssistantService(
            FakeLLMAdapter(responses=["建议学习路线"]),
            InMemoryPathKnowledge(),
            CourseRepository(s),
            external_courses=_FakeExternal(),
        )

    def override_supervision():
        return SupervisionService(CourseRepository(s), StubMessageChannel())

    app = create_app()
    app.dependency_overrides[get_session] = override_session
    app.dependency_overrides[get_course_assistant_service] = override_course_service
    app.dependency_overrides[get_supervision_service] = override_supervision
    return TestClient(app)


def test_course_plan_endpoint_ok():
    c = _client()
    r = c.post(
        "/api/v1/course/plan",
        json={"position": "大模型应用开发岗", "studentId": "s1"},
    )
    assert r.status_code == 200
    body = r.json()
    assert body["code"] == 0
    assert body["data"]["position"] == "大模型应用开发岗"
    assert body["data"]["items"][0]["courseId"]


def test_course_plan_validation_error():
    c = _client()
    r = c.post("/api/v1/course/plan", json={})
    assert r.status_code == 400
    assert r.json()["code"] == 40000


def test_course_refresh_endpoint_ok():
    c = _client()
    r = c.post(
        "/api/v1/course/plan/refresh",
        json={"position": "大模型应用开发岗", "studentId": "s1"},
    )
    assert r.status_code == 200
    assert r.json()["code"] == 0


def test_supervision_check_endpoint_ok():
    c = _client()
    r = c.post("/api/v1/course/supervision/check")
    assert r.status_code == 200
    assert r.json()["code"] == 0
    assert isinstance(r.json()["data"], list)
    assert r.json()["data"][0]["studentId"] == "s1"


def test_course_catalog_and_purchased_endpoints():
    c = _client()
    r_cat = c.get("/api/v1/course/catalog")
    assert r_cat.status_code == 200
    assert r_cat.json()["data"]["items"][0]["courseId"] == "mbz_c1"

    r_owned = c.get("/api/v1/course/purchased", headers={"token": "valid-tok"})
    assert r_owned.status_code == 200
    assert r_owned.json()["data"]["source"] == "mbz"
    assert r_owned.json()["data"]["items"][0]["courseId"] == "mbz_owned"

    r_local = c.get("/api/v1/course/purchased?studentId=s1")
    assert r_local.status_code == 200
    assert r_local.json()["data"]["source"] == "local"
    assert r_local.json()["data"]["items"][0]["courseId"] == "local_c1"


def test_course_agent_endpoint_ok():
    c = _client()
    r = c.post(
        "/api/v1/course/agent",
        json={"message": "帮我规划大模型应用开发岗的学习计划", "studentId": "s1"},
    )
    assert r.status_code == 200
    data = r.json()["data"]
    assert data["agentName"] == "course_agent"
    assert "大模型应用开发岗" in data["reply"]
    assert data["toolCalls"][0]["tool"] == "course_assistant.generate_learning_plan"
