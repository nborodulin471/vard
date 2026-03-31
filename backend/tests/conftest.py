from __future__ import annotations

import asyncio
from dataclasses import dataclass
from types import SimpleNamespace
from typing import Any
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1 import ai as ai_router_module
from app.core.ai_config import ai_settings
from app.db import SessionLocal
from app.models import Cell, CellExecutionStatus, CellLanguage, CellType, Notebook, NotebookMember, NotebookRole, Project, User
from app.services.ai import OllamaAIService


def _run(coro: Any) -> Any:
    return asyncio.run(coro)


@dataclass(slots=True)
class TestNotebookEntities:
    user: User
    project: Project
    notebook: Notebook
    code_cell: Cell
    sql_cell: Cell


class TestEntityFactory:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.created_user_ids: list[int] = []

    async def create_user_project_notebook_cells(self) -> TestNotebookEntities:
        suffix = uuid4().hex[:10]
        user = User(
            email=f"ai-live-{suffix}@vard.local",
            name=f"AI Live {suffix}",
            password_hash="not-used-in-live-ai-tests",
        )
        self.db.add(user)
        await self.db.flush()

        project = Project(
            owner_id=user.id,
            name=f"AI Integration Project {suffix}",
            description="Live Ollama integration test entities.",
        )
        self.db.add(project)
        await self.db.flush()

        notebook = Notebook(
            project_id=project.id,
            title=f"AI Integration Notebook {suffix}",
        )
        self.db.add(notebook)
        await self.db.flush()

        membership = NotebookMember(
            user_id=user.id,
            notebook_id=notebook.id,
            role=NotebookRole.OWNER,
        )
        self.db.add(membership)

        code_cell = Cell(
            notebook_id=notebook.id,
            order_index=0,
            type=CellType.CODE,
            language=CellLanguage.PYTHON,
            source="print('hello from ai integration')",
            output=None,
            execution_status=CellExecutionStatus.IDLE,
        )
        sql_cell = Cell(
            notebook_id=notebook.id,
            order_index=1,
            type=CellType.CODE,
            language=CellLanguage.SQL,
            source="SELECT 1 AS one",
            output=None,
            execution_status=CellExecutionStatus.IDLE,
        )
        self.db.add_all([code_cell, sql_cell])
        await self.db.commit()

        self.created_user_ids.append(user.id)

        return TestNotebookEntities(
            user=user,
            project=project,
            notebook=notebook,
            code_cell=code_cell,
            sql_cell=sql_cell,
        )

    async def cleanup(self) -> None:
        if not self.created_user_ids:
            return
        await self.db.execute(delete(User).where(User.id.in_(self.created_user_ids)))
        await self.db.commit()


@pytest.fixture(scope="session")
def live_ollama_env() -> dict[str, str]:
    ai_settings.ai_provider = "ollama"
    ai_settings.ollama_base_url = "http://host.docker.internal:11434"
    ai_settings.ollama_model = "qwen2.5-coder:1.5b"
    return {
        "AI_PROVIDER": ai_settings.ai_provider,
        "OLLAMA_BASE_URL": ai_settings.ollama_base_url,
        "OLLAMA_MODEL": ai_settings.ollama_model,
    }


@pytest.fixture(scope="session")
def require_live_ollama(live_ollama_env: dict[str, str]) -> None:
    is_available, detail = _run(
        OllamaAIService.check_availability(
            base_url=live_ollama_env["OLLAMA_BASE_URL"],
            model_name=live_ollama_env["OLLAMA_MODEL"],
            timeout_seconds=20,
        )
    )
    if not is_available:
        pytest.skip(f"Live Ollama is unavailable: {detail}")


@pytest.fixture
def db_session() -> AsyncSession:
    session = SessionLocal()
    try:
        yield session
    finally:
        _run(session.close())


@pytest.fixture
def test_entities(db_session: AsyncSession) -> TestNotebookEntities:
    factory = TestEntityFactory(db_session)
    try:
        entities = _run(factory.create_user_project_notebook_cells())
        yield entities
    finally:
        _run(factory.cleanup())


@pytest.fixture
def ai_api_client(
    db_session: AsyncSession,
    live_ollama_env: dict[str, str],
    test_entities: TestNotebookEntities,
) -> TestClient:
    app = FastAPI()
    app.include_router(ai_router_module.router, prefix="/api/v1")

    async def _override_db() -> Any:
        yield db_session

    def _override_user() -> Any:
        return SimpleNamespace(id=test_entities.user.id)

    app.dependency_overrides[ai_router_module.get_db_session] = _override_db
    app.dependency_overrides[ai_router_module.get_current_user] = _override_user

    return TestClient(app)
