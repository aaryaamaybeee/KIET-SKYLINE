"""Intent training data. Seeds (English + Hinglish) ko augment karke dataset banta hai.
Naye phrases add karna = SEEDS mein line add karo aur `python -m ml.train_intent` chalao."""
import random

COMPANIES = ["technova", "cloudnest", "datavista", "finedge", "infratek", "orbit aerospace",
             "tcs", "infosys", "wipro", "amazon", "google", "capgemini", "zoho"]

SEEDS: dict[str, list[str]] = {
    "greeting": [
        "hi", "hello", "hey", "hii", "helo", "good morning", "good evening", "good afternoon", "namaste",
        "hello helpdesk", "hey there", "hi bot", "kya haal hai", "namaskar", "hello sir", "hi assistant",
        "sup", "hey buddy", "salaam", "hello team",
    ],
    "thanks_bye": [
        "thanks", "thank you", "thanks a lot", "thank you so much", "shukriya", "dhanyavaad", "ok thanks",
        "bye", "goodbye", "see you later", "theek hai thanks", "ok bye", "great thank you", "got it thanks",
        "that helps thanks", "cool thanks bye", "bahut shukriya", "chalo bye", "thanks for the help",
    ],
    "knowledge": [
        "what is the admission process", "how can i apply for admission", "documents required for admission",
        "admission eligibility criteria", "how to cancel admission and refund", "is lateral entry available",
        "exam form kab bharna hai", "how to fill the examination form",
        "what is the revaluation process", "how to apply for re evaluation", "revaluation fee kitni hai",
        "what is the grading system", "how is cgpa calculated", "backlog exam rules", "how to clear a backlog",
        "what is the penalty for unfair means", "when are results declared", "contact number of exam cell",
        "what is the minimum attendance required for exams", "what is the attendance policy", "detention rules",
        "what is attendance condonation", "how to apply for medical leave", "on duty leave procedure",
        "how do i pay my fees online", "what are the fee payment methods",
        "what is the fee structure for btech", "what is the late fine for fees", "can i pay fees in installments",
        "what is the refund policy", "payment deducted but receipt not generated what to do",
        "what scholarships are available", "scholarship eligibility", "how to apply for scholarship",
        "how to get a hostel room", "hostel rules and timings", "hostel fees", "mess timings", "mess menu",
        "can i change my hostel room", "hostel leave policy", "library timings", "how many books can i issue",
        "library fine for late return", "how to access e resources", "how to connect to campus wifi",
        "forgot wifi password what to do", "how to get college email id", "computer lab timings",
        "how to get bonafide certificate", "transfer certificate process", "how to get noc for internship",
        "my id card is lost how to get duplicate", "character certificate kaise milega", "how to get transcript",
        "migration certificate process", "what clubs can i join", "when is the technical fest", "bus routes and transport fee",
        "medical facilities on campus", "is counselling available", "what is the anti ragging policy",
        "how to raise a grievance", "dress code in college", "mobile phone policy in campus", "sports quota and facilities",
        "what is the placement policy", "what is the one offer policy", "what is dream offer policy",
        "internship and pre placement offer policy", "pre placement training details", "how to prepare resume for placements",
        "hostel ke rules kya hain", "library kab khulti hai", "bonafide kaise milega", "scholarship ke liye kya karna hoga",
        "exam kab hain", "revaluation ka process kya hai", "bus ka route batao", "fees kaise bharte hain online",
        "wifi kaise chalu karu", "id card kho gaya kya karu", "mess ka time kya hai", "admission ke liye kaun se documents chahiye",
        "attendance policy kya hai college ki", "backlog clear kaise karte hain", "noc kaise milega internship ke liye",
        "college ki chutti kab hai", "hostel me kitni fees lagti hai", "scholarship ka form kahan bharna hai",
        "tell me about the college clubs", "kya college me gym hai", "when is the cultural fest", "college mein medical facility hai kya",
        "who handles the scholarship", "tell me about anti ragging helpline", "what is the cgpa to percentage formula",
        "what happens if i fail a subject", "how does condonation work", "is there an instalment facility for fees",
    ],
    "attendance": [
        "what is my attendance", "show my attendance", "mera attendance kitna hai", "attendance percentage",
        "my attendance in dbms", "am i short of attendance", "how many classes can i bunk", "kitni classes miss kar sakta hu",
        "subject wise attendance", "attendance shortage", "mere attendance kitni hai", "check my attendance",
        "is my attendance below 75", "how many classes do i need to attend", "am i in the detention list",
        "kya mera attendance kam hai", "attendance dikhao", "my overall attendance", "attendance in operating systems",
        "meri attendance kitni percent hai", "how many lectures can i skip", "mera attendance short toh nahi hai",
    ],
    "marks": [
        "show my marks", "what are my marks", "mere marks kitne hain", "ct1 marks", "my internal marks", "my results",
        "what did i score in dbms", "mid sem marks", "mera result", "marks in operating systems", "my grades",
        "how much did i get in ct 2", "internal marks kitne mile", "my average marks", "class test marks dikhao",
        "meri marks sheet", "show my ct scores", "mere ct ke marks batao", "subject wise marks", "how did i do in the class tests",
        "mujhe dbms me kitne marks mile",
    ],
    "fees": [
        "what is my fee due", "how much fees do i have to pay", "mera fees kitna baki hai", "my pending fees",
        "what is my fee due date", "last date to pay my fees", "my fee status", "have i paid my fees",
        "kitni fees bharni hai", "show my fee details", "my outstanding dues", "my fee balance", "mera fee status batao",
        "how much fee is left for me", "meri fees due kab hai", "how much have i paid so far", "my fee payment status",
        "mere upar kitna due hai",
    ],
    "timetable": [
        "what is my timetable", "today's classes", "aaj ki classes", "tomorrow's schedule", "kal ka time table",
        "monday timetable", "what classes do i have on friday", "my class schedule", "what is my next class",
        "mera timetable batao", "aaj kaun si class hai", "time table dikhao", "lecture timings today",
        "which room is my next class in", "wednesday ki classes", "do i have class tomorrow", "mera aaj ka schedule",
        "show timetable for thursday", "kal kaunse lectures hain", "what lectures do i have today",
    ],
    "profile": [
        "show my profile", "what is my cgpa", "my cgpa", "mera cgpa kitna hai", "my backlogs",
        "how many backlogs do i have", "my roll number", "my details", "mera section kaunsa hai",
        "which year am i in", "my department", "show my student details", "meri profile dikhao", "mere kitne backlogs hain",
        "what is my current cgpa", "which section am i in", "mera roll number kya hai", "my academic details",
    ],
    "placement_drives": [
        "upcoming placement drives", "which companies are coming", "show placement drives", "campus recruitment schedule",
        "open drives", "companies visiting campus", "kaun si companies aa rahi hain", "placement drive list",
        "any new drives", "upcoming campus drives", "jobs available on campus", "naukri ke liye kaun si company aa rahi hai",
        "drives this month", "last date to apply for drives", "list of companies for placement", "which drives are open now",
        "placement ke liye kaun kaun si company aayegi", "show me the current job openings", "new campus drive announcements",
    ],
    "placement_eligibility": [
        "am i eligible for placements", "which drives am i eligible for", "can i apply to {co}", "am i eligible for {co}",
        "eligibility for {co}", "kya main {co} ke liye eligible hu", "what is the cgpa cutoff for drives",
        "am i eligible for any company", "eligible companies for me", "mai kaun si company ke liye eligible hu",
        "check my placement eligibility", "why am i not eligible for {co}", "are backlogs allowed in drives",
        "can i sit for {co} drive", "mujhe kaunsi drives me baithna allowed hai", "meri eligibility check karo",
        "do i meet the criteria for {co}", "what is the eligibility for {co}",
    ],
    "placement_apply": [
        "apply for {co} drive", "i want to apply to {co}", "register me for {co}", "{co} me apply karna hai",
        "submit my application for {co}", "enroll me in the {co} placement drive", "mujhe {co} ke liye apply karna hai",
        "register for campus drive of {co}", "apply to {co} now", "please apply me to {co}", "{co} ke drive me register karo",
        "i would like to register for the {co} recruitment", "apply for this drive", "apply me for the drive",
    ],
    "placement_status": [
        "my placement applications", "status of my application", "which drives have i applied to",
        "have i applied for {co}", "meri applications dikhao", "application status", "am i shortlisted",
        "shortlist result", "did i get selected", "show my registered drives", "mene kahan kahan apply kiya hai",
        "what is my placement status", "my applied companies",
    ],
    "placement_stats": [
        "placement statistics", "what is the average package", "highest package this year", "how many students got placed",
        "placement percentage", "top recruiters", "last year placement record", "placement report",
        "kitne students placed hue", "average ctc", "branch wise placements", "median package", "placement record of the college",
        "how many companies visited last year", "college ka average package kitna hai", "highest ctc offered",
        "placement results this year",
    ],
    "ticket_create": [
        "i want to raise a complaint", "raise a ticket", "my wifi is not working in hostel", "complaint about mess food",
        "the fan in my room is broken", "there is a problem with my fee receipt", "create a support ticket", "report an issue",
        "my marks are wrong i want to complain", "hostel me paani nahi aa raha", "lab computer not working",
        "library me ac kharab hai", "i want to complain about", "log a request", "id card not received need help",
        "complaint darj karni hai", "ticket banao", "issue report karna hai", "water cooler not working in block c",
        "raise a ticket for this", "i am facing a problem with the portal login", "projector not working in classroom",
        "mere result me galti hai complaint karni hai", "bathroom not clean in hostel complaint", "internet is very slow in campus",
        "please register my complaint", "i need to report harassment", "my bus did not come today complaint",
        "mess me khana kharab tha complaint", "attendance galat lagi hai ticket raise karo", "i want to file a grievance",
    ],
    "ticket_status": [
        "status of my ticket", "track my complaint", "what happened to my complaint", "ticket status",
        "meri complaint ka kya hua", "any update on my ticket", "my open tickets", "complaint status batao",
        "show my tickets", "check ticket tkt 1001", "ticket tkt 1023 status", "kya meri complaint resolve hui",
        "has my complaint been resolved", "update on tkt 1005", "meri complaints dikhao", "my raised tickets",
        "when will my issue be resolved", "kab tak solve hoga mera issue",
    ],
    "human_handoff": [
        "i want to talk to a human", "connect me to a real person", "talk to staff", "i need a human agent",
        "can i speak to someone", "bot se baat nahi karni insaan se baat karao", "representative se baat karni hai",
        "call me back", "connect me to the helpdesk staff", "i want to speak to my counsellor", "escalate this",
        "please escalate my issue", "this bot is useless connect me to a person", "mujhe kisi insaan se baat karni hai",
        "give me a real agent", "i want to speak to an officer", "transfer me to a human", "staff se connect karo",
    ],
    "out_of_scope": [
        "what is the weather today", "tell me a joke", "who won the cricket match", "latest movie recommendations",
        "what is the capital of france", "write my assignment for me", "solve this math problem", "bitcoin price today",
        "recipe for pasta", "who is the prime minister", "song recommendations", "play some music", "mujhe joke sunao",
        "aaj ka mausam kaisa hai", "ipl score", "write a python program to sort a list", "who is your favorite actor",
        "tell me a story", "what is the stock price of tesla", "how to lose weight fast", "best phone under 20000",
    ],
}

