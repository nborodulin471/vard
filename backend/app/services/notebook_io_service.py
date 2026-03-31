from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories import CellRepository
from app.schemas import (
    APP_NOTEBOOK_FORMAT,
    CellCreate,
    NotebookAppDocument,
    NotebookCreate,
    NotebookDocumentCell,
    NotebookDocumentMeta,
    NotebookImportResponse,
    NotebookRead,
    NotebookTransferFormat,
)
from app.schemas.cell_output import parse_cell_output
from app.services.notebook_service import NotebookService


class NotebookIOService:
    SUPPORTED_FORMAT = "app_json"

    def __init__(
        self,
        notebook_service: NotebookService | None = None,
        cell_repository: CellRepository | None = None,
    ) -> None:
        self.notebook_service = notebook_service or NotebookService()
        self.cell_repository = cell_repository or CellRepository()

    async def export_notebook(
        self,
        db: AsyncSession,
        notebook_id: int,
        user_id: int,
        export_format: NotebookTransferFormat,
    ) -> NotebookAppDocument:
        self._ensure_supported_format(export_format)

        notebook = await self.notebook_service.get_notebook(db, notebook_id, user_id)
        cells = await self.cell_repository.list_cells(db, notebook_id, user_id)

        return NotebookAppDocument(
            format=APP_NOTEBOOK_FORMAT,
            notebook=NotebookDocumentMeta(
                title=notebook.title,
                metadata={
                    "project_id": notebook.project_id,
                    "source": "collab_ide",
                },
            ),
            cells=[
                NotebookDocumentCell(
                    order_index=cell.order_index,
                    type=cell.type,
                    language=cell.language,
                    source=cell.source,
                    output=parse_cell_output(cell.output),
                    execution_status=cell.execution_status,
                )
                for cell in cells
            ],
        )

    async def import_notebook(
        self,
        db: AsyncSession,
        project_id: int,
        user_id: int,
        payload: NotebookAppDocument,
        import_format: NotebookTransferFormat,
    ) -> NotebookImportResponse:
        self._ensure_supported_format(import_format)

        notebook = await self.notebook_service.create_notebook(
            db,
            project_id,
            user_id,
            NotebookCreate(title=payload.notebook.title),
        )

        # Normalize order indexes to preserve user structure even if source has duplicates/gaps.
        ordered_cells = sorted(enumerate(payload.cells), key=lambda item: (item[1].order_index, item[0]))
        normalized_cells = [
            CellCreate(
                order_index=index,
                type=cell.type,
                language=cell.language,
                source=cell.source,
                output=cell.output,
                execution_status=cell.execution_status,
            )
            for index, (_, cell) in enumerate(ordered_cells)
        ]

        await self.cell_repository.bulk_create_cells(db, notebook.id, normalized_cells)

        return NotebookImportResponse(
            format=self.SUPPORTED_FORMAT,
            notebook=NotebookRead.model_validate(notebook),
            imported_cells=len(normalized_cells),
        )

    def _ensure_supported_format(self, requested_format: NotebookTransferFormat) -> None:
        if requested_format == self.SUPPORTED_FORMAT:
            return

        if requested_format == "ipynb":
            # Future extension point: dedicated ipynb serializer/deserializer.
            raise HTTPException(
                status_code=status.HTTP_501_NOT_IMPLEMENTED,
                detail="ipynb format is not implemented yet",
            )

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported notebook format '{requested_format}'",
        )
