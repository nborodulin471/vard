from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import CellExecutionStatus, CellLanguage, CellType
from app.schemas.cell_output import CellOutput, parse_cell_output


class CellCreate(BaseModel):
    order_index: int = Field(ge=0)
    type: CellType
    language: CellLanguage
    source: str = ""
    output: CellOutput | None = None
    execution_status: CellExecutionStatus = CellExecutionStatus.IDLE


class CellUpdate(BaseModel):
    order_index: int | None = Field(default=None, ge=0)
    type: CellType | None = None
    language: CellLanguage | None = None
    source: str | None = None
    output: CellOutput | None = None
    execution_status: CellExecutionStatus | None = None


class CellRead(BaseModel):
    id: int
    notebook_id: int
    order_index: int
    type: CellType
    language: CellLanguage
    source: str
    output: CellOutput | None = None
    execution_status: CellExecutionStatus
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


def build_cell_read(cell: object) -> CellRead:
    return CellRead(
        id=int(getattr(cell, "id")),
        notebook_id=int(getattr(cell, "notebook_id")),
        order_index=int(getattr(cell, "order_index")),
        type=getattr(cell, "type"),
        language=getattr(cell, "language"),
        source=str(getattr(cell, "source")),
        output=parse_cell_output(getattr(cell, "output")),
        execution_status=getattr(cell, "execution_status"),
        created_at=getattr(cell, "created_at"),
        updated_at=getattr(cell, "updated_at"),
    )
