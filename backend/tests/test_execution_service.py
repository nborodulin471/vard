from __future__ import annotations

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException

from app.models import CellExecutionStatus, CellLanguage, CellType
from app.schemas import CellExecuteRequest
from app.services import ExecutionService, NotebookAccessService
from app.services.execution import TableExecutionResult, TextExecutionResult


def _run(coro):
    return asyncio.run(coro)


def _build_cell(**overrides):
    base = {
        "id": 1,
        "notebook_id": 10,
        "type": CellType.CODE,
        "language": CellLanguage.PYTHON,
        "source": "print('demo')",
        "output": None,
        "execution_status": CellExecutionStatus.IDLE,
    }
    base.update(overrides)
    return SimpleNamespace(**base)


def test_execute_cell_returns_404_when_cell_is_missing() -> None:
    db = SimpleNamespace()
    repository = AsyncMock()
    repository.get_cell_by_id_for_user.return_value = None
    service = ExecutionService(
        repository=repository,
        access_service=AsyncMock(),
        python_executor=AsyncMock(),
        r_executor=AsyncMock(),
        sql_executor=AsyncMock(),
    )

    with pytest.raises(HTTPException) as error:
        _run(service.execute_cell(db, 7, 1, CellExecuteRequest()))

    assert error.value.status_code == 404
    assert error.value.detail == "Cell not found"


def test_execute_cell_rejects_non_code_cells() -> None:
    db = SimpleNamespace()
    cell = _build_cell(type=CellType.MARKDOWN, language=CellLanguage.MARKDOWN)
    repository = AsyncMock()
    repository.get_cell_by_id_for_user.return_value = cell
    access_service = AsyncMock()
    service = ExecutionService(
        repository=repository,
        access_service=access_service,
        python_executor=AsyncMock(),
        r_executor=AsyncMock(),
        sql_executor=AsyncMock(),
    )

    with pytest.raises(HTTPException) as error:
        _run(service.execute_cell(db, 7, 1, CellExecuteRequest()))

    access_service.ensure_access.assert_awaited_once_with(
        db,
        10,
        7,
        NotebookAccessService.EDIT_ROLES,
    )
    assert error.value.status_code == 400
    assert error.value.detail == "Only code cells can be executed."


def test_execute_python_cell_returns_text_response() -> None:
    db = SimpleNamespace()
    cell = _build_cell()
    repository = AsyncMock()
    repository.get_cell_by_id_for_user.return_value = cell
    repository.update_cell.side_effect = [cell, cell]
    executor = AsyncMock()
    executor.execute.return_value = TextExecutionResult(
        stdout="hello\n",
        stderr="",
        result="42",
        status=CellExecutionStatus.SUCCEEDED,
    )
    service = ExecutionService(
        repository=repository,
        access_service=AsyncMock(),
        python_executor=executor,
        r_executor=AsyncMock(),
        sql_executor=AsyncMock(),
    )

    response = _run(service.execute_cell(db, 7, 1, CellExecuteRequest(source="print('hello')")))

    assert response.status == CellExecutionStatus.SUCCEEDED
    assert response.output_type == "text"
    assert response.output.stdout == "hello\n"
    assert response.output.result == "42"
    assert response.error is None
    assert repository.update_cell.await_count == 2
    first_update = repository.update_cell.await_args_list[0].args[2]
    second_update = repository.update_cell.await_args_list[1].args[2]
    assert first_update.execution_status == CellExecutionStatus.RUNNING
    assert second_update.execution_status == CellExecutionStatus.SUCCEEDED


def test_execute_python_cell_infers_table_and_collects_all_columns() -> None:
    db = SimpleNamespace()
    cell = _build_cell()
    repository = AsyncMock()
    repository.get_cell_by_id_for_user.return_value = cell
    repository.update_cell.side_effect = [cell, cell]
    executor = AsyncMock()
    executor.execute.return_value = TextExecutionResult(
        stdout="",
        stderr="",
        result='[{"a": 1}, {"b": 2}]',
        status=CellExecutionStatus.SUCCEEDED,
    )
    service = ExecutionService(
        repository=repository,
        access_service=AsyncMock(),
        python_executor=executor,
        r_executor=AsyncMock(),
        sql_executor=AsyncMock(),
    )

    response = _run(service.execute_cell(db, 7, 1, CellExecuteRequest()))

    assert response.output_type == "table"
    assert response.output.columns == ["a", "b"]
    assert response.output.rows == [[1, None], [None, 2]]
    assert response.output.row_count == 2
    assert response.error is None


def test_execute_python_cell_converts_executor_exception_to_failed_response() -> None:
    db = SimpleNamespace()
    cell = _build_cell()
    repository = AsyncMock()
    repository.get_cell_by_id_for_user.return_value = cell
    repository.update_cell.side_effect = [cell, cell]
    executor = AsyncMock()
    executor.execute.side_effect = RuntimeError("boom")
    service = ExecutionService(
        repository=repository,
        access_service=AsyncMock(),
        python_executor=executor,
        r_executor=AsyncMock(),
        sql_executor=AsyncMock(),
    )

    response = _run(service.execute_cell(db, 7, 1, CellExecuteRequest()))

    assert response.status == CellExecutionStatus.FAILED
    assert response.output_type == "text"
    assert response.error == "Execution failed: boom"
    second_update = repository.update_cell.await_args_list[1].args[2]
    assert second_update.execution_status == CellExecutionStatus.FAILED


def test_execute_sql_cell_returns_table_response() -> None:
    db = SimpleNamespace()
    cell = _build_cell(language=CellLanguage.SQL, source="SELECT 1")
    repository = AsyncMock()
    repository.get_cell_by_id_for_user.return_value = cell
    repository.update_cell.side_effect = [cell, cell]
    sql_executor = AsyncMock()
    sql_executor.execute.return_value = TableExecutionResult(
        columns=["value"],
        rows=[[1]],
        row_count=1,
        status=CellExecutionStatus.SUCCEEDED,
        error=None,
    )
    service = ExecutionService(
        repository=repository,
        access_service=AsyncMock(),
        python_executor=AsyncMock(),
        r_executor=AsyncMock(),
        sql_executor=sql_executor,
    )

    response = _run(service.execute_cell(db, 7, 1, CellExecuteRequest(source="SELECT 1")))

    assert response.status == CellExecutionStatus.SUCCEEDED
    assert response.output_type == "table"
    assert response.output.columns == ["value"]
    assert response.output.rows == [[1]]
    assert response.error is None
