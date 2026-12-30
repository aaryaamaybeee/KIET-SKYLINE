"""SQLite data layer. Zero setup, free, a single file. To move to Postgres/Supabase later, only this file needs to change."""
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone

from .config import settings

SCHEMA = """
CREATE TABLE IF NOT EXISTS students(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  roll_no TEXT UNIQUE NOT NULL, name TEXT NOT NULL, department TEXT NOT NULL,
  year INTEGER NOT NULL, section TEXT, cgpa REAL, backlogs INTEGER DEFAULT 0,
  email TEXT, claimed INTEGER DEFAULT 0
);
CREATE TABLE IF NOT EXISTS users(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  email TEXT UNIQUE NOT NULL, password_hash TEXT NOT NULL,
  role TEXT NOT NULL CHECK(role IN ('student','faculty','admin')),
  name TEXT NOT NULL, student_id INTEGER REFERENCES students(id),
  failed_attempts INTEGER DEFAULT 0, locked_until TEXT,
  created_at TEXT, last_login TEXT
);
CREATE TABLE IF NOT EXISTS attendance(
  id INTEGER PRIMARY KEY AUTOINCREMENT, student_id INTEGER NOT NULL REFERENCES students(id),
  subject TEXT NOT NULL, attended INTEGER NOT NULL, total INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS marks(
  id INTEGER PRIMARY KEY AUTOINCREMENT, student_id INTEGER NOT NULL REFERENCES students(id),
  subject TEXT NOT NULL, exam TEXT NOT NULL, marks REAL NOT NULL, max_marks REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS fees(
  id INTEGER PRIMARY KEY AUTOINCREMENT, student_id INTEGER NOT NULL REFERENCES students(id),
  term TEXT NOT NULL, amount REAL NOT NULL, paid REAL NOT NULL, due_date TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS timetable(
  id INTEGER PRIMARY KEY AUTOINCREMENT, department TEXT NOT NULL, year INTEGER NOT NULL,
  day TEXT NOT NULL, slot TEXT NOT NULL, subject TEXT NOT NULL, room TEXT, faculty TEXT
);
CREATE TABLE IF NOT EXISTS drives(
  id INTEGER PRIMARY KEY AUTOINCREMENT, company TEXT NOT NULL, role TEXT NOT NULL,
  ctc_lpa REAL NOT NULL, min_cgpa REAL NOT NULL, max_backlogs INTEGER NOT NULL,
  branches TEXT NOT NULL, eligible_year INTEGER NOT NULL DEFAULT 4,
  drive_date TEXT, last_date TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'open', description TEXT
);
CREATE TABLE IF NOT EXISTS applications(
  id INTEGER PRIMARY KEY AUTOINCREMENT, student_id INTEGER NOT NULL REFERENCES students(id),
  drive_id INTEGER NOT NULL REFERENCES drives(id), status TEXT NOT NULL DEFAULT 'applied',
  applied_at TEXT, UNIQUE(student_id, drive_id)
);
CREATE TABLE IF NOT EXISTS placement_results(
  id INTEGER PRIMARY KEY AUTOINCREMENT, student_id INTEGER NOT NULL REFERENCES students(id),
  company TEXT NOT NULL, role TEXT, ctc_lpa REAL NOT NULL, year INTEGER
);
CREATE TABLE IF NOT EXISTS tickets(
  id INTEGER PRIMARY KEY AUTOINCREMENT, code TEXT UNIQUE, user_id INTEGER REFERENCES users(id),
  category TEXT, department TEXT, subject TEXT, description TEXT, priority TEXT,
  status TEXT NOT NULL DEFAULT 'open', sla_due TEXT, assigned_to TEXT, source TEXT,
  created_at TEXT, updated_at TEXT
);
CREATE TABLE IF NOT EXISTS ticket_events(
  id INTEGER PRIMARY KEY AUTOINCREMENT, ticket_id INTEGER NOT NULL REFERENCES tickets(id),
  actor TEXT, event TEXT, note TEXT, created_at TEXT
);
CREATE TABLE IF NOT EXISTS chat_logs(
  id INTEGER PRIMARY KEY AUTOINCREMENT, session_id TEXT, user_id INTEGER,
  user_text TEXT, bot_reply TEXT, intent TEXT, confidence REAL, agent TEXT,
  latency_ms INTEGER, escalated INTEGER DEFAULT 0, feedback INTEGER, flags TEXT,
  synthetic INTEGER DEFAULT 0, created_at TEXT
);
CREATE TABLE IF NOT EXISTS audit_logs(
  id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT, user_id INTEGER, action TEXT, detail TEXT, ip TEXT
);
CREATE TABLE IF NOT EXISTS notifications(
  id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL, text TEXT NOT NULL,
  kind TEXT DEFAULT 'info', is_read INTEGER DEFAULT 0, created_at TEXT
);
CREATE TABLE IF NOT EXISTS faculty_assignments(
  id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL REFERENCES users(id),
  department TEXT NOT NULL, year INTEGER, subject TEXT
);
CREATE TABLE IF NOT EXISTS uploaded_files(
  id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL, category TEXT, audience TEXT NOT NULL DEFAULT 'students',
  department TEXT, filename TEXT NOT NULL, stored_name TEXT NOT NULL, size INTEGER, uploaded_by INTEGER REFERENCES users(id),
  in_kb INTEGER DEFAULT 0, created_at TEXT
);
CREATE TABLE IF NOT EXISTS events(
  id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL, category TEXT, club TEXT, date TEXT NOT NULL, start_time TEXT,
  venue TEXT, description TEXT, registration_open INTEGER DEFAULT 1, capacity INTEGER, audience TEXT DEFAULT 'public',
  synthetic INTEGER DEFAULT 1
);
CREATE TABLE IF NOT EXISTS event_registrations(
  id INTEGER PRIMARY KEY AUTOINCREMENT, event_id INTEGER NOT NULL REFERENCES events(id), user_id INTEGER NOT NULL REFERENCES users(id),
  created_at TEXT, UNIQUE(event_id, user_id)
);
CREATE TABLE IF NOT EXISTS academic_calendar(
  id INTEGER PRIMARY KEY AUTOINCREMENT, date TEXT NOT NULL, end_date TEXT, title TEXT NOT NULL,
  kind TEXT NOT NULL DEFAULT 'academic', description TEXT, synthetic INTEGER DEFAULT 1
);
CREATE TABLE IF NOT EXISTS buildings(
  id INTEGER PRIMARY KEY AUTOINCREMENT, code TEXT UNIQUE NOT NULL, name TEXT NOT NULL, category TEXT, description TEXT,
  hours TEXT, contact TEXT, keywords TEXT, placeholder INTEGER DEFAULT 1
);
CREATE TABLE IF NOT EXISTS agent_prompts(
  agent_id TEXT PRIMARY KEY, name TEXT, enabled INTEGER DEFAULT 1, active_version INTEGER, updated_at TEXT
);
CREATE TABLE IF NOT EXISTS agent_prompt_versions(
  id INTEGER PRIMARY KEY AUTOINCREMENT, agent_id TEXT NOT NULL, version INTEGER NOT NULL, prompt TEXT NOT NULL,
  note TEXT, created_by INTEGER, created_at TEXT, UNIQUE(agent_id, version)
);
CREATE INDEX IF NOT EXISTS ix_events_date ON events(date);
CREATE INDEX IF NOT EXISTS ix_cal_date ON academic_calendar(date);
CREATE INDEX IF NOT EXISTS ix_fa_user ON faculty_assignments(user_id);
CREATE INDEX IF NOT EXISTS ix_chat_session ON chat_logs(session_id);
CREATE INDEX IF NOT EXISTS ix_chat_created ON chat_logs(created_at);
CREATE INDEX IF NOT EXISTS ix_tickets_user ON tickets(user_id);
CREATE INDEX IF NOT EXISTS ix_att_student ON attendance(student_id);
CREATE INDEX IF NOT EXISTS ix_marks_student ON marks(student_id);
"""


def utcnow() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def connect() -> sqlite3.Connection:
    conn = sqlite3.connect(settings.DB_PATH, check_same_thread=False, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


@contextmanager
def db():
    conn = connect()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def query(sql: str, args: tuple = ()) -> list[dict]:
    with db() as c:
        return [dict(r) for r in c.execute(sql, args).fetchall()]


def query_one(sql: str, args: tuple = ()) -> dict | None:
    rows = query(sql, args)
    return rows[0] if rows else None


def execute(sql: str, args: tuple = ()) -> int:
    with db() as c:
        return c.execute(sql, args).lastrowid


def init_db() -> None:
    os.makedirs(os.path.dirname(settings.DB_PATH) or ".", exist_ok=True)
    with db() as c:
        c.executescript(SCHEMA)
