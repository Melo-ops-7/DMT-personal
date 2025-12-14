import json

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from api.main import create_app
from contexts.course_assistant.application.agent import CourseAgent
from contexts.course_assistant.application.service import (
    CourseAssistantService,
    SupervisionService,
)
from contexts.course_assistant.infrastructure.message_channel import StubMessageChannel
from contexts.course_assistant.infrastructure.path_knowledge import InMemoryPathKnowledge
from contexts.course_assistant.infrastructure.repository import CourseRepository
from contexts.exam_grading.infrastructure.adapter import GradingAdapter
from contexts.exam_grading.infrastructure.agent import ExamGradingAgent
from contexts.exam_paper_generation.infrastructure.adapter import (
    QuestionGenerationAdapter,
)
from contexts.exam_paper_generation.infrastructure.agent import ExamPaperGenerationAgent
from contexts.learning_analytics.application.agent import LearningAnalyticsAgent
from contexts.learning_analytics.application.service import LearningAnalyticsService
from contexts.learning_analytics.infrastructure.repository import LearningRepository
from contexts.sales_assistant.application.agent import SalesAgent
from contexts.sales_assistant.application.service import SalesChatService
from contexts.sales_assistant.infrastructure.repository import (
    SalesConversationRepository,
    SalesRepository,
)
from contexts.sales_assistant.infrastructure.vip_report import StubVipReport
from contexts.self_practice.application.agent import SelfPracticeAgent
from contexts.self_practice.application.service import PracticeService
from contexts.self_practice.infrastructure.repository import PracticeRepository
from contexts.teaching_assistant.application.agent import TeachingAgent
from contexts.teaching_assistant.application.service import TeachingAssistantService
from contexts.teaching_assistant.domain.chunks import RetrievedChunk
from contexts.teaching_assistant.infrastructure.conversation_repository import (
    ConversationRepository,
)
from orchestrator.agent import OrchestratorAgent
from orchestrator.interface.dependencies import get_orchestrator_agent
from shared.infrastructure.agent.base import AgentRegistry
from shared.infrastructure.db.base import Base
import shared.infrastructure.db.models  # noqa: F401
from shared.infrastructure.db.session import get_session
from shared.infrastructure.llm.fake import FakeLLMAdapter
from shared.infrastructure.memory.in_memory import InMemoryStore
from shared.infrastructure.tool_registry.registry import get_tool_registry


class _StubSalesKB:
    def search(self, question: str, top_k: int = 4):
        return []


class _StubTeachingRetrieval:
    def search(self, question: str, top_k: int):
        return [
            RetrievedChunk(
                chunk_id="c1",
                document_name="课件.md",
                chapter="第2章",
                heading_path="第2章 > 2.1 循环",
                text="for 循环用于遍历序列",
                score=0.9,
            )
        ]


def _client():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    s = Session(engine)

    def override_session():
        yield s

    def override_orchestrator():
        tool_reg = get_tool_registry()
        reg = AgentRegistry()
        reg.register(
            SalesAgent(
                SalesChatService(
                    FakeLLMAdapter(responses=['{"intent": "direction_guide", "direction": "", "position": ""}']),
                    InMemoryStore(),
                    SalesRepository(s),
                    StubVipReport(),
                    _StubSalesKB(),
                    conversation_record=SalesConversationRepository(s),
                ),
                registry=tool_reg,
            )
        )
        reg.register(
            TeachingAgent(
                TeachingAssistantService(
                    FakeLLMAdapter(responses=["for 循环用于遍历序列。"]),
                    _StubTeachingRetrieval(),
                    ConversationRepository(s),
                ),
                registry=tool_reg,
            )
        )
        reg.register(
            CourseAgent(
                FakeLLMAdapter(),
                CourseAssistantService(
                    FakeLLMAdapter(responses=["先打牢基础"]),
                    InMemoryPathKnowledge(),
                    CourseRepository(s),
                ),
                SupervisionService(CourseRepository(s), StubMessageChannel()),
                registry=tool_reg,
            )
        )
        qgen = QuestionGenerationAdapter(s, FakeLLMAdapter(responses=["[]"]))
        grader = GradingAdapter(s, FakeLLMAdapter())
        reg.register(SelfPracticeAgent(PracticeService(qgen, grader, PracticeRepository(s)), registry=tool_reg))
        reg.register(ExamPaperGenerationAgent(qgen, registry=tool_reg))
        reg.register(ExamGradingAgent(grader, registry=tool_reg))
        reg.register(
            LearningAnalyticsAgent(
                LearningAnalyticsService(LearningRepository(s), FakeLLMAdapter()),
                FakeLLMAdapter(responses=["学情正常"]),
                registry=tool_reg,
            )
        )
        return OrchestratorAgent(
            llm=FakeLLMAdapter(responses=['{"context": "teaching_assistant"}']),
            agent_registry=reg,
            tool_registry=tool_reg,
        )

    app = create_app()
    app.dependency_overrides[get_session] = override_session
    app.dependency_overrides[get_orchestrator_agent] = override_orchestrator
    return TestClient(app)


def test_list_agents_and_tools():
    c = _client()
    r = c.get("/api/v1/agent/list")
    assert r.status_code == 200
    data = r.json()["data"]
    assert data["orchestrator"]["name"] == "orchestrator_agent"
    contexts = {a["context"] for a in data["agents"]}
    assert contexts == {
        "sales_assistant",
        "teaching_assistant",
        "course_assistant",
        "self_practice",
        "exam_paper_generation",
        "exam_grading",
        "learning_analytics",
    }

    r_tools = c.get("/api/v1/agent/tools")
    assert r_tools.status_code == 200
    assert len(r_tools.json()["data"]["tools"]) >= 10


def test_orchestrator_routes_across_modules():
    c = _client()

    r_sales = c.post("/api/v1/agent/chat", json={"message": "我想咨询报名和学费"})
    assert r_sales.status_code == 200
    assert r_sales.json()["data"]["data"]["routedTo"]["context"] == "sales_assistant"

    r_teaching = c.post("/api/v1/agent/chat", json={"message": "请问课件里的循环是什么原理"})
    assert r_teaching.status_code == 200
    assert r_teaching.json()["data"]["data"]["routedTo"]["context"] == "teaching_assistant"
    assert r_teaching.json()["data"]["sources"][0]["sourceRef"] == "2.1 循环"

    r_explicit = c.post(
        "/api/v1/agent/chat",
        json={"message": "随便看看", "userId": "s1", "targetContext": "learning_analytics"},
    )
    assert r_explicit.status_code == 200
    assert r_explicit.json()["data"]["data"]["routedTo"]["context"] == "learning_analytics"


def test_orchestrator_stream_endpoint():
    c = _client()
    r = c.post(
        "/api/v1/agent/chat/stream",
        json={"message": "课件循环怎么理解", "userId": "s1"},
    )
    assert r.status_code == 200
    events = [json.loads(ln[6:]) for ln in r.text.split("\n") if ln.startswith("data: ")]
    assert events[0]["type"] == "meta"
    assert events[0]["routedTo"]["context"] == "teaching_assistant"
    assert events[-1]["type"] == "done"
