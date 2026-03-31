from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Notebook, NotebookMember, Project
from app.schemas import ProjectCreate, ProjectUpdate


class ProjectRepository:
    """Репозиторий проектов пользователя."""

    async def list_projects(self, db: AsyncSession, user_id: int) -> list[Project]:
        """Возвращает проекты владельца и проекты с доступными ноутбуками."""
        result = await db.execute(
            select(Project)
            .outerjoin(Notebook, Notebook.project_id == Project.id)
            .outerjoin(
                NotebookMember,
                NotebookMember.notebook_id == Notebook.id,
            )
            .where(
                or_(
                    Project.owner_id == user_id,
                    NotebookMember.user_id == user_id,
                )
            )
            .order_by(Project.created_at.desc())
            .distinct()
        )
        return list(result.scalars().all())

    async def get_project_by_id_for_user(self, db: AsyncSession, project_id: int, user_id: int) -> Project | None:
        """Возвращает проект, если он принадлежит пользователю или открыт через membership."""
        result = await db.execute(
            select(Project)
            .outerjoin(Notebook, Notebook.project_id == Project.id)
            .outerjoin(
                NotebookMember,
                NotebookMember.notebook_id == Notebook.id,
            )
            .where(
                Project.id == project_id,
                or_(
                    Project.owner_id == user_id,
                    NotebookMember.user_id == user_id,
                ),
            )
            .distinct()
        )
        return result.scalar_one_or_none()

    async def get_project_by_id_for_owner(self, db: AsyncSession, project_id: int, owner_id: int) -> Project | None:
        """Возвращает проект только для владельца."""
        result = await db.execute(
            select(Project).where(Project.id == project_id, Project.owner_id == owner_id)
        )
        return result.scalar_one_or_none()

    async def create_project(self, db: AsyncSession, owner_id: int, data: ProjectCreate) -> Project:
        """Создает проект владельца."""
        project = Project(owner_id=owner_id, name=data.name, description=data.description)
        db.add(project)
        await db.commit()
        await db.refresh(project)
        return project

    async def update_project(self, db: AsyncSession, project: Project, data: ProjectUpdate) -> Project:
        """Обновляет поля проекта."""
        update_data = data.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(project, field, value)

        await db.commit()
        await db.refresh(project)
        return project

    async def delete_project(self, db: AsyncSession, project: Project) -> None:
        """Удаляет проект из базы."""
        await db.delete(project)
        await db.commit()
