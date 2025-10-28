"""课程助手依赖装配（组合根）。"""

from fastapi import Depends
from sqlalchemy.orm import Session

from contexts.course_assistant.application.agent import CourseAgent
from contexts.course_assistant.application.service import (
    CourseAssistantService,
    SupervisionService,
)
from contexts.course_assistant.infrastructure.external_catalog import (
    MbzExternalCourseAdapter,
)
from contexts.course_assistant.infrastructure.message_channel import StubMessageChannel
from contexts.course_assistant.infrastructure.path_knowledge import InMemoryPathKnowledge
from contexts.course_assistant.infrastructure.repository import CourseRepository
from shared.infrastructure.config import get_settings
from shared.infrastructure.db.session import get_session
from shared.infrastructure.external.mbz_client import get_mbz_client
from shared.infrastructure.llm.factory import get_llm

_path_knowledge = InMemoryPathKnowledge()
_message_channel = StubMessageChannel()


def get_course_assistant_service(
    session: Session = Depends(get_session),
) -> CourseAssistantService:
    settings = get_settings()
    return CourseAssistantService(
        llm=get_llm(settings),
        path_knowledge=_path_knowledge,
        progress=CourseRepository(session),
        external_courses=MbzExternalCourseAdapter(get_mbz_client(settings)),
    )


def get_supervision_service(
    session: Session = Depends(get_session),
) -> SupervisionService:
    return SupervisionService(
        progress=CourseRepository(session),
        message_channel=_message_channel,
    )


def get_course_agent(
    course_service: CourseAssistantService = Depends(get_course_assistant_service),
    supervision_service: SupervisionService = Depends(get_supervision_service),
) -> CourseAgent:
    return CourseAgent(
        llm=get_llm(get_settings()),
        course_service=course_service,
        supervision_service=supervision_service,
    )
