from __future__ import annotations

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock

from app.realtime.notebook_hub import NotebookRealtimeHub
from app.realtime.schemas import CellEventType, NotebookCellEventOut


def _run(coro):
    return asyncio.run(coro)


def _build_event() -> NotebookCellEventOut:
    return NotebookCellEventOut(
        notebook_id=10,
        event=CellEventType.UPDATE_CELL,
        payload={"cell_id": 1},
        source_client_id="client-a",
        server_ts="2026-03-29T12:00:00Z",
    )


def test_hub_connects_and_disconnects_websocket_room() -> None:
    hub = NotebookRealtimeHub()
    websocket = SimpleNamespace(accept=AsyncMock(), send_json=AsyncMock())

    connection_id = _run(hub.connect(10, websocket, "client-a"))

    websocket.accept.assert_awaited_once()
    assert 10 in hub._rooms
    assert connection_id in hub._rooms[10]

    hub.disconnect(10, connection_id)

    assert 10 not in hub._rooms


def test_hub_broadcasts_event_to_all_connections() -> None:
    hub = NotebookRealtimeHub()
    websocket_a = SimpleNamespace(accept=AsyncMock(), send_json=AsyncMock())
    websocket_b = SimpleNamespace(accept=AsyncMock(), send_json=AsyncMock())

    _run(hub.connect(10, websocket_a, "client-a"))
    _run(hub.connect(10, websocket_b, "client-b"))
    event = _build_event()

    _run(hub.broadcast_cell_event(10, event))

    payload = event.model_dump(mode="json")
    websocket_a.send_json.assert_awaited_once_with(payload)
    websocket_b.send_json.assert_awaited_once_with(payload)


def test_hub_prunes_failed_connections_after_broadcast() -> None:
    hub = NotebookRealtimeHub()
    failing_socket = SimpleNamespace(accept=AsyncMock(), send_json=AsyncMock(side_effect=RuntimeError("closed")))
    healthy_socket = SimpleNamespace(accept=AsyncMock(), send_json=AsyncMock())

    failing_connection_id = _run(hub.connect(10, failing_socket, "client-a"))
    healthy_connection_id = _run(hub.connect(10, healthy_socket, "client-b"))

    _run(hub.broadcast_cell_event(10, _build_event()))

    assert failing_connection_id not in hub._rooms[10]
    assert healthy_connection_id in hub._rooms[10]
    healthy_socket.send_json.assert_awaited_once()
