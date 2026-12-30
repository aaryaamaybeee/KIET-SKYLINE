"""Ticket (Helpdesk) Agent: auto-categorise -> department routing -> priority -> SLA -> status tracking.
Admin side: list / assign / update / comment with notifications."""
import re
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException

from ..config import settings
from ..db import execute, query, query_one, utcnow
from . import audit
from .base import Ctx, Result, login_required

CATEGORIES = {
    # category: (department, keywords)
    "hostel": ("Hostel Administration", ["hostel", "warden", "room", "mess", "water", "paani", "fan", "bathroom", "washroom", "geyser", "khana", "food", "curfew", "laundry"]),
    "fees": ("Accounts Office", ["fee", "fees", "receipt", "payment", "refund", "scholarship", "challan", "due", "transaction"]),
    "examination": ("Examination Cell", ["exam", "result", "marks", "revaluation", "backlog", "admit card", "marksheet", "grade", "cgpa", "answer sheet"]),
    "academics": ("Academic Office", ["attendance", "timetable", "faculty", "lecture", "syllabus", "class", "classroom", "projector", "professor", "lab"]),
    "it_services": ("IT Services", ["wifi", "wi-fi", "internet", "portal", "login", "password", "email", "network", "server", "computer"]),
    "library": ("Library", ["library", "book", "journal", "reading hall"]),
    "transport": ("Transport Office", ["bus", "transport", "route", "driver"]),
    "placement": ("Training & Placement Cell", ["placement", "drive", "company", "interview", "resume", "internship", "offer letter"]),
    "certificates": ("Student Services", ["certificate", "bonafide", "noc", "id card", "transcript", "tc", "migration"]),
    "grievance": ("Grievance Cell", ["ragging", "harass", "harassment", "bully", "discriminat", "misbehav", "threat", "abuse", "ragged"]),
}
CRITICAL_RE = re.compile(r"\b(ragging|ragged|harass\w*|threat\w*|assault|suicid\w*|molest\w*)\b", re.I)
URGENT_RE = re.compile(r"\b(urgent|emergency|immediately|asap|jaldi|tomorrow|kal exam|medical|hospital|fire|sparking|leak\w*)\b", re.I)
LOW_RE = re.compile(r"\b(suggestion|feedback|request|query|doubt)\b", re.I)
SLA_HOURS = {"critical": 4, "high": 24, "medium": 72, "low": 120}
OPEN_STATES = ("open", "in_progress", "waiting_user")
STATES = ("open", "in_progress", "waiting_user", "resolved", "closed")
PREFIX_RE = re.compile(r"^\s*(raise (a )?ticket( for this)?|create (a )?(support )?ticket|ticket banao|complaint)\s*[:\-]?\s*", re.I)


SUFFIX_RE = re.compile(r"\s*\b(create (a )?ticket|ticket create|raise (a )?ticket|ticket raise|ticket|complaint)\s*[.!]*$", re.I)


def classify(text: str) -> tuple[str, str]:
    t = text.lower()
    best, best_hits = "general", 0
    for cat, (_, kws) in CATEGORIES.items():
        hits = sum(1 for k in kws if re.search(rf"\b{re.escape(k)}", t))
        if cat == "grievance" and hits:
            hits += 5   # safety-related ko hamesha upar rakho
        if hits > best_hits:
            best, best_hits = cat, hits
    dept = CATEGORIES[best][0] if best in CATEGORIES else "Student Helpdesk"
    return best, dept


def priority_of(text: str, category: str) -> str:
    if category == "grievance" or CRITICAL_RE.search(text):
        return "critical"
    if URGENT_RE.search(text):
        return "high"
    if LOW_RE.search(text):
        return "low"
    return "medium"


def _public(t: dict) -> dict:
    due = t.get("sla_due")
    breached = bool(due and t["status"] in OPEN_STATES and datetime.fromisoformat(due) < datetime.now(timezone.utc))
    return {**t, "sla_breached": breached}


def create_ticket(user_id: int, text: str, source: str = "chat", subject: str | None = None,
                  category: str | None = None, priority: str | None = None, extra: str = "") -> dict:
    cleaned = PREFIX_RE.sub("", text).strip() or text
    cleaned = SUFFIX_RE.sub("", cleaned).strip() or cleaned
    cat, dept = classify(cleaned) if not category else (category, CATEGORIES.get(category, ("Student Helpdesk",))[0])
    prio = priority or priority_of(cleaned, cat)
    now = datetime.now(timezone.utc)
    sla = (now + timedelta(hours=SLA_HOURS[prio])).isoformat(timespec="seconds")
    tid = execute(
        """INSERT INTO tickets(user_id,category,department,subject,description,priority,status,sla_due,source,created_at,updated_at)
           VALUES(?,?,?,?,?,?,'open',?,?,?,?)""",
        (user_id, cat, dept, (subject or cleaned)[:90], (cleaned + ("\n\n" + extra if extra else ""))[:2000], prio, sla, source, utcnow(), utcnow()),
    )
    code = f"TKT-{1000 + tid}"
    execute("UPDATE tickets SET code=? WHERE id=?", (code, tid))
    execute("INSERT INTO ticket_events(ticket_id,actor,event,note,created_at) VALUES(?,?,?,?,?)",
            (tid, "system", "created", f"Auto-routed to {dept} ({prio})", utcnow()))
    audit.log("ticket_created", user_id, {"code": code, "dept": dept, "priority": prio, "source": source})
    from .notification import notify
    notify(user_id, f"Ticket {code} created and sent to {dept}. Expected response within {SLA_HOURS[prio]} hours.", "ticket")
    return _public(query_one("SELECT * FROM tickets WHERE id=?", (tid,)))


