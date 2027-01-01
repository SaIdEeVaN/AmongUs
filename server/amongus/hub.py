"""WebSocket hub. Handlers never touch sockets; the tick loop decides when to push, and a push is only a
nudge ("state version N is ready") that clients answer by refetching. That keeps every client consistent
even if a push is lost, and a lost socket falls back to polling.

The tick loop also runs the round clock, so it must never wait on one client: a laptop that stops reading fills its
connection's buffer and a send to it then never returns. Sends go out together and each has a deadline.
"""
import asyncio
import json
import threading

SEND_SECONDS = 1.0


class Hub:
    def __init__(self):
        self.clients = set()
        self.team_sockets = {}  # websocket -> team_id (verified via session token)
        self._team_lock = threading.Lock()
        self._closing = set()  # keeps the close tasks alive until they finish

    async def connect(self, websocket):
        await websocket.accept()
        self.clients.add(websocket)

    def remove(self, websocket):
        self.clients.discard(websocket)
        with self._team_lock:
            self.team_sockets.pop(websocket, None)

    def mark_team(self, websocket, team_id):
        if websocket in self.clients and team_id:
            with self._team_lock:
                self.team_sockets[websocket] = team_id

    def clear_team(self, websocket):
        with self._team_lock:
            self.team_sockets.pop(websocket, None)

    def online_team_ids(self):
        with self._team_lock:
            return set(self.team_sockets.values())

    async def broadcast(self, message):
        text = json.dumps(message)
        await asyncio.gather(*(self._send(websocket, text) for websocket in list(self.clients)))

    async def _send(self, websocket, text):
        try:
            await asyncio.wait_for(websocket.send_text(text), SEND_SECONDS)
        except Exception:  # gone, or too slow to keep up: it polls until it connects again
            self.remove(websocket)
            task = asyncio.ensure_future(self._close(websocket))
            self._closing.add(task)
            task.add_done_callback(self._closing.discard)

    async def _close(self, websocket):
        try:
            await asyncio.wait_for(websocket.close(code=1008), SEND_SECONDS)
        except Exception:
            pass

    def count(self):
        return len(self.clients)
