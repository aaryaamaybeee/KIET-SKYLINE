"""Routing accuracy benchmark (hand-written, training data se alag). Run: python -m tests.routing_eval
Classifier-only vs Supervisor (multi-signal) ka comparison."""
import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("DB_PATH", os.path.join(tempfile.mkdtemp(), "eval.db"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.db import init_db, query_one  # noqa: E402
from data.seed import seed  # noqa: E402

CASES = [  # (query, expected_intent)  -- tricky: personal vs general, Hinglish, ambiguous words
    ("what is the fee structure for btech", "knowledge"), ("how much fee do i still have to pay", "fees"),
    ("mera fees kitna baki hai", "fees"), ("how can i pay fees online", "knowledge"), ("what is the late fine for fees", "knowledge"),
    ("what is the attendance policy", "knowledge"), ("what is my attendance in dbms", "attendance"), ("meri attendance kam hai kya", "attendance"),
    ("how many classes can i bunk", "attendance"), ("minimum attendance required for exam", "knowledge"),
    ("show my ct1 marks", "marks"), ("when are results declared", "calendar_info"), ("mere marks kitne aaye", "marks"),
    ("how is cgpa calculated", "knowledge"), ("what is my cgpa", "profile"), ("how many backlogs do i have", "profile"),
    ("what happens if i fail a subject", "knowledge"), ("today's classes", "timetable"), ("kal ka timetable", "timetable"),
    ("which companies are visiting campus", "placement_drives"), ("upcoming placement drives", "placement_drives"),
    ("am i eligible for technova", "placement_eligibility"), ("kya main cloudnest ke liye eligible hu", "placement_eligibility"),
    ("apply for datavista", "placement_apply"), ("register me for finedge bank drive", "placement_apply"),
    ("my placement applications", "placement_status"), ("what is the average package", "placement_stats"),
    ("how many students got placed", "placement_stats"), ("what is the one offer policy", "knowledge"),
    ("how do i prepare resume for placements", "knowledge"), ("wifi is not working in hostel", "ticket_create"),
    ("complaint about mess food", "ticket_create"), ("fee receipt not generated after payment", "ticket_create"),
    ("how do i reset wifi password", "knowledge"), ("raise a ticket for projector not working", "ticket_create"),
    ("status of my complaint", "ticket_status"), ("check ticket tkt 1002", "ticket_status"), ("meri complaint ka kya hua", "ticket_status"),
    ("i want to talk to a human", "human_handoff"), ("connect me to staff", "human_handoff"),
    ("hello", "greeting"), ("namaste", "greeting"), ("thanks bye", "thanks_bye"), ("tell me a joke", "out_of_scope"),
    ("who won the ipl match", "out_of_scope"), ("hostel ke rules kya hain", "knowledge"), ("how to get bonafide certificate", "knowledge"),
    ("scholarship kaise milegi", "knowledge"), ("someone is ragging me", "ticket_create"), ("i am being harassed by a senior", "ticket_create"),
    ("what is the anti ragging policy", "knowledge"), ("how many books can i issue from library", "library_info"),
    ("library me ac kharab hai", "ticket_create"), ("mess timings", "knowledge"), ("bus ka route batao", "knowledge"),
    ("what is the revaluation process", "knowledge"), ("when is the next semester exam", "calendar_info"),
    ("do i have any dues", "fees"), ("am i in the detention list", "attendance"), ("which drives can i apply to", "placement_eligibility"),
]


def main():
    init_db()
    if not query_one("SELECT 1 FROM students LIMIT 1"):
        seed()
    from app.agents import supervisor
    from app.agents.router import router
    user = query_one("SELECT id,email,role,name,student_id FROM users WHERE email='student@demo.edu'")
    clf_ok = sup_ok = 0
    miss = []
    for q, exp in CASES:
        _, _, ent, top = router.route(q, user)
        p = supervisor.plan(q, user, ent, top)
        c_ok, s_ok = top[0][0] == exp, p.intent == exp
        clf_ok += c_ok
        sup_ok += s_ok
        if not s_ok:
            miss.append((q, exp, p.intent, top[0][0]))
    n = len(CASES)
    print(f"Cases: {n}\nClassifier only : {clf_ok}/{n} = {100 * clf_ok / n:.1f}%\nSupervisor      : {sup_ok}/{n} = {100 * sup_ok / n:.1f}%")
    for q, exp, got, clf in miss:
        print(f"  MISS: '{q}' expected={exp} supervisor={got} classifier={clf}")
    return sup_ok / n


if __name__ == "__main__":
    main()
