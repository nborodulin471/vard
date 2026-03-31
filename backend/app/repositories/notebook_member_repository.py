from sqlalchemy import and_, case, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Notebook, NotebookMember, NotebookRole, User


class NotebookMemberRepository:
    """Репозиторий участников ноутбука."""

    async def get_membership(self, db: AsyncSession, notebook_id: int, user_id: int) -> NotebookMember | None:
        """Возвращает membership пользователя в ноутбуке."""
        result = await db.execute(
            select(NotebookMember)
            .where(NotebookMember.notebook_id == notebook_id, NotebookMember.user_id == user_id)
            # populate_existing avoids stale role cache for long-lived websocket sessions.
            .execution_options(populate_existing=True)
        )
        return result.scalar_one_or_none()

    async def notebook_exists(self, db: AsyncSession, notebook_id: int) -> bool:
        """Проверяет существование ноутбука по id."""
        result = await db.execute(select(Notebook.id).where(Notebook.id == notebook_id))
        return result.scalar_one_or_none() is not None

    async def list_notebook_members(self, db: AsyncSession, notebook_id: int) -> list[tuple[NotebookMember, User]]:
        """Возвращает участников ноутбука в стабильном порядке для UI."""
        result = await db.execute(
            select(NotebookMember, User)
            .join(User, NotebookMember.user_id == User.id)
            .where(NotebookMember.notebook_id == notebook_id)
            .order_by(
                # Owner is always first to keep UI deterministic.
                case(
                    (NotebookMember.role == NotebookRole.OWNER, 0),
                    (NotebookMember.role == NotebookRole.EDITOR, 1),
                    else_=2,
                ),
                User.email.asc(),
            )
        )
        return list(result.all())

    async def get_notebook_member(
        self,
        db: AsyncSession,
        notebook_id: int,
        target_user_id: int,
    ) -> tuple[NotebookMember, User] | None:
        """Возвращает участника ноутбука вместе с данными пользователя."""
        result = await db.execute(
            select(NotebookMember, User)
            .join(User, NotebookMember.user_id == User.id)
            .where(
                and_(
                    NotebookMember.notebook_id == notebook_id,
                    NotebookMember.user_id == target_user_id,
                )
            )
        )
        row = result.one_or_none()
        return row if row is not None else None

    async def upsert_member(
        self,
        db: AsyncSession,
        notebook_id: int,
        user_id: int,
        role: NotebookRole,
    ) -> NotebookMember:
        """Создает участника или обновляет его роль."""
        member = await self.get_membership(db, notebook_id, user_id)
        if member is None:
            member = NotebookMember(notebook_id=notebook_id, user_id=user_id, role=role)
            db.add(member)
        else:
            member.role = role

        await db.commit()
        await db.refresh(member)
        return member

    async def update_member_role(
        self,
        db: AsyncSession,
        member: NotebookMember,
        role: NotebookRole,
    ) -> NotebookMember:
        """Меняет роль существующего участника."""
        member.role = role
        await db.commit()
        await db.refresh(member)
        return member
