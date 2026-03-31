from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Project
from app.repositories import ProjectRepository
from app.schemas import ProjectCreate, ProjectUpdate

PROJECT_NOT_FOUND_DETAIL = "Project not found"


class ProjectService:
    """Сервис работы с проектами пользователя."""

    def __init__(self, repository: ProjectRepository | None = None) -> None:
        self.repository = repository or ProjectRepository()

    async def list_projects(self, db: AsyncSession, user_id: int) -> list[Project]:
        """Возвращает список проектов, доступных пользователю."""
        return await self.repository.list_projects(db, user_id)

    async def create_project(self, db: AsyncSession, owner_id: int, data: ProjectCreate) -> Project:
        """Создает новый проект от имени владельца."""
        return await self.repository.create_project(db, owner_id, data)

    async def get_project(self, db: AsyncSession, project_id: int, user_id: int) -> Project:
        """Возвращает проект, если пользователь имеет к нему доступ."""
        return await self._get_project_for_user_or_404(db, project_id, user_id)

    async def update_project(self, db: AsyncSession, project_id: int, owner_id: int, data: ProjectUpdate) -> Project:
        """Обновляет проект. Изменять проект может только владелец."""
        project = await self._get_project_for_owner_or_404(db, project_id, owner_id)
        return await self.repository.update_project(db, project, data)

    async def delete_project(self, db: AsyncSession, project_id: int, owner_id: int) -> None:
        """Удаляет проект. Удаление доступно только владельцу."""
        project = await self._get_project_for_owner_or_404(db, project_id, owner_id)
        await self.repository.delete_project(db, project)

    async def _get_project_for_user_or_404(self, db: AsyncSession, project_id: int, user_id: int) -> Project:
        project = await self.repository.get_project_by_id_for_user(db, project_id, user_id)
        if project is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=PROJECT_NOT_FOUND_DETAIL)
        return project

    async def _get_project_for_owner_or_404(self, db: AsyncSession, project_id: int, owner_id: int) -> Project:
        project = await self.repository.get_project_by_id_for_owner(db, project_id, owner_id)
        if project is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=PROJECT_NOT_FOUND_DETAIL)
        return project
