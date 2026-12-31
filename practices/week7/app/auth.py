"""Phase 1: HMAC-SHA256 bearer authentication."""
import base64
import binascii
import hashlib
import hmac
import json
import os
import time
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

# Load .env from the week7 project root
PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

bearer = HTTPBearer(auto_error=False)
ISSUER = os.getenv("WEEK7_TOKEN_ISSUER", "assessmentai")
AUDIENCE = os.getenv("WEEK7_TOKEN_AUDIENCE", "assessmentai-api")

@dataclass(frozen=True)
class AuthenticatedUser:
    user_id: str
    role: str
    projects: tuple[str, ...]


def _secret() -> bytes:
    value = os.getenv("WEEK7_AUTH_SECRET")
    if len(value.encode()) < 32:
        raise RuntimeError("WEEK7_AUTH_SECRET must contain at least 32 bytes")
    return value.encode()


def _enc(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def _dec(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


def create_access_token(user_id: str, role: str, projects: list[str],
                        ttl_seconds: int = 3600) -> str:
    if not isinstance(user_id, str) or not user_id.strip():
        raise ValueError("Invalid user_id")
    if role not in {"user", "pm", "admin"}:
        raise ValueError("Invalid role")
    if not isinstance(projects, list) or not all(isinstance(p, str) for p in projects):
        raise ValueError("projects must be a list of strings")
    if not isinstance(ttl_seconds, int) or isinstance(ttl_seconds, bool) or not 1 <= ttl_seconds <= 86400:
        raise ValueError("Invalid token TTL")
    now = int(time.time())
    payload = {
        "sub": user_id.strip(), "role": role,
        "projects": sorted({p.strip().upper() for p in projects if p.strip()}),
        "iss": ISSUER, "aud": AUDIENCE, "iat": now, "exp": now + ttl_seconds,
    }
    body = _enc(json.dumps(payload, separators=(",", ":"), sort_keys=True).encode())
    signing_input = f"v1.{body}"
    sig = hmac.new(_secret(), signing_input.encode("ascii"), hashlib.sha256).digest()
    return f"{signing_input}.{_enc(sig)}"


def verify_access_token(token: str) -> AuthenticatedUser:
    if not isinstance(token, str) or len(token) > 8192:
        raise ValueError("Invalid token")
    parts = token.split(".")
    if len(parts) != 3 or parts[0] != "v1":
        raise ValueError("Invalid token")
    signing_input = ".".join(parts[:2])
    expected = _enc(hmac.new(_secret(), signing_input.encode("ascii"), hashlib.sha256).digest())
    if not hmac.compare_digest(parts[2], expected):
        raise ValueError("Invalid token")
    try:
        payload = json.loads(_dec(parts[1]))
    except (ValueError, UnicodeDecodeError, binascii.Error):
        raise ValueError("Invalid token") from None
    now = int(time.time())
    if not isinstance(payload, dict):
        raise ValueError("Invalid token")
    if payload.get("iss") != ISSUER or payload.get("aud") != AUDIENCE:
        raise ValueError("Invalid token")
    iat, exp = payload.get("iat"), payload.get("exp")
    if (not isinstance(iat, int) or isinstance(iat, bool)
            or not isinstance(exp, int) or isinstance(exp, bool)
            or iat > now + 60 or exp <= now or exp <= iat):
        raise ValueError("Invalid token")
    sub, role, projects = payload.get("sub"), payload.get("role"), payload.get("projects")
    if not isinstance(sub, str) or not sub.strip() or role not in {"user", "pm", "admin"}:
        raise ValueError("Invalid token")
    if not isinstance(projects, list) or not all(isinstance(p, str) for p in projects):
        raise ValueError("Invalid token")
    return AuthenticatedUser(sub, role, tuple(sorted({p.upper() for p in projects})))


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
) -> AuthenticatedUser:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(401, "Authentication required", headers={"WWW-Authenticate": "Bearer"})
    try:
        return verify_access_token(credentials.credentials)
    except (ValueError, RuntimeError):
        raise HTTPException(401, "Invalid or expired access token",
                            headers={"WWW-Authenticate": "Bearer"}) from None
