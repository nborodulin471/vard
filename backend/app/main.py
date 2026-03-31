from datetime import datetime, UTC
from contextlib import asynccontextmanager
import logging
from urllib.parse import parse_qs
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Query, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from pydantic import ValidationError
from starlette.websockets import WebSocketState
try:
    # Current pycrdt packages expose websocket server under `pycrdt.websocket`.
    from pycrdt.websocket import ASGIServer, WebsocketServer
except ModuleNotFoundError:  # pragma: no cover - compatibility fallback for legacy package layout.
    from pycrdt_websocket import ASGIServer, WebsocketServer

from app.api import api_router
from app.core.ai_config import ai_settings
from app.core.config import settings
from app.core.security import decode_access_token
from app.db import SessionLocal
from app.realtime import notebook_realtime_hub
from app.realtime.schemas import (
    CellEventType,
    NotebookCellEventIn,
    NotebookCellEventOut,
    NotebookJoinAck,
    NotebookRealtimeError,
)
from app.services import NotebookAccessService
from app.services.ai import OllamaAIService

yjs_websocket_server = WebsocketServer()
yjs_asgi_server = ASGIServer(yjs_websocket_server)
notebook_access_service = NotebookAccessService()
_ = ai_settings  # Eager settings load validates AI provider configuration on app startup.
logger = logging.getLogger(__name__)

MUTATING_CELL_EVENTS = {
    CellEventType.CREATE_CELL,
    CellEventType.UPDATE_CELL,
    CellEventType.DELETE_CELL,
    CellEventType.REORDER_CELLS,
}


def _ws_close_code_from_http_status(http_status: int) -> int:
    if http_status == 401:
        return 4401
    if http_status == 403:
        return 4403
    if http_status == 404:
        return 4404
    return 1011


def _extract_user_id_from_token(token: str | None) -> int | None:
    if not token:
        return None

    try:
        payload = decode_access_token(token)
        subject = payload.get("sub")
        return int(subject) if subject is not None else None
    except (TypeError, ValueError):
        return None


def _extract_notebook_id_from_yjs_scope(scope: dict) -> int | None:
    path = str(scope.get("path") or "")
    for segment in path.split("/"):
        if not segment.startswith("notebook-"):
            continue

        raw_id = segment.removeprefix("notebook-").strip()
        if not raw_id.isdigit():
            return None
        return int(raw_id)
    return None


def _extract_query_params(scope: dict) -> dict[str, list[str]]:
    query_bytes = scope.get("query_string", b"")
    if not isinstance(query_bytes, (bytes, bytearray)):
        return {}
    return parse_qs(query_bytes.decode("utf-8"), keep_blank_values=False)


async def _safe_websocket_send_json(websocket: WebSocket, payload: dict) -> bool:
    # Client may disconnect between receive and server reply; this must not escalate to ASGI error logs.
    if websocket.client_state == WebSocketState.DISCONNECTED:
        return False

    try:
        await websocket.send_json(payload)
        return True
    except WebSocketDisconnect:
        return False
    except Exception as exc:  # noqa: BLE001 - transport-level disconnect may bubble up from ASGI server internals.
        logger.debug("WebSocket send skipped due to closed connection: %s", type(exc).__name__)
        return False


class AuthenticatedYjsASGI:
    def __init__(self, wrapped_app) -> None:
        self.wrapped_app = wrapped_app

    async def __call__(self, scope, receive, send):  # noqa: ANN001 - ASGI callable signature.
        if scope.get("type") != "websocket":
            await self.wrapped_app(scope, receive, send)
            return

        notebook_id = _extract_notebook_id_from_yjs_scope(scope)
        query = _extract_query_params(scope)
        token = query.get("token", [None])[0]
        user_id = _extract_user_id_from_token(token)

        if user_id is None or notebook_id is None:
            await send({"type": "websocket.close", "code": 4401})
            return

        async with SessionLocal() as db:
            try:
                # Yjs is used for text editing, so write-level access is required.
                await notebook_access_service.ensure_access(
                    db,
                    notebook_id,
                    user_id,
                    NotebookAccessService.EDIT_ROLES,
                )
            except HTTPException as error:
                await send({"type": "websocket.close", "code": _ws_close_code_from_http_status(error.status_code)})
                return

        await self.wrapped_app(scope, receive, send)


