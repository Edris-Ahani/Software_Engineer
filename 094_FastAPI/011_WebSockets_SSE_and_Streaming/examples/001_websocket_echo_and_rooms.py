"""
Example 001: WebSocket ConnectionManager with Rooms, Token Check, Echo, and Broadcast.

Demonstrates:
1. Validating an authentication token before accepting or continuing a WebSocket
   handshake, closing unauthorized sockets with code 1008 (Policy Violation).
2. Managing per-room active connections cleanly in a `ConnectionManager` with
   guaranteed cleanup inside `except WebSocketDisconnect` / `finally`.
3. Supporting both direct echo (`/ws/echo`) and room-scoped JSON broadcasting
   (`/ws/rooms/{room_id}`), tested with `TestClient.websocket_connect`.
"""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from fastapi import FastAPI, Query, WebSocket, WebSocketDisconnect, status
from fastapi.testclient import TestClient

VALID_WS_TOKENS: dict[str, str] = {
    "ws-token-alice": "alice",
    "ws-token-bob": "bob",
}


class ConnectionManager:
    """Tracks active WebSocket clients grouped by room name."""

    def __init__(self) -> None:
        self._rooms: dict[str, set[WebSocket]] = defaultdict(set)

    async def connect(self, room_id: str, websocket: WebSocket) -> None:
        await websocket.accept()
        self._rooms[room_id].add(websocket)

    def disconnect(self, room_id: str, websocket: WebSocket) -> None:
        room = self._rooms.get(room_id)
        if room is not None:
            room.discard(websocket)
            if not room:
                del self._rooms[room_id]

    async def broadcast_json(self, room_id: str, message: dict[str, Any]) -> None:
        """Broadcast a JSON payload to every live socket in the room."""
        dead_sockets: list[WebSocket] = []
        for connection in list(self._rooms.get(room_id, set())):
            try:
                await connection.send_json(message)
            except RuntimeError:
                dead_sockets.append(connection)
        for dead in dead_sockets:
            self.disconnect(room_id, dead)

    def room_size(self, room_id: str) -> int:
        return len(self._rooms.get(room_id, set()))


manager = ConnectionManager()
app = FastAPI(title="WebSocket Echo and Room Broadcast Demo")


@app.websocket("/ws/echo")
async def websocket_echo(websocket: WebSocket) -> None:
    """Simple bidirectional text echo endpoint."""
    await websocket.accept()
    try:
        while True:
            incoming = await websocket.receive_text()
            await websocket.send_text(f"echo: {incoming}")
    except WebSocketDisconnect:
        pass


@app.websocket("/ws/rooms/{room_id}")
async def websocket_room(
    websocket: WebSocket,
    room_id: str,
    token: str | None = Query(default=None),
) -> None:
    """Authenticated room chat endpoint broadcasting JSON messages to all room members."""
    username = VALID_WS_TOKENS.get(token or "")
    if username is None:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION, reason="Invalid token")
        return

    await manager.connect(room_id, websocket)
    try:
        await manager.broadcast_json(
            room_id,
            {
                "event": "join",
                "room": room_id,
                "user": username,
                "members": manager.room_size(room_id),
            },
        )
        while True:
            text = await websocket.receive_text()
            await manager.broadcast_json(
                room_id,
                {
                    "event": "message",
                    "room": room_id,
                    "user": username,
                    "text": text,
                },
            )
    except WebSocketDisconnect:
        manager.disconnect(room_id, websocket)
        await manager.broadcast_json(
            room_id,
            {
                "event": "leave",
                "room": room_id,
                "user": username,
                "members": manager.room_size(room_id),
            },
        )


if __name__ == "__main__":
    with TestClient(app) as client:
        # 1. Echo test
        with client.websocket_connect("/ws/echo") as ws_echo:
            ws_echo.send_text("hello fastapi")
            reply = ws_echo.receive_text()
            print("WS /ws/echo ->", reply)
            assert reply == "echo: hello fastapi"

        # 2. Unauthorized room connection rejected with 1008 Policy Violation
        rejected_code: int | None = None
        try:
            with client.websocket_connect("/ws/rooms/general?token=invalid"):
                pass
        except WebSocketDisconnect as exc:
            rejected_code = exc.code
        print("Unauthorized WS close code ->", rejected_code)
        assert rejected_code == status.WS_1008_POLICY_VIOLATION

        # 3. Two authenticated clients join the same room and exchange broadcasts
        with client.websocket_connect("/ws/rooms/engineering?token=ws-token-alice") as ws_alice:
            alice_join = ws_alice.receive_json()
            print("Alice received ->", alice_join)
            assert alice_join["event"] == "join" and alice_join["members"] == 1

            with client.websocket_connect("/ws/rooms/engineering?token=ws-token-bob") as ws_bob:
                # Both Alice and Bob receive Bob's join event
                alice_sees_bob = ws_alice.receive_json()
                bob_join = ws_bob.receive_json()
                assert alice_sees_bob["user"] == "bob" and alice_sees_bob["members"] == 2
                assert bob_join["user"] == "bob" and bob_join["members"] == 2

                # Alice broadcasts a message; both clients receive it
                ws_alice.send_text("Deployment succeeded!")
                msg_for_alice = ws_alice.receive_json()
                msg_for_bob = ws_bob.receive_json()
                print("Broadcast received by Bob ->", msg_for_bob)
                assert msg_for_alice["text"] == "Deployment succeeded!"
                assert msg_for_bob == msg_for_alice

            # Bob disconnected; Alice receives Bob's leave notification
            leave_msg = ws_alice.receive_json()
            print("Alice received leave ->", leave_msg)
            assert leave_msg["event"] == "leave" and leave_msg["members"] == 1

        assert manager.room_size("engineering") == 0

    print("All WebSocket echo, auth, and room broadcast assertions passed.")
