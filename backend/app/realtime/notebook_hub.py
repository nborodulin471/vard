from dataclasses import dataclass
import logging
from uuid import uuid4

from fastapi import WebSocket

from app.realtime.schemas import NotebookCellEventOut


@dataclass(slots=True)
class NotebookConnection:
    connection_id: str
    client_id: str
    websocket: WebSocket


logger = logging.getLogger(__name__)


class NotebookRealtimeHub:
    """In-memory hub для fanout websocket-событий по комнатам ноутбуков."""

    def __init__(self) -> None:
        self._rooms: dict[int, dict[str, NotebookConnection]] = {}

    async def connect(self, notebook_id: int, websocket: WebSocket, client_id: str) -> str:
        """Регистрирует websocket-подключение в комнате ноутбука."""
        await websocket.accept()
        connection_id = str(uuid4())
        room = self._rooms.setdefault(notebook_id, {})
        room[connection_id] = NotebookConnection(
            connection_id=connection_id,
            client_id=client_id,
            websocket=websocket,
        )
        return connection_id

    def disconnect(self, notebook_id: int, connection_id: str) -> None:
        """Удаляет websocket-подключение из комнаты ноутбука."""
        room = self._rooms.get(notebook_id)
        if room is None:
            return

        room.pop(connection_id, None)
        if not room:
            self._rooms.pop(notebook_id, None)

    async def broadcast_cell_event(self, notebook_id: int, event: NotebookCellEventOut) -> None:
        """Отправляет событие всем участникам комнаты и очищает битые подключения."""
        room = self._rooms.get(notebook_id)
        if room is None:
            return

        disconnected_ids: list[str] = []
        payload = event.model_dump(mode="json")

        # Best-effort fanout for MVP; disconnected sockets are pruned after send attempts.
        for connection_id, connection in list(room.items()):
            try:
                await connection.websocket.send_json(payload)
            except Exception:  # noqa: BLE001 - websocket failures should not crash broadcast loop.
                logger.debug(
                    "Dropping websocket connection %s in notebook %s after send failure.",
                    connection_id,
                    notebook_id,
                )
                disconnected_ids.append(connection_id)

        for connection_id in disconnected_ids:
            self.disconnect(notebook_id, connection_id)
