from collections.abc import Sequence
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    description: str | None = None


class ProjectUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = None


class ProjectRead(BaseModel):
    id: int
    owner_id: int
    name: str
    description: str | None = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


def build_project_read(project: object) -> ProjectRead:
    return ProjectRead(
        id=int(getattr(project, "id")),
        owner_id=int(getattr(project, "owner_id")),
        name=str(getattr(project, "name")),
        description=getattr(project, "description"),
        created_at=getattr(project, "created_at"),
        updated_at=getattr(project, "updated_at"),
    )


def build_project_read_list(projects: Sequence[object]) -> list[ProjectRead]:
    return [build_project_read(project) for project in projects]
