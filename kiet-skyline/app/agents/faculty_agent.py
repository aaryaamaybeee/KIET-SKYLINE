"""FACULTIQ: faculty-only information about assigned classes and the students in scope (read-only via chat)."""
from ..db import query, query_one
from .base import Ctx, Result


class FacultyAgent:
    name = "faculty"

    def handle(self, ctx: Ctx) -> Result:
        u = ctx.user
        if not u:
            return Result("Please log in with a faculty account first.", self.name, 1.0, data={"needs_login": True})
        if u["role"] not in ("faculty", "admin"):
            return Result("This information is available only to faculty accounts.", self.name, 1.0)
        if u["role"] == "admin":
            n = query_one("SELECT COUNT(*) n FROM students")["n"]
            return Result(f"You are signed in as admin. You can manage all {n} students and all faculty from the admin panel.", self.name, 0.9,
                          suggestions=["Placement statistics"])
        rows = query("SELECT department,year,subject FROM faculty_assignments WHERE user_id=?", (u["id"],))
        if not rows:
            return Result("You have no assigned classes yet. Please ask the admin to assign your departments and subjects.", self.name, 0.9)
        lines, total = [], 0
        for a in rows:
            sql, args = "SELECT COUNT(*) n FROM students WHERE lower(department)=lower(?)", [a["department"]]
            if a["year"]:
                sql += " AND year=?"; args.append(a["year"])
            n = query_one(sql, tuple(args))["n"]; total += n
            lines.append(f"• {a['department']}" + (f" year {a['year']}" if a["year"] else " (all years)") + (f" — {a['subject']}" if a["subject"] else " — all subjects") + f": {n} students")
        return Result("Your assigned classes:\n" + "\n".join(lines) + f"\nTotal students in scope: {total}.", self.name, 0.95,
                      suggestions=["Placement statistics", "Upcoming events"])


faculty_agent = FacultyAgent()
