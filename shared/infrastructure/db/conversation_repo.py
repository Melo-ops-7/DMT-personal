"""会话消息通用持久化仓储（基于 `conversation_message` 表，按 `source` 隔离）。

供 `teaching_assistant`（source="teaching"）与 `sales_assistant`（source="sales"）共享，
消除重复的分页/分组/删除 SQLAlchemy 查询逻辑。
"""

import uuid

from sqlalchemy import and_, delete, func, select
from sqlalchemy.orm import Session

from shared.infrastructure.db.models.business import ConversationMessage


class ConversationMessageRepository:
    """通用会话消息仓储：绑定一个 SQLAlchemy Session 与固定来源标识 `source`。"""

    def __init__(self, session: Session, source: str) -> None:
        self._session = session
        self._source = source

    def record_exchange(
        self,
        conversation_id: str,
        user_id: str | None,
        question: str,
        reply: str,
        sources: list[dict] | None = None,
        context: dict | None = None,
    ) -> None:
        """记录一轮问答：用户问题 + 助手回复各一条（含可选意向方向/岗位上下文），内部 commit。"""
        self._session.add(
            ConversationMessage(
                message_id="msg_" + uuid.uuid4().hex[:12],
                conversation_id=conversation_id,
                user_id=user_id,
                role="user",
                message=question,
                sources=None,
                context=context,
                source=self._source,
            )
        )
        self._session.add(
            ConversationMessage(
                message_id="msg_" + uuid.uuid4().hex[:12],
                conversation_id=conversation_id,
                user_id=user_id,
                role="assistant",
                message=reply,
                sources=sources if sources is not None else [],
                context=context,
                source=self._source,
            )
        )
        self._session.commit()

    def list_conversations(
        self, user_id: str | None = None, limit: int = 10, offset: int = 0
    ) -> dict:
        """分页返回会话列表：按每会话最后消息 id 倒序。"""
        conditions = [ConversationMessage.source == self._source]
        if user_id is not None:
            conditions.append(ConversationMessage.user_id == user_id)
        base = and_(*conditions)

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
        title_stmt = (
            select(ConversationMessage.conversation_id, ConversationMessage.message)
            .where(
                ConversationMessage.source == self._source,
                ConversationMessage.conversation_id.in_(conv_ids),
                ConversationMessage.role == "user",
            )
            .order_by(ConversationMessage.id.asc())
        )
        for conv_id, msg in self._session.execute(title_stmt).all():
            first_user.setdefault(conv_id, msg)

        last_stmt = select(
            ConversationMessage.id,
            ConversationMessage.message,
            ConversationMessage.context,
            ConversationMessage.created_at,
        ).where(ConversationMessage.id.in_(last_ids))
        last_by_id = {row.id: row for row in self._session.execute(last_stmt).all()}

        items = []
        for r in page_rows:
            last = last_by_id.get(r.last_id)
            ctx = last.context if last and isinstance(last.context, dict) else None
            item = {
                "conversationId": r.conversation_id,
                "title": (first_user.get(r.conversation_id) or "")[:50],
                "lastMessage": (last.message if last else "")[:50],
                "messageCount": r.message_count,
                "updatedAt": (
                    last.created_at.isoformat() if last and last.created_at else None
                ),
            }
            if ctx is not None:
                item["context"] = ctx
            items.append(item)
        return {"items": items, "total": total}

    def list_messages(
        self, conversation_id: str, limit: int = 50, offset: int = 0
    ) -> dict:
        """分页返回某个会话的消息：倒序取最新一页后转正序。"""
        base = and_(
            ConversationMessage.source == self._source,
            ConversationMessage.conversation_id == conversation_id,
        )
        total = self._session.execute(
            select(func.count(ConversationMessage.id)).where(base)
        ).scalar_one()

        stmt = (
            select(ConversationMessage)
            .where(base)
            .order_by(ConversationMessage.id.desc())
            .limit(limit)
            .offset(offset)
        )
        rows = list(self._session.execute(stmt).scalars().all())
        rows.reverse()
        items = []
        for r in rows:
            entry = {
                "role": r.role,
                "content": r.message,
                "sources": r.sources,
                "createdAt": r.created_at.isoformat() if r.created_at else None,
            }
            if r.context is not None:
                entry["context"] = r.context
            items.append(entry)
        return {"items": items, "total": total}

    def delete_conversation(
        self, conversation_id: str, user_id: str | None = None
    ) -> int:
        """删除某个会话的全部消息（限定 source；若传 user_id 则同步校验归属）。"""
        conditions = [
            ConversationMessage.conversation_id == conversation_id,
            ConversationMessage.source == self._source,
        ]
        if user_id is not None:
            conditions.append(ConversationMessage.user_id == user_id)
        stmt = delete(ConversationMessage).where(and_(*conditions))
        result = self._session.execute(stmt)
        self._session.commit()
        return result.rowcount
