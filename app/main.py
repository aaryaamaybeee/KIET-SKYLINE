"""KIET Skyline backend: FastAPI. Run: uvicorn app.main:app --reload   |   Docs: http://localhost:8000/docs"""
from contextlib import asynccontextmanager
from datetime import date

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from . import llm
from .agents import analytics, audit, credentials, notification
from .agents.knowledge import knowledge_agent
from .agents.orchestrator import handle_chat
from .agents.registry import AGENTS, EDGES
from .agents.placement import check_eligibility
from .agents.ticket import create_ticket, list_tickets, update_ticket
from .config import settings
from .db import execute, init_db, query, query_one, utcnow
from .manage import router as manage_router
from .campus_api import router as campus_router
from . import ratelimit
from .portal_api import router as portal_router
from .web import setup_web
from .security import optional_user, require_role, require_user


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    if settings.AUTO_SEED:
        from data.seed import seed
        seed()
    knowledge_agent.reload()
    yield


app = FastAPI(title="KIET Skyline Helpdesk API", version="1.0", lifespan=lifespan,
              description="Multi-agent college helpdesk: RAG, student records, placements, tickets, auth, audit, analytics.")
app.add_middleware(CORSMiddleware, allow_origins=settings.CORS_ORIGINS, allow_methods=["*"], allow_headers=["*"])


def ip_of(request: Request) -> str:
    return request.client.host if request.client else ""


# ---------------- schemas ----------------
class LoginIn(BaseModel):
    email: str
    password: str


class RegisterIn(BaseModel):
    roll_no: str
    email: str
    password: str


class PasswordIn(BaseModel):
    old_password: str
    new_password: str


