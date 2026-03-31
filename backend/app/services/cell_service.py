from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Cell
from app.repositories import CellRepository
from app.schemas import CellCreate, CellUpdate
from app.services.notebook_access_service import NotebookAccessService

CELL_NOT_FOUND_DETAIL = "Cell not found"


class CellService:
    """Сервис CRUD-операций над ячейками ноутбука."""

    def __init__(
        self,
        repository: CellRepository | None = None,
        access_service: NotebookAccessService | None = None,
    ) -> None:
        self.repository = repository or CellRepository()
        self.access_service = access_service or NotebookAccessService()

    async def list_cells(self, db: AsyncSession, notebook_id: int, user_id: int) -> list[Cell]:
        """Возвращает ячейки ноутбука в порядке `order_index`."""
        await self.access_service.ensure_access(db, notebook_id, user_id, NotebookAccessService.VIEW_ROLES)
        return await self.repository.list_cells(db, notebook_id, user_id)

    async def get_cell(self, db: AsyncSession, cell_id: int, user_id: int) -> Cell:
        """Возвращает ячейку, если пользователь имеет доступ к ее ноутбуку."""
        return await self._get_cell_or_404(db, cell_id, user_id)

    async def create_cell(self, db: AsyncSession, notebook_id: int, user_id: int, data: CellCreate) -> Cell:
        """Создает ячейку в ноутбуке. Создание доступно owner/editor."""
        await self.access_service.ensure_access(db, notebook_id, user_id, NotebookAccessService.EDIT_ROLES)
        return await self.repository.create_cell(db, notebook_id, data)

    async def update_cell(self, db: AsyncSession, cell_id: int, user_id: int, data: CellUpdate) -> Cell:
        """Обновляет ячейку. Изменение доступно owner/editor."""
        cell = await self._get_cell_or_404(db, cell_id, user_id)
        await self.access_service.ensure_access(db, cell.notebook_id, user_id, NotebookAccessService.EDIT_ROLES)
        return await self.repository.update_cell(db, cell, data)

    async def delete_cell(self, db: AsyncSession, cell_id: int, user_id: int) -> None:
        """Удаляет ячейку. Удаление доступно owner/editor."""
        cell = await self._get_cell_or_404(db, cell_id, user_id)
        await self.access_service.ensure_access(db, cell.notebook_id, user_id, NotebookAccessService.EDIT_ROLES)
        await self.repository.delete_cell(db, cell)

    async def _get_cell_or_404(self, db: AsyncSession, cell_id: int, user_id: int) -> Cell:
        cell = await self.repository.get_cell_by_id_for_user(db, cell_id, user_id)
        if cell is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=CELL_NOT_FOUND_DETAIL)
        return cell
