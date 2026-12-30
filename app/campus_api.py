"""Events, academic calendar, campus buildings, personas and admin agent-prompt management."""
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from .agents import audit
from .agents.personas import PERSONAS, public_list
from .agents.registry import AGENTS
from .db import execute, query, query_one, utcnow
from .security import require_role

router = APIRouter(tags=["campus"])
admin_only = require_role("admin")
student_only = require_role("student")
DISCLAIMER = "SYNTHETIC DEMO DATA — NOT OFFICIAL KIET RECORDS."


# ---------- public reads ----------
@router.get("/personas")
def personas():
    return {"personas": public_list(), "orchestrator": {"id": "SAGE", "role": "Master orchestrator: classifies, routes, verifies and escalates"}}


@router.get("/events")
def events(category: str | None = None, past: bool = False):
    from datetime import date
    today = date.today().isoformat()
    sql, args = "SELECT * FROM events WHERE date " + ("<" if past else ">=") + " ?", [today]
    if category:
        sql += " AND lower(category)=?"
        args.append(category.lower())
    rows = query(sql + " ORDER BY date " + ("DESC" if past else "ASC"), tuple(args))
    for r in rows:
        r["registered_count"] = query_one("SELECT COUNT(*) n FROM event_registrations WHERE event_id=?", (r["id"],))["n"]
    return {"disclaimer": DISCLAIMER, "events": rows}


@router.get("/calendar")
def calendar(kind: str | None = None):
    sql, args = "SELECT * FROM academic_calendar", ()
    if kind:
        sql, args = sql + " WHERE kind=?", (kind,)
    return {"disclaimer": DISCLAIMER, "items": query(sql + " ORDER BY date", args)}


@router.get("/buildings")
def buildings():
    return {"disclaimer": "Placeholder destinations - replace with the official KIET campus list.", "buildings": query("SELECT * FROM buildings ORDER BY code")}


@router.get("/buildings/{code}")
def building(code: str):
    b = query_one("SELECT * FROM buildings WHERE upper(code)=upper(?)", (code,))
    if not b:
        raise HTTPException(404, "Building not found")
    return b


# ---------- student registration ----------
@router.post("/events/{eid}/register", status_code=201)
def register(eid: int, user: dict = Depends(student_only)):
    ev = query_one("SELECT * FROM events WHERE id=?", (eid,))
    if not ev:
        raise HTTPException(404, "Event not found")
    if not ev["registration_open"]:
        raise HTTPException(409, "Registration is closed for this event")
    if query_one("SELECT 1 x FROM event_registrations WHERE event_id=? AND user_id=?", (eid, user["id"])):
        raise HTTPException(409, "You are already registered")
    if ev["capacity"] and query_one("SELECT COUNT(*) n FROM event_registrations WHERE event_id=?", (eid,))["n"] >= ev["capacity"]:
        raise HTTPException(409, "This event is full")
    execute("INSERT INTO event_registrations(event_id,user_id,created_at) VALUES(?,?,?)", (eid, user["id"], utcnow()))
    return {"ok": True}


@router.delete("/events/{eid}/register")
def unregister(eid: int, user: dict = Depends(student_only)):
    execute("DELETE FROM event_registrations WHERE event_id=? AND user_id=?", (eid, user["id"]))
    return {"ok": True}


@router.get("/events/mine")
def my_events(user: dict = Depends(student_only)):
    return query("SELECT e.* FROM events e JOIN event_registrations r ON r.event_id=e.id WHERE r.user_id=? ORDER BY e.date", (user["id"],))


# ---------- admin CRUD ----------
class EventIn(BaseModel):
    title: str = Field(min_length=2, max_length=160)
    category: str | None = None
    club: str | None = None
    date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    start_time: str | None = None
    venue: str | None = None
    description: str | None = None
    registration_open: bool = True
    capacity: int | None = Field(default=None, ge=1)


class CalIn(BaseModel):
    date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    end_date: str | None = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    title: str = Field(min_length=2, max_length=160)
    kind: str = Field(default="academic", pattern=r"^(exam|holiday|deadline|result|academic)$")
    description: str | None = None


class BuildingIn(BaseModel):
    code: str = Field(min_length=2, max_length=12)
    name: str = Field(min_length=2, max_length=120)
    category: str | None = None
    description: str | None = None
    hours: str | None = None
    contact: str | None = None
    keywords: str | None = None
    placeholder: bool = True


