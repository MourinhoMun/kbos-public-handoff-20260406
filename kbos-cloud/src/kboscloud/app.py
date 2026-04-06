from __future__ import annotations

from fastapi import FastAPI

from kboscloud.api import auth, devices, events, console
from kboscloud.db.sqlite import DB
from kboscloud.settings import load_settings


def create_app() -> FastAPI:
    settings = load_settings()
    db = DB(path=settings.db_path)
    db.init()

    app = FastAPI(title="kbos-cloud", version="0.1.0")
    app.state.settings = settings
    app.state.db = db

    app.include_router(auth.router)
    app.include_router(devices.router)
    app.include_router(events.router)
    app.include_router(console.router)

    @app.get("/health")
    def health():
        return {"ok": True}

    return app
