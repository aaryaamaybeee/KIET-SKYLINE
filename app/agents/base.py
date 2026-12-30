from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))

def now_ist() -> datetime:
    return datetime.now(IST)


@dataclass
class Ctx:
    message: str
    user: dict | None = None
    session_id: str = ""
    intent: str = "unknown"
    confidence: float = 0.0
    entities: dict = field(default_factory=dict)
    ip: str = ""
    flags: list = field(default_factory=list)
    raw: str = ""        # the user's original (PII-masked) text, before auto-correction

    @property
    def student_id(self):
        return (self.user or {}).get("student_id")


@dataclass
class Result:
    reply: str
    agent: str
    confidence: float = 1.0
    data: dict = field(default_factory=dict)
    sources: list = field(default_factory=list)
    escalate: bool = False
    ticket: dict | None = None
    suggestions: list = field(default_factory=list)


def login_required(ctx: Ctx, agent: str) -> Result:
    return Result(
        reply=("This needs your personal records, so please log in first and ask again."),
        agent=agent, confidence=1.0, data={"needs_login": True}, suggestions=["How do I log in?"],
    )
