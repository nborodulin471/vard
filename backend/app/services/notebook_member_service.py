from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import NotebookMember, NotebookRole
from app.repositories import NotebookMemberRepository, UserRepository
from app.schemas import NotebookMemberInviteRequest, NotebookMemberRead, NotebookMemberRoleUpdate
from app.services.notebook_access_service import NotebookAccessService


class NotebookMemberService:
    """Сервис управления доступом участников ноутбука."""

    def __init__(
        self,
        member_repository: NotebookMemberRepository | None = None,
        user_repository: UserRepository | None = None,
        access_service: NotebookAccessService | None = None,
    ) -> None:
        self.member_repository = member_repository or NotebookMemberRepository()
        self.user_repository = user_repository or UserRepository()
        self.access_service = access_service or NotebookAccessService(self.member_repository)

    async def list_members(self, db: AsyncSession, notebook_id: int, current_user_id: int) -> list[NotebookMemberRead]:
        """Возвращает участников ноутбука для пользователя с правом просмотра."""
        await self.access_service.ensure_access(db, notebook_id, current_user_id, NotebookAccessService.VIEW_ROLES)
        rows = await self.member_repository.list_notebook_members(db, notebook_id)
        return [self._to_read(member, user.email, user.name) for member, user in rows]

    async def invite_member(
        self,
        db: AsyncSession,
        notebook_id: int,
        current_user_id: int,
        payload: NotebookMemberInviteRequest,
    ) -> NotebookMemberRead:
        """Добавляет участника в ноутбук или обновляет его роль."""
        await self.access_service.ensure_access(db, notebook_id, current_user_id, NotebookAccessService.MANAGE_ROLES)
        self._validate_assignable_role(payload.role)

        user = await self.user_repository.get_user_by_email(db, payload.email.lower())
        if user is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User with this email was not found")

        existing = await self.member_repository.get_membership(db, notebook_id, user.id)
        if existing is not None and existing.role == NotebookRole.OWNER:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Notebook owner role cannot be changed")

        member = await self.member_repository.upsert_member(db, notebook_id, user.id, payload.role)
        return self._to_read(member, user.email, user.name)

    async def update_member_role(
        self,
        db: AsyncSession,
        notebook_id: int,
        target_user_id: int,
        current_user_id: int,
        payload: NotebookMemberRoleUpdate,
    ) -> NotebookMemberRead:
        """Меняет роль существующего участника ноутбука."""
        await self.access_service.ensure_access(db, notebook_id, current_user_id, NotebookAccessService.MANAGE_ROLES)
        self._validate_assignable_role(payload.role)

        row = await self.member_repository.get_notebook_member(db, notebook_id, target_user_id)
        if row is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notebook member not found")

        member, user = row
        if member.role == NotebookRole.OWNER:
            # Owner transfer is intentionally out of scope for MVP and must be explicit later.
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot change notebook owner role")

        updated_member = await self.member_repository.update_member_role(db, member, payload.role)
        return self._to_read(updated_member, user.email, user.name)

    def _validate_assignable_role(self, role: NotebookRole) -> None:
        if role == NotebookRole.OWNER:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Owner role assignment is not supported by this endpoint",
            )

    def _to_read(self, member: NotebookMember, email: str, name: str) -> NotebookMemberRead:
        return NotebookMemberRead(
            notebook_id=member.notebook_id,
            user_id=member.user_id,
            role=member.role,
            created_at=member.created_at,
            email=email,
            name=name,
        )
