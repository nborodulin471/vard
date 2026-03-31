from __future__ import annotations

from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.v1 import cells as cells_router_module
from app.api.v1 import notebooks as notebooks_router_module
from app.api.v1 import projects as projects_router_module
from app.api.v1 import schema as schema_router_module
from app.models.enums import CellExecutionStatus, CellLanguage, CellType
from app.schemas.execution import CellExecuteResponse, TextExecutionOutput
from app.services.schema_service import SchemaServiceError

DB_SENTINEL = object()
USER_ID = 77


def _build_client(router_module, service_dependency, service) -> TestClient:
    app = FastAPI()
    app.include_router(router_module.router, prefix="/api/v1")

    async def _override_db():
        yield DB_SENTINEL

    def _override_user():
        return SimpleNamespace(id=USER_ID)

    def _override_service():
        return service

    app.dependency_overrides[router_module.get_db_session] = _override_db
    app.dependency_overrides[router_module.get_current_user] = _override_user
    app.dependency_overrides[service_dependency] = _override_service
    return TestClient(app)


def test_projects_router_serializes_project_list() -> None:
    now = datetime.now(UTC)
    serialized_now = now.isoformat().replace("+00:00", "Z")
    project = SimpleNamespace(
        id=5,
        owner_id=USER_ID,
        name="Demo project",
        description="Readable API response.",
        created_at=now,
        updated_at=now,
    )
    service = SimpleNamespace(list_projects=AsyncMock(return_value=[project]))
    client = _build_client(projects_router_module, projects_router_module.get_project_service, service)

    response = client.get("/api/v1/projects")

    assert response.status_code == 200
    assert response.json() == [
        {
            "id": 5,
            "owner_id": USER_ID,
            "name": "Demo project",
            "description": "Readable API response.",
            "created_at": serialized_now,
            "updated_at": serialized_now,
        }
    ]
    service.list_projects.assert_awaited_once_with(DB_SENTINEL, USER_ID)


def test_notebooks_router_updates_notebook_and_returns_read_model() -> None:
    now = datetime.now(UTC)
    notebook = SimpleNamespace(
        id=9,
        project_id=3,
        title="Renamed notebook",
        created_at=now,
        updated_at=now,
    )
    service = SimpleNamespace(update_notebook=AsyncMock(return_value=notebook))
    client = _build_client(notebooks_router_module, notebooks_router_module.get_notebook_service, service)

    response = client.patch("/api/v1/notebooks/9", json={"title": "Renamed notebook"})

    assert response.status_code == 200
    assert response.json()["title"] == "Renamed notebook"
    called_db, called_notebook_id, called_user_id, payload = service.update_notebook.await_args.args
    assert called_db is DB_SENTINEL
    assert called_notebook_id == 9
    assert called_user_id == USER_ID
    assert payload.title == "Renamed notebook"


def test_cells_router_returns_execution_response_from_service() -> None:
    service = SimpleNamespace(
        execute_cell=AsyncMock(
            return_value=CellExecuteResponse(
                status=CellExecutionStatus.SUCCEEDED,
                language=CellLanguage.PYTHON,
                output_type="text",
                output=TextExecutionOutput(stdout="1\n", stderr="", result=None),
                error=None,
            )
        )
    )
    client = _build_client(cells_router_module, cells_router_module.get_execution_service, service)

    response = client.post("/api/v1/cells/12/execute", json={"source": "print(1)"})

    assert response.status_code == 200
    assert response.json() == {
        "status": "succeeded",
        "language": "python",
        "output_type": "text",
        "output": {"stdout": "1\n", "stderr": "", "result": None},
        "error": None,
    }
    called_db, called_user_id, called_cell_id, payload = service.execute_cell.await_args.args
    assert called_db is DB_SENTINEL
    assert called_user_id == USER_ID
    assert called_cell_id == 12
    assert payload.source == "print(1)"


def test_cells_router_serializes_cell_update_response() -> None:
    now = datetime.now(UTC)
    cell = SimpleNamespace(
        id=12,
        notebook_id=9,
        order_index=1,
        type=CellType.CODE,
        language=CellLanguage.SQL,
        source="SELECT 42",
        output=None,
        execution_status=CellExecutionStatus.IDLE,
        created_at=now,
        updated_at=now,
    )
    service = SimpleNamespace(update_cell=AsyncMock(return_value=cell))
    client = _build_client(cells_router_module, cells_router_module.get_cell_service, service)

    response = client.patch("/api/v1/cells/12", json={"source": "SELECT 42"})

    assert response.status_code == 200
    assert response.json()["language"] == "sql"
    assert response.json()["source"] == "SELECT 42"


def test_schema_router_maps_schema_service_error_to_bad_request() -> None:
    service = SimpleNamespace(import_csv=AsyncMock(side_effect=SchemaServiceError("CSV file is empty.")))
    client = _build_client(schema_router_module, schema_router_module.get_schema_service, service)

    response = client.post(
        "/api/v1/schema/import-csv",
        files={"file": ("demo.csv", b"", "text/csv")},
    )

    assert response.status_code == 400
    assert response.json() == {"detail": "CSV file is empty."}
    assert service.import_csv.await_count == 1
