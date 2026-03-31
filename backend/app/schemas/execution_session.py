from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import ExecutionSessionStatus


class ExecutionSessionCreate(BaseModel):
    user_id: int = Field(gt=0)
    notebook_id: int = Field(gt=0)
    status: ExecutionSessionStatus = ExecutionSessionStatus.ACTIVE


class ExecutionSessionRead(BaseModel):
    id: int
    user_id: int
    notebook_id: int
    status: ExecutionSessionStatus
    started_at: datetime
    ended_at: datetime | None = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)
