"""Demo data generator. `python -m data.seed` (ya AUTO_SEED=1 par app start hone par apne aap).
All data is FICTIONAL (roll numbers KT22.., fictional companies). To use real data, replace this file with an import script."""
import random
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.db import db, init_db, utcnow  # noqa: E402
from app.security import hash_password  # noqa: E402

DEMO_PASSWORD = "Demo@123"
DEPTS = {"CSE": "CS", "CSE-AIML": "AM", "IT": "IT", "ECE": "EC", "EE": "EE", "ME": "ME", "CE": "CE"}
SUBJECTS = {
    "CSE": ["DBMS", "Operating Systems", "Computer Networks", "Design and Analysis of Algorithms", "Software Engineering", "Machine Learning"],
    "CSE-AIML": ["Machine Learning", "Deep Learning", "Natural Language Processing", "DBMS", "Computer Vision", "Operating Systems"],
    "IT": ["DBMS", "Web Technologies", "Computer Networks", "Cloud Computing", "Information Security", "Operating Systems"],
    "ECE": ["Digital Signal Processing", "VLSI Design", "Microprocessors", "Communication Systems", "Embedded Systems", "Antenna Theory"],
    "EE": ["Power Systems", "Control Systems", "Electrical Machines", "Power Electronics", "Measurements", "Renewable Energy"],
    "ME": ["Thermodynamics", "Fluid Mechanics", "Machine Design", "Manufacturing Processes", "Heat Transfer", "CAD CAM"],
    "CE": ["Structural Analysis", "Geotechnical Engineering", "Transportation Engineering", "Hydrology", "Concrete Technology", "Surveying"],
}
FIRST = ["Aarav", "Vivaan", "Aditya", "Arjun", "Rohan", "Ishaan", "Kabir", "Rahul", "Karan", "Nikhil", "Ananya", "Diya", "Isha", "Kavya",
         "Meera", "Priya", "Riya", "Sneha", "Tanvi", "Neha", "Pooja", "Shreya", "Aman", "Harsh", "Yash", "Manav", "Simran", "Jiya", "Dev", "Om"]
LAST = ["Sharma", "Verma", "Gupta", "Singh", "Yadav", "Mishra", "Agarwal", "Tiwari", "Pandey", "Chauhan", "Saxena", "Jain", "Kapoor", "Malhotra", "Bansal"]
FACULTY = ["Dr. R. Mehta", "Prof. S. Kulkarni", "Dr. A. Banerjee", "Prof. N. Iyer", "Dr. P. Reddy", "Prof. M. Khan", "Dr. V. Nair", "Prof. T. Das"]
SLOTS = ["09:00-10:00", "10:00-11:00", "11:15-12:15", "12:15-13:15", "14:00-15:00", "15:00-16:00"]
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]
COMPANIES = [  # fictional
    ("TechNova Systems", "Software Engineer", 12.0, 7.5, 0, "CSE,CSE-AIML,IT", 18, -3), ("CloudNest Labs", "Cloud Engineer", 9.0, 7.0, 0, "CSE,IT,CSE-AIML,ECE", 12, -2),
    ("DataVista Analytics", "Data Analyst", 7.5, 6.5, 1, "CSE,CSE-AIML,IT,EE", 9, -2), ("FinEdge Bank", "Technology Analyst", 6.5, 6.5, 1, "ALL", 6, -1),
    ("InfraTek Engineering", "Graduate Engineer Trainee", 5.0, 6.0, 2, "ME,CE,EE", 14, -4), ("Orbit Aerospace", "Embedded Engineer", 8.5, 7.5, 0, "ECE,EE,CSE", 20, -5),
    ("PixelForge Games", "Game Developer", 10.0, 7.0, 0, "CSE,IT,CSE-AIML", 25, -6), ("GreenGrid Energy", "Power Engineer", 6.0, 6.0, 1, "EE,ME,CE", 16, -7),
    ("SwiftServe Consulting", "Associate Consultant", 5.5, 6.0, 2, "ALL", -3, 12), ("NeuralWorks AI", "ML Engineer", 14.0, 8.0, 0, "CSE,CSE-AIML", -10, 15),
    ("BuildRight Constructions", "Site Engineer", 4.8, 5.5, 2, "CE,ME", -15, 20), ("QuantumLeap Semis", "VLSI Engineer", 11.0, 7.5, 0, "ECE,EE", -20, 25),
]
TICKET_SAMPLES = [
    ("hostel", "Hostel Administration", "Water supply stopped in Block C second floor", "medium"),
    ("it_services", "IT Services", "Campus wifi very slow in library", "medium"),
    ("fees", "Accounts Office", "Fee receipt not generated after payment deduction", "high"),
    ("examination", "Examination Cell", "CT-2 marks mismatch with answer sheet", "medium"),
    ("academics", "Academic Office", "Attendance not updated for DBMS lab", "medium"),
    ("transport", "Transport Office", "Bus route 7 consistently late", "low"),
    ("certificates", "Student Services", "Bonafide certificate delayed beyond 5 days", "medium"),
    ("library", "Library", "Required textbook not available in library", "low"),
    ("hostel", "Hostel Administration", "Fan sparking in room 214 urgent", "high"),
    ("placement", "Training & Placement Cell", "Resume verification pending for drive", "high"),
]
STATUSES = ["open", "in_progress", "waiting_user", "resolved", "closed"]
SYN_INTENTS = [("knowledge", "knowledge", 0.72), ("attendance", "student_records", 0.95), ("marks", "student_records", 0.94),
               ("fees", "student_records", 0.95), ("timetable", "student_records", 0.96), ("placement_drives", "placement", 0.95),
               ("placement_stats", "placement", 0.93), ("ticket_create", "ticket", 0.97), ("ticket_status", "ticket", 0.96),
               ("greeting", "smalltalk", 1.0), ("knowledge", "knowledge", 0.22)]