class ChatIn(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    session_id: str | None = None
    lang: str = Field("auto", pattern="^(auto|en|hinglish)$")  # auto = follow the user's query language


class FeedbackIn(BaseModel):
    message_id: int
    rating: int = Field(description="1 = helpful, -1 = not helpful")


class TicketIn(BaseModel):
    subject: str = Field(min_length=3, max_length=120)
    description: str = Field(min_length=5, max_length=2000)
    category: str | None = None


class TicketUpdateIn(BaseModel):
    status: str | None = None
    assigned_to: str | None = None
    note: str | None = None


class DriveIn(BaseModel):
    company: str
    role: str
    ctc_lpa: float
    min_cgpa: float = 6.0
    max_backlogs: int = 0
    branches: str = "ALL"
    eligible_year: int = 4
    drive_date: str | None = None
    last_date: str
    description: str = ""


# ---------------- system ----------------
@app.get("/health", tags=["system"])
def health():
    return {"status": "ok", "llm_provider": settings.LLM_PROVIDER if llm.available() else "none (extractive mode)",
            "kb_chunks": len(knowledge_agent.chunks)}


# ---------------- auth ----------------
@app.post("/auth/login", tags=["auth"])
def login(body: LoginIn, request: Request):
    ratelimit.check("login:" + ip_of(request), 10)
    return credentials.login(body.email, body.password, ip_of(request))


@app.post("/auth/register", tags=["auth"])
def register(body: RegisterIn, request: Request):
    return credentials.register(body.roll_no, body.email, body.password, ip_of(request))


@app.get("/auth/me", tags=["auth"])
def me(user: dict = Depends(require_user)):
    out = dict(user)
    if user.get("student_id"):
        out["student"] = query_one("SELECT roll_no,department,year,section,cgpa,backlogs FROM students WHERE id=?", (user["student_id"],))
    return out


@app.post("/auth/change-password", tags=["auth"])
def change_password(body: PasswordIn, request: Request, user: dict = Depends(require_user)):
    credentials.change_password(user["id"], body.old_password, body.new_password, ip_of(request))
    return {"ok": True}


# ---------------- chat ----------------
@app.post("/chat", tags=["chat"])
def chat(body: ChatIn, request: Request, user: dict | None = Depends(optional_user)):
    """Main endpoint: the frontend chat box sends messages here. Token optional (guest = public FAQs only)."""
    ratelimit.check("chat:" + (str(user["id"]) if user else ip_of(request)), int(settings.__dict__.get("CHAT_RATE", 30)))
    return handle_chat(user, body.message, body.session_id, ip_of(request), body.lang)


@app.get("/agents", tags=["chat"])
def agents():
    """Agent registry for the frontend: ids, labels, roles, tower/window blocks and the connection graph."""
    return {"agents": AGENTS, "edges": EDGES}


@app.post("/chat/stream", tags=["chat"])
def chat_stream(body: ChatIn, request: Request, delay_ms: int = 0, user: dict | None = Depends(optional_user)):
    """Server-Sent Events: replays the workflow events one by one (optional delay), then sends the final response."""
    import json, time
    from fastapi.responses import StreamingResponse
    res = handle_chat(user, body.message, body.session_id, ip_of(request), body.lang)
    delay = max(0, min(delay_ms, 3000)) / 1000

    def gen():
        for e in res["workflow"]:
            yield f"event: step\ndata: {json.dumps(e)}\n\n"
            if delay:
                time.sleep(delay)
        yield f"event: final\ndata: {json.dumps(res, default=str)}\n\n"
    return StreamingResponse(gen(), media_type="text/event-stream", headers={"Cache-Control": "no-cache"})


@app.get("/chat/history", tags=["chat"])
def chat_history(session_id: str, user: dict = Depends(require_user)):
    return query("SELECT id,user_text,bot_reply,intent,agent,created_at FROM chat_logs WHERE session_id=? AND user_id=? ORDER BY id",
                 (session_id, user["id"]))


@app.post("/chat/feedback", tags=["chat"])
def chat_feedback(body: FeedbackIn, user: dict | None = Depends(optional_user)):
    if body.rating not in (1, -1):
        raise HTTPException(422, "rating must be 1 or -1")
    execute("UPDATE chat_logs SET feedback=? WHERE id=?", (body.rating, body.message_id))
    return {"ok": True}


# ---------------- tickets ----------------
@app.post("/tickets", tags=["tickets"])
def new_ticket(body: TicketIn, user: dict = Depends(require_user)):
    return create_ticket(user["id"], body.description, source="form", subject=body.subject, category=body.category)


@app.get("/tickets", tags=["tickets"])
def my_tickets(user: dict = Depends(require_user)):
    return list_tickets(user_id=user["id"])


@app.get("/tickets/{code}", tags=["tickets"])
def ticket_detail(code: str, user: dict = Depends(require_user)):
    t = query_one("SELECT * FROM tickets WHERE code=?", (code,))
    if not t or (t["user_id"] != user["id"] and user["role"] == "student"):
        raise HTTPException(404, "Ticket not found.")
    return {"ticket": t, "events": query("SELECT actor,event,note,created_at FROM ticket_events WHERE ticket_id=? ORDER BY id", (t["id"],))}


# ---------------- placements ----------------
@app.get("/placements/drives", tags=["placements"])
def drives(user: dict | None = Depends(optional_user)):
    rows = query("SELECT * FROM drives ORDER BY last_date DESC")
    student = query_one("SELECT * FROM students WHERE id=?", (user["student_id"],)) if user and user.get("student_id") else None
    for d in rows:
        if student:
            d["eligible"], d["reasons"] = check_eligibility(student, d)
    return rows


@app.post("/placements/apply/{drive_id}", tags=["placements"])
def apply_drive(drive_id: int, request: Request, user: dict = Depends(require_role("student"))):
    d = query_one("SELECT * FROM drives WHERE id=?", (drive_id,))
    if not d:
        raise HTTPException(404, "Drive not found.")
    student = query_one("SELECT * FROM students WHERE id=?", (user["student_id"],))
    ok, reasons = check_eligibility(student, d)
    if not ok:
        raise HTTPException(400, "; ".join(reasons))
    if query_one("SELECT id FROM applications WHERE student_id=? AND drive_id=?", (student["id"], drive_id)):
        raise HTTPException(409, "Already applied.")
    execute("INSERT INTO applications(student_id,drive_id,status,applied_at) VALUES(?,?,'applied',?)", (student["id"], drive_id, utcnow()))
    audit.log("placement_apply", user["id"], {"drive": d["company"]}, ip_of(request))
    notification.notify(user["id"], f"Registered for {d['company']} drive.", "placement")
    return {"ok": True, "drive": d["company"]}


@app.get("/placements/stats", tags=["placements"])
def placement_stats():
    from .agents.base import Ctx
    from .agents.placement import placement_agent
    return placement_agent.stats(Ctx(message="", intent="placement_stats")).data


# ---------------- student dashboard data (raw JSON for the gamified UI widgets) ----------------
@app.get("/student/dashboard", tags=["student"])
def student_dashboard(user: dict = Depends(require_role("student"))):
    from .agents.base import Ctx
    from .agents.student import student_agent
    out = {}
    for intent in ("attendance", "marks", "fees", "timetable", "profile"):
        out[intent] = student_agent.handle(Ctx(message="", user=user, intent=intent)).data
    return out


# ---------------- notifications ----------------
@app.get("/notifications", tags=["notifications"])
def notifications(unread_only: bool = False, user: dict = Depends(require_user)):
    return notification.list_for(user["id"], unread_only)


@app.post("/notifications/read", tags=["notifications"])
def notifications_read(notif_id: int | None = None, user: dict = Depends(require_user)):
    notification.mark_read(user["id"], notif_id)
    return {"ok": True}


app.include_router(manage_router)
app.include_router(campus_router)
app.include_router(portal_router)


# ---------------- staff / admin ----------------
staff = require_role("admin", "faculty")
admin = require_role("admin")


@app.get("/admin/tickets", tags=["admin"])
def admin_tickets(status: str | None = None, department: str | None = None, priority: str | None = None, _: dict = Depends(staff)):
    return list_tickets(status, department, priority)


@app.patch("/admin/tickets/{code}", tags=["admin"])
def admin_update_ticket(code: str, body: TicketUpdateIn, actor: dict = Depends(staff)):
    return update_ticket(code, actor, body.status, body.assigned_to, body.note)


@app.get("/admin/analytics", tags=["admin"])
def admin_analytics(days: int = Query(14, ge=1, le=90), _: dict = Depends(staff)):
    return analytics.summary(days)


@app.get("/admin/logs", tags=["admin"])
def admin_logs(limit: int = 100, action: str | None = None, _: dict = Depends(admin)):
    return audit.recent_logs(limit, action)


@app.post("/admin/kb/reload", tags=["admin"])
def kb_reload(_: dict = Depends(admin)):
    return {"chunks": knowledge_agent.reload()}


@app.post("/admin/drives", tags=["admin"])
def add_drive(body: DriveIn, actor: dict = Depends(admin)):
    if body.last_date < date.today().isoformat():
        raise HTTPException(422, "last_date is in the past.")
    did = execute("""INSERT INTO drives(company,role,ctc_lpa,min_cgpa,max_backlogs,branches,eligible_year,drive_date,last_date,status,description)
                     VALUES(?,?,?,?,?,?,?,?,?,'open',?)""",
                  (body.company, body.role, body.ctc_lpa, body.min_cgpa, body.max_backlogs, body.branches, body.eligible_year,
                   body.drive_date, body.last_date, body.description))
    drive = query_one("SELECT * FROM drives WHERE id=?", (did,))
    notified = notification.notify_eligible_students(drive)
    audit.log("drive_created", actor["id"], {"company": body.company, "notified": notified})
    return {"drive": drive, "students_notified": notified}


setup_web(app)  # keep last: serves the built website at /
