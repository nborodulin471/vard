from __future__ import annotations

import asyncio
import sys
from types import SimpleNamespace
from uuid import uuid4
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1 import schema as schema_router_module
from app.core.config import settings

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())


def _run(coro):
    return asyncio.run(coro)


def _build_client(db_session: AsyncSession) -> TestClient:
    app = FastAPI()
    app.include_router(schema_router_module.router, prefix="/api/v1")

    async def _override_db():
        yield db_session

    def _override_user():
        return SimpleNamespace(id=77)

    app.dependency_overrides[schema_router_module.get_db_session] = _override_db
    app.dependency_overrides[schema_router_module.get_current_user] = _override_user
    return TestClient(app)


def test_import_csv_creates_table_and_exposes_it_in_schema(db_session: AsyncSession) -> None:
    client = _build_client(db_session)
    table_name = f"csv_demo_{uuid4().hex[:8]}"
    snapshot_path = Path(settings.csv_import_storage_dir) / "77" / f"{table_name}.csv"

    try:
        response = client.post(
            "/api/v1/schema/import-csv",
            files={"file": ("demo.csv", "id,name\n1,Ada\n2,Bob\n", "text/csv")},
            data={"table_name": table_name},
        )

        assert response.status_code == 201
        payload = response.json()
        assert payload["schema"] == "public"
        assert payload["table_name"] == table_name
        assert payload["columns"] == ["id", "name"]
        assert payload["imported_rows"] == 2
        assert payload["description"] == f"Table '{table_name}' imported from 'demo.csv' (rows: 2)."
        assert snapshot_path.exists()

        schema_response = client.get("/api/v1/schema")
        assert schema_response.status_code == 200
        tables = schema_response.json()["tables"]
        imported_table = next(
            (
                table
                for table in tables
                if table.get("schema") == "public" and table.get("name") == table_name
            ),
            None,
        )
        assert imported_table is not None
        assert [column["name"] for column in imported_table["columns"]] == ["id", "name"]

        delete_response = client.delete(f"/api/v1/schema/csv-imports/{table_name}")
        assert delete_response.status_code == 204
        assert not snapshot_path.exists()
    finally:
        _run(db_session.execute(text(f'DROP TABLE IF EXISTS "public"."{table_name}"')))
        _run(db_session.commit())
        snapshot_path.unlink(missing_ok=True)
