from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from contexts.sales_assistant.domain.catalog import CourseInfo, SubjectNode
from contexts.sales_assistant.infrastructure.sqlite_catalog import (
    SqliteCourseCatalog,
    sync_catalog_to_sqlite,
)
from shared.infrastructure.db.base import Base
import shared.infrastructure.db.models  # noqa: F401


class _StubRemoteCatalog:
    def __init__(self):
        self._tree = [
            SubjectNode(
                id="ai_id",
                name="人工智能",
                parent_id=None,
                children=(
                    SubjectNode(id="algo_id", name="大模型算法开发岗", parent_id="ai_id"),
                    SubjectNode(id="app_id", name="大模型应用开发岗", parent_id="ai_id"),
                ),
            ),
            SubjectNode(
                id="fe_id",
                name="前端开发",
                parent_id=None,
                children=(SubjectNode(id="js_id", name="JavaScript", parent_id="fe_id"),),
            ),
        ]
        self._by_key = {
            ("", ""): [
                CourseInfo("c1", "大模型工程化落地算法引擎", "大模型实战", 0.0, 20, 7200.0, ""),
                CourseInfo("c2", "AI全栈班", "全栈实战", 0.0, 30, 10800.0, ""),
                CourseInfo("c3", "JavaScript其他框架", "前端框架", 0.0, 12, 3600.0, ""),
            ],
            ("", "ai_id"): [
                CourseInfo("c1", "大模型工程化落地算法引擎", "大模型实战", 0.0, 20, 7200.0, ""),
                CourseInfo("c2", "AI全栈班", "全栈实战", 0.0, 30, 10800.0, ""),
            ],
            ("algo_id", "ai_id"): [
                CourseInfo("c1", "大模型工程化落地算法引擎", "大模型实战", 0.0, 20, 7200.0, ""),
            ],
            ("app_id", "ai_id"): [],
            ("", "fe_id"): [
                CourseInfo("c3", "JavaScript其他框架", "前端框架", 0.0, 12, 3600.0, ""),
            ],
            ("js_id", "fe_id"): [
                CourseInfo("c3", "JavaScript其他框架", "前端框架", 0.0, 12, 3600.0, ""),
            ],
        }

    def get_subject_tree(self):
        return self._tree

    def get_courses(self, subject_id: str = "", subject_parent_id: str = ""):
        return list(self._by_key.get((subject_id, subject_parent_id), []))


def _mem_session() -> Session:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    return Session(engine)


def test_sqlite_catalog_sync_and_queries():
    session = _mem_session()
    remote = _StubRemoteCatalog()
    summary = sync_catalog_to_sqlite(session, remote)
    assert summary == {"subjects": 5, "courses": 3}

    catalog = SqliteCourseCatalog(session=session, remote=None, auto_sync_if_empty=False)
    tree = catalog.get_subject_tree()
    assert [n.name for n in tree] == ["人工智能", "前端开发"]
    assert [c.name for c in tree[0].children] == ["大模型算法开发岗", "大模型应用开发岗"]

    # 全量 / 一级 / 二级均直接读本地 SQLite
    assert len(catalog.get_courses("", "")) == 3
    assert [c.id for c in catalog.get_courses("", "ai_id")] == ["c1", "c2"]
    assert [c.id for c in catalog.get_courses("algo_id", "ai_id")] == ["c1"]
    assert [c.id for c in catalog.get_courses("js_id", "fe_id")] == ["c3"]
