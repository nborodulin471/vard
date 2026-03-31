from __future__ import annotations

import asyncio
import selectors
import sys
from uuid import uuid4

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Cell, Notebook, NotebookMember, NotebookRole, Project, User
from app.models.enums import CellExecutionStatus, CellLanguage, CellType
from app.repositories import CellRepository, NotebookRepository, ProjectRepository
from app.schemas import CellCreate, NotebookCreate


def _run(coro):
    if sys.platform == "win32":
        return asyncio.run(coro, loop_factory=lambda: asyncio.SelectorEventLoop(selectors.SelectSelector()))
    return asyncio.run(coro)


async def _create_user(db: AsyncSession, *, suffix: str, label: str) -> User:
    user = User(
        email=f"{label}-{suffix}@vard.local",
        name=label.title(),
        password_hash="test-hash",
    )
    db.add(user)
    await db.flush()
    return user


async def _create_project(db: AsyncSession, *, owner: User, suffix: str) -> Project:
    project = Project(
        owner_id=owner.id,
        name=f"Project {suffix}",
        description="Repository test project.",
    )
    db.add(project)
    await db.flush()
    return project


async def _create_notebook(db: AsyncSession, *, project: Project, title: str) -> Notebook:
    notebook = Notebook(project_id=project.id, title=title)
    db.add(notebook)
    await db.flush()
    return notebook


async def _create_membership(
    db: AsyncSession,
    *,
    notebook: Notebook,
    user: User,
    role: NotebookRole,
) -> NotebookMember:
    membership = NotebookMember(notebook_id=notebook.id, user_id=user.id, role=role)
    db.add(membership)
    await db.flush()
    return membership


async def _cleanup_users(db: AsyncSession, user_ids: list[int]) -> None:
    if not user_ids:
        return
    await db.execute(delete(User).where(User.id.in_(user_ids)))
    await db.commit()


def test_notebook_repository_create_notebook_creates_owner_membership(db_session: AsyncSession) -> None:
    suffix = uuid4().hex[:8]
    created_user_ids: list[int] = []

    async def _scenario() -> tuple[Notebook, NotebookMember]:
        owner = await _create_user(db_session, suffix=suffix, label="owner")
        created_user_ids.append(owner.id)
        project = await _create_project(db_session, owner=owner, suffix=suffix)

        repository = NotebookRepository()
        notebook = await repository.create_notebook(
            db_session,
            project.id,
            owner.id,
            NotebookCreate(title="Demo notebook"),
        )
        membership = (
            await db_session.execute(
                select(NotebookMember).where(
                    NotebookMember.notebook_id == notebook.id,
                    NotebookMember.user_id == owner.id,
                )
            )
        ).scalar_one()
        return notebook, membership

    try:
        notebook, membership = _run(_scenario())
        assert notebook.title == "Demo notebook"
        assert membership.role == NotebookRole.OWNER
    finally:
        _run(_cleanup_users(db_session, created_user_ids))


def test_cell_repository_bulk_create_cells_returns_cells_in_order(db_session: AsyncSession) -> None:
    suffix = uuid4().hex[:8]
    created_user_ids: list[int] = []

    async def _scenario() -> list[Cell]:
        owner = await _create_user(db_session, suffix=suffix, label="owner")
        created_user_ids.append(owner.id)
        project = await _create_project(db_session, owner=owner, suffix=suffix)
        notebook = await NotebookRepository().create_notebook(
            db_session,
            project.id,
            owner.id,
            NotebookCreate(title="Cells notebook"),
        )

        repository = CellRepository()
        return await repository.bulk_create_cells(
            db_session,
            notebook.id,
            [
                CellCreate(
                    order_index=2,
                    type=CellType.CODE,
                    language=CellLanguage.PYTHON,
                    source="print('later')",
                    execution_status=CellExecutionStatus.IDLE,
                ),
                CellCreate(
                    order_index=0,
                    type=CellType.CODE,
                    language=CellLanguage.SQL,
                    source="SELECT 1",
                    execution_status=CellExecutionStatus.IDLE,
                ),
            ],
        )

    try:
        cells = _run(_scenario())
        assert [cell.order_index for cell in cells] == [0, 2]
        assert [cell.source for cell in cells] == ["SELECT 1", "print('later')"]
    finally:
        _run(_cleanup_users(db_session, created_user_ids))


def test_project_repository_list_projects_deduplicates_shared_project(db_session: AsyncSession) -> None:
    suffix = uuid4().hex[:8]
    created_user_ids: list[int] = []

    async def _scenario() -> list[Project]:
        owner = await _create_user(db_session, suffix=suffix, label="owner")
        collaborator = await _create_user(db_session, suffix=suffix, label="collaborator")
        created_user_ids.extend([owner.id, collaborator.id])

        project = await _create_project(db_session, owner=owner, suffix=suffix)
        notebook_a = await _create_notebook(db_session, project=project, title="Notebook A")
        notebook_b = await _create_notebook(db_session, project=project, title="Notebook B")
        await _create_membership(
            db_session,
            notebook=notebook_a,
            user=collaborator,
            role=NotebookRole.EDITOR,
        )
        await _create_membership(
            db_session,
            notebook=notebook_b,
            user=collaborator,
            role=NotebookRole.VIEWER,
        )
        await db_session.commit()

        return await ProjectRepository().list_projects(db_session, collaborator.id)

    try:
        projects = _run(_scenario())
        assert len(projects) == 1
        assert projects[0].name == f"Project {suffix}"
    finally:
        _run(_cleanup_users(db_session, created_user_ids))
