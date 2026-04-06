from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request

from kboscloud.api.models import AuthResponse, LoginRequest, MeResponse, RegisterRequest
from kboscloud.db.sqlite import DB
from kboscloud.security.passwords import hash_password, verify_password
from kboscloud.security.tokens import new_token, utc_expiry_iso, utc_now_iso


router = APIRouter(prefix="/v1/auth", tags=["auth"])


def _db(request: Request) -> DB:
    return request.app.state.db


@router.post("/register", response_model=AuthResponse)
def register(req: RegisterRequest, request: Request):
    db = _db(request)
    conn = db.connect()
    try:
        now = utc_now_iso()
        pw_hash = hash_password(req.password, salt=request.app.state.settings.password_salt)
        try:
            cur = conn.execute(
                "INSERT INTO users(email, password_hash, created_at, notify_email, notify_enabled) VALUES(?,?,?,?,1)",
                (str(req.email).lower(), pw_hash, now, str(req.email).lower()),
            )
            user_id = int(cur.lastrowid)
        except Exception:
            raise HTTPException(status_code=409, detail="email already registered")

        token = new_token()
        exp = utc_expiry_iso(request.app.state.settings.auth_token_ttl_seconds)
        conn.execute("INSERT INTO sessions(token, user_id, created_at, expires_at) VALUES(?,?,?,?)", (token, user_id, now, exp))
        conn.commit()
        return AuthResponse(token=token, expires_at=exp)
    finally:
        conn.close()


@router.post("/login", response_model=AuthResponse)
def login(req: LoginRequest, request: Request):
    db = _db(request)
    conn = db.connect()
    try:
        row = conn.execute("SELECT id, password_hash FROM users WHERE email=?", (str(req.email).lower(),)).fetchone()
        if row is None:
            raise HTTPException(status_code=401, detail="invalid credentials")
        if not verify_password(req.password, row["password_hash"]):
            raise HTTPException(status_code=401, detail="invalid credentials")

        token = new_token()
        now = utc_now_iso()
        exp = utc_expiry_iso(request.app.state.settings.auth_token_ttl_seconds)
        conn.execute("INSERT INTO sessions(token, user_id, created_at, expires_at) VALUES(?,?,?,?)", (token, int(row["id"]), now, exp))
        conn.commit()
        return AuthResponse(token=token, expires_at=exp)
    finally:
        conn.close()


def require_user(request: Request) -> int:
    auth = request.headers.get("Authorization", "")
    if not auth.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="missing bearer token")
    token = auth.removeprefix("Bearer ").strip()
    if not token:
        raise HTTPException(status_code=401, detail="missing bearer token")

    db = _db(request)
    conn = db.connect()
    try:
        row = conn.execute(
            """
            SELECT s.user_id, s.expires_at
            FROM sessions s
            WHERE s.token=?
            """,
            (token,),
        ).fetchone()
        if row is None:
            raise HTTPException(status_code=401, detail="invalid token")

        # ISO compare is OK since we store UTC ISO with timezone.
        if str(row["expires_at"]) <= utc_now_iso():
            raise HTTPException(status_code=401, detail="token expired")

        return int(row["user_id"])
    finally:
        conn.close()


@router.get("/me", response_model=MeResponse)
def me(request: Request, user_id: int = Depends(require_user)):
    db = _db(request)
    conn = db.connect()
    try:
        row = conn.execute("SELECT email, notify_email, notify_enabled FROM users WHERE id=?", (user_id,)).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="user not found")
        return MeResponse(email=row["email"], notify_email=row["notify_email"], notify_enabled=bool(row["notify_enabled"]))
    finally:
        conn.close()