# --- extra seeds: weak classes ko mazboot karne ke liye ---
SEEDS["out_of_scope"] += [
    "what is the price of gold today", "who is virat kohli", "tell me about bollywood news", "how to cook biryani",
    "translate this sentence to french", "what is the time in new york", "suggest a good web series", "write an essay on pollution",
    "can you do my homework", "who is the president of usa", "mujhe gaana sunao", "football score kya hai", "best laptop to buy",
    "how to make money online", "what is the meaning of life", "recommend a book to read", "tell me a riddle", "kya tum mujhse dosti karoge",
    "how is the weather in delhi", "flight ticket booking", "movie tickets near me", "what is machine learning in simple words",
]
SEEDS["placement_status"] += [
    "have i been shortlisted for any company", "check my application status for drives", "which companies did i register for",
    "meri registered drives kaun si hain", "list of drives i applied", "did my application get accepted", "result of my placement application",
    "placement me meri application ka status", "am i selected for the interview", "show companies i have applied to",
    "what happened to my application", "mera application accept hua kya",
]
SEEDS["placement_drives"] += [
    "which companies will visit next week", "list upcoming recruiters", "show all active placement openings",
    "kaun si company ka drive kab hai", "campus drives ki list dikhao", "what drives are scheduled this semester",
    "show open recruitment drives", "placement calendar", "companies hiring from our college", "drive dates batao",
]
SEEDS["marks"] += [
    "what are my class test results", "show my marks in all subjects", "my sessional marks", "mera ct 1 ka result",
    "how many marks did i get", "marks of my last test", "show scores", "my marks in computer networks",
]
SEEDS["ticket_create"] += [
    "i have a problem and need support", "something is broken in my hostel room please fix", "log a complaint about the bus service",
    "complaint: the wifi in library is down", "register a complaint about faculty behaviour", "my fee receipt shows wrong amount raise issue",
    "i want to report a problem", "please open a ticket for my certificate delay", "my scholarship amount has not come create a ticket",
    "the lights in classroom 204 are not working", "kuch kharab hai hostel me complaint karni hai",
]
SEEDS["fees"] += [
    "how much tuition fee is pending on my account", "mera fees pending hai kya", "show my fee receipts and dues", "do i have any dues",
]
SEEDS["thanks_bye"] += ["okay thanks that is all", "nice thanks", "thank u", "tysm", "ok done thanks", "alright bye", "thnx"]

