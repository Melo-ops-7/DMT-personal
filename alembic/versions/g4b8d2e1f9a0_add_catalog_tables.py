"""add catalog_subject and catalog_course tables

Revision ID: g4b8d2e1f9a0
Revises: c3d4e5f6a7b8
Create Date: 2026-12-10 20:15:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "g4b8d2e1f9a0"
down_revision: Union[str, Sequence[str], None] = "c3d4e5f6a7b8"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create local SQLite/MySQL catalog_subject and catalog_course tables."""
    op.create_table(
        "catalog_subject",
        sa.Column("subject_id", sa.String(length=64), nullable=False),
        sa.Column("parent_id", sa.String(length=64), nullable=True),
        sa.Column("title", sa.String(length=128), nullable=False),
        sa.Column("level", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("synced_at", sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint("subject_id"),
    )
    op.create_index("ix_catalog_subject_parent_id", "catalog_subject", ["parent_id"], unique=False)

    op.create_table(
        "catalog_course",
        sa.Column("course_id", sa.String(length=64), nullable=False),
        sa.Column("title", sa.String(length=256), nullable=False),
        sa.Column("direction_id", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("direction_name", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("subproject_id", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("subproject_name", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("lesson_num", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("duration_seconds", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("price", sa.Numeric(precision=10, scale=2), nullable=False, server_default="0"),
        sa.Column("cover", sa.String(length=512), nullable=False, server_default=""),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("synced_at", sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint("course_id"),
    )
    op.create_index("ix_catalog_course_title", "catalog_course", ["title"], unique=False)
    op.create_index("ix_catalog_course_direction_id", "catalog_course", ["direction_id"], unique=False)
    op.create_index("ix_catalog_course_direction_name", "catalog_course", ["direction_name"], unique=False)
    op.create_index("ix_catalog_course_subproject_id", "catalog_course", ["subproject_id"], unique=False)
    op.create_index("ix_catalog_course_subproject_name", "catalog_course", ["subproject_name"], unique=False)


def downgrade() -> None:
    """Drop catalog_course and catalog_subject tables."""
    op.drop_index("ix_catalog_course_subproject_name", table_name="catalog_course")
    op.drop_index("ix_catalog_course_subproject_id", table_name="catalog_course")
    op.drop_index("ix_catalog_course_direction_name", table_name="catalog_course")
    op.drop_index("ix_catalog_course_direction_id", table_name="catalog_course")
    op.drop_index("ix_catalog_course_title", table_name="catalog_course")
    op.drop_table("catalog_course")
    op.drop_index("ix_catalog_subject_parent_id", table_name="catalog_subject")
    op.drop_table("catalog_subject")