@asynccontextmanager
async def lifespan(_: FastAPI):
    await _run_ai_startup_check()
    # Runs shared Yjs websocket server in-process for MVP deployment.
    async with yjs_websocket_server:
        yield


async def _run_ai_startup_check() -> None:
    if ai_settings.ai_provider != "ollama":
        return

    is_available, detail = await OllamaAIService.check_availability(
        base_url=ai_settings.ollama_base_url,
        model_name=ai_settings.ollama_model,
        timeout_seconds=ai_settings.ollama_timeout_seconds,
    )
    if is_available:
        logger.info("AI startup-check passed: %s", detail)
        return

    message = f"AI startup-check failed: {detail}"
    logger.warning("%s Continuing startup in degraded AI mode.", message)


app = FastAPI(
    title="Collaborative Data IDE API",
    version="0.1.0",
    description="MVP scaffold backend for collaborative analytics IDE",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router)
# Yjs provider endpoint (room path is appended by y-websocket client).
app.mount("/ws/yjs", AuthenticatedYjsASGI(yjs_asgi_server))


@app.websocket("/ws/notebooks/{notebook_id}")
async def websocket_notebook_room(
    websocket: WebSocket,
    notebook_id: int,
    client_id: str | None = Query(default=None),
    token: str | None = Query(default=None),
) -> None:
    user_id = _extract_user_id_from_token(token)
    if user_id is None:
        await websocket.close(code=4401)
        return

    try:
        async with SessionLocal() as db:
            await notebook_access_service.ensure_access(
                db,
                notebook_id,
                user_id,
                NotebookAccessService.VIEW_ROLES,
            )
    except HTTPException as error:
        await websocket.close(code=_ws_close_code_from_http_status(error.status_code))
        return

    resolved_client_id = client_id or str(uuid4())
    connection_id = await notebook_realtime_hub.connect(notebook_id, websocket, resolved_client_id)

    join_ack_sent = await _safe_websocket_send_json(
        websocket,
        NotebookJoinAck(
            notebook_id=notebook_id,
            client_id=resolved_client_id,
            server_ts=datetime.now(UTC).isoformat(),
        ).model_dump(mode="json"),
    )
    if not join_ack_sent:
        notebook_realtime_hub.disconnect(notebook_id, connection_id)
        return

    try:
        while True:
            raw_message = await websocket.receive_json()
            try:
                message = NotebookCellEventIn.model_validate(raw_message)
            except ValidationError:
                error_sent = await _safe_websocket_send_json(
                    websocket,
                    NotebookRealtimeError(detail="Invalid websocket event payload.").model_dump(mode="json"),
                )
                if not error_sent:
                    break
                continue

            if message.event in MUTATING_CELL_EVENTS:
                try:
                    async with SessionLocal() as db:
                        await notebook_access_service.ensure_access(
                            db,
                            notebook_id,
                            user_id,
                            NotebookAccessService.EDIT_ROLES,
                        )
                except HTTPException:
                    error_sent = await _safe_websocket_send_json(
                        websocket,
                        NotebookRealtimeError(detail="Notebook write access denied.").model_dump(mode="json"),
                    )
                    if not error_sent:
                        break
                    continue

            # Server stamps metadata for deterministic fanout payload.
            outgoing_event = NotebookCellEventOut(
                notebook_id=notebook_id,
                event=message.event,
                payload=message.payload,
                source_client_id=resolved_client_id,
                server_ts=datetime.now(UTC).isoformat(),
            )
            await notebook_realtime_hub.broadcast_cell_event(notebook_id, outgoing_event)
    except WebSocketDisconnect:
        pass
    finally:
        notebook_realtime_hub.disconnect(notebook_id, connection_id)
