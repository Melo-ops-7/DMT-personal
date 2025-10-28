"""智能助教会话记录仓储（实现 `ConversationRecordPort`）。

复用 `shared.infrastructure.db.conversation_repo.ConversationMessageRepository`，
固定 `source == "teaching"` 并保持用户隔离语义。
"""

from sqlalchemy import and_, delete, func, select
from sqlalchemy.orm import Session

from shared.infrastructure.db.conversation_repo import ConversationMessageRepository
from shared.infrastructure.db.models.business import ConversationMessage


class ConversationRepository(ConversationMessageRepository):
    """助教会话消息持久化仓储（固定 source='teaching'）。"""

    def __init__(self, session: Session):
        super().__init__(session, source="teaching")

    def list_conversations(
        self, user_id: str | None, limit: int = 10, offset: int = 0
    ) -> dict:
        """分页返回会话列表（助教侧按 `user_id == user_id` 精确隔离，含 user_id=None）。"""
        base = and_(
            ConversationMessage.source == "teaching",
            ConversationMessage.user_id == user_id,
        )
        page_stmt = (
            select(
                ConversationMessage.conversation_id.label("conversation_id"),
                func.max(ConversationMessage.id).label("last_id"),
                func.count(ConversationMessage.id).label("message_count"),
            )
            .where(base)
            .group_by(ConversationMessage.conversation_id)
            .order_by(func.max(ConversationMessage.id).desc())
            .limit(limit)
            .offset(offset)
        )
        page_rows = list(self._session.execute(page_stmt).all())
        total = self._session.execute(
            select(func.count(func.distinct(ConversationMessage.conversation_id))).where(base)
        ).scalar_one()
        if not page_rows:
            return {"items": [], "total": total}

        conv_ids = [r.conversation_id for r in page_rows]
        last_ids = [r.last_id for r in page_rows]
        first_user: dict[str, str] = {}
        for conv_id, msg in self._session.execute(
            select(ConversationMessage.conversation_id, ConversationMessage.message)
            .where(
                ConversationMessage.source == "teaching",
                ConversationMessage.conversation_id.in_(conv_ids),
                ConversationMessage.role == "user",
            )
            .order_by(ConversationMessage.id.asc())
        ).all():
            first_user.setdefault(conv_id, msg)

        last_by_id = {
            row.id: row
            for row in self._session.execute(
                select(
                    ConversationMessage.id,
                    ConversationMessage.message,
                    ConversationMessage.created_at,
                ).where(ConversationMessage.id.in_(last_ids))
            ).all()
        }

        items = [
            {
                "conversationId": r.conversation_id,
                "title": (first_user.get(r.conversation_id) or "")[:50],
                "lastMessage": (
                    last_by_id[r.last_id].message if r.last_id in last_by_id else ""
                )[:50],
                "messageCount": r.message_count,
                "updatedAt": (
                    last_by_id[r.last_id].created_at.isoformat()
                    if r.last_id in last_by_id and last_by_id[r.last_id].created_at
                    else None
                ),
            }
            for r in page_rows
        ]
        return {"items": items, "total": total}

    def delete_conversation(self, conversation_id: str, user_id: str | None) -> int:
        """删除某个会话的全部消息（按会话 + 用户 + 来源三重限定）。"""
        stmt = delete(ConversationMessage).where(
            ConversationMessage.conversation_id == conversation_id,
            ConversationMessage.user_id == user_id,
            ConversationMessage.source == "teaching",
        )
        result = self._session.execute(stmt)
        self._session.commit()
        return result.rowcount
