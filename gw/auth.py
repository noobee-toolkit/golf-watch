"""Device sign-in for the cloud server.

No passwords. The first device to open a fresh server within an hour of it starting claims it. Every other device
joins with a 6-digit code shown on a device that is already signed in. Each device keeps a long random token in a
cookie (only its hash is stored). Off unless GW_REQUIRE_AUTH=1, so the home PC set-up works as before.
"""
from __future__ import annotations

import hashlib
import os
import secrets
import time
from datetime import datetime, timedelta

from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy import delete, func, select

from . import db
from .models import Device, PairCode

REQUIRED = os.environ.get("GW_REQUIRE_AUTH") == "1"
CLAIM_WINDOW_S = int(os.environ.get("GW_CLAIM_WINDOW_S", "3600"))
STARTED = time.time()
COOKIE = "gw_device"
OPEN = ("/api/auth/",)

router = APIRouter()


def _hash(t: str) -> str:
    return hashlib.sha256(t.encode()).hexdigest()


def device_for(request: Request):
    tok = request.cookies.get(COOKIE) or request.headers.get("x-gw-device")
    if not tok:
        return None
    with db.session() as s:
        d = s.scalar(select(Device).where(Device.token_hash == _hash(tok)))
        if d:
            d.last_seen = datetime.utcnow()
            return {"id": d.id, "name": d.name}
    return None


async def middleware(request: Request, call_next):
    p = request.url.path
    if REQUIRED and (p.startswith("/api/") or p.startswith("/media/")) and not p.startswith(OPEN):
        if not device_for(request):
            return JSONResponse({"detail": "sign in"}, status_code=401)
    return await call_next(request)


def _issue(resp: Response, name: str) -> dict:
    tok = secrets.token_urlsafe(32)
    with db.session() as s:
        s.add(Device(token_hash=_hash(tok), name=name[:120] or "Device"))
    resp.set_cookie(COOKIE, tok, max_age=10 * 365 * 86400, httponly=True, samesite="lax",
                    secure=os.environ.get("GW_SECURE_COOKIE") == "1")
    return {"ok": True}


@router.get("/api/auth/status")
def status(request: Request):
    with db.session() as s:
        n = s.scalar(select(func.count()).select_from(Device)) or 0
    me = device_for(request)
    return {"required": REQUIRED, "signed_in": bool(me) or not REQUIRED, "device": me,
            "claimable": REQUIRED and n == 0 and time.time() - STARTED < CLAIM_WINDOW_S}


class NameIn(BaseModel):
    name: str = "Device"


@router.post("/api/auth/claim")
def claim(body: NameIn, response: Response):
    with db.session() as s:
        n = s.scalar(select(func.count()).select_from(Device)) or 0
    if n or time.time() - STARTED > CLAIM_WINDOW_S:
        raise HTTPException(403, "Already set up. Use a code from a signed-in device.")
    return _issue(response, body.name)


@router.post("/api/auth/code")
def new_code(request: Request):
    if REQUIRED and not device_for(request):
        raise HTTPException(401)
    code = f"{secrets.randbelow(1_000_000):06d}"
    with db.session() as s:
        s.execute(delete(PairCode).where(PairCode.expires < datetime.utcnow()))
        s.add(PairCode(code=code, expires=datetime.utcnow() + timedelta(minutes=10)))
    return {"code": code, "minutes": 10}


class PairIn(BaseModel):
    code: str
    name: str = "Device"


_tries: dict[str, list[float]] = {}


@router.post("/api/auth/pair")
def pair(body: PairIn, request: Request, response: Response):
    ip = request.client.host if request.client else "?"
    recent = [t for t in _tries.get(ip, []) if time.time() - t < 600]
    if len(recent) >= 8:
        raise HTTPException(429, "Too many tries. Wait ten minutes.")
    _tries[ip] = recent + [time.time()]
    with db.session() as s:
        pc = s.get(PairCode, body.code.strip())
        ok = bool(pc and pc.expires > datetime.utcnow())
        if pc:
            s.delete(pc)
    if not ok:
        raise HTTPException(403, "That code didn't work or has run out. Make a new one.")
    return _issue(response, body.name)


@router.get("/api/auth/devices")
def devices(request: Request):
    if REQUIRED and not device_for(request):
        raise HTTPException(401)
    with db.session() as s:
        return [{"id": d.id, "name": d.name, "created": d.created.isoformat(),
                 "last_seen": d.last_seen.isoformat() if d.last_seen else None} for d in s.scalars(select(Device))]


@router.delete("/api/auth/devices/{did}")
def remove_device(did: int, request: Request):
    if REQUIRED and not device_for(request):
        raise HTTPException(401)
    with db.session() as s:
        d = s.get(Device, did)
        if d:
            s.delete(d)
    return {"ok": True}
