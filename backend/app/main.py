import fcntl
import logging
from contextlib import asynccontextmanager
from html import escape
from ipaddress import ip_address
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, HTMLResponse
from sqlalchemy.exc import OperationalError
from starlette.exceptions import HTTPException

from . import audio, catalog, editions, jobs, profile
from .config import Settings
from .database import Database
from .http_api import problem
from .providers.news.registry import load_registry, sync_registry

API = "/api/v1"
logger = logging.getLogger(__name__)


def loopback(peer):
    try:
        return ip_address(peer).is_loopback
    except ValueError:
        return False


def create_app(settings: Settings | None = None):
    settings = settings or Settings()

    @asynccontextmanager
    async def lifespan(app):
        db = Database(settings)
        with (settings.data_dir / ".instance.lock").open("a") as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as exc:
                db.engine.dispose()
                raise RuntimeError("Another Shruti process owns this data directory") from exc
            try:
                db.initialize()
                audio.prepare_samples(settings)
                registry = load_registry()
                sync_registry(db, registry)
                app.state.db = db
                app.state.registry = registry
                service = jobs.RefreshService(db, registry)
                app.state.refresh = service
                service.start()
                try:
                    yield
                finally:
                    await service.stop()
            finally:
                db.engine.dispose()

    app = FastAPI(
        title="Shruti local API", version="0.1.0", lifespan=lifespan, docs_url=None, redoc_url=None
    )
    hosts = {
        f"{host}:{port}"
        for host in ("127.0.0.1", "localhost", "[::1]")
        for port in (settings.port, 5173)
    }
    origins = {f"http://{host}" for host in hosts}

    @app.middleware("http")
    async def guard(request: Request, call_next):
        supplied_hosts = request.headers.getlist("host")
        if len(supplied_hosts) != 1 or supplied_hosts[0].lower() not in hosts:
            return problem(403, "forbidden", "Untrusted Host")
        client = request.client
        local = bool(client and loopback(client.host))
        if request.url.path.startswith(f"{API}/system/") and not local:
            return problem(403, "forbidden", "Loopback client required")
        if request.method not in {"GET", "HEAD", "OPTIONS"}:
            sent = request.headers.getlist("origin")
            if not local or len(sent) > 1 or (sent and sent[0] not in origins):
                return problem(403, "forbidden", "Loopback origin required")
            if not sent and request.headers.get("sec-fetch-site") in {"cross-site", "same-site"}:
                return problem(403, "forbidden", "Loopback origin required")
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        if request.url.path.startswith(API) and "cache-control" not in response.headers:
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.exception_handler(HTTPException)
    async def http_error(request, exc):
        codes = {
            400: "bad_request",
            403: "forbidden",
            404: "not_found",
            405: "method_not_allowed",
            409: "conflict",
            416: "invalid_range",
            422: "validation_error",
            503: "unavailable",
        }
        response = problem(
            exc.status_code, codes.get(exc.status_code, "http_error"), str(exc.detail)
        )
        if exc.headers:
            response.headers.update(exc.headers)
        return response

    @app.exception_handler(OperationalError)
    async def database_error(request, exc):
        logger.exception("Local database unavailable", exc_info=exc)
        return problem(503, "unavailable", "Local database unavailable")

    @app.exception_handler(Exception)
    async def unhandled_error(request, exc):
        return problem(500, "internal_error", "Unexpected local server error")

    @app.exception_handler(RequestValidationError)
    async def validation_error(request, exc):
        details = [{"field": list(error["loc"]), "message": error["msg"]} for error in exc.errors()]
        return problem(422, "validation_error", "Invalid request", details)

    app.include_router(catalog.router, prefix=API)
    app.include_router(profile.router, prefix=API)
    app.include_router(audio.router, prefix=API)
    app.include_router(editions.router, prefix=API)
    app.include_router(jobs.router, prefix=API)

    @app.get("/docs", response_class=HTMLResponse, include_in_schema=False)
    def offline_docs():
        schema = app.openapi()
        endpoints = "".join(
            f"<li><code>{escape(method.upper())} {escape(path)}</code> — {escape(operation.get('summary', ''))}</li>"
            for path, methods in schema["paths"].items()
            for method, operation in methods.items()
        )
        return (
            '<!doctype html><html lang="en"><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            "<title>Shruti local API</title><main><h1>Shruti local API</h1>"
            '<p><a href="/openapi.json">OpenAPI JSON and request schemas</a></p>'
            f"<ul>{endpoints}</ul></main></html>"
        )

    dist = settings.frontend_dist.resolve()

    @app.api_route("/{path:path}", methods=["GET", "HEAD"], include_in_schema=False)
    def static(path: str):
        parts = Path(path).parts
        if (parts and parts[0] == "api") or any(part.startswith(".") for part in parts):
            raise HTTPException(404, "Resource not found")
        target = (dist / path).resolve()
        if not target.is_relative_to(dist):
            raise HTTPException(404, "Resource not found")
        if target.is_file():
            return FileResponse(target, headers={"Cache-Control": "no-cache"})
        index = (dist / "index.html").resolve()
        if Path(path).suffix or (parts and parts[0] == "assets") or not index.is_relative_to(dist):
            raise HTTPException(404, "Resource not found")
        if index.is_file():
            return FileResponse(index, headers={"Cache-Control": "no-cache"})
        raise HTTPException(404, "Frontend build not found; run scripts/setup.sh")

    return app


app = create_app()
