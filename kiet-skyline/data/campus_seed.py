"""Synthetic demo content for events, academic calendar and campus buildings.
Everything here is FICTIONAL/PLACEHOLDER. Replace with official data through the admin panel or an import script."""
from datetime import date, timedelta

# 16 placeholder destinations. Replace names/descriptions with the official list from the KIET presentation.
BUILDINGS = [
    ("B01", "Main Gate", "entry", "Main entrance and security desk.", "Gate staff", "gate entrance security visitor pass"),
    ("B02", "Administration Block", "admin", "Administrative offices, accounts and student services counters.", "Admin office", "admin office accounts counter bonafide certificate"),
    ("B03", "Academic Block", "academic", "Lecture halls and department offices.", "Department offices", "classroom lecture hall department"),
    ("B04", "Central Library", "library", "Reading halls, book lending and digital resources.", "Library desk", "library books reading borrow issue return journals"),
    ("B05", "Computer Labs", "lab", "Computer and project laboratories.", "Lab coordinator", "lab laboratory computer project"),
    ("B06", "Placement Cell", "placement", "Training, drives and recruiter coordination.", "Placement office", "placement cell training recruiter drive"),
    ("B07", "Examination Cell", "exam", "Examination forms, results and revaluation.", "Exam cell", "exam examination results revaluation"),
    ("B08", "Grievance Cell", "support", "Complaints and escalations.", "Grievance officer", "grievance complaint ragging committee"),
    ("B09", "Boys Hostel", "hostel", "Residential block for boys with warden office.", "Warden office", "hostel boys warden room mess"),
    ("B10", "Girls Hostel", "hostel", "Residential block for girls with warden office.", "Warden office", "hostel girls warden room mess"),
    ("B11", "Cafeteria", "food", "Food court and canteen.", "Cafeteria manager", "cafeteria canteen food court mess snacks"),
    ("B12", "Sports Complex", "sports", "Indoor and outdoor sports facilities.", "Sports officer", "sports ground gym cricket football basketball"),
    ("B13", "Auditorium", "events", "Seminars, events and cultural programmes.", "Events coordinator", "auditorium seminar event hall fest"),
    ("B14", "Medical Centre", "health", "First aid and basic medical support.", "Medical officer", "medical doctor first aid health ambulance"),
    ("B15", "Transport Bay", "transport", "College bus pick-up and drop point.", "Transport office", "bus transport pickup route parking"),
    ("B16", "Innovation Centre", "innovation", "Incubation, projects and clubs.", "Innovation coordinator", "innovation incubation startup club project"),
]


def seed_campus(c, today: date) -> None:
    for code, name, cat, desc, contact, kw in BUILDINGS:
        c.execute("INSERT OR REPLACE INTO buildings(code,name,category,description,hours,contact,keywords,placeholder) VALUES(?,?,?,?,?,?,?,1)",
                  (code, name, cat, desc, "Demo hours: 9:00 AM - 5:00 PM", contact, kw))
    d = lambda n: (today + timedelta(days=n)).isoformat()
    events = [
        ("CodeSprint Hackathon", "technical", "Coding Club", d(6), "10:00", "Computer Labs", "24-hour team hackathon on practical campus problems.", 1, 120),
        ("Intro to Machine Learning Workshop", "workshop", "AI Club", d(9), "14:00", "Auditorium", "Hands-on beginner workshop. Bring your laptop.", 1, 80),
        ("Resume and Interview Masterclass", "placement", "Placement Cell", d(12), "11:00", "Auditorium", "Resume review and mock interview tips for final-year students.", 1, 200),
        ("Inter-Department Cricket League", "sports", "Sports Committee", d(15), "08:00", "Sports Complex", "Knockout cricket tournament between departments.", 1, None),
        ("Cultural Night Auditions", "cultural", "Cultural Club", d(18), "16:00", "Auditorium", "Auditions for music, dance and drama.", 1, 150),
        ("Library Orientation for New Students", "academic", "Library", d(3), "10:30", "Central Library", "How to borrow books and use digital resources.", 1, 100),
        ("Blood Donation Camp", "social", "NSS Unit", d(21), "09:30", "Medical Centre", "Voluntary blood donation camp.", 0, None),
        ("Startup Pitch Day", "technical", "Innovation Centre", d(27), "13:00", "Innovation Centre", "Pitch early ideas to a mentor panel.", 1, 60),
        ("Annual Tech Fest Planning Meeting", "technical", "Tech Fest Team", d(-4), "15:00", "Academic Block", "Past event: planning meeting.", 0, None),
    ]
    for t, cat, club, date_, tm, venue, desc, reg, cap in events:
        c.execute("INSERT INTO events(title,category,club,date,start_time,venue,description,registration_open,capacity,audience,synthetic) VALUES(?,?,?,?,?,?,?,?,?,'public',1)",
                  (t, cat, club, date_, tm, venue, desc, reg, cap))
    cal = [
        (d(-30), d(-1), "Odd semester classes", "academic", "Regular classes in progress."),
        (d(14), d(21), "Mid-semester examinations", "exam", "Mid-semester theory examinations."),
        (d(10), None, "Last date: examination form submission", "deadline", "Submit the examination form on the portal."),
        (d(7), None, "Last date: semester fee payment (without late fine)", "deadline", "After this date a late fine applies."),
        (d(25), d(26), "Festival holiday", "holiday", "Institute closed."),
        (d(30), None, "Mid-semester results", "result", "Results are published on the portal."),
        (d(40), d(55), "Practical examinations", "exam", "Laboratory practical examinations."),
        (d(60), d(75), "End-semester examinations", "exam", "End-semester theory examinations."),
        (d(80), None, "Semester break begins", "holiday", "Semester break."),
        (d(5), None, "Last date: scholarship application", "deadline", "Apply with required documents."),
        (d(35), None, "Republic Day", "holiday", "National holiday."),
    ]
    for dt, end, title, kind, desc in cal:
        c.execute("INSERT INTO academic_calendar(date,end_date,title,kind,description,synthetic) VALUES(?,?,?,?,?,1)", (dt, end, title, kind, desc))
