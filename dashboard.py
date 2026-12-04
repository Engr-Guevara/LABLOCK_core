"""Dashboard + kiosk-monitor gateway.
  WS   /ws                      live events (state changes, prompts, inspections, alerts)
  GET  /state                   current snapshot
  POST /choice                  answer an on-screen prompt   {"choice": "borrow"}
  POST /admin/unlock/{locker}   remote unlock               (X-Admin-Key header)
  POST /admin/enroll            enroll a fingerprint        (X-Admin-Key header)
  POST /dev/scan/{slot}         fake a fingerprint scan     (mock mode only)
The kiosk monitor is just a browser on static/index.html (or your real dashboard)
subscribed to /ws."""
import asyncio
import json
import os
from collections import deque
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Header, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from pydantic import BaseModel

import config

STATIC = os.path.join(os.path.dirname(os.path.dirname(__file__)), "static")


class Choice(BaseModel):
    choice: str


class Enroll(BaseModel):
    student_id: int
    finger: str = "right_index"


def create_app(controller, broker, bus) -> FastAPI:
    clients: set = set()
    history: deque = deque(maxlen=50)
    ctx = {"loop": None}

    @asynccontextmanager
    async def lifespan(app):
        ctx["loop"] = asyncio.get_running_loop()
        yield

    app = FastAPI(title="Lab Station Dashboard Gateway", lifespan=lifespan)

    async def broadcast(ev):
        for ws in list(clients):
            try:
                await ws.send_json(ev)
            except Exception:
                clients.discard(ws)

    def on_event(ev):                       
        history.append(ev)
        if ctx["loop"]:
            asyncio.run_coroutine_threadsafe(broadcast(ev), ctx["loop"])

    bus.subscribe(on_event)

    def require_admin(x_admin_key: str = Header(...)):
        if x_admin_key != config.ADMIN_KEY:
            raise HTTPException(401, "Bad admin key")

    def snapshot():
        return {"type": "snapshot", "state": controller.state,
                "pending": broker.pending, "history": list(history),
                "lockers": config.LOCKERS}

    @app.get("/")
    def index():
        return FileResponse(os.path.join(STATIC, "index.html"))

    @app.get("/state")
    def state():
        return snapshot()

    @app.websocket("/ws")
    async def ws_endpoint(ws: WebSocket):
        await ws.accept()
        clients.add(ws)
        await ws.send_json(snapshot())
        try:
            while True:
                msg = json.loads(await ws.receive_text())
                if "choice" in msg:          
                    broker.submit_choice(msg["choice"])
        except (WebSocketDisconnect, ValueError):
            pass
        finally:
            clients.discard(ws)

    @app.post("/choice")
    def choice(body: Choice):
        broker.submit_choice(body.choice)
        return {"ok": True}

    @app.post("/admin/unlock/{locker}", dependencies=[Depends(require_admin)])
    def admin_unlock(locker: int):
        if locker not in config.LOCKERS:
            raise HTTPException(404, "No such locker")
        return {"ok": controller.admin_unlock(locker)}

    @app.post("/admin/enroll", dependencies=[Depends(require_admin)])
    def admin_enroll(body: Enroll):
        return {"ok": controller.enroll_student(body.student_id, body.finger)}

    if hasattr(controller.fp, "inject"):     
        @app.post("/dev/scan/{slot}")
        def dev_scan(slot: int):
            controller.fp.inject(slot)
            return {"ok": True}

    return app