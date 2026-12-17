"""WebSocket hub. Handlers never touch sockets; the tick loop decides when to push, and a push is only a
nudge ("state version N is ready") that clients answer by refetching. That keeps every client consistent
even if a push is lost, and a lost socket falls back to polling.
"""
import json


class Hub:
    def __init__(self):
        self.clients = set()

    async def connect(self, websocket):
        await websocket.accept()
        self.clients.add(websocket)

    def remove(self, websocket):
        self.clients.discard(websocket)

    async def broadcast(self, message):
        text = json.dumps(message)
        dead = []
        for websocket in list(self.clients):
            try:
                await websocket.send_text(text)
            except Exception:
                dead.append(websocket)
        for websocket in dead:
            self.remove(websocket)

    def count(self):
        return len(self.clients)
