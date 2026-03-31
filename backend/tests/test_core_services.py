from __future__ import annotations

import asyncio
from datetime import datetime, UTC
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException

from app.models import NotebookRole
from app.schemas import (
    CellUpdate,
    NotebookMemberInviteRequest,
    NotebookMemberRoleUpdate,
    NotebookUpdate,
    ProjectUpdate,
)
from app.services import CellService, NotebookAccessService, NotebookMemberService, NotebookService, ProjectService


def _run(coro):
    return asyncio.run(coro)


def test_project_service_returns_404_for_missing_project() -> None:
    db = SimpleNamespace()
    repository = AsyncMock()
    repository.get_project_by_id_for_user.return_value = None
    service = ProjectService(repository=repository)

    with pytest.raises(HTTPException) as error:
        _run(service.get_project(db, 10, 7))

    assert error.value.status_code == 404
    assert error.value.detail == "Project not found"


def test_project_service_updates_project_for_owner() -> None:
    db = SimpleNamespace()
    project = SimpleNamespace(id=10, owner_id=7, name="Old")
    updated_project = SimpleNamespace(id=10, owner_id=7, name="New")
    repository = AsyncMock()
    repository.get_project_by_id_for_owner.return_value = project
    repository.update_project.return_value = updated_project
    service = ProjectService(repository=repository)

    result = _run(service.update_project(db, 10, 7, ProjectUpdate(name="New")))

    assert result is updated_project
    repository.update_project.assert_awaited_once_with(db, project, ProjectUpdate(name="New"))


def test_notebook_service_update_checks_edit_access_only_once() -> None:
    db = SimpleNamespace()
    notebook = SimpleNamespace(id=5, project_id=2, title="Notebook")
    updated_notebook = SimpleNamespace(id=5, project_id=2, title="Updated")
    repository = AsyncMock()
    repository.get_notebook_by_id_for_user.return_value = notebook
    repository.update_notebook.return_value = updated_notebook
    access_service = AsyncMock()
    service = NotebookService(repository=repository, access_service=access_service)

    result = _run(service.update_notebook(db, 5, 99, NotebookUpdate(title="Updated")))

    assert result is updated_notebook
    access_service.ensure_access.assert_awaited_once_with(
        db,
        5,
        99,
        NotebookAccessService.EDIT_ROLES,
    )
    repository.get_notebook_by_id_for_user.assert_awaited_once_with(db, 5, 99)


def test_notebook_service_delete_checks_manage_access_only_once() -> None:
    db = SimpleNamespace()
    notebook = SimpleNamespace(id=6, project_id=2, title="Notebook")
    repository = AsyncMock()
    repository.get_notebook_by_id_for_user.return_value = notebook
    access_service = AsyncMock()
    service = NotebookService(repository=repository, access_service=access_service)

    _run(service.delete_notebook(db, 6, 55))

    access_service.ensure_access.assert_awaited_once_with(
        db,
        6,
        55,
        NotebookAccessService.MANAGE_ROLES,
    )
    repository.delete_notebook.assert_awaited_once_with(db, notebook)


def test_notebook_service_returns_404_when_notebook_missing() -> None:
    db = SimpleNamespace()
    repository = AsyncMock()
    repository.get_notebook_by_id_for_user.return_value = None
    access_service = AsyncMock()
    service = NotebookService(repository=repository, access_service=access_service)

    with pytest.raises(HTTPException) as error:
        _run(service.get_notebook(db, 42, 7))

    assert error.value.status_code == 404
    assert error.value.detail == "Notebook not found"


def test_cell_service_returns_404_for_missing_cell() -> None:
    db = SimpleNamespace()
    repository = AsyncMock()
    repository.get_cell_by_id_for_user.return_value = None
    service = CellService(repository=repository, access_service=AsyncMock())

    with pytest.raises(HTTPException) as error:
        _run(service.update_cell(db, 3, 7, CellUpdate(source="print(1)")))

    assert error.value.status_code == 404
    assert error.value.detail == "Cell not found"


