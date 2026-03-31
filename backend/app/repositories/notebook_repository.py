from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Notebook, NotebookMember, NotebookRole, Project
from app.schemas import NotebookCreate, NotebookUpdate


class NotebookRepository:
    """Репозиторий ноутбуков и проектного доступа."""

    async def get_project_by_id_for_owner(self, db: AsyncSession, project_id: int, owner_id: int) -> Project | None:
        """Возвращает проект, если пользователь является владельцем."""
        result = await db.execute(
            select(Project).where(Project.id == project_id, Project.owner_id == owner_id)
        )
        return result.scalar_one_or_none()

    async def get_project_by_id_for_user(self, db: AsyncSession, project_id: int, user_id: int) -> Project | None:
        """Возвращает проект, доступный владельцу или участнику ноутбука."""
        result = await db.execute(
            select(Project)
            .outerjoin(Notebook, Notebook.project_id == Project.id)
            .outerjoin(
                NotebookMember,
                NotebookMember.notebook_id == Notebook.id,
            )
            .where(
                Project.id == project_id,
                or_(Project.owner_id == user_id, NotebookMember.user_id == user_id),
            )
            .distinct()
        )
        return result.scalar_one_or_none()

    async def list_notebooks(self, db: AsyncSession, project_id: int, user_id: int) -> list[Notebook]:
        """Возвращает ноутбуки проекта, в которых пользователь состоит участником."""
        result = await db.execute(
            select(Notebook)
            .join(
                NotebookMember,
                and_(
                    NotebookMember.notebook_id == Notebook.id,
                    NotebookMember.user_id == user_id,
                ),
            )
            .where(Notebook.project_id == project_id)
            .order_by(Notebook.created_at.desc())
        )
        return list(result.scalars().all())

    async def get_notebook_by_id_for_user(self, db: AsyncSession, notebook_id: int, user_id: int) -> Notebook | None:
        """Возвращает один ноутбук по id с учетом membership пользователя."""
        result = await db.execute(
            select(Notebook)
            .join(
                NotebookMember,
                and_(
                    NotebookMember.notebook_id == Notebook.id,
                    NotebookMember.user_id == user_id,
                ),
            )
            .where(Notebook.id == notebook_id)
        )
        return result.scalar_one_or_none()

    async def create_notebook(self, db: AsyncSession, project_id: int, owner_id: int, data: NotebookCreate) -> Notebook:
        """Создает ноутбук и owner-membership в одной транзакции."""
        notebook = Notebook(project_id=project_id, title=data.title)
        db.add(notebook)
        await db.flush()

        # The owner membership row is created eagerly so all access checks are uniform.
        db.add(
            NotebookMember(
                notebook_id=notebook.id,
                user_id=owner_id,
                role=NotebookRole.OWNER,
            )
        )
        await db.commit()
        await db.refresh(notebook)
        return notebook

    async def update_notebook(self, db: AsyncSession, notebook: Notebook, data: NotebookUpdate) -> Notebook:
        """Обновляет поля ноутбука."""
        update_data = data.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(notebook, field, value)

        await db.commit()
        await db.refresh(notebook)
        return notebook

    async def delete_notebook(self, db: AsyncSession, notebook: Notebook) -> None:
        """Удаляет ноутбук из базы."""
        await db.delete(notebook)
        await db.commit()
