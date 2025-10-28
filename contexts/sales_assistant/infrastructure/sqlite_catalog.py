"""基于本地 SQLite（`catalog_subject` + `catalog_course`）的课程目录适配器。

按前端「全部课程」页的一级方向、二级子项目和完整课程清单落盘：
- 咨询阶段直接读取本地 SQLite，毫秒级响应且与前端分类名称严格一致；
- 当本地表为空时支持从外部平台 `MbCourseCatalog` 自动同步一次；
- 提供显式 `sync_from_remote()` 方法，供命令行或管理接口按需刷新。
"""

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from contexts.sales_assistant.domain.catalog import (
    DEFAULT_SUBJECTS,
    CourseInfo,
    SubjectNode,
)
from contexts.sales_assistant.domain.ports import CourseCatalogPort
from shared.infrastructure.db.base import utcnow
from shared.infrastructure.db.models.sync_cache import CatalogCourse, CatalogSubject
from shared.infrastructure.observability.logging import get_logger

logger = get_logger("sales_assistant.sqlite_catalog")

# 上游目录里混进来的三门空壳课：封面 403、平台上也点不进去，前端课程墙不展示，
# 同步时直接跳过，免得重新同步一次又把它们带回目录里。
DELISTED_COURSE_IDS: frozenset[str] = frozenset(
    {
        "1571788819375067138",  # Mybatis-plus技术精讲
        "1585545070953107457",  # JavaEE项目（孙老师版本）
        "1507211985778499586",  # 每章作业详解
    }
)

# 本地补充的三门模块课：只在已购列表里出现、上游公开目录查不到，
# 但前端「全部课程」里有（w39–w41），咨询目录也要对齐，不然客服答「有哪些算法课」会漏。
# course_id 用本地课程 id；学员真买了以后，已购记录里的真实 courseId 会在前端按标题对回 local.id。
LOCAL_EXTRA_COURSES: tuple[dict, ...] = (
    {
        "course_id": "pytorch",
        "title": "第二模块：Pytorch编程",
        "lesson_num": 30,
        "duration_seconds": 14400,
        "cover": "/art/wall/w39.jpg",
        "description": (
            "PyTorch 是当下深度学习工程里最主流的框架。本模块从张量这一基础数据结构讲起，"
            "把张量的创建、切片、广播与 GPU 搬移讲透，再进入自动求导（autograd）与计算图，"
            "最后用一个完整的小项目把数据加载、模型定义、损失与优化器、训练与验证的流程跑通。"
        ),
    },
    {
        "course_id": "deep-learning",
        "title": "第三模块：深度学习",
        "lesson_num": 37,
        "duration_seconds": 24480,
        "cover": "/art/wall/w40.jpg",
        "description": (
            "从感知机与反向传播讲起，逐层拆开神经网络为什么能拟合复杂函数。核心内容覆盖 CNN 的卷积、"
            "池化与感受野，序列建模里的 RNN、LSTM 与梯度消失问题，以及训练侧的学习率、正则化、"
            "BatchNorm 与常用调参套路。"
        ),
    },
    {
        "course_id": "nlp-theory",
        "title": "第四模块：NLP理论基础",
        "lesson_num": 19,
        "duration_seconds": 10440,
        "cover": "/art/wall/w41.jpg",
        "description": (
            "这一模块打的是自然语言处理的底子：文本预处理与分词、词袋与 TF-IDF、词向量的直觉与训练、"
            "语言模型从 n-gram 到神经网络的演进，以及分词、NER、词性标注这类序列标注任务的常见做法，"
            "最后落到注意力机制与 Transformer 的基本结构。"
        ),
    },
)

# 这三门都挂在「人工智能 · 大模型算法开发岗」下（与前端 courses.js 的归属一致）
LOCAL_EXTRA_DIRECTION = ("1934275035996008450", "人工智能")
LOCAL_EXTRA_SUBPROJECT = ("2114657205011783682", "大模型算法开发岗")


