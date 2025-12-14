import json

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from api.main import create_app
from contexts.exam_grading.infrastructure.adapter import GradingAdapter
from contexts.learning_analytics.application.service import LearningAnalyticsService
from contexts.learning_analytics.domain.ports import AnswerRecord
from contexts.learning_analytics.interface.dependencies import (
    get_learning_analytics_service,
)
from contexts.sales_assistant.application.service import SalesChatService
from contexts.sales_assistant.domain.catalog import CourseInfo, SubjectNode
from contexts.sales_assistant.infrastructure.repository import (
    SalesConversationRepository,
    SalesRepository,
)
from contexts.sales_assistant.infrastructure.vip_report import StubVipReport
from contexts.sales_assistant.interface.dependencies import get_sales_chat_service
from contexts.self_practice.domain.ports import GradeResult, Question
from contexts.self_practice.infrastructure.repository import PracticeRepository
from contexts.teaching_assistant.infrastructure.local_retrieval import (
    LocalChunksRetrieval,
)
from shared.infrastructure.db.base import Base
import shared.infrastructure.db.models  # noqa: F401
from shared.infrastructure.db.models.business import ConversationMessage
from shared.infrastructure.db.session import get_session
from shared.infrastructure.llm.fake import FakeLLMAdapter
from shared.infrastructure.memory.in_memory import InMemoryStore


def _session():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    return Session(engine)


def test_sales_persists_conversation_messages_and_recovers_catalog():
    s = _session()

    class _FlakyCatalog:
        def __init__(self):
            self.calls = 0

        def get_subject_tree(self):
            self.calls += 1
            if self.calls == 1:
                raise RuntimeError("temporary outage")
            return [SubjectNode(id="ai", name="人工智能", parent_id=None, children=())]

        def get_courses(self, subject_id="", subject_parent_id=""):
            return [CourseInfo(id="c_all", title="全量测试课", description="d", price=0, lesson_num=1, duration=10, cover="")]

    class _EmptyKB:
        def search(self, q, top_k=4):
            return []

    catalog = _FlakyCatalog()
    svc = SalesChatService(
        FakeLLMAdapter(
            responses=[
                '{"intent": "direction_guide", "direction": "", "position": ""}',
                '{"intent": "direction_guide", "direction": "", "position": ""}',
            ]
        ),
        InMemoryStore(),
        SalesRepository(s),
        StubVipReport(),
        _EmptyKB(),
        catalog=catalog,
        conversation_record=SalesConversationRepository(s),
    )

    # 首次目录失败：降级 DEFAULT_SUBJECTS 但不锁定缓存
    r1 = svc.chat(None, "想学编程", "web", user_id="guest_1")
    assert "人工智能" in r1["reply"]
    assert svc._tree_cache is None

    # 第二次目录恢复：成功拉取并缓存
    r2 = svc.chat(r1["conversationId"], "再看看", "web", user_id="guest_1")
    assert svc._tree_cache is not None
    assert r2["conversationId"] == r1["conversationId"]

    # 会话消息持久化为 source="sales"
    rows = list(s.execute(select(ConversationMessage)).scalars().all())
    assert len(rows) == 4
    assert all(row.source == "sales" for row in rows)
    assert svc.list_conversations("guest_1")["total"] == 1
    assert svc.list_messages(r1["conversationId"])["total"] == 4
    assert svc.list_courses()[0]["courseId"] == "c_all"


def test_sales_conversation_and_courses_http_endpoints():
    s = _session()

    class _Cat:
        def get_subject_tree(self):
            return []

        def get_courses(self, subject_id="", subject_parent_id=""):
            return [CourseInfo(id="c100", title="AI全量课程", description="介绍", price=0, lesson_num=5, duration=600, cover="")]

    class _KB:
        def search(self, q, top_k=4):
            return []

    def override_session():
        yield s

    def override_sales():
        return SalesChatService(
            FakeLLMAdapter(responses=['{"intent": "direction_guide", "direction": "", "position": ""}']),
            InMemoryStore(),
            SalesRepository(s),
            StubVipReport(),
            _KB(),
            catalog=_Cat(),
            conversation_record=SalesConversationRepository(s),
        )

    app = create_app()
    app.dependency_overrides[get_session] = override_session
    app.dependency_overrides[get_sales_chat_service] = override_sales
    c = TestClient(app)

    chat_res = c.post("/api/v1/sales/chat", json={"message": "你好", "userId": "u1"})
    conv_id = chat_res.json()["data"]["conversationId"]

    assert c.get("/api/v1/sales/courses").json()["data"]["courses"][0]["courseId"] == "c100"
    assert c.get("/api/v1/sales/conversations", params={"userId": "u1"}).json()["data"]["total"] == 1
    assert c.get(f"/api/v1/sales/conversations/{conv_id}").json()["data"]["total"] == 2
    assert c.delete(f"/api/v1/sales/conversations/{conv_id}", params={"userId": "u1"}).json()["data"]["deleted"] == 2


