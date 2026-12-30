"""The nine named specialist personas. They are configurations (identity, colour, block, scope, quick actions) over the shared
agents and one shared model - not nine separate services. SAGE is the master orchestrator."""

PERSONAS = {
    "ADMIRA": {"role": "Admissions, programmes, eligibility, fees, applications, scholarships and deadlines", "color": "#f59e0b", "block": "Admissions Office",
               "welcome": "Hi, I'm ADMIRA. Ask me about admissions, programmes, eligibility, fees and scholarships.",
               "quick": ["What is the admission process?", "Documents required for admission", "What scholarships are available?", "Fee structure for BTech"],
               "docs": ["admissions", "fees_scholarships", "kiet_official"], "intents": []},
    "ACADEMIX": {"role": "Curriculum, academic regulations, academic calendar and examinations", "color": "#2f8cff", "block": "Academic Affairs",
                 "welcome": "Hi, I'm ACADEMIX. I can help with exam rules, the academic calendar and regulations.",
                 "quick": ["Academic calendar", "When are the exams?", "What is the revaluation process?", "Attendance policy"],
                 "docs": ["exams", "attendance_leave"], "intents": ["calendar_info"]},
    "PLEASement": {"role": "Placements, companies, recruiters, training and verified placement statistics", "color": "#34d399", "block": "Placement Tower",
                   "welcome": "Hi, I'm PLEASement. Ask about drives, eligibility, applications and placement statistics.",
                   "quick": ["Upcoming placement drives", "Which drives am I eligible for?", "Placement statistics", "My placement applications"],
                   "docs": ["placements_policy"], "intents": ["placement_drives", "placement_eligibility", "placement_apply", "placement_status", "placement_stats"]},
    "CAMPUSIA": {"role": "Campus buildings, facilities, hostels, laboratories, transport, sports and directions", "color": "#22d3ee", "block": "Campus Hub",
                 "welcome": "Hi, I'm CAMPUSIA. Ask me where things are and about hostels, transport and facilities.",
                 "quick": ["Where is the cafeteria?", "Where is the sports complex?", "Hostel rules and timings", "Where is the medical centre?"],
                 "docs": ["hostel_mess", "campus_life"], "intents": ["campus_info"]},
    "EVENTRA": {"role": "Events, clubs, workshops, festivals and registrations", "color": "#ec4899", "block": "Events Hall",
                "welcome": "Hi, I'm EVENTRA. Ask me about upcoming events, clubs and workshops.",
                "quick": ["Upcoming events", "Any hackathon coming up?", "Sports events", "Workshops this month"], "docs": [], "intents": ["events_info"]},
    "LIBRIA": {"role": "Library timings, catalogue, policies, borrowing and digital resources", "color": "#a78bfa", "block": "Library",
               "welcome": "Hi, I'm LIBRIA. Ask me about the library, borrowing rules and digital resources.",
               "quick": ["Where is the library?", "Library borrowing rules", "How many books can I borrow?", "Digital library access"],
               "docs": ["library_it"], "intents": ["library_info"]},
    "GRIEVIA": {"role": "Grievances, complaint procedure, tickets and escalation", "color": "#fb7185", "block": "Helpdesk Tower",
                "welcome": "Hi, I'm GRIEVIA. I can raise a complaint ticket, track it, or connect you to a human.",
                "quick": ["Raise a ticket: ", "Show my tickets", "Talk to a human", "How do I file a grievance?"],
                "docs": ["certificates_services"], "intents": ["ticket_create", "ticket_status", "human_handoff"]},
    "SCHOLARA": {"role": "Student attendance, marks, results, timetable, fees and personal services", "color": "#60a5fa", "block": "Academics Tower",
                 "welcome": "Hi, I'm SCHOLARA. I can show your attendance, marks, timetable, fees and profile.",
                 "quick": ["Show my attendance", "Show my marks", "Today's timetable", "How much fee is pending?"],
                 "docs": [], "intents": ["attendance", "marks", "fees", "timetable", "profile"]},
    "FACULTIQ": {"role": "Faculty information, assigned classes and authorised student records", "color": "#facc15", "block": "Faculty Hub",
                 "welcome": "Hi, I'm FACULTIQ. I can show your assigned classes and the students in your scope.",
                 "quick": ["Show my assigned classes", "Upcoming events", "Academic calendar"], "docs": [], "intents": ["faculty_info"]},
}

INTENT_TO_PERSONA = {i: p for p, v in PERSONAS.items() for i in v["intents"]}
DOC_TO_PERSONA = {d: p for p, v in PERSONAS.items() for d in v["docs"]}

# fixed windows per intent (record-style answers); knowledge answers use "Ask <PERSONA>" in the persona's block
WINDOWS = {
    "attendance": "Attendance", "marks": "Marks", "timetable": "Timetable", "profile": "Profile", "fees": "Fees",
    "placement_drives": "Drives", "placement_eligibility": "Eligibility", "placement_apply": "Apply", "placement_status": "My Applications",
    "placement_stats": "Statistics", "ticket_create": "Raise Ticket", "ticket_status": "My Tickets", "human_handoff": "Human Support",
    "events_info": "Events", "calendar_info": "Calendar", "library_info": "Library Desk", "campus_info": "Directions", "faculty_info": "My Classes",
}


def persona_for(intent: str, sources: list | None = None) -> str | None:
    if intent in INTENT_TO_PERSONA:
        return INTENT_TO_PERSONA[intent]
    if intent in ("knowledge", "unknown") and sources:
        return DOC_TO_PERSONA.get(str(sources[0].get("doc", "")).replace(".md", ""))
    return None


def ui_for(intent: str, persona: str | None) -> dict | None:
    """Which block and window the frontend should light up."""
    if not persona:
        return {"tower": "Knowledge Tower", "window": "Ask Anything"} if intent in ("knowledge", "unknown") else None
    block = PERSONAS[persona]["block"]
    if intent == "fees":
        block = "Finance Tower"
    return {"tower": block, "window": WINDOWS.get(intent, f"Ask {persona}")}


def public_list() -> list[dict]:
    return [{"id": k, **{x: v[x] for x in ("role", "color", "block", "welcome", "quick")}} for k, v in PERSONAS.items()]
