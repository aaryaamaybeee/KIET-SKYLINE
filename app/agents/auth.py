"""Auth & Credentials agent: registration, login, JWT, lockout, role checks.
Passwords: PBKDF2-HMAC-SHA256 + per-user salt (stdlib). Public sign-up can ONLY create students."""
import hashlib
import hmac
import os
import re
import time

import jwt

from .. import config, db
from .logger import logger

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MAX_FAILS, LOCK_SECONDS = 5, 600


class AuthError(Exception):
    def __init__(self, msg: str, status: int = 400):
        super().__init__(msg)
        self.status = status


def hash_password(password: str, salt: str | None = None) -> tuple[str, str]:
    salt = salt or os.urandom(16).hex()
    h = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), 150_000).hex()
    return h, salt


def public_user(u: dict) -> dict:
    hidden = {"password_hash", "salt", "failed_attempts", "locked_until"}
    return {k: v for k, v in u.items() if k not in hidden}


def _check_password_strength(pw: str) -> None:
    if len(pw) < 8 or not re.search(r"[A-Za-z]", pw) or not re.search(r"\d", pw):
        raise AuthError("Password must be 8+ characters with letters and digits")


def register(email: str, name: str, password: str, branch: str = "", year: int = 1, cgpa: float = 0.0,
             backlogs: int = 0, skills: str = "", role: str = "student") -> dict:
    email = email.strip().lower()
    if not EMAIL_RE.match(email):
        raise AuthError("Invalid email")
    _check_password_strength(password)
    if db.query("SELECT id FROM users WHERE email=?", (email,), one=True):
        raise AuthError("Email already registered", 409)
    h, salt = hash_password(password)
    uid = db.execute(
        "INSERT INTO users(email,name,role,password_hash,salt,branch,year,cgpa,backlogs,skills) VALUES(?,?,?,?,?,?,?,?,?,?)",
        (email, name.strip()[:80], role, h, salt, branch, year, cgpa, backlogs, skills),
    )
    logger.log(uid, "auth", "register", detail=email)
    return public_user(db.query("SELECT * FROM users WHERE id=?", (uid,), one=True))


def login(email: str, password: str) -> dict:
    email = email.strip().lower()
    u = db.query("SELECT * FROM users WHERE email=?", (email,), one=True)
    generic = AuthError("Invalid email or password", 401)  # same message => no user enumeration
    if not u:
        logger.log(None, "auth", "login", status="fail", detail=f"unknown {email}")
        raise generic
    if u["locked_until"] and u["locked_until"] > time.time():
        logger.log(u["id"], "auth", "login", status="locked")
        raise AuthError("Account temporarily locked. Try again in a few minutes.", 423)
    h, _ = hash_password(password, u["salt"])
    if not hmac.compare_digest(h, u["password_hash"]):
        fails = u["failed_attempts"] + 1
        lock = time.time() + LOCK_SECONDS if fails >= MAX_FAILS else 0
        db.execute("UPDATE users SET failed_attempts=?, locked_until=? WHERE id=?", (0 if lock else fails, lock, u["id"]))
        logger.log(u["id"], "auth", "login", status="fail", detail=f"attempt {fails}")
        raise generic
    db.execute("UPDATE users SET failed_attempts=0, locked_until=0 WHERE id=?", (u["id"],))
    token = jwt.encode(
        {"sub": str(u["id"]), "role": u["role"], "exp": int(time.time()) + config.JWT_HOURS * 3600},
        config.JWT_SECRET, algorithm="HS256",
    )
    logger.log(u["id"], "auth", "login")
    return {"access_token": token, "token_type": "bearer", "user": public_user(u)}


def user_from_token(token: str) -> dict | None:
    try:
        payload = jwt.decode(token, config.JWT_SECRET, algorithms=["HS256"])
        return db.query("SELECT * FROM users WHERE id=?", (int(payload["sub"]),), one=True)
    except Exception:
        return None
