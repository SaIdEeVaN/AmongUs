"""App factory: wires the pack, sandbox, game and routes, and runs the one tick loop."""
import asyncio
import json
import os
import secrets as pysecrets
import time
from contextlib import asynccontextmanager
from pathlib import Path
from .file_security import owner_only
from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import MutableHeaders

from . import config, sandbox
from .api import build_router, install_error_handlers, spa_response
from .db import Database
from .game import Game
from .guard import Guard, RequestBodies
from .hub import Hub
from .pack import Pack
from .sandbox_db import SandboxManager

REPO = Path(__file__).resolve().parents[2]
PING_GAP = 0.2
STAFF = {"admin": ("admin", None), "mc": ("mc", None), "judge1": ("judge", None), "judge2": ("judge", None)}


def load_secrets(data_dir, demo):
    """Event secrets live in data/secrets.json, which is git-ignored. Created on first start."""
    path = Path(data_dir) / "secrets.json"
    shared = config.env("STAFF_PASSWORD")  # a hosted demo sets one password for every staff account
    make = (lambda: shared) if shared else ((lambda: "demo") if demo else (lambda: pysecrets.token_urlsafe(6)))
    if path.exists():
        data = json.loads(path.read_text(encoding="utf-8"))
        missing = [name for name in staff_names() if name not in data["staff"]]
        if missing:  # a file written for five zones gains mod6..mod8 without touching the passwords already printed
            data["staff"].update({name: make() for name in missing})
            _write_secret_file(path, data)
        try:
            owner_only(None, path)
        except OSError:
            pass
        return data
    data = {"hmac_key": pysecrets.token_hex(32), "staff": {name: make() for name in staff_names()}}
    _write_secret_file(path, data)
    return data


def _write_secret_file(path, data):
    """Atomically persist credentials with owner-only permissions."""
    import tempfile
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=".secrets-", dir=path.parent)
    try:
        owner_only(fd, temporary)
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(data, stream, indent=2)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
        owner_only(None, path)
    finally:
        try:
            os.unlink(temporary)
        except FileNotFoundError:
            pass


def validate_cloud_configuration(data_dir, demo):
    """Fail closed on common unsafe cloud deployment configurations."""
    if config.env("CLOUD") != "1":
        return
    problems = []
    if demo or config.env("DEMO") == "1":
        problems.append("demo mode must be disabled")
    if Path(data_dir).resolve() != Path(config.env("DATA", data_dir)).resolve():
        problems.append("AMONGUS_DATA must point at the persistent volume")
    if config.env("PUBLIC") != "1":
        problems.append("AMONGUS_PUBLIC=1 is required behind the internet-facing proxy")
    if config.env("TRUST_PROXY", "0") != "1":
        problems.append("AMONGUS_TRUST_PROXY=1 is required for the single trusted TLS proxy")
    if config.env("GUARD", "1") == "0":
        problems.append("request protection cannot be disabled")
    if config.env("API_DOCS", "0") == "1":
        problems.append("API docs must be disabled in production")
    if config.env("RUNNER", "local").lower() != "docker":
        problems.append("AMONGUS_RUNNER=docker is required for isolated code execution")
    if config.env("UPLOADS", "1") != "1":
        problems.append("AMONGUS_UPLOADS=1 is required for event submissions")
    if not config.env("STANDBY_DIR"):
        problems.append("AMONGUS_STANDBY_DIR must point to an independent durable backup target")
    if problems:
        raise RuntimeError("Unsafe cloud configuration: " + "; ".join(problems))


def staff_names():
    """Every staff login: admin, MC, judges and one moderator per possible zone (the admin may choose up to MAX_ZONES)."""
    return list(STAFF) + ["mod%d" % z for z in range(1, config.MAX_ZONES + 1)]


def staff_accounts(secret_staff):
    accounts = {name: (role, None, secret_staff[name]) for name, (role, _zone) in STAFF.items()}
    for zone in range(1, config.MAX_ZONES + 1):
        accounts["mod%d" % zone] = ("moderator", zone, secret_staff["mod%d" % zone])
    return accounts


