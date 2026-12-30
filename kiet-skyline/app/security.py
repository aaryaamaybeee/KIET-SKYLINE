"""Password hashing (stdlib PBKDF2) + JWT + role-based dependencies."""
import hashlib
import hmac
import os
import re
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from .config import settings
from .db import query_one

ITERATIONS = 200_000


def hash_password(password: str, iterations: int = ITERATIONS) -> str:
    salt = os.urandom(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, iterations)
    return f"pbkdf2${iterations}${salt.hex()}${dk.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        _, iters, salt, digest = stored.split("$")
        dk = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), int(iters))
        return hmac.compare_digest(dk.hex(), digest)
    except Exception:
        return False


def password_problem(password: str) -> str | None:
    if len(password) < 8:
        return "Password must be at least 8 characters long."
    if not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
        return "Password must contain both letters and digits."
    return None


def create_token(user: dict) -> str:
    exp = datetime.now(timezone.utc) + timedelta(hours=settings.JWT_HOURS)
    payload = {"sub": str(user["id"]), "role": user["role"], "name": user["name"], "exp": exp}
    return jwt.encode(payload, settings.JWT_SECRET, algorithm="HS256")


def decode_token(token: str) -> dict:
    return jwt.decode(token, settings.JWT_SECRET, algorithms=["HS256"])


_bearer = HTTPBearer(auto_error=False)


def _load_user(creds: HTTPAuthorizationCredentials | None) -> dict | None:
    if not creds:
        return None
    try:
        payload = decode_token(creds.credentials)
    except jwt.PyJWTError:
        raise HTTPException(401, "Token is invalid or has expired. Please log in again.")
    user = query_one(
        "SELECT id,email,role,name,student_id FROM users WHERE id=?", (int(payload["sub"]),)
    )
    if not user:
        raise HTTPException(401, "User not found.")
    return user


def optional_user(creds: HTTPAuthorizationCredentials | None = Depends(_bearer)) -> dict | None:
    """Works for guests too (a guest can only ask public FAQs)."""
    return _load_user(creds)


def require_user(creds: HTTPAuthorizationCredentials | None = Depends(_bearer)) -> dict:
    user = _load_user(creds)
    if not user:
        raise HTTPException(401, "Login required.")
    return user


def require_role(*roles: str):
    def dep(user: dict = Depends(require_user)) -> dict:
        if user["role"] not in roles:
            raise HTTPException(403, "You do not have permission for this action.")
        return user

    return dep
