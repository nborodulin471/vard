from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, Field


class CellEventType(str, Enum):
    CREATE_CELL = "create_cell"
    UPDATE_CELL = "update_cell"
    DELETE_CELL = "delete_cell"
    REORDER_CELLS = "reorder_cells"


class NotebookCellEventIn(BaseModel):
    type: Literal["cell_event"]
    event: CellEventType
    payload: dict[str, Any] = Field(default_factory=dict)


class NotebookCellEventOut(BaseModel):
    type: Literal["cell_event"] = "cell_event"
    notebook_id: int
    event: CellEventType
    payload: dict[str, Any] = Field(default_factory=dict)
    source_client_id: str
    server_ts: str


class NotebookJoinAck(BaseModel):
    type: Literal["join_ack"] = "join_ack"
    notebook_id: int
    client_id: str
    server_ts: str


class NotebookRealtimeError(BaseModel):
    type: Literal["error"] = "error"
    detail: str
