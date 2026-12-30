"""Orchestrator: the complete multi-agent pipeline.
guardrail -> router -> (student | placement | ticket | knowledge | smalltalk) -> escalation check -> guardrail(out) -> audit log"""
import time
import uuid

from ..config import settings
from . import audit
from .base import Ctx, Result
from .escalation import escalate, should_escalate
from .guardrail import check_input, scrub_output
from .knowledge import knowledge_agent
from .normalizer import normalizer
from .placement import placement_agent
from .localizer import localize, resolve
from .registry import build_workflow
from .router import router
from . import supervisor
from .calendar_agent import calendar_agent
from .campus_agent import campus_agent
from ..map_places import find_place
from .faculty_agent import faculty_agent
from .personas import persona_for, ui_for
from .student import student_agent
from .ticket import ticket_agent

SIDE_EFFECT_INTENTS = {"ticket_create", "placement_apply", "human_handoff"}
CLARIFY_LABEL = {
    "attendance": "my attendance", "marks": "my marks", "fees": "my fee dues", "timetable": "my timetable", "profile": "my profile",
    "placement_drives": "placement drives", "placement_eligibility": "my placement eligibility", "placement_apply": "apply to a drive",
    "placement_status": "my applications", "placement_stats": "placement statistics", "ticket_create": "raise a complaint ticket",
    "ticket_status": "my ticket status", "human_handoff": "talk to a human", "knowledge": "a college policy question",
    "events_info": "upcoming events", "calendar_info": "the academic calendar", "library_info": "the library", "campus_info": "a campus location",
    "faculty_info": "my assigned classes",
}
DEFAULT_SUGGESTIONS = ["Show my attendance", "Upcoming placement drives", "How do I get a bonafide certificate?", "Raise a ticket"]


def _smalltalk(ctx: Ctx) -> Result:
    name = (ctx.user or {}).get("name", "").split(" ")[0]
    if ctx.intent == "greeting":
        en = f"Hello{(' ' + name) if name else ''}! 👋 I'm the KIET Skyline helpdesk assistant. Ask me about attendance, marks, fees, placements, certificates or raise a complaint."
        return Result((en), "smalltalk", 1.0, suggestions=DEFAULT_SUGGESTIONS)
    if ctx.intent == "thanks_bye":
        return Result(("You're welcome! Come back anytime. 🙂"), "smalltalk", 1.0)
    return Result(("That's outside what I can help with. I can answer college questions, show your records, handle placements and raise tickets."),
                  "smalltalk", 0.9, suggestions=DEFAULT_SUGGESTIONS)


def _dispatch(ctx: Ctx) -> Result:
    i = ctx.intent
    if i in ("greeting", "thanks_bye", "out_of_scope"):
        return _smalltalk(ctx)
    if i in ("attendance", "marks", "fees", "timetable", "profile"):
        return student_agent.handle(ctx)
    if i.startswith("placement_"):
        return placement_agent.handle(ctx)
    if i in ("ticket_create", "ticket_status"):
        return ticket_agent.handle(ctx)
    if i == "events_info":
        return calendar_agent.events(ctx)
    if i == "calendar_info":
        return calendar_agent.calendar(ctx)
    if i in ("library_info", "campus_info"):
        return campus_agent.handle(ctx)
    if i == "faculty_info":
        return faculty_agent.handle(ctx)
    return knowledge_agent.handle(ctx)  # knowledge / unknown


