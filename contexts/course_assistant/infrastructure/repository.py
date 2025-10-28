"""课程助手只读数据仓储（实现 `ProgressPort`）。"""

from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from contexts.course_assistant.domain.ports import StudentProfile
from shared.infrastructure.db.models.sync_cache import (
    Chapter,
    Course,
    Student,
    StudentCourse,
    StudentVideoProgress,
)


class CourseRepository:
    """读同步缓存表获取学员画像、已完成课程与督学进度。"""

    def __init__(self, session: Session) -> None:
        self._session = session

    def get_profile(self, student_id: str) -> StudentProfile | None:
        student = self._session.get(Student, student_id)
        if student is None:
            return None
        return StudentProfile(education=student.education, major=student.major)

    def completed_course_ids(self, student_id: str) -> set[str]:
        stmt = (
            select(Chapter.course_id)
            .join(StudentVideoProgress, StudentVideoProgress.chapter_id == Chapter.chapter_id)
            .where(
                StudentVideoProgress.student_id == student_id,
                StudentVideoProgress.completed_at.isnot(None),
            )
            .distinct()
        )
        rows = self._session.scalars(stmt).all()
        return {cid for cid in rows if cid}

    def enrolled_student_ids(self) -> list[str]:
        stmt = select(StudentCourse.student_id).distinct()
        rows = self._session.scalars(stmt).all()
        return [sid for sid in rows if sid]

    def last_completed_at(self, student_id: str) -> datetime | None:
        stmt = select(func.max(StudentVideoProgress.completed_at)).where(
            StudentVideoProgress.student_id == student_id
        )
        return self._session.execute(stmt).scalar_one_or_none()

    def get_course_title(self, course_id: str) -> str | None:
        course = self._session.get(Course, course_id)
        return course.name if course else None

    def list_enrolled_courses(self, student_id: str) -> list[dict]:
        """从本地同步缓存兜底查询学员已购课程。"""
        stmt = (
            select(Course)
            .join(StudentCourse, StudentCourse.course_id == Course.course_id)
            .where(StudentCourse.student_id == student_id)
        )
        courses = self._session.scalars(stmt).all()
        return [
            {
                "courseId": c.course_id,
                "title": c.name,
                "description": c.highlights or "",
                "price": float(c.price) if c.price is not None else 0.0,
                "lessonNum": 0,
                "duration": float((c.duration_hours or 0) * 3600),
                "cover": "",
            }
            for c in courses
        ]
