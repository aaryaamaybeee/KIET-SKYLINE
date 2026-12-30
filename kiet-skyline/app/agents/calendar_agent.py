"""EVENTRA + calendar: events, clubs, academic calendar, exam dates, holidays and deadlines (database-backed, no guessing)."""
import re
from datetime import date, timedelta

from ..db import query
from .base import Ctx, Result

KIND_WORDS = {
    "exam": r"\b(exams?|examinations?|mid ?sem\w*|end ?sem\w*|practicals?|viva)\b",
    "holiday": r"\b(holidays?|break|vacation|off|closed)\b",
    "deadline": r"\b(deadlines?|last date|due date|form|submission|apply by)\b",
    "result": r"\bresults?\b",
}
CATS = {"technical": r"\b(tech\w*|hackathon|coding|code)\b", "cultural": r"\b(cultural|dance|music|drama|fest)\b",
        "sports": r"\b(sports?|cricket|football|tournament|match)\b", "workshop": r"\b(workshops?|seminar|masterclass|session)\b",
        "placement": r"\b(placement|interview|resume)\b", "social": r"\b(nss|blood|social|volunteer)\b"}


def _fmt(d: str) -> str:
    y, m, dd = map(int, d.split("-"))
    return date(y, m, dd).strftime("%a %d %b %Y")


def _range(r: dict) -> str:
    return _fmt(r["date"]) + (f" to {_fmt(r['end_date'])}" if r["end_date"] and r["end_date"] != r["date"] else "")


class CalendarAgent:
    name = "calendar"

    def events(self, ctx: Ctx) -> Result:
        text, today = ctx.message.lower(), date.today().isoformat()
        past = bool(re.search(r"\b(past|previous|last|ago)\b", text))
        rows = query("SELECT * FROM events WHERE date " + ("<" if past else ">=") + " ? ORDER BY date " + ("DESC" if past else "ASC"), (today,))
        for cat, rx in CATS.items():
            if re.search(rx, text):
                sel = [r for r in rows if r["category"] == cat]
                if sel:
                    rows = sel
                break
        words = [w for w in re.findall(r"[a-z]{4,}", text) if w not in {"event", "events", "upcoming", "when", "what", "show", "about", "club", "next", "tell", "list", "college", "campus"}]
        named = [r for r in rows if any(w in (r["title"] + " " + (r["club"] or "")).lower() for w in words)]
        if named and len(named) < len(rows):
            rows = named
        if not rows:
            return Result("There are no matching events right now.", self.name, 0.9, suggestions=["Academic calendar", "Where is the auditorium?"])
        rows = rows[:5]
        lines = [f"• {r['title']} — {_fmt(r['date'])}, {r['start_time'] or 'time TBA'}, {r['venue']}" + (" (registration open)" if r["registration_open"] and not past else "") for r in rows]
        head = f"{len(rows)} {'past' if past else 'upcoming'} event(s):"
        return Result(head + "\n" + "\n".join(lines) + "\n\nSample/demo events — verify with the official notice.", self.name, 0.9,
                      data={"events": [{"id": r["id"], "title": r["title"], "date": r["date"]} for r in rows]},
                      suggestions=["Academic calendar", "Where is the auditorium?"])

    def calendar(self, ctx: Ctx) -> Result:
        text, today = ctx.message.lower(), date.today()
        kind = next((k for k, rx in KIND_WORDS.items() if re.search(rx, text)), None)
        sql, args = "SELECT * FROM academic_calendar WHERE COALESCE(end_date,date) >= ?", [today.isoformat()]
        if kind:
            sql += " AND kind=?"; args.append(kind)
        month = re.search(r"\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)\w*\b", text)
        rows = query(sql + " ORDER BY date LIMIT 40", tuple(args))
        if month:
            rows = [r for r in rows if date.fromisoformat(r["date"]).strftime("%b").lower() == month.group(1)]
        elif re.search(r"\b(this week|next week)\b", text):
            lim = (today + timedelta(days=7 if "this" in text else 14)).isoformat()
            rows = [r for r in rows if r["date"] <= lim]
        if not rows:
            return Result("No matching dates were found in the academic calendar.", self.name, 0.8, suggestions=["Upcoming events"])
        rows = rows[:5]
        lines = [f"• {r['title']} — {_range(r)}" for r in rows]
        label = {"exam": "exam", "holiday": "holiday", "deadline": "deadline", "result": "result"}.get(kind or "", "")
        return Result(f"Next {label + ' ' if label else ''}dates:\n" + "\n".join(lines) + "\n\nSample/demo calendar — verify with the official academic calendar.",
                      self.name, 0.9, data={"calendar": [{"title": r["title"], "date": r["date"], "kind": r["kind"]} for r in rows]},
                      suggestions=["Upcoming events", "What are the exam rules?"])


calendar_agent = CalendarAgent()
