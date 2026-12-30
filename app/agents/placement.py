"""Placement Agent: drives, eligibility (policy-aware), apply, application status, statistics."""
from datetime import date

from ..db import execute, query, query_one, utcnow
from . import audit
from .base import Ctx, Result, login_required

DREAM_LPA = 8.0  # keep in sync with placements_policy.md


def check_eligibility(student: dict, drive: dict) -> tuple[bool, list[str]]:
    reasons = []
    if drive["status"] != "open" or drive["last_date"] < date.today().isoformat():
        reasons.append("registration closed")
    if student["year"] != drive["eligible_year"]:
        reasons.append(f"only for year {drive['eligible_year']} students")
    branches = [b.strip().upper() for b in drive["branches"].split(",")]
    if "ALL" not in branches and student["department"].upper() not in branches:
        reasons.append(f"branch {student['department']} not listed ({drive['branches']})")
    if (student["cgpa"] or 0) < drive["min_cgpa"]:
        reasons.append(f"CGPA {student['cgpa']} is below cut-off {drive['min_cgpa']}")
    if (student["backlogs"] or 0) > drive["max_backlogs"]:
        reasons.append(f"{student['backlogs']} backlog(s), max allowed {drive['max_backlogs']}")
    placed = query("SELECT MAX(ctc_lpa) AS best FROM placement_results WHERE student_id=?", (student["id"],))[0]["best"]
    if placed is not None:
        if placed >= DREAM_LPA:
            reasons.append(f"already placed in dream category ({placed} LPA)")
        elif drive["ctc_lpa"] < DREAM_LPA:
            reasons.append(f"already placed ({placed} LPA); only dream drives (≥{DREAM_LPA:g} LPA) allowed")
    return (not reasons), reasons


def _drive_line(d: dict, elig: tuple | None = None) -> str:
    mark = "" if elig is None else (" ✅ eligible" if elig[0] else " ❌ not eligible")
    return (f"• {d['company']} — {d['role']}, {d['ctc_lpa']:g} LPA | CGPA ≥ {d['min_cgpa']:g}, backlogs ≤ {d['max_backlogs']} | "
            f"apply by {d['last_date']}{mark}")


