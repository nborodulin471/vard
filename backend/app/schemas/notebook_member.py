from datetime import datetime

from pydantic import BaseModel, Field

from app.models import NotebookRole


class NotebookMemberInviteRequest(BaseModel):
    email: str = Field(min_length=3, max_length=320)
    role: NotebookRole = NotebookRole.EDITOR


class NotebookMemberRoleUpdate(BaseModel):
    role: NotebookRole = Field(description="Allowed updates for MVP: editor/viewer")


class NotebookMemberRead(BaseModel):
    notebook_id: int
    user_id: int
    email: str
    name: str
    role: NotebookRole
    created_at: datetime
