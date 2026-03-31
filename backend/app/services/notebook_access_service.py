from collections.abc import Iterable

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import NotebookRole
from app.repositories import NotebookMemberRepository


class NotebookAccessService:
    """Проверяет роль пользователя в ноутбуке и выдает понятные HTTP-ошибки."""

    VIEW_ROLES = frozenset({NotebookRole.OWNER, NotebookRole.EDITOR, NotebookRole.VIEWER})
    EDIT_ROLES = frozenset({NotebookRole.OWNER, NotebookRole.EDITOR})
    MANAGE_ROLES = frozenset({NotebookRole.OWNER})

    def __init__(self, repository: NotebookMemberRepository | None = None) -> None:
        self.repository = repository or NotebookMemberRepository()

    async def get_role(self, db: AsyncSession, notebook_id: int, user_id: int) -> NotebookRole | None:
        """Возвращает роль пользователя в ноутбуке или `None`, если доступа нет."""
        membership = await self.repository.get_membership(db, notebook_id, user_id)
        if membership is None:
            return None
        return membership.role

    async def ensure_access(
        self,
        db: AsyncSession,
        notebook_id: int,
        user_id: int,
        allowed_roles: Iterable[NotebookRole],
    ) -> NotebookRole:
        """Проверяет доступ к ноутбуку и возвращает подтвержденную роль пользователя."""
        membership = await self.repository.get_membership(db, notebook_id, user_id)
        if membership is None:
            notebook_exists = await self.repository.notebook_exists(db, notebook_id)
            if not notebook_exists:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notebook not found")
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Notebook access denied")

        allowed = set(allowed_roles)
        if membership.role not in allowed:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient notebook permissions")

        return membership.role
