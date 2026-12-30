"""Small read-only endpoints used by the web portals."""
import time

from fastapi import APIRouter, Depends

from . import llm
from .agents.knowledge import knowledge_agent
from .db import query, query_one
from .security import require_role

router = APIRouter(tags=["portal"])
STARTED = time.time()
AGENT_NAMES = [("student_records", "Student records"), ("knowledge", "Policies and FAQs"), ("placement", "Placements"),
               ("ticket", "Support requests"), ("campus", "Campus directions"), ("library", "Library"),
               ("calendar", "Events and calendar"), ("faculty", "Faculty information")]


@router.get("/student/timetable")
def student_week(user: dict = Depends(require_role("student"))):
    s = query_one("SELECT department,year FROM students WHERE id=?", (user["student_id"],))
    return query("SELECT day,slot,subject,room,faculty AS detail FROM timetable WHERE department=? AND year=? ORDER BY slot",
                 (s["department"], s["year"]))


@router.get("/faculty/timetable")
def faculty_week(user: dict = Depends(require_role("faculty"))):
    return query("SELECT day,slot,subject,room,department || ', year ' || year AS detail FROM timetable WHERE faculty=? ORDER BY slot",
                 (user["name"],))


@router.get("/admin/overview")
def overview(_: dict = Depends(require_role("admin"))):
    one = lambda sql: query_one(sql)["n"]
    stats = {r["agent"]: r for r in query("SELECT agent, COUNT(*) n, ROUND(AVG(latency_ms)) ms FROM chat_logs GROUP BY agent")}
    return {
        "students": one("SELECT COUNT(*) n FROM students"),
        "faculty": one("SELECT COUNT(*) n FROM users WHERE role='faculty'"),
        "questions": one("SELECT COUNT(*) n FROM chat_logs WHERE created_at >= datetime('now','-14 days')"),
        "open_requests": one("SELECT COUNT(*) n FROM tickets WHERE status IN ('open','in_progress','waiting_user')"),
        "daily": query("SELECT substr(created_at,1,10) label, COUNT(*) n FROM chat_logs WHERE created_at >= datetime('now','-14 days') GROUP BY 1 ORDER BY 1"),
        "departments": query("SELECT department label, COUNT(*) n FROM students GROUP BY 1 ORDER BY n DESC"),
        "requests": query("SELECT status label, COUNT(*) n FROM tickets GROUP BY 1 ORDER BY 1"),
        "agents": [{"name": label, "answers": stats.get(k, {}).get("n", 0), "ms": stats.get(k, {}).get("ms")} for k, label in AGENT_NAMES],
        "health": {"uptime_min": int((time.time() - STARTED) // 60), "database": "Connected", "kb_sections": len(knowledge_agent.chunks),
                   "answer_mode": "External AI" if llm.available() else "Built-in (no external AI)"},
    }