# --- round 3: real-world phrasing patterns (problem statements, planning questions, comparisons) ---
SEEDS["ticket_create"] += [
    "payment got deducted but i did not get the receipt", "paisa cut gaya par receipt nahi mili", "i filled the exam form but admit card is not available",
    "my marks are entered wrongly please correct", "number galat chadha hai sudharo", "scholarship money has not been credited yet",
    "i was charged twice for the same fee", "hostel room key is lost need replacement help", "faculty is not taking classes regularly complaint",
    "my certificate application is stuck for many days", "the portal shows error when i try to submit", "senior is troubling me in hostel",
    "water purifier is broken in block b", "bus driver was rude today", "mess food had insects complaint",
]
SEEDS["attendance"] += [
    "can i skip class tomorrow and still stay above 75", "how many more lectures can i miss in dbms", "if i miss tomorrow will i fall short",
    "kal class chhod doon to attendance short hogi kya", "attendance kitni chahiye mujhe 75 tak pahunchne ke liye", "which subjects am i short in",
]
SEEDS["placement_stats"] += [
    "which company pays the highest package", "which company offered the most ctc", "kaun si company sabse zyada package deti hai",
    "how many offers did each company give", "what was the median salary last year", "sabse zyada placements kis branch me hue",
]
SEEDS["placement_eligibility"] += [
    "what is the package at {co} and can i sit for it", "{co} ke liye kya criteria hai", "do i qualify for {co} drive with my cgpa",
    "mere cgpa se kaun si companies me baith sakta hu", "can i sit for {co} with one backlog",
]
SEEDS["knowledge"] += [
    "how many marks are needed to pass a subject", "pass hone ke liye kitne marks chahiye", "what is the passing criteria",
    "what happens if i come late to hostel at night", "hostel me late aane par kya hota hai", "what is the procedure if i lose my admit card",
    "how are internal marks calculated", "what is the minimum cgpa for scholarship", "can i change my branch",
]
SEEDS["timetable"] += ["kal kitne baje college jaana hai", "what time does my first class start tomorrow", "kal ki pehli class kaunsi hai"]

