from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_schema_service
from app.core.auth import get_current_user
from app.db import get_db_session
from app.models import User
from app.schemas.schema import CSVImportListResponse, CSVImportResponse, DatabaseSchemaResponse
from app.services.schema_service import SchemaService, SchemaServiceError

router = APIRouter(prefix="/schema", tags=["schema"])


@router.get("", response_model=DatabaseSchemaResponse)
async def get_database_schema(
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_user),
    service: SchemaService = Depends(get_schema_service),
) -> DatabaseSchemaResponse:
    _ = current_user.id
    return await service.get_database_schema(db)


@router.post("/import-csv", response_model=CSVImportResponse, status_code=status.HTTP_201_CREATED)
async def import_csv_to_database(
    file: UploadFile = File(...),
    table_name: str | None = Form(default=None),
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_user),
    service: SchemaService = Depends(get_schema_service),
) -> CSVImportResponse:
    raw_bytes = await file.read()
    try:
        return await service.import_csv(
            db,
            file_bytes=raw_bytes,
            file_name=file.filename,
            table_name=table_name,
            user_id=current_user.id,
        )
    except SchemaServiceError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))


@router.get("/csv-imports", response_model=CSVImportListResponse)
async def list_csv_imports(
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_user),
    service: SchemaService = Depends(get_schema_service),
) -> CSVImportListResponse:
    return await service.list_csv_imports(db, user_id=current_user.id)


@router.delete("/csv-imports/{table_name}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_csv_import(
    table_name: str,
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_user),
    service: SchemaService = Depends(get_schema_service),
) -> None:
    try:
        await service.delete_csv_import(db, table_name=table_name, user_id=current_user.id)
    except SchemaServiceError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