def test_exam_grading_handles_fenced_json_and_rubric_hits():
    s = _session()

    class _SpyLLM:
        def __init__(self):
            self.messages = []

        def chat(self, messages):
            self.messages.append(messages)
            from shared.infrastructure.llm.port import LLMResult

            return LLMResult(
                content='```json\n{"is_correct": true, "score": 0.85, "feedback": "命中关键要点"}\n```'
            )

    spy = _SpyLLM()
    adapter = GradingAdapter(s, spy)
    q = Question(
        "q1",
        "v1",
        "short_answer",
        {"stem": "解释闭包"},
        {"points": ["内部函数", "外部作用域"]},
        "解析",
    )
    res = adapter.grade(q, {"text": "闭包是内部函数引用外部作用域的变量"})
    assert res.is_correct is True
    assert res.score == 0.85
    payload = json.loads(spy.messages[0][1]["content"])
    assert payload["rubric_hits"] == 2
    assert payload["rubric_total"] == 2


def test_local_chunks_retrieval_fallback(tmp_path):
    docs_dir = tmp_path / "docs"
    docs_dir.mkdir()
    (docs_dir / "python.md").write_text("# 第一章\n## 1.1 闭包\n闭包是引用了外部变量的函数。\n", encoding="utf-8")

    retrieval = LocalChunksRetrieval(chunks_file=tmp_path / "missing.jsonl", docs_dir=docs_dir)
    hits = retrieval.search("什么是闭包", top_k=3)
    assert len(hits) == 1
    assert "闭包" in hits[0].heading_path


def test_practice_repository_counts_in_progress_questions_and_batch_loads():
    s = _session()
    repo = PracticeRepository(s)
    repo.save_session("pr_1", "stu", ["v1"])
    repo.save_questions(
        "pr_1",
        [
            Question("q1", "v1", "multi_choice", {"stem": "s1", "options": ["A", "B", "C", "D"]}, {"correct": ["A"]}, "e1"),
            Question("q2", "v1", "short_answer", {"stem": "s2"}, {"points": ["p"]}, "e2"),
        ],
    )
    # 即使尚未提交（PracticeAnswer 为空），questionCount 也应准确返回 2
    sessions = repo.list_sessions("stu")
    assert sessions[0]["questionCount"] == 2

    repo.save_answers(
        "pr_1",
        "stu",
        [
            (Question("q1", "v1", "multi_choice", {}, {}, ""), {"selected": ["A"]}, GradeResult(True, 1.0, "ok")),
            (Question("q2", "v1", "short_answer", {}, {}, ""), {"text": "p"}, GradeResult(True, 1.0, "ok")),
        ],
    )
    detail = repo.get_practice_result("pr_1")
    assert detail is not None
    assert detail["summary"]["total"] == 2
    assert detail["results"][0]["explanation"] == "e1"


def test_learning_analytics_external_study_and_me_endpoint():
    s = _session()

    class _StubData:
        def enrolled_course_count(self, student_id):
            return 0

        def completed_video_count(self, student_id):
            return 1

        def enrolled_video_count(self, student_id):
            return 5

        def answer_records(self, student_id):
            return [AnswerRecord(course_id="c1", course_title="AI", is_correct=True)]

        def last_completed_at(self, student_id):
            return None

    class _StubExternal:
        def get_member_study_info(self, token=None):
            if token == "tok_member":
                return {"id": "2056989", "nickname": "孙老师-666", "dayStudyTime": 3600}
            return None

        def get_purchased_course_count(self, token=None):
            return 3 if token == "tok_member" else None

    def override_session():
        yield s

    def override_analytics():
        return LearningAnalyticsService(
            _StubData(), FakeLLMAdapter(), external=_StubExternal()
        )

    app = create_app()
    app.dependency_overrides[get_session] = override_session
    app.dependency_overrides[get_learning_analytics_service] = override_analytics
    c = TestClient(app)

    r = c.get("/api/v1/analytics/me", headers={"token": "tok_member"})
    assert r.status_code == 200
    data = r.json()["data"]
    assert data["profile"]["enrolledCourses"] == 3
    assert data["externalStudy"]["nickname"] == "孙老师-666"