PREFIX = ["", "", "", "please ", "bhai ", "sir ", "hello ", "hi, ", "mujhe batao ", "can you tell me ", "i want to know ",
          "excuse me ", "ek baat batao ", "help: "]
SUFFIX = ["", "", "", " please", " pls", " urgent", " batao", " bataiye", "?", " ?", " asap", " yaar"]


def _fill(text: str, rng: random.Random) -> str:
    return text.replace("{co}", rng.choice(COMPANIES)) if "{co}" in text else text


def augment(seed: str, n: int, rng: random.Random) -> list[str]:
    out = {_fill(seed, rng)}
    tries = 0
    while len(out) < n and tries < n * 8:
        tries += 1
        t = _fill(seed, rng)
        if rng.random() < 0.7:
            t = rng.choice(PREFIX) + t + rng.choice(SUFFIX)
        if rng.random() < 0.15:  # typo noise: ek letter drop (real users typos karte hain)
            i = rng.randrange(len(t))
            t = t[:i] + t[i + 1:]
        out.add(t.strip())
    return list(out)


def build_dataset(variants: int = 8, seed: int = 42):
    """Returns list of (text, intent, seed_id). seed_id group split ke liye (data leakage rokne ke liye)."""
    rng = random.Random(seed)
    rows = []
    for intent, seeds in SEEDS.items():
        for sid, s in enumerate(seeds):
            for t in augment(s, variants, rng):
                rows.append((t, intent, f"{intent}:{sid}"))
    return rows