def sync_catalog_to_sqlite(session: Session, remote: CourseCatalogPort) -> dict[str, int]:
    """从外部平台拉取前端完整分类树 + 全部课程，并按前端分类/子项目名称写入 SQLite。"""
    tree = remote.get_subject_tree()
    all_courses = remote.get_courses("", "")

    # 1) 归属映射：先按一级方向标记，再按二级子项目细化（确保每门课对应准确的前端分类与子项目名）
    dir_map: dict[str, tuple[str, str]] = {}
    sub_map: dict[str, tuple[str, str]] = {}
    course_pool: dict[str, CourseInfo] = {
        c.id: c for c in all_courses if c.id and c.id not in DELISTED_COURSE_IDS
    }
    order_list: list[str] = [cid for cid in course_pool]

    for parent in tree:
        for c in remote.get_courses("", parent.id):
            if not c.id or c.id in DELISTED_COURSE_IDS:
                continue
            dir_map[c.id] = (parent.id, parent.name)
            if c.id not in course_pool:
                course_pool[c.id] = c
                order_list.append(c.id)
        for child in parent.children:
            for c in remote.get_courses(child.id, parent.id):
                if not c.id or c.id in DELISTED_COURSE_IDS:
                    continue
                dir_map[c.id] = (parent.id, parent.name)
                sub_map[c.id] = (child.id, child.name)
                if c.id not in course_pool:
                    course_pool[c.id] = c
                    order_list.append(c.id)

    now = utcnow()

    # 2) 全量刷新 catalog_subject 与 catalog_course，避免已下架旧记录残留
    session.execute(delete(CatalogSubject))
    session.execute(delete(CatalogCourse))

    subject_count = 0
    for p_idx, parent in enumerate(tree):
        session.add(
            CatalogSubject(
                subject_id=parent.id,
                parent_id=None,
                title=parent.name,
                level=1,
                sort_order=p_idx,
                synced_at=now,
            )
        )
        subject_count += 1
        for c_idx, child in enumerate(parent.children):
            session.add(
                CatalogSubject(
                    subject_id=child.id,
                    parent_id=parent.id,
                    title=child.name,
                    level=2,
                    sort_order=c_idx,
                    synced_at=now,
                )
            )
            subject_count += 1

    for idx, cid in enumerate(order_list):
        c = course_pool[cid]
        d_id, d_name = dir_map.get(cid, ("", ""))
        s_id, s_name = sub_map.get(cid, ("", ""))
        session.add(
            CatalogCourse(
                course_id=c.id,
                title=c.title,
                direction_id=d_id,
                direction_name=d_name,
                subproject_id=s_id,
                subproject_name=s_name,
                lesson_num=int(c.lesson_num or 0),
                duration_seconds=int(round(float(c.duration or 0))),
                price=float(c.price or 0),
                cover=c.cover or "",
                description=c.description or "",
                sort_order=idx,
                synced_at=now,
            )
        )

    # 3) 补上本地特有三门模块课（sort_order 用负数，排在各方向课程的最前面）
    total_extra = len(LOCAL_EXTRA_COURSES)
    for offset, extra in enumerate(LOCAL_EXTRA_COURSES):
        session.add(
            CatalogCourse(
                course_id=extra["course_id"],
                title=extra["title"],
                direction_id=LOCAL_EXTRA_DIRECTION[0],
                direction_name=LOCAL_EXTRA_DIRECTION[1],
                subproject_id=LOCAL_EXTRA_SUBPROJECT[0],
                subproject_name=LOCAL_EXTRA_SUBPROJECT[1],
                lesson_num=int(extra["lesson_num"]),
                duration_seconds=int(extra["duration_seconds"]),
                price=0.0,
                cover=extra["cover"],
                description=extra["description"],
                sort_order=offset - total_extra,
                synced_at=now,
            )
        )

    session.commit()
    logger.info(
        "sales.sqlite_catalog_synced",
        subjects=subject_count,
        courses=len(order_list),
    )
    return {"subjects": subject_count, "courses": len(order_list)}


