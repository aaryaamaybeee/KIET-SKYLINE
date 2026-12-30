"""Agent registry + workflow events for the frontend.

The backend describes WHAT happened (ordered events). The frontend decides HOW to show it
(camera zoom, Jarvis animation, walking to a tower, etc.).
"""

AGENTS = [
    {"id": "guardrail", "label": "Guardrail", "role": "Safety, PII masking, abuse and prompt-injection checks", "group": "core", "block": None},
    {"id": "normalizer", "label": "Auto-Correct", "role": "Fixes case, typos and mixed-language input", "group": "core", "block": None},
    {"id": "router", "label": "Intent Router", "role": "Classifies the query and extracts entities", "group": "core", "block": None},
    {"id": "supervisor", "label": "SAGE (Supervisor)", "role": "Cross-verifies the route and transfers to the right agent", "group": "core", "block": "Command Center"},
    {"id": "student_records", "label": "Student Records Agent", "role": "Attendance, marks, fees, timetable, profile", "group": "specialist", "block": "Academics Tower"},
    {"id": "placement", "label": "Placement Agent", "role": "Drives, eligibility, applications, statistics", "group": "specialist", "block": "Placement Tower"},
    {"id": "ticket", "label": "Ticket Agent", "role": "Complaints and ticket tracking", "group": "specialist", "block": "Helpdesk Tower"},
    {"id": "knowledge", "label": "Knowledge Agent", "role": "College policies, FAQs and documents (RAG)", "group": "specialist", "block": "Knowledge Tower"},
    {"id": "calendar", "label": "EVENTRA / ACADEMIX Calendar", "role": "Events and academic calendar", "group": "specialist", "block": "Events Hall"},
    {"id": "campus", "label": "CAMPUSIA", "role": "Campus buildings and directions", "group": "specialist", "block": "Campus Hub"},
    {"id": "library", "label": "LIBRIA", "role": "Library information", "group": "specialist", "block": "Library"},
    {"id": "faculty", "label": "FACULTIQ", "role": "Faculty assignments", "group": "specialist", "block": "Faculty Hub"},
    {"id": "smalltalk", "label": "Greeter", "role": "Greetings and out-of-scope replies", "group": "support", "block": "Reception"},
    {"id": "escalation", "label": "Escalation Agent", "role": "Hands over to a human when confidence is low or the case is critical", "group": "support", "block": "Helpdesk Tower"},
    {"id": "audit", "label": "Audit Logger", "role": "Logs every step for review", "group": "support", "block": None},
]
EDGES = [["guardrail", "normalizer"], ["normalizer", "router"], ["router", "supervisor"],
         ["supervisor", "student_records"], ["supervisor", "placement"], ["supervisor", "ticket"],
         ["supervisor", "knowledge"], ["supervisor", "smalltalk"], ["supervisor", "calendar"], ["supervisor", "campus"], ["supervisor", "library"], ["supervisor", "faculty"], ["student_records", "escalation"],
         ["knowledge", "escalation"], ["ticket", "escalation"], ["placement", "escalation"]]
_BY_ID = {a["id"]: a for a in AGENTS}
# Optional agents resolved by intent in the future (credentials, notification, analytics) can be added here.


def _ev(seq, actor, kind, label, detail=None, status="ok", **extra):
    a = _BY_ID.get(actor, {})
    return {"seq": seq, "actor": actor, "kind": kind, "label": label, "detail": detail or {}, "status": status,
            "block": extra.pop("block", a.get("block")), **extra}


def build_workflow(resp: dict, norm=None, guard_flags=None) -> list[dict]:
    """Turn a finished chat response into an ordered list of animation-friendly events."""
    ev, n = [], 0

    def add(*a, **k):
        nonlocal n
        n += 1
        ev.append(_ev(n, *a, **k))

    add("guardrail", "received", "Query received", {"flags": guard_flags or []})
    if resp.get("intent") == "blocked":
        add("guardrail", "blocked", "Query blocked by safety checks", {"flags": guard_flags or []}, status="blocked")
        add("audit", "logged", "Logged")
        return ev
    q = resp.get("query") or {}
    add("normalizer", "corrected", "Query cleaned", {"original": q.get("original"), "normalized": q.get("normalized"),
                                                      "corrections": q.get("corrections", [])})
    rt = resp.get("routing") or {}
    add("router", "classified", "Intent predicted", {"top": rt.get("classifier_top")})
    add("supervisor", "zoom", "SAGE is analysing the query",
        {"candidates": rt.get("candidates", []), "agreement": rt.get("agreement"), "notes": rt.get("notes", [])})
    for t in rt.get("trace", []):
        if t.get("step") == "clarify":
            add("supervisor", "clarify", "Asking the user to clarify", {"options": t.get("options")}, status="needs_input")
            continue
        tgt = _BY_ID.get(t.get("agent"), {})
        add("supervisor", "transfer", f"Routing to {tgt.get('label', t.get('agent'))}",
            {"to": t.get("agent"), "intent": t.get("intent"), "score": t.get("score")}, block=tgt.get("block"), to=t.get("agent"))
        add(t.get("agent"), "process", f"{tgt.get('label', t.get('agent'))} is working", {"intent": t.get("intent")})
        add("supervisor", "verify", "Answer verified" if t.get("verified") else "Answer rejected, trying next agent",
            {"reason": t.get("reason")}, status="ok" if t.get("verified") else "retry")
    if resp.get("escalated"):
        add("escalation", "escalated", "Escalated to human support", {"ticket": resp.get("ticket")}, status="escalated")
    add(resp.get("agent") or "supervisor", "answer", "Final answer ready",
        {"agent": resp.get("agent"), "ui": resp.get("ui")}, block=(resp.get("ui") or {}).get("tower"))
    add("audit", "logged", "Logged")
    return ev
