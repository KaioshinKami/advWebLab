import asyncio
import json
import secrets
import time
from collections import defaultdict

from fastapi import WebSocket, WebSocketDisconnect

from config import settings
from db import SessionLocal
from models import User


class Hub:
    def __init__(self):
        self.loop = None
        self.tickets = {}
        self.clients = defaultdict(set)

    def ticket(self, user_id):
        now = time.monotonic()
        self.tickets = {k: v for k, v in self.tickets.items() if v[1] > now}
        value = secrets.token_urlsafe(32)
        self.tickets[value] = (user_id, now + 30)
        return {"ticket": value, "expiresIn": 30}

    def publish(self, event):
        if self.loop is not None:
            self.loop.call_soon_threadsafe(lambda: asyncio.create_task(self.broadcast(event)))

    async def broadcast(self, event):
        async def send(user_id, ws):
            try:
                await asyncio.wait_for(ws.send_json(event), timeout=1)
            except Exception:
                self.clients[user_id].discard(ws)

        await asyncio.gather(*(send(uid, ws) for uid, clients in list(self.clients.items()) for ws in list(clients)))

    async def connect(self, ws: WebSocket):
        if ws.headers.get("origin") != settings.frontend_origin:
            await ws.close()
            return
        ticket = self.tickets.pop(ws.query_params.get("ticket", ""), None)
        if ticket is None or ticket[1] < time.monotonic():
            await ws.close()
            return
        user_id = ticket[0]
        with SessionLocal() as db:
            if db.get(User, user_id) is None:
                await ws.close()
                return
        await ws.accept()
        if len(self.clients[user_id]) >= 5:
            await ws.close(code=4429)
            return
        self.clients[user_id].add(ws)
        try:
            while True:
                packet = await ws.receive()
                if packet["type"] == "websocket.disconnect":
                    return
                message = packet.get("text")
                if message is None:
                    await ws.close(code=1008)
                    return
                if len(message.encode()) > 1024:
                    await ws.close(code=1008)
                    return
                try:
                    value = json.loads(message)
                except ValueError:
                    value = None
                if value != {"type": "ping"}:
                    await ws.close(code=1008)
                    return
                await ws.send_json({"type": "pong"})
        except (WebSocketDisconnect, RuntimeError):
            pass
        finally:
            self.clients[user_id].discard(ws)
            if not self.clients[user_id]:
                self.clients.pop(user_id, None)


hub = Hub()
