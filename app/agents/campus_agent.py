"""CAMPUSIA + LIBRIA: buildings, facilities, library. Building data is placeholder until official data is imported."""
import re

from ..db import query
from .base import Ctx, Result
from .knowledge import knowledge_agent

STOP = {"where", "what", "which", "is", "the", "of", "a", "an", "in", "on", "at", "to", "how", "do", "i", "find", "locate", "location",
        "show", "tell", "me", "about", "timing", "timings", "hours", "open", "contact", "campus", "college", "my", "get", "reach", "can"}
POLICY_RE = re.compile(r"\b(borrow|issue|return|renew|fine|limit|policy|rules?|membership|card|e-?resources?|journals?|digital|catalogue|catalog)\b", re.I)


def find_building(text: str) -> dict | None:
    words = {w for w in re.findall(r"[a-z]{3,}", text.lower()) if w not in STOP}
    best, best_n = None, 0
    for b in query("SELECT * FROM buildings"):
        hay = set(re.findall(r"[a-z]{3,}", (b["name"] + " " + (b["keywords"] or "")).lower()))
        n = len(words & hay) + (2 if b["name"].lower() in text.lower() else 0)
        if n > best_n:
            best, best_n = b, n
    return best


class CampusAgent:
    name = "campus"

    def handle(self, ctx: Ctx) -> Result:
        b = find_building(ctx.message)
        library = ctx.intent == "library_info"
        if library and POLICY_RE.search(ctx.message):        # library rules come from documents, not the building card
            r = knowledge_agent.handle(ctx)
            r.agent = "library"
            return r
        if library and not b:
            b = next(iter(query("SELECT * FROM buildings WHERE code='B04'")), None)
        if not b:
            r = knowledge_agent.handle(ctx)
            # only trust the knowledge fallback when it is clearly about the question, otherwise ask which place is meant
            if r.sources and r.confidence >= 0.6 and not re.search(r"\b(moon|mars|dean of)\b", ctx.message, re.I):
                return r
            names = ", ".join(x["name"] for x in query("SELECT name FROM buildings ORDER BY code LIMIT 8"))
            return Result(f"Which place do you mean? For example: {names}.", self.name, 0.6, suggestions=["Where is the library?", "Where is the cafeteria?"])
        text = f"{b['name']}: {b['description']}\nHours: {b['hours']}. Contact: {b['contact']}."
        if b["placeholder"]:
            text += "\n\nPlaceholder campus record — replace with official building details."
        return Result(text, "library" if b["category"] == "library" else self.name, 0.9,
                      data={"building": {"code": b["code"], "name": b["name"], "category": b["category"]}},
                      suggestions=["Library borrowing rules", "Where is the cafeteria?", "Upcoming events"])


campus_agent = CampusAgent()
