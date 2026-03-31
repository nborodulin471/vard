from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Cell, Notebook, NotebookMember
from app.schemas import CellCreate, CellUpdate
from app.schemas.cell_output import serialize_cell_output


class CellRepository:
    """Репозиторий ячеек ноутбука."""

    async def list_cells(self, db: AsyncSession, notebook_id: int, user_id: int) -> list[Cell]:
        """Возвращает ячейки ноутбука, доступного пользователю."""
        result = await db.execute(
            select(Cell)
            .join(Notebook, Cell.notebook_id == Notebook.id)
            .join(
                NotebookMember,
                and_(
                    NotebookMember.notebook_id == Notebook.id,
                    NotebookMember.user_id == user_id,
                ),
            )
            .where(Cell.notebook_id == notebook_id)
            .order_by(Cell.order_index.asc(), Cell.id.asc())
        )
        return list(result.scalars().all())

    async def get_cell_by_id_for_user(self, db: AsyncSession, cell_id: int, user_id: int) -> Cell | None:
        """Ищет ячейку по id с учетом доступа пользователя к ноутбуку."""
        result = await db.execute(
            select(Cell)
            .join(Notebook, Cell.notebook_id == Notebook.id)
            .join(
                NotebookMember,
                and_(
                    NotebookMember.notebook_id == Notebook.id,
                    NotebookMember.user_id == user_id,
                ),
            )
            .where(Cell.id == cell_id)
        )
        return result.scalar_one_or_none()

    async def create_cell(self, db: AsyncSession, notebook_id: int, data: CellCreate) -> Cell:
        """Создает новую ячейку и сохраняет ее в базе."""
        cell = Cell(
            notebook_id=notebook_id,
            order_index=data.order_index,
            type=data.type,
            language=data.language,
            source=data.source,
            output=serialize_cell_output(data.output),
            execution_status=data.execution_status,
        )
        db.add(cell)
        await db.commit()
        await db.refresh(cell)
        return cell

    async def bulk_create_cells(self, db: AsyncSession, notebook_id: int, cells_data: list[CellCreate]) -> list[Cell]:
        """Массово создает ячейки, например при импорте ноутбука."""
        if not cells_data:
            return []

        rows = [
            Cell(
                notebook_id=notebook_id,
                order_index=data.order_index,
                type=data.type,
                language=data.language,
                source=data.source,
                output=serialize_cell_output(data.output),
                execution_status=data.execution_status,
            )
            for data in cells_data
        ]
        db.add_all(rows)
        await db.commit()

        result = await db.execute(
            select(Cell)
            .where(Cell.notebook_id == notebook_id)
            .order_by(Cell.order_index.asc(), Cell.id.asc())
        )
        return list(result.scalars().all())

    async def update_cell(self, db: AsyncSession, cell: Cell, data: CellUpdate) -> Cell:
        """Обновляет поля существующей ячейки."""
        update_data = data.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            if field == "output":
                setattr(cell, field, serialize_cell_output(value))
                continue
            setattr(cell, field, value)

        await db.commit()
        await db.refresh(cell)
        return cell

    async def delete_cell(self, db: AsyncSession, cell: Cell) -> None:
        """Удаляет ячейку из базы."""
        await db.delete(cell)
        await db.commit()