def test_cell_service_deletes_cell_after_edit_access_check() -> None:
    db = SimpleNamespace()
    cell = SimpleNamespace(id=9, notebook_id=100, source="print(1)")
    repository = AsyncMock()
    repository.get_cell_by_id_for_user.return_value = cell
    access_service = AsyncMock()
    service = CellService(repository=repository, access_service=access_service)

    _run(service.delete_cell(db, 9, 77))

    access_service.ensure_access.assert_awaited_once_with(
        db,
        100,
        77,
        NotebookAccessService.EDIT_ROLES,
    )
    repository.delete_cell.assert_awaited_once_with(db, cell)


def test_notebook_member_service_lists_members_as_dto() -> None:
    db = SimpleNamespace()
    created_at = datetime.now(UTC)
    member = SimpleNamespace(notebook_id=10, user_id=2, role=NotebookRole.EDITOR, created_at=created_at)
    user = SimpleNamespace(email="editor@example.com", name="Editor")
    member_repository = AsyncMock()
    member_repository.list_notebook_members.return_value = [(member, user)]
    access_service = AsyncMock()
    service = NotebookMemberService(
        member_repository=member_repository,
        user_repository=AsyncMock(),
        access_service=access_service,
    )

    result = _run(service.list_members(db, 10, 1))

    access_service.ensure_access.assert_awaited_once_with(
        db,
        10,
        1,
        NotebookAccessService.VIEW_ROLES,
    )
    assert len(result) == 1
    assert result[0].email == "editor@example.com"
    assert result[0].name == "Editor"
    assert result[0].role == NotebookRole.EDITOR


def test_notebook_member_service_rejects_owner_role_assignment() -> None:
    db = SimpleNamespace()
    service = NotebookMemberService(
        member_repository=AsyncMock(),
        user_repository=AsyncMock(),
        access_service=AsyncMock(),
    )

    with pytest.raises(HTTPException) as error:
        _run(
            service.invite_member(
                db,
                10,
                1,
                NotebookMemberInviteRequest(email="user@example.com", role=NotebookRole.OWNER),
            )
        )

    assert error.value.status_code == 400
    assert error.value.detail == "Owner role assignment is not supported by this endpoint"


def test_notebook_member_service_returns_404_for_unknown_invited_user() -> None:
    db = SimpleNamespace()
    user_repository = AsyncMock()
    user_repository.get_user_by_email.return_value = None
    access_service = AsyncMock()
    service = NotebookMemberService(
        member_repository=AsyncMock(),
        user_repository=user_repository,
        access_service=access_service,
    )

    with pytest.raises(HTTPException) as error:
        _run(
            service.invite_member(
                db,
                10,
                1,
                NotebookMemberInviteRequest(email="missing@example.com", role=NotebookRole.VIEWER),
            )
        )

    access_service.ensure_access.assert_awaited_once()
    assert error.value.status_code == 404
    assert error.value.detail == "User with this email was not found"


def test_notebook_member_service_forbids_owner_role_change() -> None:
    db = SimpleNamespace()
    created_at = datetime.now(UTC)
    owner_member = SimpleNamespace(notebook_id=10, user_id=2, role=NotebookRole.OWNER, created_at=created_at)
    owner_user = SimpleNamespace(email="owner@example.com", name="Owner")
    member_repository = AsyncMock()
    member_repository.get_notebook_member.return_value = (owner_member, owner_user)
    access_service = AsyncMock()
    service = NotebookMemberService(
        member_repository=member_repository,
        user_repository=AsyncMock(),
        access_service=access_service,
    )

    with pytest.raises(HTTPException) as error:
        _run(
            service.update_member_role(
                db,
                10,
                2,
                1,
                NotebookMemberRoleUpdate(role=NotebookRole.VIEWER),
            )
        )

    assert error.value.status_code == 400
    assert error.value.detail == "Cannot change notebook owner role"
    member_repository.update_member_role.assert_not_called()
