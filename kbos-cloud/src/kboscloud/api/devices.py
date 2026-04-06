from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException, Request

from kboscloud.api.auth import require_user
from kboscloud.api.models import DeviceRegisterRequest, DeviceRegisterResponse
from kboscloud.db.sqlite import DB
from kboscloud.security.tokens import utc_now_iso


router = APIRouter(prefix="/v1/devices", tags=["devices"])


def _db(request: Request) -> DB:
    return request.app.state.db


@router.post("/register", response_model=DeviceRegisterResponse)
def register_device(req: DeviceRegisterRequest, request: Request, user_id: int = Depends(require_user)):
    db = _db(request)
    conn = db.connect()
    try:
        now = utc_now_iso()
        conn.execute(
            """
            INSERT INTO devices(user_id, device_id, device_name, os, client_version, last_seen_at)
            VALUES(?,?,?,?,?,?)
            ON CONFLICT(user_id, device_id) DO UPDATE SET
              device_name=excluded.device_name,
              os=excluded.os,
              client_version=excluded.client_version,
              last_seen_at=excluded.last_seen_at
            """,
            (user_id, req.device_id, req.device_name, req.os, req.client_version, now),
        )
        conn.commit()
        return DeviceRegisterResponse(device_id=req.device_id, ok=True)
    finally:
        conn.close()
