from collections.abc import Sequence
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class NotebookCreate(BaseModel):
    title: str = Field(min_length=1, max_length=255)


class NotebookUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=255)


class NotebookRead(BaseModel):
    id: int
    project_id: int
    title: str
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


def build_notebook_read(notebook: object) -> NotebookRead:
    return NotebookRead(
        id=int(getattr(notebook, "id")),
        project_id=int(getattr(notebook, "project_id")),
        title=str(getattr(notebook, "title")),
        created_at=getattr(notebook, "created_at"),
        updated_at=getattr(notebook, "updated_at"),
    )


def build_notebook_read_list(notebooks: Sequence[object]) -> list[NotebookRead]:
    return [build_notebook_read(notebook) for notebook in notebooks]
