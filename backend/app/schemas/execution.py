from typing import Literal

from pydantic import BaseModel, Field

from app.models.enums import CellExecutionStatus, CellLanguage

SQLCellValue = str | int | float | bool | None


class CellExecuteRequest(BaseModel):
    # Source is optional so UI can execute saved cell content without sending payload.
    source: str | None = None


class TextExecutionOutput(BaseModel):
    stdout: str = ""
    stderr: str = ""
    result: str | None = None


class TableExecutionOutput(BaseModel):
    columns: list[str] = Field(default_factory=list)
    rows: list[list[SQLCellValue]] = Field(default_factory=list)
    row_count: int = 0


class CellExecuteResponse(BaseModel):
    status: CellExecutionStatus
    language: CellLanguage
    output_type: Literal["text", "table"]
    output: TextExecutionOutput | TableExecutionOutput | None = None
    error: str | None = None
