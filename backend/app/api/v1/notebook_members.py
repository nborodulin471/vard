from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_notebook_member_service
from app.core.auth import get_current_user
from app.db import get_db_session
from app.models import User
from app.schemas import NotebookMemberInviteRequest, NotebookMemberRead, NotebookMemberRoleUpdate
from app.services import NotebookMemberService

router = APIRouter(tags=["notebook-members"])


@router.get("/notebooks/{notebook_id}/members", response_model=list[NotebookMemberRead])
async def list_notebook_members(
    notebook_id: int,
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_user),
    service: NotebookMemberService = Depends(get_notebook_member_service),
) -> list[NotebookMemberRead]:
    return await service.list_members(db, notebook_id, current_user.id)


@router.post(
    "/notebooks/{notebook_id}/members/invite",
    response_model=NotebookMemberRead,
    status_code=status.HTTP_201_CREATED,
)
async def invite_notebook_member(
    notebook_id: int,
    payload: NotebookMemberInviteRequest,
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_user),
    service: NotebookMemberService = Depends(get_notebook_member_service),
) -> NotebookMemberRead:
    return await service.invite_member(db, notebook_id, current_user.id, payload)


@router.patch("/notebooks/{notebook_id}/members/{target_user_id}", response_model=NotebookMemberRead)
async def update_notebook_member_role(
    notebook_id: int,
    target_user_id: int,
    payload: NotebookMemberRoleUpdate,
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_user),
    service: NotebookMemberService = Depends(get_notebook_member_service),
) -> NotebookMemberRead:
    return await service.update_member_role(db, notebook_id, target_user_id, current_user.id, payload)
