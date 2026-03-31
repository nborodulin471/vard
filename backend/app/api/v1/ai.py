from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_ai_assistant_service
from app.core.auth import get_current_user
from app.db import get_db_session
from app.models import User
from app.schemas.ai import AIHealthResponse, AIAutocompleteRequest, AIAutocompleteResponse, AISuggestRequest, AISuggestResponse
from app.services.ai import AIProviderError
from app.services.ai_assistant_service import AIAssistantService

router = APIRouter(prefix="/ai", tags=["ai"])


@router.post("/suggest", response_model=AISuggestResponse)
async def suggest_cell_improvement(
    payload: AISuggestRequest,
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_user),
    service: AIAssistantService = Depends(get_ai_assistant_service),
) -> AISuggestResponse:
    try:
        return await service.suggest(db, current_user.id, payload)
    except AIProviderError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.client_message) from exc


@router.post("/autocomplete", response_model=AIAutocompleteResponse)
async def autocomplete_cell_source(
    payload: AIAutocompleteRequest,
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_user),
    service: AIAssistantService = Depends(get_ai_assistant_service),
) -> AIAutocompleteResponse:
    try:
        return await service.autocomplete(db, current_user.id, payload)
    except AIProviderError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.client_message) from exc


@router.get("/health", response_model=AIHealthResponse)
async def ai_provider_health(
    current_user: User = Depends(get_current_user),
    service: AIAssistantService = Depends(get_ai_assistant_service),
) -> AIHealthResponse:
    _ = current_user.id
    return await service.health()
