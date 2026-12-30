"""Escalation / Human Handoff Agent: decides when to hand a conversation over to a human."""
from ..config import settings
from ..db import query
from .base import Ctx, Result
from .ticket import SLA_HOURS, create_ticket


def recent_failures(session_id: str, window: int = 3) -> int:
    rows = query("SELECT confidence, intent, escalated FROM chat_logs WHERE session_id=? ORDER BY id DESC LIMIT ?", (session_id, window))
    return sum(1 for r in rows if r["intent"] in ("knowledge", "unknown") and (r["confidence"] or 0) < 0.35)


def should_escalate(ctx: Ctx, res: Result) -> str | None:
    """Return reason string ya None."""
    if ctx.intent == "human_handoff":
        return "user_requested_human"
    if "frustrated" in ctx.flags:
        return "user_frustrated"
    if res.escalate and recent_failures(ctx.session_id) >= 2:
        return "repeated_failures"
    return None


def escalate(ctx: Ctx, res: Result, reason: str) -> Result:
    if not ctx.user:
        return Result(
            (f"I'm connecting you to a human, but I need you to log in first so the staff can reply to you. "
                    f"Meanwhile you can call {settings.HELPDESK_PHONE} or email {settings.HELPDESK_EMAIL}."),
            "escalation", 1.0, {"needs_login": True, "reason": reason}, escalate=True)
    transcript = query("SELECT user_text, bot_reply FROM chat_logs WHERE session_id=? ORDER BY id DESC LIMIT 4", (ctx.session_id,))
    context = "\n".join(f"User: {r['user_text']}\nBot: {r['bot_reply'][:200]}" for r in reversed(transcript))
    t = create_ticket(ctx.user["id"], ctx.message, source=f"escalation:{reason}", priority=None,
                      extra=f"[Auto-escalated: {reason}]\nRecent chat:\n{context}")
    if reason == "user_frustrated" and t["priority"] == "medium":
        pass  # priority stays as classified; staff receive the chat context
    msg = (f"I'm sorry I couldn't solve this. I've passed it to a human: ticket {t['code']} ({t['department']}). "
                  f"They'll reply within {SLA_HOURS[t['priority']]} hours and can see our chat.")
    return Result(msg, "escalation", 1.0, {"reason": reason, "ticket": t}, escalate=True, ticket=t,
                  suggestions=["Check my ticket status"])
