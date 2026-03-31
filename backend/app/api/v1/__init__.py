from fastapi import APIRouter

from app.api.v1.ai import router as ai_router
from app.api.v1.auth import router as auth_router
from app.api.v1.cells import router as cells_router
from app.api.v1.notebook_members import router as notebook_members_router
from app.api.v1.notebooks import router as notebooks_router
from app.api.health import router as health_router
from app.api.v1.projects import router as projects_router
from app.api.v1.schema import router as schema_router

v1_router = APIRouter(prefix="/api/v1")
v1_router.include_router(health_router)
v1_router.include_router(auth_router)
v1_router.include_router(projects_router)
v1_router.include_router(notebooks_router)
v1_router.include_router(notebook_members_router)
v1_router.include_router(cells_router)
v1_router.include_router(ai_router)
v1_router.include_router(schema_router)