def lock_data_dir(data_dir):
    """One server per data folder: a second one would run the same clock and release every patch twice. The operating system
    drops the lock when the process ends, however it ends. Returns the open file that holds it."""
    held = open(Path(data_dir) / "server.lock", "a+")
    try:
        if os.name == "nt":
            import msvcrt
            held.seek(0)
            msvcrt.locking(held.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(held, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError as error:
        if os.name != "nt" and not isinstance(error, BlockingIOError):
            print("warning: this filesystem cannot lock %s, so a second server would not be noticed: %s" % (data_dir, error))
            return held
        held.close()
        raise RuntimeError("Another server is already running on %s. Stop it first, or choose another --data folder." % data_dir) from None
    return held


def create_app(data_dir=None, pack_dir=None, demo=None, now=time.time, scorer=None, inline_scoring=False, start_loops=True, lite=None):
    data_dir = Path(data_dir or config.env("DATA", REPO / "data"))
    data_dir.mkdir(parents=True, exist_ok=True)
    demo = bool(config.env("DEMO") == "1") if demo is None else demo
    validate_cloud_configuration(data_dir, demo)
    pack = Pack(pack_dir or config.env("PACK", REPO / "pack"))
    secrets = load_secrets(data_dir, demo)
    db = Database(data_dir / "event.sqlite", now=now)
    lite = bool(config.env("LITE") == "1") if lite is None else lite
    if scorer is None and lite:
        scorer = sandbox.make_lite_scorer(pack)  # runs no code; see its docstring for why uploads must stay off
        runner, runner_name = sandbox.LocalRunner(), "lite"
    elif scorer is None:
        runner = sandbox.select_runner()
        scorer = sandbox.make_scorer(pack, runner)
        runner_name = runner.name
    else:
        runner, runner_name = sandbox.LocalRunner(), "custom"
    # On a public host nothing a visitor sends is run by the server, unless its runner is isolated (Docker) or the organizer switches
    # uploads on knowingly with AMONGUS_UPLOADS=1: the local runner is not a security boundary.
    public = config.env("PUBLIC") == "1"
    uploads = config.env("UPLOADS", "0" if public and (demo or runner_name in ("local", "custom")) else "1") == "1" and not lite
    game = Game(db, pack, data_dir, scorer, now=now, hmac_key=secrets["hmac_key"], allow_uploads=uploads,
                runner_name=runner_name, inline_scoring=inline_scoring, demo=demo)
    game.vetter = lambda number, diff: sandbox.dynamic_vet(pack, number, diff, runner)
    # Run code for a compiled language (Java) happens here, in the same runner as scoring, and only where uploads are allowed.
    game.visible_runner = sandbox.make_visible_runner(pack, runner) if runner_name not in ("lite",) else None
    game.ensure_staff(staff_accounts(secrets["staff"]))
    hub = Hub()
    game.hub = hub
    sandbox_mgr = SandboxManager(data_dir, pack, now=now, hmac_key=secrets["hmac_key"])
    default_dist = REPO / "dist" if (REPO / "dist" / "index.html").exists() else REPO / "portal" / "dist"
    dist = Path(config.env("UI", default_dist))
    standby = config.env("STANDBY_DIR")
    game.standby_dir = standby

    @asynccontextmanager
    async def lifespan(app):
        tasks = []
        lock = lock_data_dir(data_dir) if start_loops else None  # before the queue is picked up
        if start_loops:
            game.recover_queue()
            tasks.append(asyncio.create_task(tick_loop()))
            tasks.append(asyncio.create_task(backup_loop()))
            if game.workspace_enabled:
                tasks.append(asyncio.create_task(workspace_loop()))
        yield
        for task in tasks:
            task.cancel()
        game.pool.shutdown(wait=False, cancel_futures=True)
        game.ws_shutdown()
        sandbox_mgr._close()
        if lock:
            lock.close()

    nudge_gap = float(config.env("NUDGE_GAP", "1.5"))

    async def tick_loop():
        last_beat = 0.0
        last_nudge = 0.0
        while True:
            try:
                await run_in_threadpool(game.tick)
                # Every nudge makes every open screen refetch, so nudges are spaced at least NUDGE_GAP seconds apart:
                # changes inside the gap ride on the next nudge. Without this a busy round nudged twice a second and
                # 280 open screens were enough to saturate the server.
                ready = time.monotonic() - last_nudge >= nudge_gap
                dirty, version = game.drain_dirty() if ready else (False, game.version)
                stamp = game.now()
                if dirty:
                    last_nudge = time.monotonic()
                    await hub.broadcast({"t": "v", "v": version, "now": stamp})
                elif stamp - last_beat >= 2.0:
                    last_beat = stamp
                    await hub.broadcast({"t": "beat", "v": version, "now": stamp})
            except asyncio.CancelledError:
                raise
            except Exception as error:  # the clock must keep running whatever one tick hits
                print("tick error:", repr(error))
            await asyncio.sleep(0.5)

    async def workspace_loop():
        """Browser teams: land released patches and upload at the hard stop. Its own loop, because git takes a moment and the
        clock above must never wait for it."""
        while True:
            try:
                await run_in_threadpool(game.ws_tick)
            except asyncio.CancelledError:
                raise
            except Exception as error:
                print("workspace error:", repr(error))
            await asyncio.sleep(1.0)

    async def backup_loop():
        while True:
            await asyncio.sleep(config.BACKUP_SECONDS)
            targets = [data_dir / "backups"] + ([standby] if standby else [])
            await run_in_threadpool(game.backup_to, *targets)

    api_docs = config.env("API_DOCS") == "1"  # the API browser is for development: at the event it would list every staff route
    app = FastAPI(title="Among Us Live Event", version="0.1.0", lifespan=lifespan,
                  docs_url="/api/docs" if api_docs else None, openapi_url="/api/openapi.json" if api_docs else None)
    install_error_handlers(app)
    guard = Guard(app)  # wraps the whole app below; see guard.py
    app.state.guard = guard
    app.include_router(build_router(game, sandbox_mgr=sandbox_mgr))
    app.state.game = game
    app.state.sandbox_mgr = sandbox_mgr
    app.state.hub = hub
    app.state.secrets = secrets

    @app.websocket("/ws")
    async def websocket_endpoint(websocket: WebSocket):
        # Public clock and version only. Personal state stays behind authenticated HTTP.
        await hub.connect(websocket)
        try:
            await websocket.send_text(json.dumps({"t": "hello", "now": game.now(), "v": game.version}))
            while True:
                message = await websocket.receive()
                if message["type"] == "websocket.disconnect":
                    break
                raw_text = message.get("text")
                if raw_text == "ping":
                    await websocket.send_text(json.dumps({"t": "pong", "now": game.now()}))
                elif raw_text and raw_text.startswith("{"):
                    try:
                        payload = json.loads(raw_text)
                    except ValueError:
                        payload = None
                    if isinstance(payload, dict):
                        msg_type = payload.get("t")
                        if msg_type == "auth":
                            token = payload.get("token")
                            if isinstance(token, str) and 0 < len(token) <= 256:
                                found = await run_in_threadpool(game.session, token)
                                if found and found["kind"] == "team":
                                    hub.mark_team(websocket, found["subject"])
                                    await websocket.send_text(json.dumps({"t": "auth_ok", "now": game.now()}))
                                else:
                                    hub.clear_team(websocket)
                        elif msg_type == "unauth":
                            hub.clear_team(websocket)
                await asyncio.sleep(PING_GAP)  # a screen pings now and then; a flood is read no faster than this
        except (WebSocketDisconnect, RuntimeError):
            pass
        finally:
            hub.remove(websocket)

    @app.get("/api/ready", include_in_schema=True)
    def readiness():
        try:
            diagnostics = db.diagnostics()
            if diagnostics["quick_check"] != "ok" or diagnostics["journal_mode"].lower() != "wal":
                raise RuntimeError("database check failed")
            db.one("SELECT 1")
            return {"ready": True, "database": {"journal_mode": diagnostics["journal_mode"],
                    "synchronous": diagnostics["synchronous"], "foreign_keys": diagnostics["foreign_keys"]}}
        except Exception:
            from fastapi.responses import JSONResponse
            return JSONResponse({"ready": False, "error": "storage unavailable"}, status_code=503)

    @app.get("/{path:path}", include_in_schema=False)
    def portal(path: str, request: Request):
        if path.startswith("api/"):
            from fastapi.responses import JSONResponse
            return JSONResponse({"error": "Not found."}, status_code=404)
        return spa_response(dist, path, request.headers.get("accept-encoding", ""))

    app.add_middleware(GuardMiddleware, guard=guard)
    return app


class GuardMiddleware:
    """Starlette middleware shim around the shared Guard, so its counters stay reachable from app.state."""

    def __init__(self, app, guard):
        guard.app = RequestBodies(app)
        self.guard = guard

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.guard(scope, receive, send)

        async def send_headers(message):
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                headers["X-Content-Type-Options"] = "nosniff"
                headers["Referrer-Policy"] = "no-referrer"
                if scope["path"].startswith("/api/"):
                    headers.setdefault("Cache-Control", "no-store")  # keep explicit kit and asset caching
            await send(message)

        return await self.guard(scope, receive, send_headers)


def app_from_env():
    """uvicorn amongus.main:app_from_env --factory"""
    if config.env("LITE") != "1":
        sandbox.require_runner()
    return create_app()


__all__ = ["create_app", "app_from_env", "os"]
