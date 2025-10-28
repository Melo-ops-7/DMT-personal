"""课程助手领域端口（Port）。"""

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from contexts.course_assistant.domain.path import PathStep


@dataclass(frozen=True)
class StudentProfile:
    """学员学历与专业画像（用于判定零基础/有基础）。"""

    education: str | None = None
    major: str | None = None


class PathKnowledgePort(Protocol):
    """岗位→课程序列知识库端口。"""

    def get_path(self, position: str) -> list[PathStep]: ...


class ProgressPort(Protocol):
    """学员学习进度与课程信息端口。"""

    def get_profile(self, student_id: str) -> StudentProfile | None: ...

    def completed_course_ids(self, student_id: str) -> set[str]: ...

    def enrolled_student_ids(self) -> list[str]: ...

    def last_completed_at(self, student_id: str) -> datetime | None: ...

    def get_course_title(self, course_id: str) -> str | None: ...


class MessageChannelPort(Protocol):
    """督学消息触达通道端口（短信/微信等）。"""

    def send(self, student_id: str, content: str) -> str: ...


class ExternalCoursePort(Protocol):
    """外部课程与已购课程查询端口（对接 mbz-edu.cn）。"""

    def list_front_courses(
        self,
        subject_id: str = "",
        subject_parent_id: str = "",
        page: int = 1,
        limit: int = 12,
    ) -> dict: ...

    def list_purchased_courses(
        self, token: str | None = None, page: int = 1, limit: int = 8
    ) -> list[dict]: ...

    def get_member_info(self, token: str | None = None) -> dict | None: ...
