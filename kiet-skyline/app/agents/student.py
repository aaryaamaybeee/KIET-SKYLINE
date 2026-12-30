"""Student Records Agent: attendance / marks / fees / timetable / profile. Only the logged-in student's own data."""
import math
import re
from datetime import date

from ..db import query, query_one
from .base import Ctx, Result, login_required, now_ist

DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
THRESHOLD = 75.0


def attendance_math(attended: int, total: int) -> dict:
    pct = round(100 * attended / total, 1) if total else 0.0
    out = {"attended": attended, "total": total, "percent": pct, "status": "safe" if pct >= THRESHOLD else "short"}
    if pct < THRESHOLD:
        out["classes_needed"] = max(0, math.ceil(3 * total - 4 * attended))   # (a+x)/(t+x) >= 0.75
    else:
        out["can_miss"] = max(0, (4 * attended) // 3 - total)                  # a/(t+y) >= 0.75
    return out


class StudentRecordsAgent:
    name = "student_records"

    def handle(self, ctx: Ctx) -> Result:
        if not ctx.user:
            return login_required(ctx, self.name)
        if ctx.user["role"] != "student" or not ctx.student_id:
            return Result("This feature is only available for student accounts.", self.name, 1.0)
        student = query_one("SELECT * FROM students WHERE id=?", (ctx.student_id,))
        fn = {"attendance": self.attendance, "marks": self.marks, "fees": self.fees,
              "timetable": self.timetable, "profile": self.profile}[ctx.intent]
        return fn(ctx, student)

    # ---- attendance ----
    def attendance(self, ctx: Ctx, s: dict) -> Result:
        """Answers exactly what was asked: one subject, the shortage list, the bunk allowance, or the overall summary."""
        rows = query("SELECT subject,attended,total FROM attendance WHERE student_id=? ORDER BY subject", (s["id"],))
        if not rows:
            return Result("Attendance data is not available yet.", self.name, 0.9)
        subs = [{"subject": r["subject"], **attendance_math(r["attended"], r["total"])} for r in rows]
        a, t = sum(r["attended"] for r in rows), sum(r["total"] for r in rows)
        overall = attendance_math(a, t)
        q = ctx.message.lower()
        asks_miss = bool(re.search(r"(bunk|skip|miss|leave|absent|fall short|stay above)", q))
        asks_short = bool(re.search(r"(short|shortage|detention|detained|below|low)", q))
        subject = ctx.entities.get("subject")

        def line(x):
            if x["status"] == "short":
                return f"{x['subject']}: {x['percent']}% ({x['attended']}/{x['total']}), attend the next {x['classes_needed']} classes to reach 75%."
            extra = f", you can miss {x['can_miss']} more class(es)" if (asks_miss or subject) else ""
            return f"{x['subject']}: {x['percent']}% ({x['attended']}/{x['total']}){extra}."

        if subject:
            lines = [line(x) for x in subs if x["subject"] == subject]
        elif asks_short and not asks_miss:
            short = [x for x in subs if x["status"] == "short"]
            lines = [line(x) for x in short] or ["You are not short in any subject. Every subject is at or above 75%."]
        elif asks_miss:
            lines = [f"Overall attendance is {overall['percent']}%."] + [line(x) for x in subs]
        else:
            lines = [f"Overall attendance: {overall['percent']}% ({a}/{t} classes)."] + [line(x) for x in subs if x["status"] == "short"]
        return Result("\n".join(lines), self.name, 0.97,
                      {"overall": overall, "subjects": subs, "short_subjects": [x["subject"] for x in subs if x["status"] == "short"]},
                      suggestions=["Show my marks", "Today's timetable"])

    # ---- marks ----
    def marks(self, ctx: Ctx, s: dict) -> Result:
        rows = query("SELECT subject,exam,marks,max_marks FROM marks WHERE student_id=? ORDER BY subject,exam", (s["id"],))
        if ctx.entities.get("subject"):
            rows = [r for r in rows if r["subject"] == ctx.entities["subject"]]
        if ctx.entities.get("exam"):
            rows = [r for r in rows if r["exam"] == ctx.entities["exam"]]
        if not rows:
            return Result(("No marks found for that selection yet."),
                          self.name, 0.8)
        by: dict[str, list] = {}
        for r in rows:
            by.setdefault(r["subject"], []).append(r)
        lines, summary = [], []
        for sub, rs in by.items():
            lines.append(f"• {sub}: " + ", ".join(f"{r['exam']} {r['marks']:g}/{r['max_marks']:g}" for r in rs))
            summary.append({"subject": sub, "exams": [{"exam": r["exam"], "marks": r["marks"], "max": r["max_marks"]} for r in rs]})
        tot, mx = sum(r["marks"] for r in rows), sum(r["max_marks"] for r in rows)
        pct = round(100 * tot / mx, 1)
        head = (f"Your marks (overall {pct}%):")
        return Result(head + "\n" + "\n".join(lines), self.name, 0.97, {"overall_percent": pct, "subjects": summary},
                      suggestions=["Show my attendance", "Raise a ticket for marks issue"])

    # ---- fees ----
    def fees(self, ctx: Ctx, s: dict) -> Result:
        rows = query("SELECT term,amount,paid,due_date FROM fees WHERE student_id=? ORDER BY due_date", (s["id"],))
        if not rows:
            return Result("No fee records found.", self.name, 0.8)
        today = date.today().isoformat()
        lines, items, total_due = [], [], 0.0
        for r in rows:
            due = r["amount"] - r["paid"]
            total_due += max(due, 0)
            status = "paid" if due <= 0 else ("overdue" if r["due_date"] < today else "pending")
            items.append({**r, "due": max(due, 0), "status": status})
            lines.append(f"• {r['term']}: ₹{r['paid']:,.0f} paid of ₹{r['amount']:,.0f}"
                         + ("" if due <= 0 else f" — ₹{due:,.0f} {status} (due {r['due_date']})"))
        head = (f"Total fee outstanding: ₹{total_due:,.0f}")
        return Result(head + "\n" + "\n".join(lines), self.name, 0.97,
                      {"total_due": total_due, "items": items}, suggestions=["Fee payment methods", "Late fee fine"])

    # ---- timetable ----
    def timetable(self, ctx: Ctx, s: dict) -> Result:
        now = now_ist()
        want = ctx.entities.get("day", "today")
        if want == "today":
            day = DAYS[now.weekday()]
        elif want == "tomorrow":
            day = DAYS[(now.weekday() + 1) % 7]
        else:
            day = want
        if day == "Sunday":
            return Result(("Sunday is a holiday — no classes."),
                          self.name, 0.95, {"day": day, "classes": []})
        rows = query("SELECT slot,subject,room,faculty FROM timetable WHERE department=? AND year=? AND day=? ORDER BY slot",
                     (s["department"], s["year"], day))
        if not rows:
            return Result(f"No timetable data found for {day}.", self.name, 0.7)
        lines = [f"• {r['slot']} — {r['subject']} ({r['room']}, {r['faculty']})" for r in rows]
        return Result((f"Your classes on {day}:") + "\n" + "\n".join(lines),
                      self.name, 0.97, {"day": day, "classes": rows}, suggestions=["Show my attendance"])

    # ---- profile ----
    def profile(self, ctx: Ctx, s: dict) -> Result:
        msg = (f"{s['name']} | Roll {s['roll_no']} | {s['department']} Year {s['year']} Sec {s['section']}\n"
               f"CGPA: {s['cgpa']} | Active backlogs: {s['backlogs']}")
        return Result(msg, self.name, 0.99, {k: s[k] for k in ("name", "roll_no", "department", "year", "section", "cgpa", "backlogs")},
                      suggestions=["Which drives am I eligible for?", "Show my attendance"])


student_agent = StudentRecordsAgent()