class PlacementAgent:
    name = "placement"

    def handle(self, ctx: Ctx) -> Result:
        fn = {"placement_drives": self.drives, "placement_eligibility": self.eligibility, "placement_apply": self.apply,
              "placement_status": self.status, "placement_stats": self.stats}[ctx.intent]
        return fn(ctx)

    def _student(self, ctx: Ctx):
        if not ctx.user:
            return None, login_required(ctx, self.name)
        if ctx.user["role"] != "student" or not ctx.student_id:
            return None, Result("Placement registration is only available for student accounts.", self.name, 1.0)
        return query_one("SELECT * FROM students WHERE id=?", (ctx.student_id,)), None

    def _open_drives(self) -> list[dict]:
        return query("SELECT * FROM drives WHERE status='open' AND last_date>=? ORDER BY last_date", (date.today().isoformat(),))

    # ---- list ----
    def drives(self, ctx: Ctx) -> Result:
        drives = self._open_drives()
        if not drives:
            return Result(("No open placement drives right now."), self.name, 0.95)
        student = query_one("SELECT * FROM students WHERE id=?", (ctx.student_id,)) if ctx.student_id else None
        lines, data = [], []
        for d in drives:
            el = check_eligibility(student, d) if student else None
            lines.append(_drive_line(d, el))
            data.append({**d, "eligible": el[0] if el else None, "reasons": el[1] if el else []})
        head = (f"{len(drives)} open drives:")
        tail = "" if student else ("\nLog in to see which ones you're eligible for.")
        return Result(head + "\n" + "\n".join(lines) + tail, self.name, 0.97, {"drives": data},
                      suggestions=["Which drives am I eligible for?", "Placement statistics"])

    # ---- eligibility ----
    def eligibility(self, ctx: Ctx) -> Result:
        student, err = self._student(ctx)
        if err:
            return err
        if ctx.entities.get("company"):
            d = query_one("SELECT * FROM drives WHERE company=? ORDER BY id DESC", (ctx.entities["company"],))
            ok, reasons = check_eligibility(student, d)
            if ok:
                msg = (f"Yes, you are eligible for {d['company']} ({d['role']}, {d['ctc_lpa']:g} LPA). Apply by {d['last_date']}.")
                return Result(msg, self.name, 0.97, {"eligible": True, "drive": d}, suggestions=[f"Apply for {d['company']}"])
            msg = (f"You are not eligible for {d['company']}: ") + "; ".join(reasons) + "."
            return Result(msg, self.name, 0.97, {"eligible": False, "reasons": reasons, "drive": d})
        drives = self._open_drives()
        elig, inel = [], []
        for d in drives:
            ok, reasons = check_eligibility(student, d)
            (elig if ok else inel).append((d, reasons))
        lines = [(f"You're eligible for {len(elig)} of {len(drives)} open drives.")]
        lines += [_drive_line(d) for d, _ in elig]
        if inel:
            lines.append(("Not eligible:"))
            lines += [f"• {d['company']}: {'; '.join(r)}" for d, r in inel[:5]]
        return Result("\n".join(lines), self.name, 0.97,
                      {"eligible": [d for d, _ in elig], "ineligible": [{"drive": d, "reasons": r} for d, r in inel]},
                      suggestions=[f"Apply for {d['company']}" for d, _ in elig[:2]])

    # ---- apply ----
    def apply(self, ctx: Ctx) -> Result:
        student, err = self._student(ctx)
        if err:
            return err
        co = ctx.entities.get("company")
        if not co:
            opts = [d for d in self._open_drives() if check_eligibility(student, d)[0]]
            if not opts:
                return Result(("You have no eligible open drives to apply to right now."), self.name, 0.9)
            return Result(("Which company do you want to apply to? Eligible drives:")
                          + "\n" + "\n".join(_drive_line(d) for d in opts),
                          self.name, 0.8, {"choose_company": [d["company"] for d in opts]},
                          suggestions=[f"Apply for {d['company']}" for d in opts[:3]])
        d = query_one("SELECT * FROM drives WHERE company=? AND status='open' ORDER BY id DESC", (co,))
        if not d:
            return Result(f"No open drive was found for {co}.", self.name, 0.9)
        ok, reasons = check_eligibility(student, d)
        if not ok:
            return Result((f"Can't register you for {co}: ") + "; ".join(reasons) + ".",
                          self.name, 0.97, {"applied": False, "reasons": reasons})
        if query_one("SELECT id FROM applications WHERE student_id=? AND drive_id=?", (student["id"], d["id"])):
            return Result((f"You have already applied to {co}."), self.name, 0.97, {"applied": False, "duplicate": True})
        execute("INSERT INTO applications(student_id,drive_id,status,applied_at) VALUES(?,?,'applied',?)", (student["id"], d["id"], utcnow()))
        audit.log("placement_apply", ctx.user["id"], {"drive": d["company"]}, ctx.ip)
        from .notification import notify
        notify(ctx.user["id"], f"Registered for {co} drive. Attend all rounds — unexplained absence leads to debarment.", "placement")
        return Result((f"✅ Registered for {co} ({d['role']}, {d['ctc_lpa']:g} LPA). Attend all rounds — absence after registration leads to a one-month debarment."),
                      self.name, 0.98, {"applied": True, "drive": d}, suggestions=["My placement applications"])

    # ---- status ----
    def status(self, ctx: Ctx) -> Result:
        student, err = self._student(ctx)
        if err:
            return err
        rows = query("""SELECT d.company,d.role,d.ctc_lpa,d.drive_date,a.status,a.applied_at FROM applications a
                        JOIN drives d ON d.id=a.drive_id WHERE a.student_id=? ORDER BY a.id DESC""", (student["id"],))
        if not rows:
            return Result(("You haven't applied to any drive yet."), self.name, 0.95,
                          suggestions=["Show placement drives"])
        lines = [f"• {r['company']} ({r['role']}) — {r['status']}, drive on {r['drive_date']}" for r in rows]
        return Result(("Your applications:") + "\n" + "\n".join(lines), self.name, 0.97, {"applications": rows})

    # ---- stats ----
    def stats(self, ctx: Ctx) -> Result:
        total = query_one("SELECT COUNT(*) AS n FROM students WHERE year=4")["n"]
        r = query_one("SELECT COUNT(DISTINCT student_id) AS placed, AVG(ctc_lpa) AS avg, MAX(ctc_lpa) AS mx FROM placement_results")
        if not r or not r["placed"]:
            return Result("Placement statistics are not available yet.", self.name, 0.8)
        top = query("SELECT company, COUNT(*) AS offers, MAX(ctc_lpa) AS best FROM placement_results GROUP BY company ORDER BY offers DESC LIMIT 5")
        by_dept = query("""SELECT s.department, COUNT(DISTINCT p.student_id) AS placed FROM placement_results p
                           JOIN students s ON s.id=p.student_id GROUP BY s.department ORDER BY placed DESC""")
        pct = round(100 * r["placed"] / total, 1) if total else 0
        lines = [(f"Placement snapshot: {r['placed']} of {total} final-year students placed ({pct}%)."),
                 f"Average package {r['avg']:.2f} LPA | Highest {r['mx']:g} LPA",
                 "Top recruiters: " + ", ".join(f"{t['company']} ({t['offers']})" for t in top)]
        return Result("\n".join(lines), self.name, 0.97,
                      {"placed": r["placed"], "total": total, "percent": pct, "avg_lpa": round(r["avg"], 2), "max_lpa": r["mx"],
                       "top_recruiters": top, "by_department": by_dept}, suggestions=["Show placement drives"])


placement_agent = PlacementAgent()
