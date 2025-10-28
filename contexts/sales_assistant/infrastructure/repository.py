"""销售助手的持久化仓储。

实现线索（Lead）落库与销售对话记录（ConversationMessage, source="sales"）持久化。
"""

import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from shared.infrastructure.db.conversation_repo import ConversationMessageRepository
from shared.infrastructure.db.models.business import Lead


class SalesRepository:
    """销售数据仓储：负责线索的写入与查询。"""

    def __init__(self, session: Session):
        self._session = session

    def save_lead(
        self,
        contact: str,
        direction: str,
        position: str | None,
        remark: str | None,
        source: str,
        student_id: str | None = None,
    ) -> Lead:
        """保存一条留资线索并返回（内部生成 lead_id 并 commit）。"""
        lead = Lead(
            lead_id="lead_" + uuid.uuid4().hex[:12],
            student_id=student_id,
            contact=contact,
            direction=direction,
            position=position,
            remark=remark,
            source=source,
        )
        self._session.add(lead)
        self._session.commit()
        return lead

    def list_leads(self, limit: int = 50, offset: int = 0) -> dict:
        """分页查询已收集的意向客户线索（按创建时间倒序）。"""
        total = self._session.scalar(select(func.count(Lead.lead_id))) or 0
        rows = list(
            self._session.scalars(
                select(Lead)
                .order_by(Lead.created_at.desc())
                .limit(limit)
                .offset(offset)
            )
        )
        items = [
            {
                "leadId": r.lead_id,
                "studentId": r.student_id,
                "contact": r.contact,
                "direction": r.direction,
                "position": r.position,
                "remark": r.remark,
                "source": r.source,
                "vipReported": bool(r.vip_reported),
                "createdAt": r.created_at.isoformat() if r.created_at else None,
            }
            for r in rows
        ]
        return {"items": items, "total": int(total)}


class SalesConversationRepository(ConversationMessageRepository):
    """销售助手会话记录仓储（固定 source='sales'）。"""

    def __init__(self, session: Session) -> None:
        super().__init__(session, source="sales")