def handle_chat(user: dict | None, message: str, session_id: str | None = None, ip: str = "", lang: str = "auto") -> dict:
    t0 = time.perf_counter()
    session_id = session_id or uuid.uuid4().hex[:12]
    uid = user["id"] if user else None

    guard = check_input(message)
    if not guard.ok:
        blocked_lang = resolve(lang, [])
        guard.reply, _ = localize(guard.reply, [], blocked_lang)
        audit.log("chat_blocked", uid, {"flags": guard.flags}, ip)
        mid = audit.log_chat(session_id, uid, guard.masked, guard.reply, "blocked", 1.0, "guardrail",
                             int((time.perf_counter() - t0) * 1000), False, guard.flags)
        out = {"session_id": session_id, "message_id": mid, "reply": guard.reply, "intent": "blocked", "confidence": 1.0,
               "agent": "guardrail", "sources": [], "suggestions": DEFAULT_SUGGESTIONS, "escalated": False, "ticket": None, "data": {}, "ui": None,
               "query": {"original": guard.masked, "normalized": guard.masked, "corrections": []}, "routing": None, "language": blocked_lang}
        out["workflow"] = build_workflow(out, None, guard.flags)
        return out

    norm = normalizer.normalize(guard.text)                       # case + typos + Hinglish -> clean English
    language = resolve(lang, norm.corrections)
    _, _, entities, top = router.route(norm.lower, user)          # classifier top-3 + entities
    plan = supervisor.plan(norm.lower, user, entities, top)       # cross-verified ranked candidates
    ctx = Ctx(message=norm.display, user=user, session_id=session_id, intent=plan.intent, confidence=plan.confidence,
              entities=entities, ip=ip, flags=guard.flags, raw=guard.masked)

    trace, result = [], None
    place = find_place(guard.text)
    if place:                                                     # a building on the website map
        ctx.intent, ctx.confidence = "campus_info", 0.95
        result = Result(place, "campus", 0.95, suggestions=["Where is Block C?", "Where is the library?"])
    elif plan.clarify:
        labels = [CLARIFY_LABEL.get(i, i) for i in plan.clarify]
        result = Result(("I want to be sure I route this correctly. Did you mean: " + " or ".join(labels) + "?"),
                        "supervisor", 0.5, {"clarify": plan.clarify}, suggestions=labels)
        trace.append({"step": "clarify", "options": plan.clarify})
    else:
        best = None
        for n, cand in enumerate(plan.candidates[:3]):
            if n > 0 and (cand.intent in SIDE_EFFECT_INTENTS or cand.score < 0.12):
                continue                       # never auto-trigger ticket / apply / handoff as a fallback
            ctx.intent, ctx.confidence = cand.intent, cand.score
            res = _dispatch(ctx)
            ok, why = supervisor.verify(ctx, res)
            trace.append({"hop": n + 1, "intent": cand.intent, "agent": res.agent, "score": cand.score,
                          "parts": cand.parts, "verified": ok, "reason": why})
            if ok:
                best = (cand, res)
                break
            if best is None or res.confidence > best[1].confidence:
                best = (cand, res)
        cand, result = best
        ctx.intent, ctx.confidence = cand.intent, cand.score
    intent, conf = ctx.intent, ctx.confidence

    reason = should_escalate(ctx, result)
    if reason:
        result = escalate(ctx, result, reason)
    if "abusive" in guard.flags and not reason:
        result.reply = ("I understand you're upset — let me try to help.\n") + result.reply

    reply = scrub_output(result.reply)
    sugg_en = (result.suggestions or DEFAULT_SUGGESTIONS)[:4]
    reply, sugg = localize(reply, sugg_en, language, result.agent)
    final_conf = result.confidence if result.agent in ("knowledge", "escalation") else min(conf, 1.0) * 0.5 + result.confidence * 0.5
    latency = int((time.perf_counter() - t0) * 1000)
    mid = audit.log_chat(session_id, uid, guard.masked, reply, intent, final_conf, result.agent, latency, bool(reason), guard.flags)
    persona = persona_for(intent, result.sources)
    ui = ui_for(intent, persona)
    out = {
        "session_id": session_id, "message_id": mid, "reply": reply, "intent": intent,
        "confidence": round(final_conf, 3), "agent": result.agent, "sources": result.sources,
        "suggestions": sugg, "language": language,
        "escalated": bool(reason), "ticket": result.ticket, "data": result.data,
        "ui": ui, "persona": persona,
        "query": {"original": guard.masked, "normalized": norm.display, "corrections": norm.corrections},
        "routing": {"classifier_top": plan.classifier_top, "final": intent, "agreement": plan.agreement, "knowledge_probe": plan.probe_score,
                    "notes": plan.notes, "trace": trace,
                    "candidates": [{"intent": c.intent, "score": c.score, **c.parts} for c in plan.candidates[:3]]},
        "debug": {"top_intents": [(c, round(p, 3)) for c, p in top], "entities": entities, "latency_ms": latency},
    }
    out["workflow"] = build_workflow(out, norm, guard.flags)
    return out
