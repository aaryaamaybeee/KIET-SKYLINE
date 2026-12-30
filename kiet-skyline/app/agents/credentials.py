"""Credentials Agent: register (roll-number claim), login with lockout, password change, roles, audit."""
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException

from ..config import settings
from ..db import execute, query_one, utcnow
from ..security import create_token, hash_password, password_problem, verify_password
from . import audit


def register(roll_no: str, email: str, password: str, ip: str = "") -> dict:
    """A student claims an account with their roll number. The roll number must exist in the students table (college data)."""
    roll_no = roll_no.strip().upper()
    email = email.strip().lower()
    problem = password_problem(password)
    if problem:
        raise HTTPException(422, problem)
    student = query_one("SELECT * FROM students WHERE roll_no=?", (roll_no,))
    if not student:
        raise HTTPException(404, "This roll number was not found in college records.")
    if student["claimed"]:
        raise HTTPException(409, "An account already exists for this roll number.")
    if query_one("SELECT id FROM users WHERE email=?", (email,)):
        raise HTTPException(409, "This email is already registered.")
    uid = execute(
        "INSERT INTO users(email,password_hash,role,name,student_id,created_at) VALUES(?,?,?,?,?,?)",
        (email, hash_password(password), "student", student["name"], student["id"], utcnow()),
    )
    execute("UPDATE students SET claimed=1, email=? WHERE id=?", (email, student["id"]))
    audit.log("register", uid, {"roll_no": roll_no}, ip)
    user = {"id": uid, "role": "student", "name": student["name"]}
    return {"token": create_token(user), "user": {**user, "email": email, "student_id": student["id"]}}


def login(email: str, password: str, ip: str = "") -> dict:
    email = email.strip().lower()
    user = query_one("SELECT * FROM users WHERE email=?", (email,))
    generic = HTTPException(401, "Incorrect email or password.")
    if not user:
        audit.log("login_failed", None, {"email": email, "reason": "no_user"}, ip)
        raise generic
    now = datetime.now(timezone.utc)
    if user["locked_until"] and datetime.fromisoformat(user["locked_until"]) > now:
        audit.log("login_blocked", user["id"], "account locked", ip)
        raise HTTPException(423, f"Too many failed attempts. Try again after {settings.LOCK_MINUTES} minutes.")
    if not verify_password(password, user["password_hash"]):
        fails = (user["failed_attempts"] or 0) + 1
        locked = None
        if fails >= settings.MAX_FAILED_LOGINS:
            locked = (now + timedelta(minutes=settings.LOCK_MINUTES)).isoformat(timespec="seconds")
            fails = 0
        execute("UPDATE users SET failed_attempts=?, locked_until=? WHERE id=?", (fails, locked, user["id"]))
        audit.log("login_failed", user["id"], {"locked": bool(locked)}, ip)
        raise generic
    execute("UPDATE users SET failed_attempts=0, locked_until=NULL, last_login=? WHERE id=?", (utcnow(), user["id"]))
    audit.log("login", user["id"], "", ip)
    return {
        "token": create_token(user),
        "user": {k: user[k] for k in ("id", "email", "role", "name", "student_id")},
    }


def change_password(user_id: int, old: str, new: str, ip: str = "") -> None:
    user = query_one("SELECT * FROM users WHERE id=?", (user_id,))
    if not user or not verify_password(old, user["password_hash"]):
        raise HTTPException(401, "The old password is incorrect.")
    problem = password_problem(new)
    if problem:
        raise HTTPException(422, problem)
    execute("UPDATE users SET password_hash=? WHERE id=?", (hash_password(new), user_id))
    audit.log("password_changed", user_id, "", ip)
