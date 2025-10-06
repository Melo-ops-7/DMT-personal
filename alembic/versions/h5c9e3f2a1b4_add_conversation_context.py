"""add context column to conversation_message

Revision ID: h5c9e3f2a1b4
Revises: g4b8d2e1f9a0
Create Date: 2026-12-10 21:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "h5c9e3f2a1b4"
down_revision: Union[str, Sequence[str], None] = "g4b8d2e1f9a0"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add nullable JSON context column to conversation_message."""
    op.add_column("conversation_message", sa.Column("context", sa.JSON(), nullable=True))


def downgrade() -> None:
    """Drop context column from conversation_message."""
    op.drop_column("conversation_message", "context")
