from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_cell_service, get_execution_service
from app.core.auth import get_current_user
from app.db import get_db_session
from app.models import User
from app.schemas import CellCreate, CellExecuteRequest, CellExecuteResponse, CellRead, CellUpdate, build_cell_read
from app.services import CellService, ExecutionService

router = APIRouter(tags=["cells"])


@router.get("/notebooks/{notebook_id}/cells", response_model=list[CellRead])
async def list_cells(
    notebook_id: int,
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_user),
    service: CellService = Depends(get_cell_service),
) -> list[CellRead]:
    # Sorting by order_index is enforced in repository query.
    cells = await service.list_cells(db, notebook_id, current_user.id)
    return [build_cell_read(cell) for cell in cells]


@router.post("/notebooks/{notebook_id}/cells", response_model=CellRead, status_code=status.HTTP_201_CREATED)
async def create_cell(
    notebook_id: int,
    payload: CellCreate,
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_user),
    service: CellService = Depends(get_cell_service),
) -> CellRead:
    cell = await service.create_cell(db, notebook_id, current_user.id, payload)
    return build_cell_read(cell)


@router.get("/cells/{cell_id}", response_model=CellRead)
async def get_cell(
    cell_id: int,
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_user),
    service: CellService = Depends(get_cell_service),
) -> CellRead:
    cell = await service.get_cell(db, cell_id, current_user.id)
    return build_cell_read(cell)


@router.patch("/cells/{cell_id}", response_model=CellRead)
async def update_cell(
    cell_id: int,
    payload: CellUpdate,
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_user),
    service: CellService = Depends(get_cell_service),
) -> CellRead:
    cell = await service.update_cell(db, cell_id, current_user.id, payload)
    return build_cell_read(cell)


@router.post("/cells/{cell_id}/execute", response_model=CellExecuteResponse)
async def execute_cell(
    cell_id: int,
    payload: CellExecuteRequest,
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_user),
    service: ExecutionService = Depends(get_execution_service),
) -> CellExecuteResponse:
    return await service.execute_cell(db, current_user.id, cell_id, payload)


@router.delete("/cells/{cell_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_cell(
    cell_id: int,
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_user),
    service: CellService = Depends(get_cell_service),
) -> Response:
    await service.delete_cell(db, cell_id, current_user.id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
