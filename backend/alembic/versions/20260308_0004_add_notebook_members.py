"""add notebook members and roles

Revision ID: 20260308_0004
Revises: 20260308_0003
Create Date: 2026-03-08 04:30:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "20260308_0004"
down_revision: Union[str, None] = "20260308_0003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


notebook_role_enum = sa.Enum("owner", "editor", "viewer", name="notebookrole", native_enum=False)


def upgrade() -> None:
    op.create_table(
        "notebook_members",
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("notebook_id", sa.Integer(), nullable=False),
        sa.Column("role", notebook_role_enum, server_default="viewer", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["notebook_id"], ["notebooks.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("user_id", "notebook_id"),
    )
    op.create_index(op.f("ix_notebook_members_user_id"), "notebook_members", ["user_id"], unique=False)
    op.create_index(op.f("ix_notebook_members_notebook_id"), "notebook_members", ["notebook_id"], unique=False)

    # Backfill notebook owners to keep legacy notebooks accessible after introducing membership checks.
    op.execute(
        sa.text(
            """
            INSERT INTO notebook_members (notebook_id, user_id, role)
            SELECT notebooks.id, projects.owner_id, 'owner'
            FROM notebooks
            INNER JOIN projects ON projects.id = notebooks.project_id
            ON CONFLICT (user_id, notebook_id) DO NOTHING
            """
        )
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_notebook_members_notebook_id"), table_name="notebook_members")
    op.drop_index(op.f("ix_notebook_members_user_id"), table_name="notebook_members")
    op.drop_table("notebook_members")