class TicketAgent:
    name = "ticket"

    def handle(self, ctx: Ctx) -> Result:
        if not ctx.user:
            return login_required(ctx, self.name)
        return self.create(ctx) if ctx.intent == "ticket_create" else self.status(ctx)

    def create(self, ctx: Ctx) -> Result:
        extra = f"Original message: {ctx.raw}" if ctx.raw and ctx.raw.strip().lower() != ctx.message.strip().lower() else ""
        t = create_ticket(ctx.user["id"], ctx.message, source="chat", extra=extra)
        eta = SLA_HOURS[t["priority"]]
        msg = (f"✅ Ticket {t['code']} created.\nDepartment: {t['department']} | Priority: {t['priority']} | Expected response: within {eta}h.")
        if t["priority"] == "critical":
            msg += ("\nThis is marked critical and sent straight to the Grievance Cell. If you are in danger right now, call campus security or 112.")
        return Result(msg, self.name, 0.98, {"ticket": t}, ticket=t, suggestions=["Check my ticket status"])

    def status(self, ctx: Ctx) -> Result:
        code = ctx.entities.get("ticket_code")
        if code:
            t = query_one("SELECT * FROM tickets WHERE code=? AND user_id=?", (code, ctx.user["id"]))
            if not t:
                return Result((f"I couldn't find ticket {code} on your account."), self.name, 0.9)
            events = query("SELECT actor,event,note,created_at FROM ticket_events WHERE ticket_id=? ORDER BY id DESC LIMIT 3", (t["id"],))
            t = _public(t)
            msg = f"{t['code']} — {t['status']} | {t['department']} | {t['priority']}" + (" | ⚠ SLA breached" if t["sla_breached"] else "")
            msg += "\n" + "\n".join(f"• {e['created_at'][:16]} {e['event']}: {e['note']}" for e in events)
            return Result(msg, self.name, 0.98, {"ticket": t, "events": events}, ticket=t)
        rows = query("SELECT * FROM tickets WHERE user_id=? ORDER BY id DESC LIMIT 5", (ctx.user["id"],))
        if not rows:
            return Result(("You have no tickets yet."), self.name, 0.95)
        rows = [_public(r) for r in rows]
        lines = [f"• {r['code']}: {r['subject'][:50]} — {r['status']} ({r['department']})" for r in rows]
        return Result(("Your recent tickets:") + "\n" + "\n".join(lines), self.name, 0.97, {"tickets": rows})


# ---------- admin / staff operations ----------
def list_tickets(status: str | None = None, department: str | None = None, priority: str | None = None,
                 user_id: int | None = None, limit: int = 100) -> list[dict]:
    sql, args = "SELECT t.*, u.name AS requester FROM tickets t LEFT JOIN users u ON u.id=t.user_id WHERE 1=1", []
    for col, val in (("t.status", status), ("t.department", department), ("t.priority", priority), ("t.user_id", user_id)):
        if val:
            sql += f" AND {col}=?"
            args.append(val)
    sql += " ORDER BY CASE t.priority WHEN 'critical' THEN 0 WHEN 'high' THEN 1 WHEN 'medium' THEN 2 ELSE 3 END, t.id DESC LIMIT ?"
    args.append(min(limit, 300))
    return [_public(r) for r in query(sql, tuple(args))]


def update_ticket(code: str, actor: dict, status: str | None = None, assigned_to: str | None = None, note: str | None = None) -> dict:
    t = query_one("SELECT * FROM tickets WHERE code=?", (code,))
    if not t:
        raise HTTPException(404, "Ticket not found.")
    if status and status not in STATES:
        raise HTTPException(422, f"status in {STATES}")
    events = []
    if status and status != t["status"]:
        execute("UPDATE tickets SET status=? WHERE id=?", (status, t["id"]))
        events.append(("status_changed", f"{t['status']} -> {status}"))
    if assigned_to:
        execute("UPDATE tickets SET assigned_to=? WHERE id=?", (assigned_to, t["id"]))
        events.append(("assigned", assigned_to))
    if note:
        events.append(("comment", note))
    execute("UPDATE tickets SET updated_at=? WHERE id=?", (utcnow(), t["id"]))
    for ev, n in events:
        execute("INSERT INTO ticket_events(ticket_id,actor,event,note,created_at) VALUES(?,?,?,?,?)",
                (t["id"], actor["name"], ev, n, utcnow()))
    if events and t["user_id"]:
        from .notification import notify
        summary = "; ".join(f"{e}: {n}" for e, n in events)
        notify(t["user_id"], f"Update on {code}: {summary}", "ticket")
    audit.log("ticket_updated", actor["id"], {"code": code, "status": status, "assigned_to": assigned_to})
    return _public(query_one("SELECT * FROM tickets WHERE id=?", (t["id"],)))


ticket_agent = TicketAgent()
