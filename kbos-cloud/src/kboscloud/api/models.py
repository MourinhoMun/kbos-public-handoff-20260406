from __future__ import annotations

from pydantic import BaseModel, EmailStr, Field


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=256)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class AuthResponse(BaseModel):
    token: str
    expires_at: str


class MeResponse(BaseModel):
    email: EmailStr
    notify_email: EmailStr
    notify_enabled: bool


class DeviceRegisterRequest(BaseModel):
    device_id: str = Field(min_length=4, max_length=128)
    device_name: str | None = Field(default=None, max_length=128)
    os: str | None = Field(default=None, max_length=64)
    client_version: str | None = Field(default=None, max_length=64)


class DeviceRegisterResponse(BaseModel):
    device_id: str
    ok: bool


class EventIngestRequest(BaseModel):
    device_id: str | None = None
    kind: str = Field(min_length=1, max_length=64)
    payload: dict = Field(default_factory=dict)
