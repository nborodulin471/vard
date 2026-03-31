from dataclasses import dataclass
from typing import Protocol

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.enums import CellExecutionStatus
from app.schemas.execution import SQLCellValue


@dataclass(slots=True)
class TextExecutionResult:
    stdout: str
    stderr: str
    status: CellExecutionStatus
    result: str | None = None


@dataclass(slots=True)
class TableExecutionResult:
    columns: list[str]
    rows: list[list[SQLCellValue]]
    row_count: int
    status: CellExecutionStatus
    error: str | None = None


class TextCodeExecutor(Protocol):
    async def execute(self, source: str, *, user_id: int | None = None) -> TextExecutionResult:
        ...


class TableCodeExecutor(Protocol):
    async def execute(self, db: AsyncSession, source: str) -> TableExecutionResult:
        ...