class SqliteCourseCatalog:
    """读取本地 SQLite `catalog_subject` + `catalog_course` 的课程目录适配器。"""

    def __init__(
        self,
        session: Session,
        remote: CourseCatalogPort | None = None,
        auto_sync_if_empty: bool = True,
    ) -> None:
        self._session = session
        self._remote = remote
        self._auto_sync_if_empty = auto_sync_if_empty

    def _ensure_seeded(self) -> None:
        if not self._auto_sync_if_empty or self._remote is None:
            return
        count = self._session.scalar(select(func.count(CatalogCourse.course_id))) or 0
        if count > 0:
            return
        try:
            sync_catalog_to_sqlite(self._session, self._remote)
        except Exception:
            logger.warning("sales.sqlite_catalog_auto_sync_failed", exc_info=True)
            self._session.rollback()

    def sync(self) -> dict[str, int]:
        """显式触发从外部平台同步到 SQLite。"""
        if self._remote is None:
            return {"subjects": 0, "courses": 0}
        return sync_catalog_to_sqlite(self._session, self._remote)

    def get_subject_tree(self) -> list[SubjectNode]:
        """从本地 `catalog_subject` 读取一级/二级分类树（空表时自动同步或回退内置分类）。"""
        self._ensure_seeded()
        rows = list(
            self._session.scalars(
                select(CatalogSubject).order_by(
                    CatalogSubject.level.asc(), CatalogSubject.sort_order.asc()
                )
            )
        )
        if not rows:
            return list(DEFAULT_SUBJECTS)

        children_by_parent: dict[str, list[SubjectNode]] = {}
        parents: list[CatalogSubject] = []
        for row in rows:
            if row.level == 1 or not row.parent_id:
                parents.append(row)
            else:
                children_by_parent.setdefault(row.parent_id, []).append(
                    SubjectNode(
                        id=row.subject_id,
                        name=row.title,
                        parent_id=row.parent_id,
                    )
                )

        return [
            SubjectNode(
                id=p.subject_id,
                name=p.title,
                parent_id=None,
                children=tuple(children_by_parent.get(p.subject_id, ())),
            )
            for p in parents
        ]

    def get_courses(
        self, subject_id: str = "", subject_parent_id: str = ""
    ) -> list[CourseInfo]:
        """从本地 `catalog_course` 按全量 / 一级方向 / 二级子项目查询课程列表。"""
        self._ensure_seeded()
        stmt = select(CatalogCourse).order_by(CatalogCourse.sort_order.asc())
        if subject_id:
            stmt = stmt.where(CatalogCourse.subproject_id == subject_id)
        if subject_parent_id:
            stmt = stmt.where(CatalogCourse.direction_id == subject_parent_id)
        rows = list(self._session.scalars(stmt))
        return [self._to_course_info(r) for r in rows]

    def count_courses_by_subject(self) -> tuple[dict[str, int], dict[str, int]]:
        """单次 SQL 统计各一级方向与各二级子项目下的课程数量。"""
        self._ensure_seeded()
        dir_counts: dict[str, int] = {}
        sub_counts: dict[str, int] = {}
        rows = self._session.execute(
            select(
                CatalogCourse.direction_id,
                CatalogCourse.subproject_id,
                func.count(CatalogCourse.course_id),
            ).group_by(CatalogCourse.direction_id, CatalogCourse.subproject_id)
        ).all()
        for d_id, s_id, cnt in rows:
            n = int(cnt or 0)
            if d_id:
                dir_counts[d_id] = dir_counts.get(d_id, 0) + n
            if s_id:
                sub_counts[s_id] = sub_counts.get(s_id, 0) + n
        return dir_counts, sub_counts

    @staticmethod
    def _to_course_info(row: CatalogCourse) -> CourseInfo:
        return CourseInfo(
            id=row.course_id,
            title=row.title,
            description=row.description or "",
            price=float(row.price or 0),
            lesson_num=int(row.lesson_num or 0),
            duration=float(row.duration_seconds or 0),
            cover=row.cover or "",
        )
