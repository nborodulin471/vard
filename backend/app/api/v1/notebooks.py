from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_notebook_io_service, get_notebook_service
from app.core.auth import get_current_user
from app.db import get_db_session
from app.models import User
from app.schemas import (
    NotebookAppDocument,
    NotebookCreate,
    NotebookImportResponse,
    NotebookRead,
    NotebookTransferFormat,
    NotebookUpdate,
    build_notebook_read,
    build_notebook_read_list,
)
from app.services import NotebookIOService, NotebookService

router = APIRouter(tags=["notebooks"])


@router.get("/projects/{project_id}/notebooks", response_model=list[NotebookRead])
async def list_notebooks(
    project_id: int,
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_user),
    service: NotebookService = Depends(get_notebook_service),
) -> list[NotebookRead]:
    notebooks = await service.list_notebooks(db, project_id, current_user.id)
    return build_notebook_read_list(notebooks)


@router.post("/projects/{project_id}/notebooks", response_model=NotebookRead, status_code=status.HTTP_201_CREATED)
async def create_notebook(
    project_id: int,
    payload: NotebookCreate,
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_user),
    service: NotebookService = Depends(get_notebook_service),
) -> NotebookRead:
    notebook = await service.create_notebook(db, project_id, current_user.id, payload)
    return build_notebook_read(notebook)


@router.get("/notebooks/{notebook_id}", response_model=NotebookRead)
async def get_notebook(
    notebook_id: int,
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_user),
    service: NotebookService = Depends(get_notebook_service),
) -> NotebookRead:
    notebook = await service.get_notebook(db, notebook_id, current_user.id)
    return build_notebook_read(notebook)


@router.patch("/notebooks/{notebook_id}", response_model=NotebookRead)
async def update_notebook(
    notebook_id: int,
    payload: NotebookUpdate,
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_user),
    service: NotebookService = Depends(get_notebook_service),
) -> NotebookRead:
    notebook = await service.update_notebook(db, notebook_id, current_user.id, payload)
    return build_notebook_read(notebook)


@router.delete("/notebooks/{notebook_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_notebook(
    notebook_id: int,
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_user),
    service: NotebookService = Depends(get_notebook_service),
) -> Response:
    await service.delete_notebook(db, notebook_id, current_user.id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/notebooks/{notebook_id}/export", response_model=NotebookAppDocument)
async def export_notebook(
    notebook_id: int,
    format: NotebookTransferFormat = Query(default="app_json"),
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_user),
    service: NotebookIOService = Depends(get_notebook_io_service),
) -> NotebookAppDocument:
    return await service.export_notebook(db, notebook_id, current_user.id, format)


@router.post(
    "/projects/{project_id}/notebooks/import",
    response_model=NotebookImportResponse,
    status_code=status.HTTP_201_CREATED,
)
async def import_notebook(
    project_id: int,
    payload: NotebookAppDocument,
    format: NotebookTransferFormat = Query(default="app_json"),
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_user),
    service: NotebookIOService = Depends(get_notebook_io_service),
) -> NotebookImportResponse:
    return await service.import_notebook(db, project_id, current_user.id, payload, format)