from data.campus_seed import seed_campus  # noqa: E402


def seed(force: bool = False) -> dict:
    init_db()
    rng = random.Random(2026)
    with db() as c:
        if c.execute("SELECT 1 FROM students LIMIT 1").fetchone():
            if not force:
                if not c.execute("SELECT 1 FROM buildings LIMIT 1").fetchone():   # existing DB from an older version
                    seed_campus(c, date.today())
                return {"seeded": False}
            for t in ["event_registrations", "events", "academic_calendar", "buildings", "ticket_events", "tickets", "applications", "placement_results", "drives", "timetable", "fees", "marks",
                      "attendance", "notifications", "chat_logs", "audit_logs", "faculty_assignments", "uploaded_files", "users", "students"]:
                c.execute(f"DELETE FROM {t}")
        today = date.today()
        students = []
        # deterministic demo students (for frontend development and testing)
        demo = [("KT22CS001", "Aarav Sharma", "CSE", 4, "A", 8.4, 0), ("KT22ME001", "Rohan Yadav", "ME", 4, "B", 6.1, 2),
                ("KT23CS001", "Diya Verma", "CSE", 3, "A", 8.9, 0)]
        n = 0
        for roll, name, dept, yr, sec, cg, bl in demo:
            students.append((roll, name, dept, yr, sec, cg, bl))
        for dept, code in DEPTS.items():
            for yr, batch in ((4, "22"), (3, "23"), (2, "24"), (1, "25")):
                for i in range(2, 2 + (8 if yr == 4 else 4)):
                    roll = f"KT{batch}{code}{i:03d}"
                    if any(s[0] == roll for s in students):
                        continue
                    cg = round(min(9.8, max(5.2, rng.gauss(7.5, 1.0))), 2)
                    bl = rng.choices([0, 1, 2, 3], weights=[70, 15, 10, 5])[0]
                    students.append((roll, f"{rng.choice(FIRST)} {rng.choice(LAST)}", dept, yr, rng.choice("AB"), cg, bl))
        sid_by_roll = {}
        for roll, name, dept, yr, sec, cg, bl in students:
            cur = c.execute("INSERT INTO students(roll_no,name,department,year,section,cgpa,backlogs,email,claimed) VALUES(?,?,?,?,?,?,?,?,0)",
                            (roll, name, dept, yr, sec, cg, bl, f"{roll.lower()}@skyline-demo.edu"))
            sid_by_roll[roll] = (cur.lastrowid, dept, yr)
        # academic data har student ke liye
        for roll, (sid, dept, yr) in sid_by_roll.items():
            for idx, sub in enumerate(SUBJECTS[dept]):
                total = rng.randint(42, 58)
                if roll == "KT22CS001" and idx == 2:
                    ratio = 0.70                     # demo: ek subject short
                elif roll == "KT22ME001":
                    ratio = rng.uniform(0.55, 0.72)
                else:
                    ratio = rng.uniform(0.66, 0.98)
                c.execute("INSERT INTO attendance(student_id,subject,attended,total) VALUES(?,?,?,?)", (sid, sub, int(total * ratio), total))
                base = rng.uniform(0.45, 0.95) if roll != "KT22ME001" else rng.uniform(0.3, 0.6)
                for exam in ("CT-1", "CT-2"):
                    c.execute("INSERT INTO marks(student_id,subject,exam,marks,max_marks) VALUES(?,?,?,?,30)",
                              (sid, sub, exam, round(min(30, max(5, 30 * base + rng.uniform(-3, 3)))), ))
            amount = 85000
            paid = rng.choice([85000, 85000, 51000, 0]) if roll not in ("KT22CS001", "KT22ME001") else (51000 if roll == "KT22CS001" else 0)
            c.execute("INSERT INTO fees(student_id,term,amount,paid,due_date) VALUES(?,?,?,?,?)",
                      (sid, f"Semester {yr * 2 - 1} Tuition", amount, paid, (today + timedelta(days=rng.randint(-20, 30))).isoformat()))
        # timetable: dept x year
        for dept in DEPTS:
            for yr in (1, 2, 3, 4):
                subs = SUBJECTS[dept]
                for d_i, day in enumerate(DAYS):
                    for s_i, slot in enumerate(SLOTS[: 5 if day != "Saturday" else 3]):
                        sub = subs[(d_i + s_i) % len(subs)]
                        c.execute("INSERT INTO timetable(department,year,day,slot,subject,room,faculty) VALUES(?,?,?,?,?,?,?)",
                                  (dept, yr, day, slot, sub, f"{rng.choice('ABC')}-{rng.randint(101, 410)}", FACULTY[1 + (d_i + s_i) % (len(FACULTY) - 1)]))
        # demo faculty (Dr. R. Mehta): three classes a day without clashes
        for dept, yr, slot in (("IT", 2, SLOTS[0]), ("CSE-AIML", 4, SLOTS[1]), ("CSE", 3, SLOTS[2])):
            c.execute("UPDATE timetable SET faculty=? WHERE department=? AND year=? AND slot=?", (FACULTY[0], dept, yr, slot))
        # drives
        drive_ids = {}
        for co, role, ctc, cg, bl, br, last_off, date_off in COMPANIES:
            last = (today + timedelta(days=last_off)).isoformat()
            status = "open" if last_off >= 0 else "closed"
            cur = c.execute("INSERT INTO drives(company,role,ctc_lpa,min_cgpa,max_backlogs,branches,eligible_year,drive_date,last_date,status,description) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                            (co, role, ctc, cg, bl, br, 4, (today + timedelta(days=last_off + 4)).isoformat(), last, status, f"{role} at {co} (demo)"))
            drive_ids[co] = cur.lastrowid
        # placement results (closed drives se) + stats
        finals = [(r, v) for r, v in sid_by_roll.items() if v[2] == 4 and r not in ("KT22CS001", "KT22ME001")]
        closed = [(co, role, ctc, br) for co, role, ctc, cg, bl, br, lo, do in COMPANIES if lo < 0]
        rng.shuffle(finals)
        for roll, (sid, dept, yr) in finals[: int(len(finals) * 0.55)]:
            cands = [x for x in closed if "ALL" in x[3] or dept in x[3].split(",")]
            if cands:
                co, role, ctc, _ = rng.choice(cands)
                c.execute("INSERT INTO placement_results(student_id,company,role,ctc_lpa,year) VALUES(?,?,?,?,?)", (sid, co, role, ctc, today.year))
        # demo application for KT22CS001
        c.execute("INSERT INTO applications(student_id,drive_id,status,applied_at) VALUES(?,?,?,?)",
                  (sid_by_roll["KT22CS001"][0], drive_ids["DataVista Analytics"], "shortlisted", utcnow()))
        # users
        pw = hash_password(DEMO_PASSWORD)
        c.execute("INSERT INTO users(email,password_hash,role,name,created_at) VALUES('admin@demo.edu',?, 'admin','Admin Office',?)", (pw, utcnow()))
        c.execute("INSERT INTO users(email,password_hash,role,name,created_at) VALUES('faculty@demo.edu',?, 'faculty','Dr. R. Mehta',?)", (pw, utcnow()))
        fid = c.execute("SELECT id FROM users WHERE email='faculty@demo.edu'").fetchone()[0]
        for dept_ in ("CSE", "CSE-AIML", "IT"):
            c.execute("INSERT INTO faculty_assignments(user_id,department,year,subject) VALUES(?,?,NULL,NULL)", (fid, dept_))
        for roll, email in (("KT22CS001", "student@demo.edu"), ("KT22ME001", "student2@demo.edu"), ("KT23CS001", "student3@demo.edu")):
            sid = sid_by_roll[roll][0]
            name = c.execute("SELECT name FROM students WHERE id=?", (sid,)).fetchone()[0]
            c.execute("INSERT INTO users(email,password_hash,role,name,student_id,created_at) VALUES(?,?,'student',?,?,?)", (email, pw, name, sid, utcnow()))
            c.execute("UPDATE students SET claimed=1, email=? WHERE id=?", (email, sid))
        # historical tickets (for analytics)
        uids = [r[0] for r in c.execute("SELECT id FROM users WHERE role='student'")]
        for k in range(40):
            cat, dept, subj, prio = rng.choice(TICKET_SAMPLES)
            created = datetime.now(timezone.utc) - timedelta(days=rng.randint(0, 20), hours=rng.randint(0, 23))
            sla_h = {"critical": 4, "high": 24, "medium": 72, "low": 120}[prio]
            st = rng.choices(STATUSES, weights=[25, 25, 8, 30, 12])[0]
            cur = c.execute("INSERT INTO tickets(user_id,category,department,subject,description,priority,status,sla_due,assigned_to,source,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                            (rng.choice(uids), cat, dept, subj, subj, prio, st, (created + timedelta(hours=sla_h)).isoformat(timespec="seconds"),
                             rng.choice([None, "Helpdesk Staff 1", "Helpdesk Staff 2"]), "chat", created.isoformat(timespec="seconds"), created.isoformat(timespec="seconds")))
            c.execute("UPDATE tickets SET code=? WHERE id=?", (f"TKT-{1000 + cur.lastrowid}", cur.lastrowid))
            c.execute("INSERT INTO ticket_events(ticket_id,actor,event,note,created_at) VALUES(?,?,?,?,?)",
                      (cur.lastrowid, "system", "created", f"Auto-routed to {dept}", created.isoformat(timespec="seconds")))
        # synthetic chat history (dashboard demo ke liye; synthetic=1 flag se alag pehchaan)
        for k in range(220):
            intent, agent, conf = rng.choice(SYN_INTENTS)
            ts = datetime.now(timezone.utc) - timedelta(days=rng.randint(0, 13), hours=rng.randint(0, 23), minutes=rng.randint(0, 59))
            c.execute("INSERT INTO chat_logs(session_id,user_id,user_text,bot_reply,intent,confidence,agent,latency_ms,escalated,feedback,synthetic,created_at) VALUES(?,?,?,?,?,?,?,?,?,?,1,?)",
                      (f"syn{k // 3}", rng.choice(uids), f"[synthetic {intent}]", "[synthetic]", intent, round(max(0.05, conf + rng.uniform(-0.1, 0.05)), 3), agent,
                       rng.randint(20, 400), 1 if conf < 0.3 and rng.random() < 0.5 else 0, rng.choice([1, 1, 1, -1, None, None]), ts.isoformat(timespec="seconds")))
        seed_campus(c, today)
        counts = {t: c.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in ["students", "users", "attendance", "marks", "drives", "tickets", "chat_logs"]}
    return {"seeded": True, **counts}


if __name__ == "__main__":
    print(seed(force="--force" in sys.argv))
    print(f"Demo logins (password {DEMO_PASSWORD}): student@demo.edu | student2@demo.edu | student3@demo.edu | faculty@demo.edu | admin@demo.edu")
