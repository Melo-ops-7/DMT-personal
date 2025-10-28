"""学习路径与计划领域模型。"""

from dataclasses import dataclass, field


@dataclass(frozen=True)
class PathStep:
    """岗位路径中的单个课程步骤。"""

    course_id: str
    chapter_ids: list[str]
    is_foundation: bool = False


@dataclass(frozen=True)
class PlanItem:
    """生成给学员的单步学习计划项。"""

    course_id: str
    chapter_ids: list[str]
    title: str
    content: str


@dataclass
class LearningPlan:
    """个性化学习计划聚合。"""

    position: str
    student_id: str | None
    items: list[PlanItem] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "position": self.position,
            "studentId": self.student_id,
            "items": [
                {
                    "courseId": item.course_id,
                    "chapterIds": list(item.chapter_ids),
                    "title": item.title,
                    "content": item.content,
                }
                for item in self.items
            ],
        }