def _ip(r: Request) -> str:
    return r.client.host if r.client else ""


@router.post("/manage/events", status_code=201)
def add_event(b: EventIn, request: Request, user: dict = Depends(admin_only)):
    eid = execute("INSERT INTO events(title,category,club,date,start_time,venue,description,registration_open,capacity,audience,synthetic) VALUES(?,?,?,?,?,?,?,?,?,'public',0)",
                  (b.title, b.category, b.club, b.date, b.start_time, b.venue, b.description, int(b.registration_open), b.capacity))
    audit.log("event_create", user["id"], {"id": eid, "title": b.title}, _ip(request))
    return {"id": eid}


@router.put("/manage/events/{eid}")
def edit_event(eid: int, b: EventIn, request: Request, user: dict = Depends(admin_only)):
    if not query_one("SELECT 1 x FROM events WHERE id=?", (eid,)):
        raise HTTPException(404, "Event not found")
    execute("UPDATE events SET title=?,category=?,club=?,date=?,start_time=?,venue=?,description=?,registration_open=?,capacity=?,synthetic=0 WHERE id=?",
            (b.title, b.category, b.club, b.date, b.start_time, b.venue, b.description, int(b.registration_open), b.capacity, eid))
    audit.log("event_update", user["id"], {"id": eid}, _ip(request))
    return {"ok": True}


@router.delete("/manage/events/{eid}")
def del_event(eid: int, request: Request, user: dict = Depends(admin_only)):
    execute("DELETE FROM event_registrations WHERE event_id=?", (eid,))
    execute("DELETE FROM events WHERE id=?", (eid,))
    audit.log("event_delete", user["id"], {"id": eid}, _ip(request))
    return {"ok": True}


@router.get("/manage/events/{eid}/registrations")
def event_regs(eid: int, user: dict = Depends(admin_only)):
    return query("SELECT u.name, u.email, r.created_at FROM event_registrations r JOIN users u ON u.id=r.user_id WHERE r.event_id=? ORDER BY r.created_at", (eid,))


@router.post("/manage/calendar", status_code=201)
def add_cal(b: CalIn, request: Request, user: dict = Depends(admin_only)):
    cid = execute("INSERT INTO academic_calendar(date,end_date,title,kind,description,synthetic) VALUES(?,?,?,?,?,0)", (b.date, b.end_date, b.title, b.kind, b.description))
    audit.log("calendar_create", user["id"], {"id": cid}, _ip(request))
    return {"id": cid}


@router.delete("/manage/calendar/{cid}")
def del_cal(cid: int, request: Request, user: dict = Depends(admin_only)):
    execute("DELETE FROM academic_calendar WHERE id=?", (cid,))
    audit.log("calendar_delete", user["id"], {"id": cid}, _ip(request))
    return {"ok": True}


@router.put("/manage/buildings/{code}")
def upsert_building(code: str, b: BuildingIn, request: Request, user: dict = Depends(admin_only)):
    if query_one("SELECT 1 x FROM buildings WHERE upper(code)=upper(?)", (code,)):
        execute("UPDATE buildings SET code=?,name=?,category=?,description=?,hours=?,contact=?,keywords=?,placeholder=? WHERE upper(code)=upper(?)",
                (b.code.upper(), b.name, b.category, b.description, b.hours, b.contact, b.keywords, int(b.placeholder), code))
    else:
        execute("INSERT INTO buildings(code,name,category,description,hours,contact,keywords,placeholder) VALUES(?,?,?,?,?,?,?,?)",
                (b.code.upper(), b.name, b.category, b.description, b.hours, b.contact, b.keywords, int(b.placeholder)))
    audit.log("building_upsert", user["id"], {"code": code}, _ip(request))
    return {"ok": True}


@router.delete("/manage/buildings/{code}")
def del_building(code: str, request: Request, user: dict = Depends(admin_only)):
    execute("DELETE FROM buildings WHERE upper(code)=upper(?)", (code,))
    audit.log("building_delete", user["id"], {"code": code}, _ip(request))
    return {"ok": True}


# ---------- admin: agent prompts with versioning ----------
DEFAULT_PROMPT = ("You are {name}, a specialist of the KIET Skyline helpdesk. Scope: {role}. Answer only from the supplied context. "
                  "Never invent KIET information. If the answer is not in the context, say so and suggest contacting the relevant office.")


