import ast
import json
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models import Cell, CellLanguage, CellType
from app.models.enums import CellExecutionStatus
from app.repositories import CellRepository
from app.schemas import (
    CellExecuteRequest,
    CellExecuteResponse,
    CellOutput,
    CellUpdate,
    TableExecutionOutput,
    TextExecutionOutput,
)
from app.services.notebook_access_service import NotebookAccessService
from app.services.execution import (
    PythonProcessRunner,
    RProcessRunner,
    SQLRunner,
    TableCodeExecutor,
    TableExecutionResult,
    TextCodeExecutor,
    TextExecutionResult,
)

CELL_NOT_FOUND_DETAIL = "Cell not found"


class ExecutionService:
    """Сервис выполнения code-ячейки и нормализации результата для API."""

    def __init__(
        self,
        repository: CellRepository | None = None,
        access_service: NotebookAccessService | None = None,
        python_executor: TextCodeExecutor | None = None,
        r_executor: TextCodeExecutor | None = None,
        sql_executor: TableCodeExecutor | None = None,
    ) -> None:
        self.repository = repository or CellRepository()
        self.access_service = access_service or NotebookAccessService()
        self.python_executor = python_executor or PythonProcessRunner(
            timeout_seconds=settings.python_execution_timeout_seconds,
            max_source_size=settings.python_execution_max_source_size,
            csv_import_storage_dir=settings.csv_import_storage_dir,
        )
        self.r_executor = r_executor or RProcessRunner(
            timeout_seconds=settings.r_execution_timeout_seconds,
            max_source_size=settings.r_execution_max_source_size,
            rscript_binary=settings.rscript_binary,
            csv_import_storage_dir=settings.csv_import_storage_dir,
        )
        self.sql_executor = sql_executor or SQLRunner()

    async def execute_cell(
        self,
        db: AsyncSession,
        user_id: int,
        cell_id: int,
        payload: CellExecuteRequest,
    ) -> CellExecuteResponse:
        """Выполняет code-ячейку доступного пользователю ноутбука."""
        cell = await self._get_code_cell_or_404(db, user_id, cell_id)
        source = payload.source if payload.source is not None else cell.source

        if cell.language == CellLanguage.SQL:
            return await self._execute_sql(db, cell, source)
        if cell.language == CellLanguage.PYTHON:
            return await self._execute_text(db, cell, source, self.python_executor, user_id=user_id)
        if cell.language == CellLanguage.R:
            return await self._execute_text(db, cell, source, self.r_executor, user_id=user_id)

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Executor is not available for language '{cell.language.value}'.",
        )

    async def _execute_text(
        self,
        db: AsyncSession,
        cell: Cell,
        source: str,
        executor: TextCodeExecutor,
        *,
        user_id: int,
    ) -> CellExecuteResponse:
        cell = await self._mark_cell_running(db, cell, source)

        try:
            execution_result = await executor.execute(source, user_id=user_id)
        except Exception as error:  # noqa: BLE001 - executor failures should not crash API handler.
            execution_result = TextExecutionResult(
                stdout="",
                stderr=f"Execution failed: {error}",
                status=CellExecutionStatus.FAILED,
            )

        text_output = TextExecutionOutput(
            stdout=execution_result.stdout,
            stderr=execution_result.stderr,
            result=execution_result.result,
        )
        error = self._text_error(execution_result)
        response_output_type = "text"
        response_output: TextExecutionOutput | TableExecutionOutput | None = text_output
        cell_output = CellOutput(output_type="text", text=text_output, table=None, error=error)

        if cell.language == CellLanguage.PYTHON and execution_result.status == CellExecutionStatus.SUCCEEDED:
            inferred_table = self._infer_python_table_output(execution_result.result)
            if inferred_table is not None:
                response_output_type = "table"
                response_output = inferred_table
                cell_output = CellOutput(output_type="table", text=None, table=inferred_table, error=None)

        await self.repository.update_cell(db, cell, CellUpdate(output=cell_output, execution_status=execution_result.status))

        return CellExecuteResponse(
            status=execution_result.status,
            language=cell.language,
            output_type=response_output_type,
            output=response_output,
            error=error,
        )

    async def _execute_sql(self, db: AsyncSession, cell: Cell, source: str) -> CellExecuteResponse:
        cell = await self._mark_cell_running(db, cell, source)

        try:
            execution_result = await self.sql_executor.execute(db, source)
        except Exception as error:  # noqa: BLE001 - executor failures should not crash API handler.
            execution_result = TableExecutionResult(
                columns=[],
                rows=[],
                row_count=0,
                status=CellExecutionStatus.FAILED,
                error=f"Execution failed: {error}",
            )

        table_output = TableExecutionOutput(
            columns=execution_result.columns,
            rows=execution_result.rows,
            row_count=execution_result.row_count,
        )
        error = execution_result.error if execution_result.status == CellExecutionStatus.FAILED else None
        await self.repository.update_cell(
            db,
            cell,
            CellUpdate(
                output=CellOutput(output_type="table", text=None, table=table_output, error=error),
                execution_status=execution_result.status,
            ),
        )

        return CellExecuteResponse(
            status=execution_result.status,
            language=cell.language,
            output_type="table",
            output=table_output,
            error=error,
        )

    async def _mark_cell_running(self, db: AsyncSession, cell: Cell, source: str) -> Cell:
        return await self.repository.update_cell(
            db,
            cell,
            CellUpdate(
                source=source,
                output=None,
                execution_status=CellExecutionStatus.RUNNING,
            ),
        )

    async def _get_code_cell_or_404(self, db: AsyncSession, user_id: int, cell_id: int) -> Cell:
        cell = await self.repository.get_cell_by_id_for_user(db, cell_id, user_id)
        if cell is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=CELL_NOT_FOUND_DETAIL)
        await self.access_service.ensure_access(db, cell.notebook_id, user_id, NotebookAccessService.EDIT_ROLES)
        if cell.type != CellType.CODE:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Only code cells can be executed.")
        return cell

    def _text_error(self, result: TextExecutionResult) -> str | None:
        if result.status != CellExecutionStatus.FAILED:
            return None
        if result.stderr.strip():
            return result.stderr.strip()
        return "Execution failed."

    def _infer_python_table_output(self, raw_result: str | None) -> TableExecutionOutput | None:
        if raw_result is None:
            return None

        parsed = self._parse_python_result_value(raw_result)
        if parsed is None or not isinstance(parsed, list) or len(parsed) == 0:
            return None

        if not all(isinstance(item, dict) for item in parsed):
            return None

        rows_as_dict: list[dict[str, Any]] = [item for item in parsed if isinstance(item, dict)]
        if not rows_as_dict:
            return None

        columns = self._collect_table_columns(rows_as_dict)
        if not columns:
            return None

        rows: list[list[str | int | float | bool | None]] = []
        for row_dict in rows_as_dict:
            row = [self._coerce_table_value(row_dict.get(column)) for column in columns]
            rows.append(row)

        return TableExecutionOutput(columns=columns, rows=rows, row_count=len(rows))

    def _parse_python_result_value(self, raw_result: str) -> Any | None:
        trimmed = raw_result.strip()
        if not trimmed:
            return None

        try:
            return json.loads(trimmed)
        except json.JSONDecodeError:
            pass

        try:
            return ast.literal_eval(trimmed)
        except (ValueError, SyntaxError):
            return None

    def _coerce_table_value(self, value: Any) -> str | int | float | bool | None:
        if value is None:
            return None
        if isinstance(value, (str, int, float, bool)):
            return value
        return str(value)

    def _collect_table_columns(self, rows_as_dict: list[dict[str, Any]]) -> list[str]:
        columns: list[str] = []
        seen: set[str] = set()
        for row_dict in rows_as_dict:
            for key in row_dict.keys():
                normalized_key = str(key)
                if normalized_key in seen:
                    continue
                seen.add(normalized_key)
                columns.append(normalized_key)
        return columns
