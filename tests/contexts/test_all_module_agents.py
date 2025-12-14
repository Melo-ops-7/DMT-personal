from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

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
from shared.infrastructure.agent.base import AgentRegistry, AgentRequest
from shared.infrastructure.db.base import Base
import shared.infrastructure.db.models  # noqa: F401
from shared.infrastructure.llm.fake import FakeLLMAdapter
from shared.infrastructure.memory.in_memory import InMemoryStore
from shared.infrastructure.tool_registry.registry import ToolRegistry


class _StubSalesKB:
    def search(self, question: str, top_k: int = 4):
        return []


class _StubTeachingRetrieval:
    def search(self, question: str, top_k: int):
        return [
            RetrievedChunk(
                chunk_id="c1",
                document_name="Python基础.md",
                chapter="第1章",
                heading_path="第1章 > 1.1 函数",
                text="函数用 def 定义。",
                score=0.9,
            )
        ]


def _session():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    return Session(engine)


def test_every_module_has_working_agent_and_registered_tools():
    s = _session()
    tool_reg = ToolRegistry()
    agent_reg = AgentRegistry()

    sales_agent = SalesAgent(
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
    teaching_agent = TeachingAgent(
        TeachingAssistantService(
            FakeLLMAdapter(responses=["函数使用 def 关键字定义。"]),
            _StubTeachingRetrieval(),
            ConversationRepository(s),
        ),
        registry=tool_reg,
    )
    course_agent = CourseAgent(
        FakeLLMAdapter(),
        CourseAssistantService(
            FakeLLMAdapter(responses=["学习路线建议"]),
            InMemoryPathKnowledge(),
            CourseRepository(s),
        ),
        SupervisionService(CourseRepository(s), StubMessageChannel()),
        registry=tool_reg,
    )
    qgen_adapter = QuestionGenerationAdapter(
        s,
        FakeLLMAdapter(
            responses=[
                '[{"content": {"stem": "选择", "options": ["A", "B", "C", "D"]}, "reference_answer": {"correct": ["A"]}, "explanation": "解析"}]',
                '[{"content": {"stem": "简答"}, "reference_answer": {"points": ["要点"]}, "explanation": "解析"}]',
                '[{"content": {"scenario": "场景", "task": "任务"}, "reference_answer": {"points": ["要点"]}, "explanation": "解析"}]',
            ]
        ),
    )
    qgen_agent = ExamPaperGenerationAgent(qgen_adapter, registry=tool_reg)
    grading_adapter = GradingAdapter(
        s,
        FakeLLMAdapter(responses=['{"is_correct": true, "score": 0.9, "feedback": "回答准确"}']),
    )
    grading_agent = ExamGradingAgent(grading_adapter, registry=tool_reg)
    practice_agent = SelfPracticeAgent(
        PracticeService(qgen_adapter, grading_adapter, PracticeRepository(s)),
        registry=tool_reg,
    )
    analytics_agent = LearningAnalyticsAgent(
        LearningAnalyticsService(
            LearningRepository(s), FakeLLMAdapter(responses=["学情良好"])
        ),
        FakeLLMAdapter(responses=["整体学习节奏稳定。"]),
        registry=tool_reg,
    )

    all_domain_agents = [
        sales_agent,
        teaching_agent,
        course_agent,
        practice_agent,
        qgen_agent,
        grading_agent,
        analytics_agent,
    ]
    for ag in all_domain_agents:
        agent_reg.register(ag)
        assert ag.list_tools() != []

    orch = OrchestratorAgent(
        llm=FakeLLMAdapter(responses=['{"context": "sales_assistant"}']),
        agent_registry=agent_reg,
        tool_registry=tool_reg,
    )
    assert orch.list_tools() != []

    assert sales_agent.handle(AgentRequest(message="想学编程")).agent_name == "sales_agent"
    assert teaching_agent.handle(AgentRequest(message="函数怎么定义")).sources[0]["sourceRef"] == "1.1 函数"
    assert "大模型应用开发岗" in course_agent.handle(AgentRequest(message="规划大模型应用开发岗学习计划")).reply
    assert practice_agent.handle(AgentRequest(message="查看我的练习历史", user_id="s1")).agent_name == "self_practice_agent"
    assert len(qgen_agent.handle(AgentRequest(message="# 课程内容\n函数定义")).data["questions"]) >= 1
    assert (
        grading_agent.handle(
            AgentRequest(
                message="批改",
                metadata={
                    "question": {
                        "questionId": "q1",
                        "questionType": "multi_choice",
                        "content": {"stem": "s", "options": ["A", "B", "C", "D"]},
                        "referenceAnswer": {"correct": ["A"]},
                    },
                    "answerContent": {"selected": ["A"]},
                },
            )
        ).data["is_correct"]
        is True
    )
    assert "整体学习节奏稳定" in analytics_agent.handle(AgentRequest(message="分析我的学情", user_id="s1")).reply

    # Orchestrator 路由到不同上下文
    routed_sales = orch.handle(AgentRequest(message="想学编程"))
    assert routed_sales.data["routedTo"]["context"] == "sales_assistant"

    routed_course = orch.handle(AgentRequest(message="制定大模型应用开发岗学习计划"))
    assert routed_course.data["routedTo"]["context"] == "course_assistant"