class PromptIn(BaseModel):
    prompt: str = Field(min_length=20, max_length=4000)
    note: str | None = Field(default=None, max_length=200)


class ToggleIn(BaseModel):
    enabled: bool


def _ensure(agent_id: str) -> None:
    if agent_id not in PERSONAS:
        raise HTTPException(404, "Unknown agent")
    if query_one("SELECT 1 x FROM agent_prompts WHERE agent_id=?", (agent_id,)):
        return
    now = utcnow()
    p = DEFAULT_PROMPT.format(name=agent_id, role=PERSONAS[agent_id]["role"])
    execute("INSERT INTO agent_prompts(agent_id,name,enabled,active_version,updated_at) VALUES(?,?,1,1,?)", (agent_id, agent_id, now))
    execute("INSERT INTO agent_prompt_versions(agent_id,version,prompt,note,created_by,created_at) VALUES(?,?,?,?,?,?)", (agent_id, 1, p, "Default", None, now))


def active_prompt(agent_id: str) -> str | None:
    """Used by agents as the LLM system prompt. None if the agent is disabled or unknown."""
    if agent_id not in PERSONAS:
        return None
    _ensure(agent_id)
    r = query_one("SELECT v.prompt, a.enabled FROM agent_prompts a JOIN agent_prompt_versions v ON v.agent_id=a.agent_id AND v.version=a.active_version WHERE a.agent_id=?", (agent_id,))
    return r["prompt"] if r and r["enabled"] else None


@router.get("/admin/agents")
def list_agents(user: dict = Depends(admin_only)):
    out = []
    for k, v in PERSONAS.items():
        _ensure(k)
        a = query_one("SELECT * FROM agent_prompts WHERE agent_id=?", (k,))
        pr = query_one("SELECT prompt FROM agent_prompt_versions WHERE agent_id=? AND version=?", (k, a["active_version"]))
        out.append({"id": k, "role": v["role"], "block": v["block"], "enabled": bool(a["enabled"]), "active_version": a["active_version"],
                    "prompt": pr["prompt"], "updated_at": a["updated_at"]})
    return out


@router.get("/admin/agents/{agent_id}/versions")
def versions(agent_id: str, user: dict = Depends(admin_only)):
    _ensure(agent_id)
    return query("SELECT version, prompt, note, created_by, created_at FROM agent_prompt_versions WHERE agent_id=? ORDER BY version DESC", (agent_id,))


@router.put("/admin/agents/{agent_id}/prompt")
def save_prompt(agent_id: str, b: PromptIn, request: Request, user: dict = Depends(admin_only)):
    _ensure(agent_id)
    nxt = query_one("SELECT MAX(version)+1 n FROM agent_prompt_versions WHERE agent_id=?", (agent_id,))["n"]
    execute("INSERT INTO agent_prompt_versions(agent_id,version,prompt,note,created_by,created_at) VALUES(?,?,?,?,?,?)", (agent_id, nxt, b.prompt.strip(), b.note, user["id"], utcnow()))
    execute("UPDATE agent_prompts SET active_version=?, updated_at=? WHERE agent_id=?", (nxt, utcnow(), agent_id))
    audit.log("agent_prompt_save", user["id"], {"agent": agent_id, "version": nxt}, _ip(request))
    return {"version": nxt}


@router.post("/admin/agents/{agent_id}/rollback/{version}")
def rollback(agent_id: str, version: int, request: Request, user: dict = Depends(admin_only)):
    _ensure(agent_id)
    if not query_one("SELECT 1 x FROM agent_prompt_versions WHERE agent_id=? AND version=?", (agent_id, version)):
        raise HTTPException(404, "Version not found")
    execute("UPDATE agent_prompts SET active_version=?, updated_at=? WHERE agent_id=?", (version, utcnow(), agent_id))
    audit.log("agent_prompt_rollback", user["id"], {"agent": agent_id, "version": version}, _ip(request))
    return {"active_version": version}


@router.patch("/admin/agents/{agent_id}")
def toggle(agent_id: str, b: ToggleIn, request: Request, user: dict = Depends(admin_only)):
    _ensure(agent_id)
    execute("UPDATE agent_prompts SET enabled=?, updated_at=? WHERE agent_id=?", (int(b.enabled), utcnow(), agent_id))
    audit.log("agent_toggle", user["id"], {"agent": agent_id, "enabled": b.enabled}, _ip(request))
    return {"enabled": b.enabled}
