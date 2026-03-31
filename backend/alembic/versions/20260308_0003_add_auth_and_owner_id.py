"""add auth fields and project owner_id

Revision ID: 20260308_0003
Revises: 20260308_0002
Create Date: 2026-03-08 01:20:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "20260308_0003"
down_revision: Union[str, None] = "20260308_0002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("users", sa.Column("password_hash", sa.String(length=255), nullable=True))
    op.execute(sa.text("UPDATE users SET password_hash = '!legacy-user-no-password' WHERE password_hash IS NULL"))
    op.alter_column("users", "password_hash", nullable=False)

    op.drop_constraint("fk_projects_user_id_users", "projects", type_="foreignkey")
    op.drop_index(op.f("ix_projects_user_id"), table_name="projects")
    op.alter_column("projects", "user_id", new_column_name="owner_id")
    op.create_index(op.f("ix_projects_owner_id"), "projects", ["owner_id"], unique=False)
    op.create_foreign_key("fk_projects_owner_id_users", "projects", "users", ["owner_id"], ["id"], ondelete="CASCADE")


def downgrade() -> None:
    op.drop_constraint("fk_projects_owner_id_users", "projects", type_="foreignkey")
    op.drop_index(op.f("ix_projects_owner_id"), table_name="projects")
    op.alter_column("projects", "owner_id", new_column_name="user_id")
    op.create_index(op.f("ix_projects_user_id"), "projects", ["user_id"], unique=False)
    op.create_foreign_key("fk_projects_user_id_users", "projects", "users", ["user_id"], ["id"], ondelete="CASCADE")

    op.drop_column("users", "password_hash")
