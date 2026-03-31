from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Notebook
from app.repositories import NotebookRepository
from app.schemas import NotebookCreate, NotebookUpdate
from app.services.notebook_access_service import NotebookAccessService

NOTEBOOK_NOT_FOUND_DETAIL = "Notebook not found"
PROJECT_NOT_FOUND_DETAIL = "Project not found"


class NotebookService:
    """Сервис CRUD-операций над ноутбуками."""

    def __init__(
        self,
        repository: NotebookRepository | None = None,
        access_service: NotebookAccessService | None = None,
    ) -> None:
        self.repository = repository or NotebookRepository()
        self.access_service = access_service or NotebookAccessService()

    async def list_notebooks(self, db: AsyncSession, project_id: int, user_id: int) -> list[Notebook]:
        """Возвращает ноутбуки проекта, доступные пользователю."""
        await self._ensure_project_exists_for_user(db, project_id, user_id)
        return await self.repository.list_notebooks(db, project_id, user_id)

    async def get_notebook(self, db: AsyncSession, notebook_id: int, user_id: int) -> Notebook:
        """Возвращает ноутбук, если пользователь имеет право просмотра."""
        await self.access_service.ensure_access(db, notebook_id, user_id, NotebookAccessService.VIEW_ROLES)
        return await self._get_notebook_or_404(db, notebook_id, user_id)

    async def create_notebook(self, db: AsyncSession, project_id: int, owner_id: int, data: NotebookCreate) -> Notebook:
        """Создает ноутбук внутри проекта владельца."""
        await self._ensure_project_exists_for_owner(db, project_id, owner_id)
        return await self.repository.create_notebook(db, project_id, owner_id, data)

    async def update_notebook(self, db: AsyncSession, notebook_id: int, user_id: int, data: NotebookUpdate) -> Notebook:
        """Обновляет ноутбук. Изменение доступно owner/editor."""
        await self.access_service.ensure_access(db, notebook_id, user_id, NotebookAccessService.EDIT_ROLES)
        notebook = await self._get_notebook_or_404(db, notebook_id, user_id)
        return await self.repository.update_notebook(db, notebook, data)

    async def delete_notebook(self, db: AsyncSession, notebook_id: int, user_id: int) -> None:
        """Удаляет ноутбук. Удаление доступно только владельцу."""
        await self.access_service.ensure_access(db, notebook_id, user_id, NotebookAccessService.MANAGE_ROLES)
        notebook = await self._get_notebook_or_404(db, notebook_id, user_id)
        await self.repository.delete_notebook(db, notebook)

    async def _ensure_project_exists_for_owner(self, db: AsyncSession, project_id: int, owner_id: int) -> None:
        project = await self.repository.get_project_by_id_for_owner(db, project_id, owner_id)
        if project is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=PROJECT_NOT_FOUND_DETAIL)

    async def _ensure_project_exists_for_user(self, db: AsyncSession, project_id: int, user_id: int) -> None:
        project = await self.repository.get_project_by_id_for_user(db, project_id, user_id)
        if project is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=PROJECT_NOT_FOUND_DETAIL)

    async def _get_notebook_or_404(self, db: AsyncSession, notebook_id: int, user_id: int) -> Notebook:
        notebook = await self.repository.get_notebook_by_id_for_user(db, notebook_id, user_id)
        if notebook is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=NOTEBOOK_NOT_FOUND_DETAIL)
        return notebook