SEEDS["events_info"] = [
    "upcoming events", "what events are happening this month", "any hackathon coming up", "is there a workshop next week",
    "tell me about the tech fest", "when is the cultural night", "sports events in college", "which clubs are there in college",
    "events kab hain", "koi workshop hai kya", "cricket tournament kab hai", "show me college events", "upcoming seminars",
    "is there any competition this week", "how to join the coding club", "any event for first year students", "fest ki dates batao",
    "college me kya events hain", "next event in college", "past events list", "when is the startup pitch day", "blood donation camp date",
    "workshops this month", "annual day kab hai", "hackathon ki date",
]
SEEDS["calendar_info"] = [
    "academic calendar", "when are the semester exams", "mid sem exam dates", "exam schedule", "what are the holidays",
    "holiday list", "when do classes start", "last date for exam form", "fee payment last date", "when are results declared",
    "when does the semester break start", "date sheet for exams", "end sem exams kab hain", "chhutti kab hai", "exam kab shuru honge",
    "what is the deadline for scholarship application", "next holiday", "important dates this month", "when are practical exams",
    "result kab aayega", "semester kab khatam hoga", "exam form ki last date", "any holiday next week", "calendar of this semester",
]
SEEDS["library_info"] = [
    "where is the library", "library timings", "how many books can i borrow", "library borrowing rules", "how to renew a book",
    "library fine for late return", "digital library access", "does the library have journals", "library kab khulti hai",
    "library ka time kya hai", "can i borrow books during exams", "library membership card", "reading room timings",
    "how to access e resources", "library me kitni books mil sakti hain", "is there a library catalogue", "who is the librarian",
    "book return kaise karte hain", "library closed on sunday", "e journals access",
]
SEEDS["campus_info"] = [
    "where is the cafeteria", "where is the sports complex", "how do i reach the auditorium", "where is the medical centre",
    "location of the examination cell", "where can i find the placement cell", "which building is the grievance cell in",
    "directions to the innovation centre", "where is the main gate", "campus map", "where is the transport bay",
    "college bus pickup point", "cafeteria kahan hai", "medical centre kahan hai", "auditorium kidhar hai", "parking kahan hai",
    "where is the girls hostel", "where is the computer lab", "gym kahan hai", "where is the administration block",
]
SEEDS["faculty_info"] = [
    "show my assigned classes", "which classes do i teach", "my students list", "how many students are in my classes",
    "my assigned subjects", "faculty dashboard", "students in my department", "meri classes kaun si hain", "mere students kitne hain",
    "which subjects am i teaching", "my teaching assignments", "list my classes", "mere assigned subjects",
]
