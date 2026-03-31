"""add ide entities

Revision ID: 20260308_0002
Revises: 20260308_0001
Create Date: 2026-03-08 00:20:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "20260308_0002"
down_revision: Union[str, None] = "20260308_0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


cell_type_enum = sa.Enum("code", "markdown", name="celltype", native_enum=False)
cell_language_enum = sa.Enum("python", "sql", "r", "markdown", name="celllanguage", native_enum=False)
cell_execution_status_enum = sa.Enum(
    "idle",
    "running",
    "succeeded",
    "failed",
    name="cellexecutionstatus",
    native_enum=False,
)
execution_session_status_enum = sa.Enum(
    "active",
    "completed",
    "failed",
    name="executionsessionstatus",
    native_enum=False,
)


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("email", sa.String(length=320), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_users_id"), "users", ["id"], unique=False)
    op.create_index(op.f("ix_users_email"), "users", ["email"], unique=True)

    # Backfills existing project rows before setting NOT NULL constraint.
    op.execute(
        sa.text(
            """
            INSERT INTO users (id, email, name)
            VALUES (1, 'system@local', 'System User')
            ON CONFLICT (id) DO NOTHING
            """
        )
    )
    op.execute(sa.text("SELECT setval(pg_get_serial_sequence('users', 'id'), (SELECT MAX(id) FROM users))"))

    op.add_column("projects", sa.Column("user_id", sa.Integer(), nullable=True))
    op.create_index(op.f("ix_projects_user_id"), "projects", ["user_id"], unique=False)
    op.execute(sa.text("UPDATE projects SET user_id = 1 WHERE user_id IS NULL"))
    op.alter_column("projects", "user_id", nullable=False)
    op.create_foreign_key("fk_projects_user_id_users", "projects", "users", ["user_id"], ["id"], ondelete="CASCADE")

    op.create_table(
        "notebooks",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("project_id", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_notebooks_id"), "notebooks", ["id"], unique=False)
    op.create_index(op.f("ix_notebooks_project_id"), "notebooks", ["project_id"], unique=False)

    op.create_table(
        "cells",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("notebook_id", sa.Integer(), nullable=False),
        sa.Column("order_index", sa.Integer(), nullable=False),
        sa.Column("type", cell_type_enum, nullable=False),
        sa.Column("language", cell_language_enum, nullable=False),
        sa.Column("source", sa.Text(), nullable=False),
        sa.Column("output", sa.Text(), nullable=True),
        sa.Column("execution_status", cell_execution_status_enum, server_default="idle", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["notebook_id"], ["notebooks.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_cells_id"), "cells", ["id"], unique=False)
    op.create_index(op.f("ix_cells_notebook_id"), "cells", ["notebook_id"], unique=False)
    op.create_index(op.f("ix_cells_order_index"), "cells", ["order_index"], unique=False)

    op.create_table(
        "execution_sessions",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("notebook_id", sa.Integer(), nullable=False),
        sa.Column("status", execution_session_status_enum, server_default="active", nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["notebook_id"], ["notebooks.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_execution_sessions_id"), "execution_sessions", ["id"], unique=False)
    op.create_index(op.f("ix_execution_sessions_user_id"), "execution_sessions", ["user_id"], unique=False)
    op.create_index(op.f("ix_execution_sessions_notebook_id"), "execution_sessions", ["notebook_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_execution_sessions_notebook_id"), table_name="execution_sessions")
    op.drop_index(op.f("ix_execution_sessions_user_id"), table_name="execution_sessions")
    op.drop_index(op.f("ix_execution_sessions_id"), table_name="execution_sessions")
    op.drop_table("execution_sessions")

    op.drop_index(op.f("ix_cells_order_index"), table_name="cells")
    op.drop_index(op.f("ix_cells_notebook_id"), table_name="cells")
    op.drop_index(op.f("ix_cells_id"), table_name="cells")
    op.drop_table("cells")

    op.drop_index(op.f("ix_notebooks_project_id"), table_name="notebooks")
    op.drop_index(op.f("ix_notebooks_id"), table_name="notebooks")
    op.drop_table("notebooks")

    op.drop_constraint("fk_projects_user_id_users", "projects", type_="foreignkey")
    op.drop_index(op.f("ix_projects_user_id"), table_name="projects")
    op.drop_column("projects", "user_id")

    op.drop_index(op.f("ix_users_email"), table_name="users")
    op.drop_index(op.f("ix_users_id"), table_name="users")
    op.drop_table("users")
